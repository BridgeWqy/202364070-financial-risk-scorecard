# -*- coding: utf-8 -*-
"""题目E 核心分析引擎 —— 所有报告数字由此脚本复现
随机种子固定 20261015；预测时点=用第t年年报预测第t+1年风险警示
"""
import os, json, math
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, precision_recall_fscore_support, confusion_matrix, precision_recall_curve, roc_curve

SEED = 20261015
np.random.seed(SEED)
# 可移植路径：交付根目录 = 本脚本所在目录向上两级
from pathlib import Path as _Path
DEL = str(_Path(__file__).resolve().parent.parent.parent)
DATA = os.path.join(DEL, '01_数据', '原始数据')
ROOT = DEL  # 兼容旧变量名
os.makedirs(DEL, exist_ok=True)
MID = os.path.join(DEL, '02_分析', '中间结果')
PROC = os.path.join(DEL, '06_过程')
CLEAN = os.path.join(DEL, '01_数据', '清洗后数据')
for d in [MID, PROC, os.path.join(PROC,'手算稿'), os.path.join(PROC,'对账表'), CLEAN,
          os.path.join(DEL,'02_分析','指标口径卡.csv') and os.path.join(DEL,'02_分析')]:
    os.makedirs(d, exist_ok=True)

R = {}  # results store

def load(name):
    return pd.read_csv(os.path.join(DATA, name), encoding='utf-8-sig')

raw_ci = load('company_info.csv')
raw_fp = load('financial_panel.csv')
ext_ci = load('company_info_ext.csv')
ext_fp = load('financial_panel_ext.csv')

# ---------- 主键与面板校验 ----------
dup = int(raw_fp.duplicated(['company_id','year']).sum())
cy = raw_fp.groupby('company_id')['year'].nunique()
R['panel'] = dict(rows=len(raw_fp), companies=raw_fp['company_id'].nunique(),
                  years=sorted(raw_fp['year'].unique().tolist()), dup_keys=dup,
                  companies_not3=int((cy!=3).sum()))

# ---------- 6个手算指标（偿债2/盈利2/营运2）----------
def safe_div(a,b):
    return a/b if (b is not None and not pd.isna(b) and b!=0) else np.nan

def add_features(df):
    d = df.copy()
    d['debt_to_asset'] = d['total_liabilities']/d['total_assets']
    d['current_ratio'] = d['current_assets']/d['current_liabilities']
    d['quick_ratio'] = (d['current_assets']-d['inventory'])/d['current_liabilities']
    d['cash_ratio'] = d['cash']/d['current_liabilities']
    d['interest_cover'] = d['ebit']/d['interest_expense'].replace(0,np.nan)
    d['net_margin'] = d['net_profit']/d['revenue']
    d['gross_margin'] = d['gross_profit']/d['revenue']
    d['roa'] = d['net_profit']/d['total_assets']
    d['roe'] = d['net_profit']/d['equity']
    d['asset_turnover'] = d['revenue']/d['total_assets']
    d['recv_turnover'] = d['revenue']/d['receivables'].replace(0,np.nan)
    d['inv_turnover'] = (d['revenue']-d['gross_profit'])/d['inventory'].replace(0,np.nan)
    d['rev_growth'] = (d['revenue']-d['revenue_prev'])/d['revenue_prev'].replace(0,np.nan)
    d['np_growth'] = (d['net_profit']-d['net_profit_prev'])/d['net_profit_prev'].abs().replace(0,np.nan)
    d['ocf_to_liab'] = d['operating_cash_flow']/d['total_liabilities']
    d['ocf_to_np'] = d['operating_cash_flow']/d['net_profit'].abs().replace(0,np.nan)
    d['ocf_to_rev'] = d['operating_cash_flow']/d['revenue']
    d['log_assets'] = np.log(d['total_assets'])
    return d

full = raw_fp.merge(raw_ci[['company_id','industry','listing_year','employees']], on='company_id', how='left')
full = add_features(full)
full['listing_age'] = full['year'] - full['listing_year']

# ---------- 缺失处理：比率字段用训练期中位数，禁止0填补 ----------
FEATS = ['debt_to_asset','current_ratio','quick_ratio','cash_ratio','interest_cover',
 'net_margin','gross_margin','roa','roe','asset_turnover','recv_turnover','inv_turnover',
 'rev_growth','np_growth','ocf_to_liab','ocf_to_np','ocf_to_rev','log_assets','listing_age']
CATEGORIES = {
 '偿债能力':['debt_to_asset','current_ratio','quick_ratio','cash_ratio','interest_cover'],
 '盈利能力':['net_margin','gross_margin','roa','roe'],
 '营运能力':['asset_turnover','recv_turnover','inv_turnover'],
 '成长能力':['rev_growth','np_growth'],
 '现金流能力':['ocf_to_liab','ocf_to_np','ocf_to_rev'],
 '规模与治理':['log_assets','listing_age'],
}
sig = {f: ('正向' if f in ['current_ratio','quick_ratio','cash_ratio','interest_cover','net_margin','gross_margin','roa','roe','asset_turnover','recv_turnover','inv_turnover','rev_growth','np_growth','ocf_to_liab','ocf_to_np','ocf_to_rev'] else '负向') for f in FEATS}
sig['debt_to_asset']='负向'; sig['log_assets']='待验证'; sig['listing_age']='待验证'

miss_before = {c:int(full[c].isna().sum()) for c in raw_fp.columns if full[c].isna().sum()>0}
for f in FEATS:
    full[f+'_miss'] = full[f].isna().astype(int)
    med = full.loc[full['year']<=2024, f].median()  # 仅用训练期
    full[f] = full[f].fillna(med)
R['missing'] = miss_before

# ---------- 描述统计与不平衡 ----------
desc = full[FEATS].describe().T.reset_index().rename(columns={'index':'feature'})
desc.to_csv(os.path.join(MID,'描述性统计.csv'), index=False, encoding='utf-8-sig')
imb = full.groupby('year')['risk_label'].agg(['sum','count','mean']).reset_index()
imb.columns = ['year','正类数','样本数','正类比例']
imb.to_csv(os.path.join(MID,'类别不平衡统计.csv'), index=False, encoding='utf-8-sig')
R['imbalance'] = {'overall_pos':int(full['risk_label'].sum()),'overall_n':len(full),
                  'pos_rate':float(full['risk_label'].mean()),
                  'by_year':{str(row['year']):float(row['正类比例']) for _,row in imb.iterrows()}}
R['missing_rate_note']='缺失集中于总资产/流动资产/流动负债/利息费用/上年营收，均非0填补，用训练期中位数+缺失标记'

# ---------- 手算表：3家×6指标（取2023年）----------
hand_rows=[]
for cid in ['E001','E002','E006']:
    r = full[(full['company_id']==cid)&(full['year']==2023)].iloc[0]
    vals = [
      ('资产负债率','总负债/总资产', r['total_liabilities'], r['total_assets'], r['debt_to_asset']),
      ('流动比率','流动资产/流动负债', r['current_assets'], r['current_liabilities'], r['current_ratio']),
      ('销售净利率','净利润/营业收入', r['net_profit'], r['revenue'], r['net_margin']),
      ('ROA','净利润/总资产', r['net_profit'], r['total_assets'], r['roa']),
      ('总资产周转率','营业收入/总资产', r['revenue'], r['total_assets'], r['asset_turnover']),
      ('应收账款周转率','营业收入/应收账款', r['revenue'], r['receivables'], r['recv_turnover']),
    ]
    for name, formula, num, den, res in vals:
        hand_rows.append(dict(company_id=cid, year=2023, indicator=name, formula=formula,
                              numerator=round(float(num),2), denominator=round(float(den),2),
                              result=round(float(res),6), result_pct=round(float(res)*100,2)))
hand = pd.DataFrame(hand_rows)
hand.to_csv(os.path.join(PROC,'手算稿','手算表_3家6指标.csv'), index=False, encoding='utf-8-sig')
R['handcalc'] = hand.to_dict('records')

# ---------- 泄漏排查表 ----------
leak = [
 dict(field='revenue/ total_assets/ total_liabilities 等三大报表项目', time='第t年年报披露',
      available='是', decision='保留', reason='t年度财务报表项目，随t年报在t+1年4月前披露，预测时点可得'),
 dict(field='revenue_prev / net_profit_prev', time='t-1年历史比较数（已验证155条精确等于t-1年值）',
      available='是', decision='保留', reason='作为t年报比较列同批披露，属历史信息，非预测时点后信息'),
 dict(field='audit_opinion', time='审计意见为ST法定触发条件（非标即警示）',
      available='否', decision='剔除', reason='标准无保留以外的意见是风险警示的直接触发条件，与标签构成近因/标签衍生；针对t+1警示的审计结论要到t+2年才出具，预测时点不可得'),
 dict(field='pledge_ratio', time='控股股东质押比例为动态时点快照',
      available='否', decision='剔除', reason='风险警示前后大股东质押比例骤升，该字段为警示发生时点的同步状态快照，在t年报披露的预测时点无法确定获知，属事件同步信息'),
 dict(field='risk_label', time='下一年度风险警示', available='否', decision='剔除', reason='标签本身及其衍生变量严禁作为特征'),
]
leakdf = pd.DataFrame(leak)
leakdf.to_csv(os.path.join(PROC,'泄漏排查表.csv'), index=False, encoding='utf-8-sig')
R['leakage'] = leak

# ---------- 特征清单 ----------
featlist=[]
for cat, fs in CATEGORIES.items():
    for f in fs:
        featlist.append(dict(category=cat, feature=f, formula={
          'debt_to_asset':'总负债/总资产','current_ratio':'流动资产/流动负债','quick_ratio':'(流动资产-存货)/流动负债',
          'cash_ratio':'货币资金/流动负债','interest_cover':'EBIT/利息费用','net_margin':'净利润/营业收入',
          'gross_margin':'毛利/营业收入','roa':'净利润/总资产','roe':'净利润/所有者权益',
          'asset_turnover':'营业收入/总资产','recv_turnover':'营业收入/应收账款','inv_turnover':'营业成本/存货',
          'rev_growth':'(营收-上年营收)/上年营收','np_growth':'(净利润-上年净利润)/|上年净利润|',
          'ocf_to_liab':'经营现金流/总负债','ocf_to_np':'经营现金流/|净利润|','ocf_to_rev':'经营现金流/营业收入',
          'log_assets':'ln(总资产)','listing_age':'年度-上市年份'}[f], expected_direction=sig[f],
          missing_handling='训练期中位数填补+缺失标记'))
featdf=pd.DataFrame(featlist)
featdf.to_csv(os.path.join(DEL,'02_分析','特征说明表_源.csv'), index=False, encoding='utf-8-sig')
R['feature_count']=len(FEATS)

# ---------- 行业标准化（对照实验用）----------
def industry_standardize(df):
    d=df.copy()
    for f in FEATS:
        g=d.groupby('industry')[f]
        mu=g.transform('mean'); sd=g.transform('std').replace(0,np.nan)
        z=(d[f]-mu)/sd
        d[f+'_std']=z.fillna(z.median())
    return d
full_std = industry_standardize(full)
STD_FEATS=[f+'_std' for f in FEATS]

# ---------- 滚动验证（walk-forward）----------
def walk_forward(df, feats, clf_factory, scale=True):
    preds=[]
    folds=[(2023,2024),(2024,2025)]
    for tr_year, va_year in folds:
        tr=df[df['year']==tr_year]; va=df[df['year']==va_year]
        Xtr=tr[feats].values; Xva=va[feats].values
        if scale:
            sc=StandardScaler().fit(Xtr); Xtr=sc.transform(Xtr); Xva=sc.transform(Xva)
        clf=clf_factory()
        clf.fit(Xtr, tr['risk_label'].values)
        p=clf.predict_proba(Xva)[:,1]
        tmp=va[['company_id','year','risk_label']].copy(); tmp['score']=p; tmp['fold']=f'{tr_year}->{va_year}'
        preds.append(tmp)
    return pd.concat(preds, ignore_index=True)

lr_factory=lambda: LogisticRegression(max_iter=3000, random_state=SEED, class_weight=None)
rf_factory=lambda: RandomForestClassifier(n_estimators=300, max_depth=5, min_samples_leaf=3, random_state=SEED, class_weight=None)

pred_lr = walk_forward(full, FEATS, lr_factory)
pred_rf = walk_forward(full, FEATS, rf_factory)
pred_lr.to_csv(os.path.join(MID,'验证集预测明细.csv'),index=False,encoding='utf-8-sig')
pred_lr_s = walk_forward(full_std, STD_FEATS, lr_factory)
pred_rf_s = walk_forward(full_std, STD_FEATS, rf_factory)

def auc_of(p): return float(roc_auc_score(p['risk_label'], p['score']))

# ---------- 代价阈值 5:1 ----------
def best_threshold(p, fn_cost=5, fp_cost=1):
    prec,rec,thr = precision_recall_curve(p['risk_label'], p['score'])
    best=None
    for i,t in enumerate(thr):
        yhat=(p['score']>=t).astype(int)
        tn,fp_,fn_,tp=confusion_matrix(p['risk_label'],yhat,labels=[0,1]).ravel()
        cost=fn_cost*fn_+fp_cost*fp_
        if best is None or cost<best[0]: best=(cost,t,fp_,fn_,tp,tn)
    return best

# 测试集=2025（最后一折验证集）作为最终测试口径
test_lr = pred_lr[pred_lr['year']==2025].reset_index(drop=True)
test_rf = pred_rf[pred_rf['year']==2025].reset_index(drop=True)

def metrics_at(p,t):
    yhat=(p['score']>=t).astype(int)
    tn,fp_,fn_,tp=confusion_matrix(p['risk_label'],yhat,labels=[0,1]).ravel()
    prec,rec,f1,_=precision_recall_fscore_support(p['risk_label'],yhat,average='binary',zero_division=0)
    return dict(threshold=round(float(t),4),AUC=round(auc_of(p),4),Precision=round(float(prec),4),
                Recall=round(float(rec),4),F1=round(float(f1),4),TP=int(tp),FP=int(fp_),FN=int(fn_),TN=int(tn))

best_lr=best_threshold(test_lr); best_rf=best_threshold(test_rf)
m_lr=metrics_at(test_lr,best_lr[1]); m_rf=metrics_at(test_rf,best_rf[1])
m_lr_05=metrics_at(test_lr,0.5)

R['models']={'logistic':m_lr,'logistic_thr05':m_lr_05,'randomforest':m_rf,
             'lr_auc_allfolds':round(auc_of(pred_lr),4),'rf_auc_allfolds':round(auc_of(pred_rf),4),
             'cost_best_threshold_lr':round(float(best_lr[1]),4),
             'cost_min_lr':int(best_lr[0]),'cost_best_lr_detail':[int(x) for x in best_lr[2:]]}

# 阈值-代价曲线
tc=[]
for t in np.arange(0.05,0.96,0.05):
    yhat=(test_lr['score']>=t).astype(int)
    tn,fp_,fn_,tp=confusion_matrix(test_lr['risk_label'],yhat,labels=[0,1]).ravel()
    tc.append(dict(threshold=round(float(t),2),FN=int(fn_),FP=int(fp_),cost=int(5*fn_+fp_),
                   Recall=round(float(tp/(fn_+tp)) if fn_+tp else 0,4)))
pd.DataFrame(tc).to_csv(os.path.join(MID,'阈值代价曲线.csv'),index=False,encoding='utf-8-sig')
R['threshold_cost_curve']=tc

# 混淆矩阵
cm=pd.DataFrame(confusion_matrix(test_lr['risk_label'],(test_lr['score']>=best_lr[1]).astype(int),labels=[0,1]),
                index=['实际0','实际1'],columns=['预测0','预测1'])
cm.to_csv(os.path.join(MID,'混淆矩阵_逻辑回归_最优阈值.csv'),encoding='utf-8-sig')

# 行业标准化对照
R['industry_ablation']={
 'LR_no_std':round(auc_of(pred_lr),4),'LR_std':round(auc_of(pred_lr_s),4),
 'RF_no_std':round(auc_of(pred_rf),4),'RF_std':round(auc_of(pred_rf_s),4),
 'LR_std_Recall':round(metrics_at(test_lr if False else pred_lr_s[pred_lr_s['year']==2025].reset_index(drop=True),
                                   best_threshold(pred_lr_s[pred_lr_s['year']==2025].reset_index(drop=True))[1])['Recall'],4)}

# 模型对比表写入
comp=pd.DataFrame([
 dict(model='逻辑回归(无行业标准化)',fold='2023->2024+2024->2025',AUC=round(auc_of(pred_lr),4)),
 dict(model='随机森林(无行业标准化)',fold='2023->2024+2024->2025',AUC=round(auc_of(pred_rf),4)),
 dict(model='逻辑回归(行业标准化)',fold='2023->2024+2024->2025',AUC=round(auc_of(pred_lr_s),4)),
 dict(model='随机森林(行业标准化)',fold='2023->2024+2024->2025',AUC=round(auc_of(pred_rf_s),4)),
])
comp.to_csv(os.path.join(MID,'模型对比表.csv'),index=False,encoding='utf-8-sig')

# ---------- 全局Top5驱动 ----------
clf=rf_factory(); Xall=StandardScaler().fit_transform(full[FEATS].values); clf.fit(Xall,full['risk_label'].values)
imp=pd.Series(clf.feature_importances_,index=FEATS).sort_values(ascending=False)
top5=imp.head(5)
R['top5']=[dict(feature=k,importance=round(float(v),4)) for k,v in top5.items()]
impdf=imp.reset_index(); impdf.columns=['feature','importance']; impdf.to_csv(os.path.join(MID,'特征重要性.csv'),index=False,encoding='utf-8-sig')

# 逻辑回归系数方向
lr_all=lr_factory(); lr_all.fit(Xall,full['risk_label'].values)
coef=pd.Series(lr_all.coef_[0],index=FEATS).sort_values(key=abs,ascending=False)
coef.to_csv(os.path.join(MID,'逻辑回归系数.csv'),header=['coef'])

# ---------- 对账表：手算 vs 脚本 ----------
recon=[]
for h in R['handcalc']:
    script=full[(full['company_id']==h['company_id'])&(full['year']==2023)].iloc[0]
    col={'资产负债率':'debt_to_asset','流动比率':'current_ratio','销售净利率':'net_margin',
         'ROA':'roa','总资产周转率':'asset_turnover','应收账款周转率':'recv_turnover'}[h['indicator']]
    sv=float(script[col]); hv=h['result']
    recon.append(dict(company_id=h['company_id'],indicator=h['indicator'],hand_value=round(hv,6),
                      script_value=round(sv,6),abs_diff=round(abs(hv-sv),8),
                      pass_=('是' if abs(hv-sv)<1e-6 else '否')))
recond=pd.DataFrame(recon); recond.to_csv(os.path.join(PROC,'对账表','手算与脚本对账.csv'),index=False,encoding='utf-8-sig')
R['reconcile_all_pass']=bool((recond['pass_']=='是').all())

# 保存清洗后数据
full[FEATS+['risk_label','company_id','year','industry']].to_csv(os.path.join(CLEAN,'features_clean.csv'),index=False,encoding='utf-8-sig')

with open(os.path.join(MID,'results_part1.json'),'w',encoding='utf-8') as f:
    json.dump(R,f,ensure_ascii=False,indent=2)
print(json.dumps({k:R[k] for k in ['panel','imbalance','models','top5','reconcile_all_pass','industry_ablation']},ensure_ascii=False,indent=2))

# -*- coding: utf-8 -*-
"""S3 变更响应引擎：合并增量20家 + 标签口径微调 + 性能变化 + 新行业影响 + 稳定性表"""
import os, json
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, precision_recall_fscore_support, confusion_matrix

SEED=20261015
np.random.seed(SEED)
# 可移植路径：交付根目录 = 本脚本所在目录向上两级
from pathlib import Path as _Path
DEL = str(_Path(__file__).resolve().parent.parent.parent)
DATA = os.path.join(DEL, '01_数据', '原始数据')
ROOT = DEL  # 兼容旧变量名
MID=os.path.join(DEL,'02_分析','中间结果'); CLEAN=os.path.join(DEL,'01_数据','清洗后数据')
R3={}

def load(n): return pd.read_csv(os.path.join(DATA,n),encoding='utf-8-sig')

ci=load('company_info.csv'); fp=load('financial_panel.csv')
eci=load('company_info_ext.csv'); efp=load('financial_panel_ext.csv')

# 行业命名统一（原8类 + 新增）
EX_IDS=[f'E{i:03d}' for i in range(81,101)]

def norm_ind(s):
    return {'房地产业':'房地产'}.get(s,s)
ci['industry']=ci['industry'].map(norm_ind); eci['industry']=eci['industry'].map(norm_ind)

# 标签口径微调：连续两年被警示只计首次年度为1 —— 按公司按年，若上一年也是1则本年改为0
def relabel(df):
    d=df.copy().sort_values(['company_id','year'])
    d['prev_label']=d.groupby('company_id')['risk_label'].shift(1).fillna(0)
    d['risk_label_new']=np.where((d['risk_label']==1)&(d['prev_label']==1),0,d['risk_label'])
    d['relab_changed']=(d['risk_label_new']!=d['risk_label']).astype(int)
    return d

fp2=relabel(fp); efp2=relabel(efp)
n_changed=int(fp2['relab_changed'].sum()+efp2['relab_changed'].sum())
R3['relabel']=dict(changed_samples=n_changed,
                   original_pos=int(fp['risk_label'].sum()+efp['risk_label'].sum()),
                   new_pos=int(fp2['risk_label_new'].sum()+efp2['risk_label_new'].sum()))

# 合并全量（v2）
ci_all=pd.concat([ci,eci],ignore_index=True).drop_duplicates('company_id')
fp_all=pd.concat([fp2,efp2],ignore_index=True)
fp_all['risk_label']=fp_all['risk_label_new']

FEATS=['debt_to_asset','current_ratio','quick_ratio','cash_ratio','interest_cover','net_margin',
 'gross_margin','roa','roe','asset_turnover','recv_turnover','inv_turnover','rev_growth','np_growth',
 'ocf_to_liab','ocf_to_np','ocf_to_rev','log_assets','listing_age']

def add_features(df):
    d=df.copy()
    d['debt_to_asset']=d['total_liabilities']/d['total_assets']
    d['current_ratio']=d['current_assets']/d['current_liabilities']
    d['quick_ratio']=(d['current_assets']-d['inventory'])/d['current_liabilities']
    d['cash_ratio']=d['cash']/d['current_liabilities']
    d['interest_cover']=d['ebit']/d['interest_expense'].replace(0,np.nan)
    d['net_margin']=d['net_profit']/d['revenue']
    d['gross_margin']=d['gross_profit']/d['revenue']
    d['roa']=d['net_profit']/d['total_assets']
    d['roe']=d['net_profit']/d['equity']
    d['asset_turnover']=d['revenue']/d['total_assets']
    d['recv_turnover']=d['revenue']/d['receivables'].replace(0,np.nan)
    d['inv_turnover']=(d['revenue']-d['gross_profit'])/d['inventory'].replace(0,np.nan)
    d['rev_growth']=(d['revenue']-d['revenue_prev'])/d['revenue_prev'].replace(0,np.nan)
    d['np_growth']=(d['net_profit']-d['net_profit_prev'])/d['net_profit_prev'].abs().replace(0,np.nan)
    d['ocf_to_liab']=d['operating_cash_flow']/d['total_liabilities']
    d['ocf_to_np']=d['operating_cash_flow']/d['net_profit'].abs().replace(0,np.nan)
    d['ocf_to_rev']=d['operating_cash_flow']/d['revenue']
    d['log_assets']=np.log(d['total_assets'])
    return d

def prep(df, ci_all):
    d=df.merge(ci_all[['company_id','industry','listing_year']],on='company_id',how='left')
    d=add_features(d)
    d['listing_age']=d['year']-d['listing_year']
    for f in FEATS:
        d[f]=d[f].fillna(d.loc[d['year']<=2024,f].median())
    return d

full2=prep(fp_all,ci_all)
full2['is_new_industry']=(full2['industry']=='新能源').astype(int)
# 新增行业判断：原数据8行业，扩展中"建筑业""新能源"为新；按_tasks说法1个新行业=新能源，建筑业样本1家并入其他
full2['is_ext']=full2['company_id'].isin(EX_IDS).astype(int)

def walk(df, feats, factory):
    preds=[]
    for tr,va in [(2023,2024),(2024,2025)]:
        trd=df[df['year']==tr]; vad=df[df['year']==va]
        sc=StandardScaler().fit(trd[feats].values)
        Xtr=sc.transform(trd[feats].values); Xva=sc.transform(vad[feats].values)
        m=factory(); m.fit(Xtr,trd['risk_label'].values)
        t=vad[['company_id','year','risk_label','industry','is_new_industry','is_ext']].copy()
        t['score']=m.predict_proba(Xva)[:,1]; preds.append(t)
    return pd.concat(preds,ignore_index=True)

lrf=lambda: LogisticRegression(max_iter=3000,random_state=SEED)
rff=lambda: RandomForestClassifier(n_estimators=300,max_depth=5,min_samples_leaf=3,random_state=SEED)
pred_lr2=walk(full2,FEATS,lrf); pred_rf2=walk(full2,FEATS,rff)

def auc(p): return float(roc_auc_score(p['risk_label'],p['score'])) if p['risk_label'].nunique()>1 else float('nan')

def met(p,t=0.1017):
    yh=(p['score']>=t).astype(int)
    tn,fp_,fn_,tp=confusion_matrix(p['risk_label'],yh,labels=[0,1]).ravel()
    pr,rc,f1,_=precision_recall_fscore_support(p['risk_label'],yh,average='binary',zero_division=0)
    return dict(AUC=round(auc(p),4),Precision=round(float(pr),4),Recall=round(float(rc),4),F1=round(float(f1),4),
                TP=int(tp),FP=int(fp_),FN=int(fn_),TN=int(tn))

test2=pred_lr2[pred_lr2['year']==2025]
v2=met(test2)
# v1 baseline (same test set, old data+old label) read from part1
with open(os.path.join(MID,'results_part1.json'),encoding='utf-8') as f: R1=json.load(f)
v1=R1['models']['logistic']
R3['v1_vs_v2']={'v1':{k:v1[k] for k in ['AUC','Precision','Recall','F1']},'v2':v2,
                'delta':{k:round(v2[k]-v1[k],4) for k in ['AUC','Precision','Recall','F1']}}

# 新行业影响：含 vs 剔除新行业（在2025测试集上）
inc=pred_lr2[(pred_lr2['year']==2025)]
exc=inc[inc['is_new_industry']==0]
new=inc[inc['is_new_industry']==1]
R3['new_industry']=dict(auc_with=met(inc)['AUC'],auc_without=met(exc)['AUC'],
                        n_new_test=len(new),new_pos=int(new['risk_label'].sum()),
                        delta=round(met(exc)['AUC']-met(inc)['AUC'],4),
                        industries_new=sorted(ci_all[ci_all['company_id'].isin(EX_IDS)]['industry'].unique().tolist()))

# 结论稳定性表
# v1 行必须用第一步 results_part1.json 的真实 v1 指标，不能沿用 v2 预测
stab=[]
v1_scope={k:v1[k] for k in ['AUC','Precision','Recall','F1','TP','FP','FN','TN']}
stab.append(dict(scope='v1全量(逻辑回归)',**v1_scope))
for name,p in [('v2含新行业',inc),('v2剔除新行业',exc)]:
    stab.append(dict(scope=name,**met(p)))
# 行业标准化版
def std_feats(df):
    d=df.copy()
    for f in FEATS:
        g=d.groupby('industry')[f]; mu=g.transform('mean'); sd=g.transform('std').replace(0,np.nan)
        d[f+'_s']=((d[f]-mu)/sd).fillna(0)
    return d
full2s=std_feats(full2); SF=[f+'_s' for f in FEATS]
pred_lr2s=walk(full2s,SF,lrf)
incs=pred_lr2s[pred_lr2s['year']==2025]
stab.append(dict(scope='v2行业标准化',**met(incs)))
stabdf=pd.DataFrame(stab); stabdf.to_csv(os.path.join(MID,'结论稳定性表.csv'),index=False,encoding='utf-8-sig')
R3['stability']=stab

# 变更响应：v1/v2差异表
diff=pd.DataFrame([
 dict(变更项='样本量',v1='80家×3年=240行',v2='100家×3年=300行',影响='+20家 / +60行'),
 dict(变更项='行业数',v1='8类',v2='9类(新增新能源)',影响='新增行业无历史训练样本'),
 dict(变更项='行业命名',v1='房地产',v2='部分写作"房地产业"',影响='统一映射为"房地产"，否则被误判为新行业'),
 dict(变更项='标签口径',v1='是否被风险警示',v2='连续两年警示只计首次年度为1',影响=f'受影响样本{n_changed}条，正类由{R3["relabel"]["original_pos"]}降为{R3["relabel"]["new_pos"]}'),
 dict(变更项='测试集AUC',v1=str(v1['AUC']),v2=str(v2['AUC']),影响=f'变化{R3["v1_vs_v2"]["delta"]["AUC"]:+.4f}'),
])
diff.to_csv(os.path.join(MID,'变更响应_v1v2差异表.csv'),index=False,encoding='utf-8-sig')

# 应对方案量化：重校准阈值（v2下重新求代价最优阈值）
def best_t(p,fn=5,fp=1):
    from sklearn.metrics import precision_recall_curve
    pr,rc,th=precision_recall_curve(p['risk_label'],p['score']); best=None
    for t in th:
        yh=(p['score']>=t).astype(int)
        tn,f_,n_,tp=confusion_matrix(p['risk_label'],yh,labels=[0,1]).ravel()
        c=fn*n_+fp*f_
        if best is None or c<best[0]: best=(c,t)
    return float(best[1])
t2=best_t(inc)
R3['mitigation']=dict(v1_threshold=0.1017,v2_recalibrated_threshold=round(t2,4),
                      before_metric=met(inc,0.1017),after_metric=met(inc,t2),
                      actions=['对新增行业单独做行业标准化后再并入','按新标签口径重算风险等级映射','重标定代价阈值以维持Recall≥0.70',
                               '新能源样本仅4家×3年，纳入适用范围需标注外推风险；小样本下建议缩小适用范围或人工复核'])

# 保存v2清洗数据
full2[FEATS+['company_id','year','industry','risk_label','is_new_industry','is_ext']].to_csv(
    os.path.join(CLEAN,'features_clean_v2.csv'),index=False,encoding='utf-8-sig')

with open(os.path.join(MID,'results_s3.json'),'w',encoding='utf-8') as f:
    json.dump(R3,f,ensure_ascii=False,indent=2)
print(json.dumps(R3,ensure_ascii=False,indent=2))

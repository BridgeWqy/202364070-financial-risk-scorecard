# -*- coding: utf-8 -*-
"""生成记分卡页面所需的公司评分数据 JSON（v1模型，全量80家）"""
import os, json
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier

# 可移植路径：交付根目录 = 本脚本所在目录向上两级
from pathlib import Path as _Path
DEL = str(_Path(__file__).resolve().parent.parent.parent)
DATA = os.path.join(DEL, '01_数据', '原始数据')
ROOT = DEL  # 兼容旧变量名
CLEAN=os.path.join(DEL,'01_数据','清洗后数据')
APP=os.path.join(DEL,'03_应用')

d=pd.read_csv(os.path.join(CLEAN,'features_clean.csv'))
FEATS=[c for c in d.columns if c not in ('risk_label','company_id','year','industry') and not c.endswith('_miss')]

# 用2023+2024训练，对全量打分（记分卡是历史回溯展示）
tr=d[d['year']<=2024]
sc=StandardScaler().fit(tr[FEATS]); X=sc.transform(d[FEATS])
lr=LogisticRegression(max_iter=3000,random_state=20261015).fit(sc.transform(tr[FEATS]),tr['risk_label'])
rf=RandomForestClassifier(n_estimators=300,max_depth=5,min_samples_leaf=3,random_state=20261015).fit(sc.transform(tr[FEATS]),tr['risk_label'])
p=lr.predict_proba(X)[:,1]
d['score100']=np.round(p*100,1)
# 风险等级映射：分数越高风险越高，5级
def grade(s):
    return '极低' if s<15 else '较低' if s<35 else '中等' if s<55 else '较高' if s<75 else '极高'
d['grade']=d['score100'].map(grade)

labelmap={'debt_to_asset':'资产负债率','quick_ratio':'速动比率','current_ratio':'流动比率','cash_ratio':'现金比率',
'rev_growth':'营收增长率','recv_turnover':'应收账款周转率','ocf_to_liab':'经营现金流/负债','net_margin':'销售净利率',
'roa':'ROA','roe':'ROE','interest_cover':'利息保障倍数','asset_turnover':'总资产周转率','inv_turnover':'存货周转率',
'np_growth':'净利润增长率','ocf_to_np':'经营现金流/净利润','ocf_to_rev':'经营现金流/营收','log_assets':'资产规模','listing_age':'上市年限','gross_margin':'销售毛利率'}
coef=pd.Series(lr.coef_[0],index=FEATS)
# 风险驱动 = 系数×标准化特征（正贡献推高风险）
imp=pd.Series(rf.feature_importances_,index=FEATS).sort_values(ascending=False)
top5=imp.head(5).index.tolist()

# 每家公司的Top3驱动（按 标准化值×系数 的风险贡献）
def drivers(row):
    contr=[]
    for f in top5:
        cf=coef[f]
        # row[f] 已是原始比率，用方向×相对水平近似贡献
        c=cf*(row[f]-d[f].median())/(d[f].std() or 1)
        contr.append((labelmap.get(f,f),round(float(c),3)))
    # 按贡献绝对值降序取主要驱动（正值推高风险、负值降低风险），与个案解释文档口径一致
    contr.sort(key=lambda x:abs(x[1]),reverse=True)
    return contr

out={}
for cid,g in d.groupby('company_id'):
    g=g.sort_values('year')
    rec=dict(company_id=cid,industry=g['industry'].iloc[-1],score100=float(g['score100'].iloc[-1]),
             points=[dict(year=int(y),score=float(s)) for y,s in zip(g['year'],g['score100'])],
             drivers=drivers(g.iloc[-1]),
             grade=grade(float(g['score100'].iloc[-1])))
    out[cid]=rec
with open(os.path.join(APP,'app_data.json'),'w',encoding='utf-8') as f:
    json.dump(out,f,ensure_ascii=False,indent=2)

# 把数据嵌入到单文件 HTML 的 <script id="data"> 中，使页面随数据同步更新（可复现）
import re
html_path=os.path.join(APP,'财务风险记分卡.html')
if os.path.exists(html_path):
    html=open(html_path,encoding='utf-8').read()
    payload=json.dumps(out,ensure_ascii=False)
    newhtml,n=re.subn(r'(<script id="data" type="application/json">).*?(</script>)',
                      lambda m:m.group(1)+payload+m.group(2),html,flags=re.S)
    if n==1:
        open(html_path,'w',encoding='utf-8').write(newhtml)
        print('embedded data into HTML',len(newhtml))
    else:
        print('WARNING: script#data not found in HTML, page not updated')
print('companies',len(out),'sample',json.dumps(out['E001'],ensure_ascii=False))

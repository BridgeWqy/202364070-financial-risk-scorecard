# -*- coding: utf-8 -*-
"""生成演示视频帧素材：真实图表、报告页、记分卡页面、字幕卡"""
import os
from PIL import Image, ImageDraw, ImageFont
import pypdfium2 as pdfium

# 可移植路径：交付根目录 = 本脚本所在目录向上两级
from pathlib import Path as _Path
DEL = str(_Path(__file__).resolve().parent.parent.parent)
DATA = os.path.join(DEL, '01_数据', '原始数据')
ROOT = DEL  # 兼容旧变量名
def _font_candidates(names):
    import os as _o
    base = _o.path.dirname(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
    cands = [names, _o.path.join(base, 'fonts', names)]
    for env in ('WINDIR', 'SystemRoot'):
        if _o.environ.get(env):
            cands.append(_o.path.join(_o.environ[env], 'Fonts', names))
    cands += ['/usr/share/fonts/truetype/' + names,
              _o.path.expanduser('~/Library/Fonts/' + names),
              '/System/Library/Fonts/' + names]
    for c in cands:
        if _o.path.exists(c):
            return c
    return names
FIG=os.path.join(DEL,'04_报告','图')
FR=os.path.join(DEL,'05_演示','frames'); os.makedirs(FR,exist_ok=True)
FONT=_font_candidates('simhei.ttf')
f28=ImageFont.truetype(FONT,28); f36=ImageFont.truetype(FONT,36); f20=ImageFont.truetype(FONT,20); f18=ImageFont.truetype(FONT,18)
W,H=1280,720

def slide(title, lines, idx, accent=(31,94,165)):
    im=Image.new('RGB',(W,H),(247,249,252)); d=ImageDraw.Draw(im)
    d.rectangle([0,0,W,90],fill=accent)
    d.text((40,26),title,font=f36,fill=(255,255,255))
    y=130
    for ln in lines:
        if ln.startswith('##'):
            d.text((50,y),ln[2:],font=f28,fill=accent); y+=52
        else:
            d.text((60,y),'• '+ln,font=f20,fill=(40,40,40)); y+=40
    d.text((40,H-45),f'题目E · 财务风险预警记分卡 · 学号202364070 吴桥雨 · 仅用于课程分析，不构成投资建议',font=f18,fill=(130,130,130))
    p=os.path.join(FR,f'f{idx:02d}.png'); im.save(p); return p

order=[]
# 0 封面
order.append(slide('财务风险预警记分卡',['题目E｜上市公司财务风险预警与可解释记分卡','海岳资本 · 投前初筛与授信复查辅助','讲解：吴桥雨　学号：202364070　随机种子：20261015'],0))
# 1 数据盘点
order.append(slide('数据盘点与预测时点',['## 面板结构','80家公司 × 2023—2025三年 = 240行','主键(公司编号,年度)无重复，每家完整3年','## 标签与不平衡','正类63条占26.25%，准确率非合适指标','## 预测时点','用第t年年报信息 → 预测第t+1年风险警示'],1))
# 2 泄漏排查
order.append(slide('泄漏排查（核心口径判断）',['## 保留','三大报表项目：随t年报披露，可得','revenue_prev/net_profit_prev：155条精确等于t-1年值，历史比较数','## 剔除','audit_opinion：ST法定触发条件，标签衍生','pledge_ratio：警示时点同步快照，预测时点不可得','判断依据是披露时点，而非相关性高低'],2,(200,60,50)))
# 3 特征与手算
order.append(slide('特征体系与手工基准',['## 19个特征 · 六类','偿债/盈利/营运/成长/现金流/规模治理','## 手算基准','3家公司 × 6指标 = 18个值','逐步记录取数与公式','与脚本对账：18个值误差均为0'],3))
# 4 建模验证
order.append(slide('建模与验证',['逻辑回归基准 + 随机森林对照','两折时间滚动验证：2023→2024、2024→2025','代价比例 漏判:误判 = 5:1','推导阈值 0.1017（非默认0.5）','测试集 AUC=0.8305 Recall=0.9524','达标线：AUC≥0.75 Recall≥0.70'],4))
# 5 图表页：阈值代价曲线
for i,name in [(5,'图1_阈值代价曲线.png'),(6,'图2_ROC曲线.png'),(7,'图3_Top5驱动因素.png')]:
    src=os.path.join(FIG,name); im=Image.open(src).convert('RGB')
    im.thumbnail((W,H-40)); bg=Image.new('RGB',(W,H),(255,255,255))
    bg.paste(im,((W-im.width)//2,20)); p=os.path.join(FR,f'f{i:02d}.png'); bg.save(p); order.append(p)
# 8 变更响应
order.append(slide('变更响应（S3）',['## 变更','新增20家含新能源新行业；标签口径改为连续两年只计首次','受影响样本11条，正类77→66','## 性能变化','AUC 0.8305→0.7800（-0.0505）','Recall 0.9524→0.9000','## 应对','重标定阈值0.0724使Recall回到1.0','新行业影响-0.0102；小样本强制人工复核'],8,(200,60,50)))
# 9 稳定性
order.append(slide('结论稳定性',['## 四种口径','v1基线 AUC=0.8305 Recall=0.9524','v2含新行业 AUC=0.7800','v2剔除新行业 AUC=0.7902','v2行业标准化 AUC=0.7856','## 核心结论','偿债维度（资产负债率/速动比率）始终主导风险','结论稳定，绝对性能按适用范围重新审视'],9))
# 10 记分卡应用
order.append(slide('记分卡应用',['单文件HTML，内嵌80家公司评分，可离线打开','输入公司编号 → 风险分 + 5级预警','Top3驱动因素 + 相对贡献强度','三年风险分趋势折线图','分数=逻辑回归概率映射，等级按15/35/55/75分界','仅用于课程分析，不构成投资建议'],10))
# 11 现场口算
order.append(slide('现场口算（指定8个数字）',['总资产10亿、总负债7亿、流动资产3.5亿、流动负债2.5亿','营业收入6亿、净利润0.3亿、经营现金流0.2亿、存货1亿','资产负债率 = 7/10 = 70%（偏高）','流动比率 = 3.5/2.5 = 1.4（偏低）','销售净利率 = 0.3/6 = 5%（偏低）','结论：较高风险，建议人工复核'],11))
# 12 结尾
order.append(slide('总结',['完成口径判断→手算基准→建模验证→变更响应→记分卡全流程','测试集AUC 0.8305、Recall 0.9524，均达标','核心驱动：偿债维度主导','所有数字可由固定种子20261015脚本复现','仅用于课程分析，不构成投资建议　谢谢'],12))

with open(os.path.join(FR,'order.txt'),'w',encoding='utf-8') as f:
    f.write('\n'.join(order))
print('frames',len(order))

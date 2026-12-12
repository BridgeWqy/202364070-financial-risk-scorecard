# -*- coding: utf-8 -*-
"""按材料包 91_模板 的列结构生成四张附录表，数据全部取自本交付包内已生成的真实结果。
可移植路径：交付根目录 = 本脚本所在目录向上两级。"""
import os, json, csv
from pathlib import Path as _Path

DEL = str(_Path(__file__).resolve().parent.parent.parent)
MID = os.path.join(DEL, '02_分析', '中间结果')
ANA = os.path.join(DEL, '02_分析')
APP = os.path.join(DEL, '03_应用')
R1 = json.load(open(os.path.join(MID, 'results_part1.json'), encoding='utf-8'))


def write_csv(path, header, rows):
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print('wrote', os.path.relpath(path, DEL), len(rows), 'rows')


# ---------- 附表1 特征说明表：特征名,类别,定义,计算公式,预期方向,缺失处理,备注 ----------
# 从既有特征说明表读取六类与公式，补充"定义"与"备注"两列，列序与模板一致。
feat_def = {
    'debt_to_asset': '总负债占总资产比重，衡量整体杠杆水平',
    'current_ratio': '流动资产对流动负债的覆盖倍数',
    'quick_ratio': '剔除存货后的流动资产对流动负债覆盖倍数',
    'cash_ratio': '货币资金对流动负债的覆盖倍数',
    'interest_cover': '息税前利润对利息费用的覆盖倍数',
    'net_margin': '净利润占营业收入比重',
    'gross_margin': '毛利占营业收入比重',
    'roa': '净利润对总资产的回报率',
    'roe': '净利润对所有者权益的回报率',
    'asset_turnover': '营业收入对总资产的周转效率',
    'recv_turnover': '营业收入对应收账款的周转效率',
    'inv_turnover': '营业成本对存货的周转效率',
    'rev_growth': '营业收入相对上年的增长率',
    'np_growth': '净利润相对上年的增长率',
    'ocf_to_liab': '经营现金流对总负债的覆盖',
    'ocf_to_np': '经营现金流对净利润的比值',
    'ocf_to_rev': '经营现金流占营业收入比重',
    'log_assets': '总资产的自然对数，衡量公司规模',
    'listing_age': '距上市年份的年数',
    }
feat_note = {
    'debt_to_asset': '全局Top5第1位，主风险驱动',
    'quick_ratio': '全局Top5第2位',
    'current_ratio': '全局Top5第3位',
    'cash_ratio': '全局Top5第4位',
    'rev_growth': '全局Top5第5位',
    'log_assets': '方向由数据验证，不做先验限定',
    'listing_age': '方向由数据验证，不做先验限定',
    }
rows1 = []
src = os.path.join(ANA, '特征说明表_源.csv')
with open(src, encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        ft = r['feature']
        direction = r['expected_direction']
        if direction == '待验证':
            direction = '待验证（不做先验限定）'
        rows1.append([ft, r['category'], feat_def.get(ft, ''), r['formula'],
                      direction, r['missing_handling'], feat_note.get(ft, '')])
write_csv(os.path.join(ANA, '特征说明表.csv'),
          ['特征名', '类别', '定义', '计算公式', '预期方向', '缺失处理', '备注'], rows1)
# 指标口径卡与特征说明表同源，保持同步（兼容既有引用）
write_csv(os.path.join(ANA, '指标口径卡.csv'),
          ['特征名', '类别', '定义', '计算公式', '预期方向', '缺失处理', '备注'], rows1)

# ---------- 附表2 模型评估记录：模型,切分方式,特征集,AUC,Recall,Precision,F1,阈值,备注 ----------
m = R1['models']
lr, lr05, rf = m['logistic'], m['logistic_thr05'], m['randomforest']
stab = {}
with open(os.path.join(MID, '结论稳定性表.csv'), encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        stab[r['scope']] = r
cmp_rows = {}
with open(os.path.join(MID, '模型对比表.csv'), encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        cmp_rows[r['model']] = r['AUC']

def row_model(name, split, feats, auc, rec, prec, f1, thr, note):
    return [name, split, feats, auc, rec, prec, f1, thr, note]

rows2 = [
    row_model('逻辑回归(基准·最优阈值)', '2024训练→2025验证(测试集)', '19特征/六类/无行业标准化',
              lr['AUC'], lr['Recall'], lr['Precision'], lr['F1'], lr['threshold'],
              '主模型；漏判:误判=5:1标定的代价最优阈值'),
    row_model('逻辑回归(默认阈值对照)', '2024训练→2025验证(测试集)', '19特征/六类/无行业标准化',
              lr05['AUC'], lr05['Recall'], lr05['Precision'], lr05['F1'], lr05['threshold'],
              '对照：Recall仅0.4762，FN=11，代价65'),
    row_model('随机森林', '2024训练→2025验证(测试集)', '19特征/六类/无行业标准化',
              rf['AUC'], rf['Recall'], rf['Precision'], rf['F1'], rf['threshold'],
              '树模型对照；捕捉非线性并提供特征重要性'),
    row_model('逻辑回归(两折合并口径)', '2023→2024与2024→2025两折合并', '19特征/六类/无行业标准化',
              cmp_rows.get('逻辑回归(无行业标准化)', ''), '', '', '', '分折标定',
              '滚动验证≥2折；AUC为两折合并口径'),
    row_model('随机森林(两折合并口径)', '2023→2024与2024→2025两折合并', '19特征/六类/无行业标准化',
              cmp_rows.get('随机森林(无行业标准化)', ''), '', '', '', '分折标定', '树模型两折合并口径'),
    row_model('逻辑回归(行业标准化)', '2023→2024与2024→2025两折合并', '19特征/比率按行业z-score',
              cmp_rows.get('逻辑回归(行业标准化)', ''), '', '', '', '分折标定', '对照实验：验证行业可比性增益'),
    row_model('随机森林(行业标准化)', '2023→2024与2024→2025两折合并', '19特征/比率按行业z-score',
              cmp_rows.get('随机森林(行业标准化)', ''), '', '', '', '分折标定', '对照实验：提升最明显'),
    row_model('逻辑回归(v2含新行业)', '2024训练→2025验证(测试集)', '19特征/合并20家增量/新标签口径',
              stab.get('v2含新行业', {}).get('AUC', ''), stab.get('v2含新行业', {}).get('Recall', ''),
              stab.get('v2含新行业', {}).get('Precision', ''), stab.get('v2含新行业', {}).get('F1', ''),
              '0.0724', '变更响应后重标定阈值，Recall回升至1.0'),
]
write_csv(os.path.join(ANA, '模型评估记录.csv'),
          ['模型', '切分方式', '特征集', 'AUC', 'Recall', 'Precision', 'F1', '阈值', '备注'], rows2)

# ---------- 附表3 风险等级映射：等级,分数区间下限,分数区间上限,风险描述,建议动作,复核频率,备注 ----------
rows3 = [
    ['极低', 0, 15, '财务结构健康，各项偿债指标良好', '常规抽查', '年度', '分数<15'],
    ['较低', 15, 35, '整体稳健，个别指标偏弱', '常规抽查', '年度', '15≤分数<35'],
    ['中等', 35, 55, '存在单项恶化迹象，需结合驱动判断', '分析师结合Top3驱动确认', '季度', '35≤分数<55'],
    ['较高', 55, 75, '多项指标弱化，杠杆或短期偿债能力明显偏高', '优先人工复核，核对原始报表', '月度', '55≤分数<75'],
    ['极高', 75, 100, '风险信号集中，偿债结构显著恶化', '最高优先级复核并调整授信', '月度/即时', '分数≥75'],
]
write_csv(os.path.join(ANA, '风险等级映射.csv'),
          ['等级', '分数区间下限', '分数区间上限', '风险描述', '建议动作', '复核频率', '备注'], rows3)

# ---------- 附表4 个案数据：来自 app_data.json 的3家可复核个案 ----------
app = json.load(open(os.path.join(APP, 'app_data.json'), encoding='utf-8'))
rows4 = []
for cid in ['E001', 'E002', 'E006']:
    d = app[cid]
    top3 = '；'.join('%s(%+.3f)' % (n, v) for n, v in sorted(d['drivers'], key=lambda x: -abs(x[1]))[:3])
    trend = '→'.join('%.1f' % p['score'] for p in d['points'])
    rows4.append([cid, d['industry'], d['score100'], d['grade'], top3, trend,
                  '数据与财务风险记分卡.html逐项对应'])
write_csv(os.path.join(ANA, '个案数据.csv'),
          ['公司编号', '行业', '2025风险分', '等级', 'Top3驱动(标准化贡献)', '三年分数趋势', '备注'], rows4)

print('ALL TEMPLATE TABLES DONE')

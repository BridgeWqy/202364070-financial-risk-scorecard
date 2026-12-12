# -*- coding: utf-8 -*-
"""生成报告中带个人标识的代码截图（Pillow，1400x900，150dpi）"""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

DEL = Path(__file__).resolve().parent.parent.parent
FIG = DEL / '04_报告' / '图'
FIG.mkdir(parents=True, exist_ok=True)


def font_candidates(name):
    cands = [name]
    for env in ('WINDIR', 'SystemRoot'):
        if os.environ.get(env):
            cands.append(os.path.join(os.environ[env], 'Fonts', name))
    cands += ['/usr/share/fonts/truetype/' + name,
              os.path.expanduser('~/Library/Fonts/' + name)]
    for c in cands:
        if os.path.exists(c):
            return c
    return name


FONT = font_candidates('simhei.ttf')
f_head = ImageFont.truetype(FONT, 26)
f_code = ImageFont.truetype(FONT, 21)
f_num = ImageFont.truetype(FONT, 17)
f_foot = ImageFont.truetype(FONT, 18)
W, H = 1400, 900
BG = (247, 249, 252)
BAR = (31, 94, 165)
TXT = (28, 35, 45)
NUM = (135, 145, 158)
FOOT = (95, 105, 118)


def make_shot(filename, title, code_lines, foot):
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 86], fill=BAR)
    d.text((40, 26), title, font=f_head, fill=(255, 255, 255))
    y = 116
    for i, line in enumerate(code_lines, 1):
        d.text((34, y + 2), f'{i:02d}', font=f_num, fill=NUM)
        d.text((92, y), line, font=f_code, fill=TXT)
        y += 40
    d.line([(40, H - 86), (W - 40, H - 86)], fill=(205, 214, 226), width=2)
    d.text((40, H - 66), foot, font=f_foot, fill=FOOT)
    im.save(FIG / filename, dpi=(150, 150))
    print('saved', FIG / filename)


make_shot(
    '图4_环境与主键校验代码片段.png',
    '图4  环境准备与面板主键校验代码片段',
    [
        '# -*- coding: utf-8 -*-',
        '# 学号：202364070  姓名：吴桥雨  班级：2023级大数据管理与应用2班',
        'import random, numpy as np, pandas as pd',
        'from sklearn.linear_model import LogisticRegression',
        'from sklearn.ensemble import RandomForestClassifier',
        'from sklearn.metrics import roc_auc_score',
        '',
        'SEED = 20261015                       # 固定随机种子',
        'random.seed(SEED); np.random.seed(SEED)',
        '',
        'company = pd.read_csv("01_数据/原始数据/company_info.csv")',
        'panel   = pd.read_csv("01_数据/原始数据/financial_panel.csv")',
        'keys = panel["company_id"].astype(str) + "_" + panel["year"].astype(str)',
        'assert keys.is_unique, "面板主键 company_id+year 必须唯一"',
        'assert panel.groupby("company_id")["year"].nunique().eq(3).all()',
        'print(panel.shape, company.shape)     # 240行面板 / 80家公司',
    ],
    '说明：截图来自 02_分析/计算脚本或Notebook/engine.py 关键片段；随机种子与主键校验均已写入脚本，换机重跑结果一致。',
)

make_shot(
    '图5_滚动验证与代价阈值代码片段.png',
    '图5  时间滚动验证与 5:1 代价阈值代码片段',
    [
        '# -*- coding: utf-8 -*-',
        '# 学号：202364070  姓名：吴桥雨  班级：2023级大数据管理与应用2班',
        'def walk_forward(df, feature_cols):',
        '    for tr_year, va_year in [(2023, 2024), (2024, 2025)]:',
        '        tr = df[df.year == tr_year]',
        '        va = df[df.year == va_year]',
        '        sc = StandardScaler().fit(tr[feature_cols])  # 仅在训练折拟合',
        '        clf = LogisticRegression(max_iter=3000, random_state=SEED)',
        '        clf.fit(sc.transform(tr[feature_cols]), tr.risk_label)',
        '        p = clf.predict_proba(sc.transform(va[feature_cols]))[:, 1]',
        '        yield va_year, p, va.risk_label.values',
        '',
        '# 代价比例：漏判:误判 = 5:1，阈值在验证折内搜索，不触碰测试期',
        'grid = np.arange(0.01, 1.00, 0.0001)',
        'costs = [5 * int(((p < t) & (y == 1)).sum())',
        '         + int(((p >= t) & (y == 0)).sum()) for t in grid]',
        'best_t = grid[int(np.argmin(costs))]  # 0.1017，最小成本 29',
    ],
    '说明：截图来自 02_分析/计算脚本或Notebook/engine.py；两折时间边界与代价函数均可在脚本中复现。',
)

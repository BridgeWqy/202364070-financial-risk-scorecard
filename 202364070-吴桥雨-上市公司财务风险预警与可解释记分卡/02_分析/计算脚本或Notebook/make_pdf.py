# -*- coding: utf-8 -*-
"""Markdown -> PDF（reportlab），中文字体，含图表与代码截图，A4。
严格按《人工智能工具应用实践》期末大作业题目E的五章结构排版：
标题二号、一级标题四号黑体、正文小四号仿宋/宋体；正文8—10页。"""
import os, re
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak, Table, TableStyle)

from pathlib import Path as _Path
DEL = str(_Path(__file__).resolve().parent.parent.parent)
DATA = os.path.join(DEL, '01_数据', '原始数据')
ROOT = DEL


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


MD = os.path.join(DEL, '04_报告', '202364070-吴桥雨-上市公司财务风险预警与可解释记分卡.md')
FIG = os.path.join(DEL, '04_报告', '图')
OUT = os.path.join(DEL, '04_报告', '202364070-吴桥雨-上市公司财务风险预警与可解释记分卡.pdf')

pdfmetrics.registerFont(TTFont('SimSun', _font_candidates('simsun.ttc')))
pdfmetrics.registerFont(TTFont('SimHei', _font_candidates('simhei.ttf')))

# 字号：标题二号22pt，一级标题四号14pt，正文小四12pt
st_title = ParagraphStyle('t', fontName='SimHei', fontSize=22, leading=29, alignment=1, spaceAfter=12)
st_sub = ParagraphStyle('s', fontName='SimSun', fontSize=12, leading=18, alignment=1, textColor=colors.HexColor('#555'))
st_h1 = ParagraphStyle('h1', fontName='SimHei', fontSize=14, leading=20, spaceBefore=8, spaceAfter=5,
                       textColor=colors.HexColor('#1F5EA5'))
st_h2 = ParagraphStyle('h2', fontName='SimHei', fontSize=12.5, leading=17, spaceBefore=6, spaceAfter=4)
st_h3 = ParagraphStyle('h3', fontName='SimHei', fontSize=11, leading=15, spaceBefore=4, spaceAfter=3)
st_body = ParagraphStyle('b', fontName='SimSun', fontSize=12, leading=17, firstLineIndent=24, spaceAfter=2)
st_li = ParagraphStyle('li', fontName='SimSun', fontSize=12, leading=16, leftIndent=18, spaceAfter=2)
st_cap = ParagraphStyle('cap', fontName='SimSun', fontSize=10, leading=13, alignment=1,
                        textColor=colors.HexColor('#666'), spaceAfter=5)
st_tabcap = ParagraphStyle('tabcap', fontName='SimHei', fontSize=10.5, leading=14, alignment=1,
                           spaceBefore=4, spaceAfter=3)
st_cell = ParagraphStyle('cell', fontName='SimSun', fontSize=8, leading=10)
st_head = ParagraphStyle('head', fontName='SimHei', fontSize=8.5, leading=10, textColor=colors.white)


def inline(t):
    t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'`(.+?)`', r'<font face="SimHei" color="#1F5EA5">\1</font>', t)
    return t


def clean_cell(c):
    return str(c).replace('<', '&lt;').replace('>', '&gt;')


def add_table(story, rows):
    """把 Markdown 管道表转为 reportlab Table；自动跳过分隔行。"""
    parsed = []
    for ln in rows:
        cells = [c.strip() for c in ln.strip().strip('|').split('|')]
        if all(re.fullmatch(r':?-{2,}:?', c or '') for c in cells):
            continue
        parsed.append(cells)
    if not parsed:
        return
    ncol = len(parsed[0])
    data = []
    for i, row in enumerate(parsed):
        st = st_head if i == 0 else st_cell
        row = row + [''] * (ncol - len(row))
        data.append([Paragraph(clean_cell(c), st) for c in row[:ncol]])
    t = Table(data, colWidths=[16.4 * cm / ncol] * ncol, repeatRows=1, hAlign='CENTER')
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1F5EA5')),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#c9d2dd')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f7fb')]),
        ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    story.append(t)
    story.append(Spacer(1, 5))


lines = open(MD, encoding='utf-8').read().split('\n')
story = []
# 封面
story += [Spacer(1, 3.5 * cm),
          Paragraph('题目E：上市公司财务风险预警与可解释记分卡', st_title),
          Paragraph('《人工智能工具应用实践》期末大作业 · 题目 E', st_sub),
          Spacer(1, 0.8 * cm),
          Paragraph('上市公司财务风险预警与可解释记分卡', st_sub),
          Spacer(1, 2.0 * cm),
          Paragraph('姓名：吴桥雨　　学号：202364070　　年级班级：2023级大数据管理与应用2班', st_sub),
          Paragraph('编制日期：2026 年 12 月', st_sub),
          PageBreak()]

figmap = {
    '图 1': '图1_阈值代价曲线.png',
    '图 2': '图2_ROC曲线.png',
    '图 3': '图3_Top5驱动因素.png',
    '图 4': '图4_环境与主键校验代码片段.png',
    '图 5': '图5_滚动验证与代价阈值代码片段.png',
}
inserted_figs = set()
i = 0
while i < len(lines):
    s = lines[i].strip()
    if not s:
        i += 1
        continue
    if s.startswith('## 附录'):
        break

    # Markdown 表格
    if s.startswith('|'):
        buf = []
        while i < len(lines) and lines[i].strip().startswith('|'):
            buf.append(lines[i].strip())
            i += 1
        add_table(story, buf)
        continue

    # 标题层级
    if s.startswith('#### ') or s.startswith('##### '):
        story.append(Paragraph(inline(re.sub(r'^#+\s*', '', s)), st_h3))
        i += 1
        continue
    if s.startswith('### '):
        story.append(Paragraph(inline(s[4:]), st_h2))
        i += 1
        continue
    if s.startswith('## '):
        story.append(Paragraph(inline(s[3:]), st_h1))
        i += 1
        continue
    if s.startswith('# '):
        i += 1
        continue

    # 图注与插图
    if s.startswith('图注：') or s.startswith('图 '):
        key = next((k for k in figmap if k in s), None)
        if key:
            if key not in inserted_figs and os.path.exists(os.path.join(FIG, figmap[key])):
                story.append(Spacer(1, 4))
                story.append(Image(os.path.join(FIG, figmap[key]), width=15 * cm,
                                   height=15 * cm * (900 / 1400)))
                inserted_figs.add(key)
            story.append(Paragraph(inline(s.replace('**', '')), st_cap))
            i += 1
            continue

    # 表题
    if s.startswith('表 '):
        story.append(Paragraph(inline(s), st_tabcap))
        i += 1
        continue

    # 列表项
    if s.startswith('- '):
        story.append(Paragraph('• ' + inline(s[2:]), st_li))
        i += 1
        continue
    if re.match(r'^\d+\.\s', s):
        story.append(Paragraph(inline(s), st_li))
        i += 1
        continue

    story.append(Paragraph(inline(s), st_body))
    i += 1


def add_csv_table(path, title, maxrows=30, widths=None):
    import csv as _csv
    if not os.path.exists(path):
        return
    with open(path, encoding='utf-8-sig') as f:
        data = list(_csv.reader(f))
    if not data:
        return
    data = data[:maxrows + 1]
    story.append(Paragraph(title, st_h2))
    rows = []
    for idx, row in enumerate(data):
        st = st_head if idx == 0 else st_cell
        rows.append([Paragraph(clean_cell(c), st) for c in row])
    ncol = len(data[0])
    if widths is None:
        widths = [16.4 * cm / ncol] * ncol
    t = Table(rows, colWidths=widths, repeatRows=1, hAlign='CENTER')
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1F5EA5')),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#c9d2dd')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f7fb')]),
        ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    story.append(t)
    story.append(Spacer(1, 6))


story.append(PageBreak())
story.append(Paragraph('附录（按材料包 91_模板 列结构）', st_h1))
ANA = os.path.join(DEL, '02_分析')
add_csv_table(os.path.join(ANA, '特征说明表.csv'),
              '附表1　特征说明表（特征名/类别/定义/公式/预期方向/缺失处理/备注）',
              30, [2.3 * cm, 1.7 * cm, 3.4 * cm, 2.6 * cm, 1.5 * cm, 2.3 * cm, 2.2 * cm])
add_csv_table(os.path.join(ANA, '模型评估记录.csv'),
              '附表2　模型评估记录（模型/切分/特征集/AUC/Recall/Precision/F1/阈值/备注）',
              10, [3.0 * cm, 2.4 * cm, 2.5 * cm, 1.1 * cm, 1.1 * cm, 1.1 * cm, 1.1 * cm, 1.1 * cm, 3.0 * cm])
add_csv_table(os.path.join(ANA, '个案数据.csv'),
              '附表3　个案数据（E001/E002/E006，可与记分卡页面复核）',
              6, [1.6 * cm, 1.8 * cm, 1.6 * cm, 1.3 * cm, 4.0 * cm, 2.4 * cm, 3.3 * cm])
add_csv_table(os.path.join(ANA, '风险等级映射.csv'),
              '附表4　风险等级映射（等级/下限/上限/风险描述/建议动作/复核频率/备注）',
              8, [1.4 * cm, 1.7 * cm, 1.7 * cm, 4.2 * cm, 3.4 * cm, 1.8 * cm, 1.8 * cm])


def footer(canv, doc):
    canv.saveState()
    canv.setFont('SimSun', 9)
    canv.setFillColor(colors.HexColor('#888'))
    canv.drawString(2 * cm, 1.2 * cm, '题目E · 财务风险预警记分卡 · 仅用于课程分析，不构成投资建议')
    canv.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f'第 {doc.page} 页')
    canv.restoreState()


doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                        topMargin=2 * cm, bottomMargin=2 * cm,
                        title='题目E：上市公司财务风险预警与可解释记分卡', author='吴桥雨')
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print('PDF built', OUT, os.path.getsize(OUT), 'pages', doc.page)

text = '\n'.join(lines)
cn = len(re.findall(r'[\u4e00-\u9fff]', text))
print('Chinese chars', cn)

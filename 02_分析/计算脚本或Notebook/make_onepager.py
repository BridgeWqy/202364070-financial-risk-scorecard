# -*- coding: utf-8 -*-
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
import os, re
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
pdfmetrics.registerFont(TTFont('SimSun',_font_candidates('simsun.ttc')))
pdfmetrics.registerFont(TTFont('SimHei',_font_candidates('simhei.ttf')))
h=ParagraphStyle('h',fontName='SimHei',fontSize=16,leading=22,alignment=1,spaceAfter=14)
h2=ParagraphStyle('h2',fontName='SimHei',fontSize=12,leading=18,spaceBefore=8,spaceAfter=4,textColor=colors.HexColor('#1F5EA5'))
b=ParagraphStyle('b',fontName='SimSun',fontSize=10.5,leading=16,leftIndent=12,spaceAfter=3)
md=open(os.path.join(DEL,'04_报告','一页纸摘要.md'),encoding='utf-8').read()
story=[Paragraph('财务风险预警记分卡｜一页纸摘要',h)]
for ln in md.split('\n'):
    s=ln.strip()
    if not s or s.startswith('#'): continue
    if s.startswith('## '): story.append(Paragraph(s[3:],h2))
    elif s.startswith('- '): story.append(Paragraph('• '+re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',s[2:]),b))
    elif s.startswith('*') and s.endswith('*'): story.append(Paragraph(re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',s.strip('*')),b))
    else: story.append(Paragraph(re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',s),b))
doc=SimpleDocTemplate(os.path.join(DEL,'04_报告','一页纸摘要.pdf'),pagesize=A4,
                      leftMargin=2*cm,rightMargin=2*cm,topMargin=1.8*cm,bottomMargin=1.8*cm)
doc.build(story)
print('onepager ok')

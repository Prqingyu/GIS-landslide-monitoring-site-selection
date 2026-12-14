# -*- coding: utf-8 -*-
"""把研究报告 Markdown 转成 Word（宋体小四、1.5 倍行距、图注楷体加粗、表格网格线）。"""
import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def set_font(run, cn='宋体', en='Times New Roman', size=12, bold=False, color=None):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = rpr.makeelement(qn('w:rFonts'), {})
        rpr.append(rfonts)
    rfonts.set(qn('w:eastAsia'), cn)
    rfonts.set(qn('w:ascii'), en)
    rfonts.set(qn('w:hAnsi'), en)


def add_para(doc, text, size=12, cn='宋体', bold=False, align=None, indent=True,
             space_before=0, space_after=4, line=1.5):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = line
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.first_line_indent = Pt(size * 2)
    if align:
        p.alignment = align
    r = p.add_run(text)
    set_font(r, cn=cn, size=size, bold=bold)
    return p


def add_caption(doc, text, size=10.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run(text)
    set_font(r, cn='楷体', size=size, bold=True)


def add_table(doc, rows):
    ncol = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=ncol)
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j in range(ncol):
            cell = t.cell(i, j)
            cell.text = ''
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            txt = row[j] if j < len(row) else ''
            r = p.add_run(txt)
            set_font(r, size=9, bold=(i == 0))
            if i == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return t


def main(md_path, docx_path, img_width_cm=15.0):
    lines = open(md_path, encoding='utf-8').read().split('\n')
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(2.0)

    st = doc.styles['Normal']
    st.font.name = 'Times New Roman'
    st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')

    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i].rstrip()
        s = ln.strip()
        if not s:
            i += 1
            continue
        if s.startswith('|') and i + 1 < n and set(lines[i + 1].replace('|', '').replace(' ', '')) <= set('-:'):
            rows = []
            while i < n and lines[i].strip().startswith('|'):
                cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
                if not set(''.join(cells)) <= set('-: '):
                    rows.append(cells)
                i += 1
            add_table(doc, rows)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
            continue
        m = re.match(r'!\[(.*?)\]\((.*?)\)', s)
        if m:
            alt, path = m.group(1), m.group(2)
            img = os.path.join(BASE, path.replace('/', os.sep))
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(0)
            if os.path.exists(img):
                wcm = img_width_cm
                if 'fig7' in path:
                    wcm = 13.0
                elif 'fig6' in path:
                    wcm = 15.0
                p.add_run().add_picture(img, width=Cm(wcm))
            else:
                p.add_run('[缺图] ' + path)
            i += 1
            continue
        if s.startswith('# '):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(6)
            r = p.add_run(s[2:].strip())
            set_font(r, cn='黑体', size=20, bold=True)
            i += 1
            continue
        if s.startswith('### '):
            txt = s[4:].strip()
            if not txt.startswith(u'——'):
                p = doc.add_paragraph()
                p.paragraph_format.space_before = Pt(10)
                p.paragraph_format.space_after = Pt(4)
                r = p.add_run(txt)
                set_font(r, cn='黑体', size=12, bold=True)
                i += 1
                continue
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(12)
            r = p.add_run(txt)
            set_font(r, cn='楷体', size=13)
            i += 1
            continue
        if s.startswith('## '):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(6)
            r = p.add_run(s[3:].strip())
            set_font(r, cn='黑体', size=14, bold=True)
            i += 1
            continue
        if s.startswith('**图') or s.startswith('**表'):
            add_caption(doc, s.strip('*'))
            i += 1
            continue
        if s == '---':
            i += 1
            continue
        # 普通段落（去掉行内 ** 强调）
        txt = re.sub(r'\*\*(.+?)\*\*', r'\1', s)
        txt = txt.replace(chr(96), '')
        add_para(doc, txt)
        i += 1

    doc.save(docx_path)
    print('saved', docx_path)


if __name__ == '__main__':
    main(os.path.join(BASE, u'研究报告_黄杨山滑坡监测优先区.md'.encode('mbcs').decode('mbcs')),
         os.path.join(BASE, u'研究报告_黄杨山滑坡监测优先区.docx'.encode('mbcs').decode('mbcs')))

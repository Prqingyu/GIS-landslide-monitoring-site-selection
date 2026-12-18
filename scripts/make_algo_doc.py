# -*- coding: utf-8 -*-
"""生成《开发文档（可视化版）》：算法图解 + 公式 + 判定条件 + 参数表。
配套：开发文档.md（2026-12-18 第2版）、文献阅读笔记_2026-12-17.md。
运行：python scripts/make_algo_doc.py（Python 3.12，python-docx）
"""
import os
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(BASE, 'figs')
OUT = os.path.join(BASE, '开发文档_可视化版.docx')

NAVY = '1F3864'
TEAL = '1F5C6E'
GRAY = '595959'
LIGHT = 'F3F6FA'


def set_font(run, cn='宋体', en='Times New Roman', size=12, bold=False, color=None, italic=False):
    run.font.name = en
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = rpr.makeelement(qn('w:rFonts'), {})
        rpr.append(rfonts)
    rfonts.set(qn('w:eastAsia'), cn)
    rfonts.set(qn('w:ascii'), en)
    rfonts.set(qn('w:hAnsi'), en)


def para(text='', size=12, cn='宋体', en='Times New Roman', bold=False, color=None,
         align=None, indent=True, space_before=0, space_after=4, line=1.45, keep=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = line
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    if indent:
        pf.first_line_indent = Pt(size * 2)
    if align is not None:
        p.alignment = align
    if keep:
        pf.keep_with_next = True
    if text:
        r = p.add_run(text)
        set_font(r, cn=cn, en=en, size=size, bold=bold, color=color)
    return p


def lead(label, text, color=NAVY, size=12):
    """带粗体小标签的正文段，如“源格｜...”。"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = 1.45
    pf.space_before = Pt(1)
    pf.space_after = Pt(4)
    pf.first_line_indent = Pt(size * 2)
    r = p.add_run(label)
    set_font(r, cn='黑体', size=size, bold=True, color=color)
    r2 = p.add_run(text)
    set_font(r2, size=size)
    return p


def bullet(text, size=12, level=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.5 + 0.4 * level)
    pf.first_line_indent = Cm(-0.35)
    pf.space_before = Pt(0)
    pf.space_after = Pt(3)
    pf.line_spacing = 1.4
    r = p.add_run('•  ' + text)
    set_font(r, size=size)
    return p


def _bottom_border(p, color=NAVY, sz='12'):
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    b = OxmlElement('w:bottom')
    b.set(qn('w:val'), 'single')
    b.set(qn('w:sz'), sz)
    b.set(qn('w:space'), '4')
    b.set(qn('w:color'), color)
    pBdr.append(b)
    pPr.append(pBdr)


def h1(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(18)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.2
    pf.keep_with_next = True
    r = p.add_run(text)
    set_font(r, cn='黑体', en='Arial', size=16.5, bold=True, color=NAVY)
    _bottom_border(p, color='9DB7CF', sz='8')
    return p


def h2(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(10)
    pf.space_after = Pt(3)
    pf.line_spacing = 1.25
    pf.keep_with_next = True
    r = p.add_run(text)
    set_font(r, cn='黑体', en='Arial', size=12.5, bold=True, color=TEAL)
    return p


def h3(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(6)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.25
    pf.keep_with_next = True
    r = p.add_run(text)
    set_font(r, cn='黑体', size=11.5, bold=True, color='333333')
    return p


def formula(text, size=12.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(8)
    pf.line_spacing = 1.2
    r = p.add_run(text)
    set_font(r, cn='宋体', en='Cambria Math', size=size, bold=True, color='17365D')
    return p


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill)
    tcPr.append(shd)


def put_cell(cell, text, size=9.5, bold=False, color=None, cn='宋体', align=None):
    cell.text = ''
    lines = str(text).split('\n')
    for i, line in enumerate(lines):
        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        pf = p.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = 1.18
        if align is not None:
            p.alignment = align
        r = p.add_run(line)
        set_font(r, cn=cn, size=size, bold=bold, color=color)


def add_table(headers, rows, widths=None, font_size=9.3, header_fill=NAVY,
              header_color='FFFFFF', zebra=True, first_col_bold=False, keep_together=False):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    hdr = t.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    th = OxmlElement('w:tblHeader')
    th.set(qn('w:val'), 'true')
    trPr.append(th)
    for i, txt in enumerate(headers):
        c = hdr.cells[i]
        put_cell(c, txt, size=font_size, bold=True, color=header_color, cn='黑体')
        shade(c, header_fill)
        if widths:
            c.width = Cm(widths[i])
    for c in hdr.cells:
        for p in c.paragraphs:
            p.paragraph_format.keep_with_next = True
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for i, val in enumerate(row):
            c = cells[i]
            put_cell(c, val, size=font_size, bold=(first_col_bold and i == 0))
            if zebra and ri % 2 == 1:
                shade(c, LIGHT)
            if widths:
                c.width = Cm(widths[i])
    # 行不跨页（数据行此时才全都存在）
    for r in t.rows:
        trPr_r = r._tr.get_or_add_trPr()
        cs = OxmlElement('w:cantSplit')
        trPr_r.append(cs)
    if keep_together:
        for row in t.rows[:-1]:
            for c in row.cells:
                for p in c.paragraphs:
                    p.paragraph_format.keep_with_next = True
    # small spacer after table
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(3)
    sp.paragraph_format.line_spacing = 1.0
    sp.runs and None
    return t


def callout(title, lines, fill='FFF4D6', title_color='7F6000', size=11):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.cell(0, 0)
    shade(c, fill)
    cell = c
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.3
    r = p.add_run(title)
    set_font(r, cn='黑体', size=size, bold=True, color=title_color)
    for text in lines:
        p = cell.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.35
        r = p.add_run(text)
        set_font(r, size=size, color='333333')
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(3)
    sp.paragraph_format.line_spacing = 1.0
    return t


def code_block(lines, size=9.2):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.cell(0, 0)
    shade(c, 'F2F2F2')
    c.text = ''
    for i, line in enumerate(lines.split('\n')):
        p = c.paragraphs[0] if i == 0 else c.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(line)
        set_font(r, cn='宋体', en='Consolas', size=size, color='222222')
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(3)
    sp.paragraph_format.line_spacing = 1.0
    return t


def figure(fname, caption, width=15.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.0
    pf.keep_with_next = True
    p.add_run().add_picture(os.path.join(FIG, fname), width=Cm(width))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.line_spacing = 1.0
    cap.paragraph_format.space_after = Pt(8)
    r = cap.add_run(caption)
    set_font(r, cn='楷体', size=10.5, bold=True, color='333333')
    return p


def add_page_field(p):
    r = p.add_run('第 ')
    set_font(r, size=9, color=GRAY)
    r = p.add_run()
    set_font(r, size=9, color=GRAY)
    fld1 = OxmlElement('w:fldChar'); fld1.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText'); instr.set(qn('xml:space'), 'preserve'); instr.text = 'PAGE'
    fld2 = OxmlElement('w:fldChar'); fld2.set(qn('w:fldCharType'), 'end')
    r._r.append(fld1); r._r.append(instr); r._r.append(fld2)
    r = p.add_run(' 页')
    set_font(r, size=9, color=GRAY)


doc = Document()
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.left_margin = Cm(2.0)
sec.right_margin = Cm(2.0)
sec.top_margin = Cm(1.9)
sec.bottom_margin = Cm(1.8)
sec.header_distance = Cm(0.8)
sec.footer_distance = Cm(0.8)

normal = doc.styles['Normal']
normal.font.name = 'Times New Roman'
normal.font.size = Pt(12)
normal.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')

# 页眉、页脚
hp = sec.header.paragraphs[0]
hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
hr = hp.add_run('滑坡监测选址 · 算法图解与开发文档（第 2 版）')
set_font(hr, size=8.5, color='8C8C8C')
fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_page_field(fp)

# ============ 封面 ============
for _ in range(2):
    doc.add_paragraph()
para('地理信息系统原理 · 小组大作业', size=12, color=GRAY, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, space_after=16)
para('滑坡监测选址：算法图解', size=30, cn='黑体', en='Arial', bold=True, color=NAVY,
     align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, space_after=6, line=1.2)
para('开发文档（可视化版） · 第 2 版', size=16, cn='黑体', en='Arial', color=TEAL,
     align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, space_after=30)
para('珠海市斗门区黄杨山一带 · 方法演示样区（正式研究区未定）', size=12, color='444444',
     align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, space_after=8)
para('2026 年 12 月 18 日', size=12, color=GRAY, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, space_after=40)
callout('这份文档怎么用', [
    '它把当前能跑的 v1 算法写成图、公式和判定条件：数据怎样变成网格，坡体单元怎样切出来，'
    '易发性 S、暴露 E、排序 P 和 GNSS 遮挡角分别怎么算。文字版（含更细的代码位置与文献）见 开发文档.md；'
    '算法选择与出处的依据见 文献阅读笔记_2026-12-17.md。',
    '所有数字来自 2026-12-14 的样区试算（data/out/summary.txt）。研究区、数据与权重都会继续变；'
    '以后每加一种算法或一份数据，都另起版本对照，不覆盖这一版。',
    '边界：不做仿真，只做指数评价和统计评估。P 是排序分数，不是概率，也不是施工方案。'
])
doc.add_page_break()

# ============ 1 ============
h1('1  算法总览')
para('整套算法做两件事：给每块坡打一个相对易发性的分，再算它顺着山坡往下可能碰到多少建成区，'
     '把两者合成一个排序分。排名前五的坡体，再按高程的上、中、下三个部位各挑一个 GNSS 候选点，'
     '估算每个候选点四周被山体遮挡的角度。图 1 是当前流程的九个阶段，下面的章节按这个顺序展开。')
figure('fig_flow_full.png', '图 1  算法总览：数据、预处理、因子与坡体单元、S、E、P、GNSS 候选点、成果', 15.5)

h2('1.1  记号')
para('后文尽量用同一套记号。r、c 是 30 m 格网的行列号；一个坡体单元记作 U，它的编号 uid 在坡体栅格里唯一。', indent=True)
add_table(['记号', '含义', '记号', '含义'], [
    ['z(r,c)', 'DEM 高程（m）；DEM 是含树冠的 DSM', 's(r,c)', '坡度（度）'],
    ['F(r,c)', 'D8 汇流累积，单位是格数', 'b(r,c)', '是否建成区（WorldCover 50 类）'],
    ['u(r,c)', '坡体单元编号 uid；0 为无效/非单元', '|U|', '单元的有效格数；A_U=0.0009·|U| km²'],
    ['S_U', '易发性指数（0–100）', 'E_U(s)', '情景 s 下的暴露面积（ha）'],
    ['P_U(w,s)', '排序分数（0–1）', 'θ, occ', '射线仰角、最大遮挡角（度）'],
], widths=[2.0, 6.3, 1.8, 6.4], font_size=9.3, first_col_bold=False)

h2('1.2  四个核心式子')
formula('S_U = 100 · Σ_k  w_k · f_k(U)，   Σ_k w_k = 1')
formula('E_U(s) = Σ_{k: U∈B_k(s), b_k=1}  (900 / |B_k(s)|) / 10⁴     [ha]')
formula('P_U(w, s) = w·S̃_U + (1−w)·Ẽ_U(s)')
formula('θ_az = atan2(z_sample − (z_0+2), d)，   occ = max_{az} θ_az')
para('其中 f_k(U) 是第 k 个因子在单元 U 上的 0–1 得分，w_k 是它的权重；B_k(s) 是在情景 s 下能沿坡下溯到像元 k 的来源坡体集合；'
     'S̃、Ẽ 是归一化后的 S 和 E；d 是水平距离。每个符号在对应章节会再交代一次。')

# ============ 2 ============
h1('2  数据到网格：预处理、地形与水文因子')
h2('2.1  数据与统一网格')
para('输入只有两件公开数据：Copernicus GLO-30 的 30 m DEM（含树冠与建筑，是 DSM 而不是纯地面 DTM）和 ESA WorldCover 2021 的 10 m 土地覆盖。'
     '先用 5′×5′ 的经纬度窗口裁剪（W=113.2333333、S=22.1833333、E=113.3166667、N=22.2666667），再定义到 CGCS2000 地理坐标（EPSG:4490），'
     '投影到 CGCS2000 3 度带第 38 带（EPSG:4526），格网重采样为 30 m。')
lead('对齐｜', 'ArcGIS 的 Resample 不吸附 Snap Raster（会比 DEM 多一列），因此 WorldCover 用栅格代数 Con 生成对齐的 wc_align.tif，而不是用 Resample 的结果。')
lead('网格｜', '最终 311 行 × 289 列、30 m；有效像元 79819 个（88.8%）；valid = (dem>−9000) & (slope>−9000)。DEM/slope/S 的 NoData 记 −9999，单元、流向、分类等记 0。')

h2('2.2  坡度、坡向、曲率、起伏度')
para('坡度、坡向用 3D Analyst 的 Slope、Aspect；坡度取 DEGREE；Hillshade 只作底图。起伏度用 Spatial Analyst 的 Focal Statistics，'
     '窗口 3×3 和 5×5 各算一份（max−min），易发性用 5×5 的均值 relief5_mean。')
formula('R_w(r,c) = max_{w×w} z − min_{w×w} z        （relief5 的 w=5，即 150 m 窗口）')
para('曲率目前由 Curvature_3d 的默认输出得到，即总曲率（gdb/curv），单元均值记 curv_mean。'
     '旧稿写的“剖面曲率”与代码不一致，见第 9 节：这条要另开 v1.1 修正，修正之前本文把它叫“曲率”。')

h2('2.3  地形湿度指数 TWI')
formula('TWI = ln( ( (F + 1)·30 ) / tan( max(s, 0.001) ) )')
para('这里 F 是 03 脚本算出的 D8 汇流累积（格数），F+1 乘 30 m 近似单位等高宽的上坡汇流面积；s 是坡度；'
     '坡度换成弧度后截到 0.001 以防除零。它是简化的地形湿度指数，能表达“汇水多、坡度缓”的沟谷和洼地，在 30 m 的 DSM 上容易受沟道破碎影响。')

h2('2.4  正地形与反地形的水文算法')
para('正地形直接做填洼（Fill）→ D8 流向（FlowDirection，NORMAL）→ 汇流累积（FlowAccumulation，FLOAT）；'
     '取 F>100 格作为河网（约 0.09 km²），用 Stream Link 编河段，再用 Watershed 按河段出口划子流域。得到的是以沟谷为界的 sub-basin（basin_gully）。')
para('反地形用 top+1−DEM 翻转高程（top=576.4；非正高程置 0），重复同一套 Fill→FlowDirection→FlowAccumulation→Con(F>100)→StreamLink→Watershed，'
     '原本的山脊变成“沟谷”，得到以山脊为界的子流域（basin_ridge）。两套子流域取交，才得到四周被山脊或沟谷围住的坡面（第 3 节）。')

# ============ 3 ============
h1('3  坡体单元：两套子流域取交、合并、筛选')
para('格网是人为划出的规则方格，一个坡常被切到好几个格子里。坡体单元用山脊和沟谷做边界，每个单元对应一块相对完整的坡，'
     '排序结果也好落到实地。图 2 是完整的划分算法。')
figure('fig_algo_units.png', '图 2  坡体单元划分：正/反地形各做一遍水文 → 组合编号 → 合并小单元 → 筛选', 16.0)

h2('3.1  组合、合并与筛选（04_units.py）')
bullet('组合：combo = basin_gully×1000 + basin_ridge，只在 valid 格上取值；本样区两个编号都 <1000，初始 1692 个组合。')
bullet('小单元合并：面积 <0.02 km² 的单元，把它并入 8 邻域（含对角）出现次数最多的另一个编号——即共享边界最长的邻域；合并后可能产生新的小单元，再判；最多 12 轮。')
bullet('筛选：保留 面积≥0.02 km² 且 steep_frac（单元内 slope≥25° 的格数占比）≥0.05 的单元；去掉太平的“非坡体”。')
bullet('重编号：uid=1..439，写入 rasters/units.tif；随后给每个单元汇总 13 个属性字段（units.csv）。')
code_block('combo = basin_gully*1000 + basin_ridge;  combo[~valid] = 0\n'
           'while 仍有 area<0.02km² 的编号 and round<12:\n'
           '    对每个小单元 s：lab[lab==s] = mode( s 的 8 邻域中其他编号 )\n'
           '重新编号；keep = area>=0.02 & steep_frac>=0.05  →  uid=1..439')
para('结果：439 个单元，面积 0.027–0.32 km²，合计 35.5 km²，中位 0.066 km²。注意：栅格 units.tif 的编号只有 439 个；'
     '07_units_poly.py 转成面后 gdb/slope_units 有 595 个面（同一个 uid 可拆成多个面），按 uid 统计或连接前先 dissolve。')

# ============ 4 ============
h1('4  易发性 S：六个因子的分段打分与加权')
para('S 是一个 0–100 的相对易发性指数。做法很直接：先给每个单元算 6 个因子的均值（或占比），按写死的断点把每个因子转成 0–1 分，'
     '再按权重相加、乘 100。它没有用历史滑坡点拟合。')
add_table(['因子（权重）', '输入量', '分段（左闭右开）→ 得分'], [
    ['平均坡度（0.28）', 'slope_mean，°', '<12→0.15；12–18→0.35；18–24→0.60；24–30→0.80；≥30→1.00'],
    ['起伏度（0.18）', 'relief5_mean，m', '<35→0.20；35–50→0.40；50–65→0.60；65–85→0.80；≥85→1.00'],
    ['陡坡比例（0.18）', 'steep_frac（≥25° 占比）', '<0.15→0.20；0.15–0.30→0.40；0.30–0.50→0.60；0.50–0.70→0.80；≥0.70→1.00'],
    ['TWI（0.14）', 'twi_mean', '<5.4→0.20；5.4–5.8→0.40；5.8–6.2→0.60；6.2–7.0→0.80；≥7.0→1.00'],
    ['曲率（0.12）※', 'curv_mean（当前是总曲率）', '<−0.10→0.85；−0.10–−0.03→0.65；−0.03–0.03→0.50；0.03–0.10→0.35；≥0.10→0.20'],
    ['地表覆盖（0.10）', '单元内逐像元 COVER 的均值', '10→0.80；20/30→0.90；40→0.50；50→0.20；60→1.00；80/90/95→0.00；其他→0.50'],
], widths=[2.6, 3.6, 10.3], font_size=8.9)
para('覆盖这一项是先逐像元把 WorldCover 类别映射成 0–1 分，再取单元均值，不是“单元内多数类”。'
     '例如一个单元 60% 是林地（0.80）、40% 是建成区（0.20），它的 cover 分是 0.56。', size=11.5)
para('权重按经验定：坡度 0.28 最高；起伏度、陡坡比例各 0.18；TWI 0.14；曲率 0.12；覆盖 0.10。权重加起来是 1，'
     '所以 S 相当于“满分 100 分里，各因子按得分拿多少分”。当前 S 的均值 56.5，范围 31.9–87.8。')
callout('易读错的两点', [
    '权重高不等于贡献一定大。实际平均贡献 = 权重 × 该因子平均得分。覆盖的均分最高（0.770），但权重只有 0.10，平均贡献约 7.7 分；'
    '坡度的均分 0.553，权重 0.28，平均贡献约 15.5 分。',
    '六项权重只作用于 S。最终排序 P 另有权重 w（0.5，另试 0.3/0.7），E 不参与六因子加权。'
], fill='EAF1F8', title_color=NAVY)

# ============ 5 ============
h1('5  暴露 E：沿 D8 下溯，按来源坡体均分')
para('暴露回答的是“坡失稳后，沿最陡的下坡方向在给定行程内会碰到多少建成区”。这一步没有现成工具，05/06 脚本用 D8 流向从源格逐格追踪，'
     '再把同一块建成区的面积按来源坡体均分。图 3 是示意。')
figure('fig_algo_share.png', '图 3  暴露的算法：源格沿 D8 下溯；同一建成格被多个来源坡体碰到时，按来源数均分 900 m²（示意）', 16.0)

h2('5.1  源格与逐格下溯')
bullet('源格：unit>0 且 slope≥25° 且 dem>−9000 且 fdir>0；本样区 13237 格（全部 ≥25° 坡有 13397 格，差额是不在单元内或无流向的格）。')
bullet('方向：用 ArcGIS D8 的 8 个编码（1 东、2 东南、4 南、8 西南、16 西、32 西北、64 北、128 东北），对角步长 30√2≈42.43 m，其余 30 m。')
bullet('每个源格向下走，最多 40 步：累加距离 d；drop=z0−z[当前格]。出界、遇 NoData、drop≤0、drop>200 m 或 d>800 m 就停。')
bullet('记录“像元 k 被 uid 触及”：reached[k][uid]=(d,drop)；同一个 uid 有多个源格到同一像元时，只留距离 d 最小的那条（其 drop 一起保留）。')

h2('5.2  三个情景与“来源均分”')
para('SCEN = S1(300 m, 100 m)、S2(500 m,150 m)、S3(800 m,200 m) 为三档“行程/落差”上限。对每个被触及的像元 k 和情景 s：'
     'B_k(s) 是所有满足 d≤L 且 drop≤D 的来源坡体集合；这一格分给每个来源坡体的面积是 900/|B_k(s)| m²（一格 900 m²）。'
     '只对建成区格（wc=50）累加，再除以 10⁴ 转公顷。')
formula('E_U(s) = Σ_{k: U∈B_k(s), b_k=1} 900 / |B_k(s)| ÷ 10⁴     (ha)')
para('这样同一格不会因被多个坡体碰到而重复计数：所有来源分到的份额加起来恰好是一格 900 m²。三档的区域总暴露是 215.5、231.9、248.9 ha；'
     'S2 有 225 个单元 E>0，最大 6.83 ha。份额是按情景重算的，所以单个单元的 E 不保证随行程单调增加——比如 U231 的 E1/E2/E3 约 6.17/6.16/6.10 ha，'
     '因为到 800 m 时同一格有更多来源来分。')
para('runout_S2.tif、runout_S3.tif 只是“至少被一个来源触及”的 0/1 栅格，表示影响范围；暴露量 E 在 runout.csv 里。'
     '这条路径规则不含速度、能量或概率传播，因此文中说“下坡影响/坡下暴露”，不能说“冲击范围”或“数值模拟”。', size=11.5)

# ============ 6 ============
h1('6  排序 P：归一化、加权与九种情形的稳定性')
para('S 是 0–100 的分，E 是公顷，两者不能直接相加。在 439 个单元上分别归一化：S 用极差归一到 [0,1]，'
     'E 按该情景的最大值归一（En=E/max E）。再按权重 w 合成 P，w 从 0.3 到 0.7 各试一遍，并与三档行程配成 9 种情形。')
formula('S̃_U = (S_U − min S) / (max S − min S)；   Ẽ_U(s) = E_U(s) / max_U E_U(s)')
formula('P_U(w,s) = w · S̃_U + (1−w) · Ẽ_U(s)；   w ∈ {0.3, 0.5, 0.7}，s ∈ {S1,S2,S3}')
para('主排序的基准取 w=0.5、s=S2；对每个单元数它在 9 种情形里进入前 5 的次数（top5freq）。'
     '基准前五是 U231、U220、U241、U244、U182，每一个的 top5freq 都是 6；第 6 名 U183 为 3。'
     '这说明排名并非只靠一次参数选择，但 top5freq=6 也不代表“很稳”——它依赖 w 与行程的选择，而且 S 内部的六个因子权重还没扰动过（见第 8 节）。')
add_table(['rank', 'uid', 'S', 'E2（ha）', 'P（基准）', 'top5freq（9 种情形）'], [
    ['1', 'U231', '60.8', '6.16', '0.709', '6'],
    ['2', 'U220', '63.9', '5.41', '0.682', '6'],
    ['3', 'U241', '65.2', '4.75', '0.646', '6'],
    ['4', 'U244', '48.0', '6.83', '0.644', '6'],
    ['5', 'U182', '85.4', '2.22', '0.641', '6'],
], widths=[1.2, 1.7, 1.7, 2.4, 2.4, 3.6], font_size=9.5, keep_together=True)
para('可以补但还没做的对照：乘性指数 RI = S̃×Ẽ（两个都高才高）；归一化改用 max 归一等；S 的因子权重取等权、单因子 ±20% 的扰动。'
     '这些不用新数据，是把“排名稳不稳”说扎实的下一步。')

# ============ 7 ============
h1('7  GNSS 候选点：遮挡角怎么算')
para('排序选出前五块坡之后，每块坡按高程的三分位分成“下/中/上”三个部位，各挑一个候选格。候选格要通过坡度、地类、距建成区等条件；'
     '对通过的格，从正北开始顺时针每 10° 取一个方位（36 个），沿这个方向每 30 m 取一个点，直到 600 m，算出各地形点相对观测点的仰角，'
     '取该方位的最大值；36 个方位里的最大值就是该候选点的遮挡角。图 4 是几何示意。')
figure('fig_algo_occlusion.png', '图 4  遮挡角：36 个方位、每 30 m 采样到 600 m；θ=atan2(Δz,d)，occ=max θ_az', 16.0)

h2('7.1  候选点条件与分带')
add_table(['步骤', '规则（09_gnss.py）'], [
    ['取哪些坡', 'rank.csv 的前 5 行（基准 S2、w=0.5），即 U231/U220/U241/U244/U182'],
    ['分三带', '对单元内全部格取 DEM 的 33%、66% 分位 q1,q2：下 z≤q1；中 q1<z≤q2；上 z>q2'],
    ['候选抽样', '每带按行优先顺序取 idx[::8][:40]（最多 40 个候选；不是全带穷举）'],
    ['坡度', '10° ≤ slope ≤ 28°'],
    ['地类', 'wc_align ∉ {50,80}（不在建成区、不在水体）'],
    ['距建成区', '到任一 WorldCover 50 类格中心的平面距离 ≥20 m'],
    ['选哪个点', '每个带在通过条件的格中取 occ 最小者；每坡每带 0 或 1 个点，共 15 个'],
], widths=[2.6, 13.5], font_size=9.3, first_col_bold=True)

h2('7.2  射线法与 Skyline 复核')
formula('z0 = DEM[r,c] + 2；θ(d) = atan2(z_sample(d) − z0, d)；occ = max_{az=0,10,…,350} max_d θ(d)')
para('d 从 30 m 到 600 m 每 30 m 取一次，坐标 (c+dx·d/30, r+dy·d/30)，其中 dx=sin(az)、dy=−cos(az)（正北为 0°、顺时针）；'
     'DEM 用双线性插值，遇到 NoData 这条射线就停。记最大仰角所在的方位 occ_az。观测点坐标为像元中心：x=XMin+(c+0.5)·30，y=YMax−(r+0.5)·30。')
para('为了确认射线法没写错，又用 3D Analyst 的 Skyline_3d 独立做了一遍：把 15 个点建成带 Z 的 3D 点（DEM+2 m），视距 600 m，'
     '对输出的天际线顶点换算仰角取最大值。两种方法逐点比较：n=15，平均绝对差 0.14°，最大 0.46°。')
para('结果：15 个候选点遮挡角 8.5°–32.1°、均值 20.7°；点位的 band 字段是“下/中/上”。注意：DEM 是 DSM，树冠和建筑会被算成遮挡物，角度偏保守；'
     '射线只取 36 个方位、每 30 m 一点，可能漏掉很窄的山脊；没有考虑真实卫星星座与多路径。这些点只是踏勘候选，不是合规点位。')

callout('规范阈值与下一步（DZ/T 0460-2023 / DB44/T 2457-2024）', [
    '规范给的条件比我们现在的算法多：障碍物高度角不应超过 15°、距反射体和大功率无线电设备 >200 m、距高压线路/微波通道 ≥50 m、'
    '基准站 24 h 测试数据可用率 >85%、多路径误差 <0.5 m、年平均下沉/位移 <2 mm。当前 09_gnss.py 只算了最大遮挡角以及坡度、地类、距建成区。',
    '这些能算的应做成硬约束或降级项（例如 15 个候选里 >15° 的标出）；算不出的（电磁、供电、防雷、树冠、建筑高度）留给现场核查。'
    '规范参数来自现行行业标准 DZ/T 0460-2023 与广东省地方标准 DB44/T 2457-2024（两套个别数值不同，引用时只选一套并注明）。'
], fill='FFF2E5', title_color='833C00')

# ============ 8 ============
h1('8  以后有数据时怎么升级算法')
para('当前没有历史滑坡点，只能做加权指数。以后补充了历史滑坡、地质、降雨等数据，算法按下面的分支升级（图 5）。'
     '这里写的是计划要做的，不是当前结果。')
figure('fig_algo_models.png', '图 5  以后加算法时的选择：先看有没有历史滑坡点，再按坡体单元正样本数决定模型', 16.0)

h2('8.1  频率比 FR、信息量 IV、确定性系数 CF')
para('有历史滑坡点（点、面或坡体单元）后，可先做双变量统计。设研究区面积 A、滑坡数 N；某因子第 i 级的面积为 A_i、其中滑坡数为 N_i：')
formula('FR_i = (N_i / N) / (A_i / A)')
formula('IV_i = ln(FR_i)')
formula('CF_i = (P_a−P_s)/[P_a(1−P_s)]  (P_a≥P_s)；  CF_i = (P_a−P_s)/[P_s(1−P_a)]  (P_a<P_s)')
para('P_a≈N_i/A_i，P_s≈N/A。FR>1 富集、IV=ln FR 正负同号，CF∈[−1,1]。零事件的级会得到 IV→−∞、CF=−1，'
     '需要先合并小类或用 0.5 的连续性校正，并在报告里写清。把 IV 或 CF 当得分，替代第 4 节的 0–1 分再由权重合成，就得到加权信息量版本。')

h2('8.2  逻辑回归、随机森林与样本门槛')
para('有标签后，先按“有滑坡记录的坡体单元数”决定模型：正样本 <30 个别把 RF/SVM 当主模型；'
     '逻辑回归可按 EPV≥10 粗算（20 个正样本约 2 个变量、30 个约 3 个、50 个约 5 个）。')
formula('ln[ p_U / (1 − p_U) ] = β₀ + Σ β_j x_jU')
bullet('LR：连续变量标准化、类别变量哑变量；共线用 VIF 筛（>5 考虑合并、>10 基本不可接受）；报告方向与系数。')
bullet('RF/XGBoost：>100 个正单元时再考虑；随机森林的重要性可归一化成权重（张伟等 2026 的 7 因子权重就是这样、来自广东全省）；用 SHAP 看方向，不当因果。')
bullet('预警/监测的点只有“隐患点”而不是发生过的滑坡时，只能当疑似（PU/半监督或外部核对），不能混成正样本。')
bullet('验证：按坡体单元空间分块（整坡留出）或时间留出，报告 AUC 均值±标准差、PR、Recall/Sensitivity、Specificity、高易发区捕获率；不要只报随机拆分的一个 AUC。')

h2('8.3  不需要新数据就能做的稳定性与“风险指数”对照')
bullet('S 的因子权重：等权对照，单因子 ±20% 后归一化重算 S；报告 S 的 Spearman、前五变化、等级面积占比。')
bullet('w=0.3/0.5/0.7 与三档行程已做（9 组，top5freq）。乘性候选 RI = S̃·Ẽ 只作对照；P 与 RI 都不是概率。')
bullet('单元阈值敏感性：改汇流阈值 100 格、MIN_AREA 0.02 km²、STEEP_FRAC 0.05 各换一套；比较单元数、面积、S 与前五。'
       'Alvioli 等（2016）的 r.slopeunits 参数（areamin/cvmin）不能直接套到我们的“正反取交”上。')

h2('8.4  加地形以外的新因子')
para('每加一个因子，先在 439 个单元上算 mean/sd/缺失比例，和现有六因子看相关、VIF；逐因子单独加进 S 重跑，记录 S 的分布、Spearman、前五变化，'
     '再决定要不要留下。优先的顺序是：岩性/工程地质岩组、到断层距离、多年平均降雨；'
     '更多地形因子（高程、坡向、平面曲率、TRI、TPI、切割深度、距河道）属于“不用等数据”的下一步，但要防共线（坡度、陡坡比例、起伏度本来就同源）。')

h2('8.5  因子评审（2026-12-18）：v2 拟做的调整')
para('2026-12-18 组内对现有六个因子提了一轮意见。我用当前 439 个单元复算了一遍：起伏度与平均坡度的 Pearson r=0.983（Spearman 0.984），'
     '确实该拆；地表覆盖的 0–1 得分均值 0.770、标准差只有 0.077，区分度也低。下面把这些意见写成 v2 的待办；v1 的数字没有动。')
add_table(['现有因子', '评审建议', '复算依据（439 个单元）', 'v2 怎么做'], [
    ['平均坡度', '保留', '—', '留在坡度组。'],
    ['地形起伏度', '用岩性（工程地质岩组）接替', '与平均坡度 r=0.983、Spearman 0.984；两者 0–1 得分 r=0.919，重复度太高',
     'v2 删掉 relief5，把 0.18 暂给岩性（需 1:20 万或 1:5 万岩性面）；没有岩性前 v1 保留，两者不能同时进模型'],
    ['陡坡比例', '保留，归入坡度组', '与平均坡度 r=0.896、Spearman 0.925', '坡度组权重草案 0.46，组内仍是 0.28/0.18；只算同一坡度信息的一次权重'],
    ['TWI', '保留，改统计方式', '单元均值 4.83–8.37，sd 0.565；90 分位、>7.0 占比与均值 r=0.842/0.921；TWI 与坡度 r=−0.769',
     'v2 先算 mean、p90、frac>7.0 三套，选一套（不混用）再分档；高分位/高值占比能保留局部汇水区'],
    ['总曲率', '改为平面曲率', '当前 curv 是总曲率（第 9 节 P0）；真平面曲率在 gdb/PLAN', '先修 v1.1；断点按新栅格重新看；平面曲率正=凸（发散）、负=凹（汇聚）'],
    ['地表覆盖', '优先换工程扰动', '覆盖得分均值 0.770、sd 0.077、25–75 分位 0.788–0.800；forest_frac 均值 0.904、中位 0.986；built_frac 中位 0',
     'v2 的工程扰动：到道路的距离、道路密度、采矿/施工/切坡斑块（需道路 shp、建筑轮廓或高分影像）；没有前保留 WorldCover 作后备'],
], widths=[1.35, 2.2, 5.4, 7.0], font_size=8.1, first_col_bold=True)
para('草案权重（数据到位、还未统计定权前）：坡度组 0.46（平均坡度 0.28 + 陡坡比例 0.18）、岩性 0.18、TWI 0.14、平面曲率 0.12、'
     '工程扰动 0.10，合计 1.00。它是把替换项放同权，不是拟合出的权重；有历史点后再用 IV/CF/LR/RF 重定。', size=11)
para('顺序：先修 P0 并存 v1 快照 → 岩性与工程扰动按数据槽位进来，先算分布、相关、VIF → 逐项替换重跑 04→05→06→08→09→11 与图 → '
     '报 S 变化、前五变化、Spearman 与稳定性。没有历史点不报 AUC。', size=11)

# ============ 9 ============
h1('9  现在已知要改的地方')
para('下面这些是 2026-12-17 逐行核对代码时发现的，列在这里，免得把旧话继续写进新图。前两条（P0）要修，修时要另开 v1.1 并保留 v1 的结果快照。')
add_table(['级别', '问题', '影响/处理'], [
    ['P0', '01_prep.py 的 Curvature_3d(dem,o,1,\u2019PROFILE\u2019/\u2019PLAN\u2019) 第 4、5 个位置参数是输出剖面/平面曲率栅格名，所以 gdb/curv_prof、curv_plan 仍是总曲率；真剖面/平面曲率在 gdb/PROFILE、PLAN。',
     '04 的 curv_mean、05 的 curv 因子、旧报告/简介里的“剖面曲率”都是总曲率。修好后 S 会变；先把旧 v1 数字存档，再改图、改文。本可视化版统一写“曲率”。'],
    ['P0', '11_summary.py 的 slope mean = −428.4：valid 没有掩住 slope 的 nodata（−9999）。',
     'summary 里坡度均值是坏值，别引用。用 valid & (slope>−9000) 重算，max 47.5 也要核。'],
    ['P1', 'gdb/slope_units 有 595 个面，不等于 439 个 uid（同 uid 可多面）；units_poly.json 也是 595 个。',
     '按面数统计会多算；按 uid dissolve/分组；图注写“439 个单元（595 面件）”。'],
    ['P1', 'lib.np_write 写的 units/S_unit/runout_S2/S3 栅格 spatialReference=0。',
     '在 ArcGIS 里做栅格运算前 DefineProjection 成 EPSG:4526。'],
    ['P1', '09_gnss.py 取 rank.csv 的前 5 行（依赖 08 已按 P 降序）；band 用中文；每带只取 idx[::8][:40] 个候选。',
     '顺序一变就选错；抽样可能漏掉更优点。v2 按 rank 显式取前 5，band 换 U/M/L，候选扩到全带并输出筛选码。'],
    ['P2', '02_stats 的 gdb/wc_align 下游不用（04 读 03b 的 rasters/wc_align.tif）；S 的六因子权重还没做等权/±20% 扰动；combo 编码要求两套流域编号 <1000。',
     '脚本头注明；补稳定性；换大区改编码。'],
], widths=[1.0, 7.3, 7.8], font_size=8.8, first_col_bold=True)

# ============ 10 ============
h1('10  参数、文件与复现')
h2('10.1  当前写死在脚本里的关键参数')
add_table(['环节', '参数（现值）', '在哪里'], [
    ['研究区', 'W,S,E,N = 113.2333333, 22.1833333, 113.3166667, 22.2666667；raw：CopDem_N22E113 / WorldCover_N21E111', '01_prep.py'],
    ['坐标/网格', 'IN_SR=4490 → SR=4526；30 m；311×289；valid 79819', '01_prep.py'],
    ['水文', 'Fill；D8；Facc；Stream 阈值 100 格；TWI 坡度下限 0.001 rad；relief 窗 3/5', '03_hydro.py'],
    ['坡体单元', 'MIN_AREA=0.02 km²；STEEP_FRAC=0.05；陡坡 slope≥25°；合并最多 12 轮；初始 1692 → 439', '04_units.py'],
    ['S 权重', '坡度 .28 / 起伏度 .18 / 陡坡比例 .18 / TWI .14 / 曲率 .12 / 覆盖 .10', '05_suscept.py'],
    ['暴露', 'S1 300/100，S2 500/150，S3 800/200；LMAX=800、DMAX=200；最多 40 步；每格 900 m²；源格 slope≥25°', '06_runout.py'],
    ['排序', 'w=0.3/0.5/0.7；基准 S2+0.5；S min–max；E/max', '08_rank.py'],
    ['GNSS', 'TOPN=5；EYE=2 m；RMAX=600 m；STEP=30 m；NAZ=36；坡 10–28°；非 50/80；距建成区≥20 m；分位 33/66；抽样 ::8 取 40', '09_gnss.py'],
    ['Skyline', '600 m；点 Z=DEM+2 m；与射线 max 比较', '14_skyline.py / 15_skyline_check.py'],
], widths=[1.9, 11.8, 2.4], font_size=8.8, first_col_bold=True)

h2('10.2  怎么重跑')
para('工作目录是 小组大作业/，用 ArcGIS 10.8 的 Python 2.7 跑 01–07、09–12、14–15；08 及图、文档脚本用 Python 3.12。'
     '多数步骤“存在即跳过”，改了参数要先删对应旧输出。顺序：', size=11.5)
code_block('01_prep → 02_stats(可选) → 03_hydro → 03b_align → 04_units → 05_suscept\n'
           '→ 06_runout → 07_units_poly → 08_rank → 09_gnss → 10_export → 11_summary\n'
           '→ 12_mxd → 13_datatable → 14_skyline → 15_skyline_check')
para('回归对照：summary.txt 的 S mean 56.5、min 31.9、max 87.8；E2 total 231.9 ha；前五 U231/U220/U241/U244/U182；'
     'GNSS 遮挡角 mean 20.7、min 8.5、max 32.1；15_skyline_check 平均差 0.14°、最大 0.46°。'
     '另外，summary 的 slope mean −428.4 是坏的，不能当对照。')
para('可复现的脚本在 scripts/；结果表在 data/out/；图在 figs/；当前 ArcMap 工程是 成果/滑坡监测优先区.mxd（6 个图层、相对路径）。'
     '本文件由 scripts/make_algo_doc.py 生成。', size=11.5)

h2('10.3  依据与延伸')
bullet('开发文档.md（第 2 版，2026-12-18）：本文的文字母本，含更细的代码位置、列名与缺陷清单。')
bullet('文献阅读笔记_2026-12-17.md：FR/IV/CF、LR/RF、验证和 GNSS 规范逐条的出处与阅读程度。')
bullet('下一步_数据需求与指数扩展_2026-12-17.md：要补的数据（研究区界线、隐患点、地质、DEM、降雨、人口/建筑/道路）。')
bullet('研究报告_黄杨山滑坡监测优先区.md / .docx：v1 结果与解释。关键文献：Reichenbach et al. (2018)；Alvioli et al. (2016)；'
       '张伟等 (2026)；Zhuo et al. (2023)；Li et al. (2026)；DZ/T 0460-2023；DB44/T 2457-2024。')

doc.save(OUT)
print('saved', OUT)

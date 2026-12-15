# -*- coding: utf-8 -*-
"""生成《滑坡监测选址 · 后续操作手册》Word 版。
版式照 lab 报告：标题 22pt 黑体，正文 12pt 宋体 1.5 倍行距、首行缩进 0.85cm，
图注 10.5pt 楷体加粗，无页眉页脚。本手册为内部操作说明，含少量表格。"""
import os
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(BASE, 'figs')
OUT = os.path.join(BASE, u'操作手册.docx')

doc = Document()
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.left_margin = Cm(2.0)
sec.right_margin = Cm(2.0)
sec.top_margin = Cm(2.0)
sec.bottom_margin = Cm(2.0)

normal = doc.styles['Normal']
normal.font.name = 'Times New Roman'
normal.font.size = Pt(12)
normal.element.rPr.rFonts.set(qn('w:eastAsia'), u'宋体')


def _east(run, name):
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = rPr.makeelement(qn('w:rFonts'), {})
        rPr.append(rFonts)
    rFonts.set(qn('w:eastAsia'), name)


def title(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(22)
    _east(r, u'黑体')
    return p


def info(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_after = Pt(2)
    p.add_run(text).font.size = Pt(11)
    return p


def h(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(8)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.5
    p.add_run(text).bold = True
    return p


def para(text, indent=True):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    if indent:
        pf.first_line_indent = Cm(0.85)
    pf.line_spacing = 1.5
    p.add_run(text)
    return p


def bullet(text):
    """无编号短行：首行不缩进，悬挂 0.4cm。"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.6)
    pf.first_line_indent = Cm(-0.3)
    pf.line_spacing = 1.5
    p.add_run(text)
    return p


def cap(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(10.5)
    _east(r, u'楷体')
    return p


def figure(fname, caption, width_cm):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(os.path.join(FIG, fname), width=Cm(width_cm))
    cap(caption)


def table(headers, rows, widths=None, font_size=10.5):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    for i, hd in enumerate(headers):
        c = t.rows[0].cells[i]
        c.text = ''
        r = c.paragraphs[0].add_run(hd)
        r.bold = True
        r.font.size = Pt(font_size)
        _east(r, u'宋体')
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ''
            r = cells[i].paragraphs[0].add_run(v)
            r.font.size = Pt(font_size)
            _east(r, u'宋体')
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


# ---------------- 标题 ----------------
title(u'滑坡监测选址 · 后续操作手册')
title(u'接着做这个项目：怎么跑、怎么改、怎么交')
doc.add_paragraph()
info(u'地理信息系统原理小组大作业')
info(u'2026年12月15日')

p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.5
r = p.add_run(u'【写在前面】')
r.font.size = Pt(14)
_east(r, u'楷体')
para(u'这份手册是给后面接着做这个项目的人写的。环境怎么配、脚本按什么顺序跑、想改参数去哪里改、ArcMap 里怎么手工走一遍、改完怎么提交，都在下面按顺序说；所有路径都相对于 小组大作业/ 这个文件夹，文中命令也在这个文件夹里执行。')

# ---------------- 一 ----------------
h(u'一、先认识这套东西')
para(u'仓库里放的是方法、报告和图，原始数据没有跟着进来：data/raw（DEM 和 WorldCover）和 data/work（地理数据库与中间栅格）都被 .gitignore 挡在仓库外，克隆下来时是空的。要重新跑，得按 01_prep.py 开头写的文件名把两张原图放回 data/raw/，分别是 CopDem_N22E113.tif 和 WorldCover_N21E111.tif，名字对不上就会找不到输入。')
para(u'跑这套流程要用三个东西：ArcGIS Desktop 10.8 的 Python 2.7（C:\\Python27\\ArcGIS10.8\\python.exe）跑 scripts/ 里带 arcpy 的脚本，内置的 Python 3.12 画图和转 Word，ArcMap 10.8 打开成果工程；这台机器上没有装 ArcGIS Pro。')
para(u'成果工程是 成果/滑坡监测优先区.mxd，打开能看到六个图层（GNSS points、Slope unit boundary、Hillshade、DEM 30m、Runout zone S2、Susceptibility S），用的是相对路径；只要 data/work 还在原来的相对位置，把整个文件夹搬走也不会断链。'),

# ---------------- 二 ----------------
h(u'二、只想看看结果')
para(u'只想看看结果，先打开 研究报告_黄杨山滑坡监测优先区.docx 看结论，想对着图看，再打开 成果/滑坡监测优先区.mxd。如果 ArcMap 提示数据缺失，多半是 data/work 还没恢复，照重跑那一节补出来就行。figs/ 里是七张专题图和流程图；每个单元的数字在 data/out/ 下，units.csv 是单元属性，suscept.csv 是易发性，runout.csv 是暴露，rank.csv 是排序，gnss.csv 是 GNSS 候选点；data/out/summary.txt 汇总了写报告要用的关键数字，省得挨个翻。')

# ---------------- 三 ----------------
h(u'三、重跑整条流程')
para(u'脚本里的路径都是按当前目录算的，所以跑之前先把工作目录切到 小组大作业/，再用带 arcpy 的 Python 按编号依次跑：')
para(u'cd C:\\Users\\sango\\Desktop\\地理信息系统\\小组大作业')
para(u'C:\\Python27\\ArcGIS10.8\\python.exe scripts\\01_prep.py')
para(u'每个脚本做什么、输出落在哪里，见表1。带 ★ 的是分析主线，照着这些跑就能得到报告里的主要结果；14、15 两步用 Skyline_3d 把遮挡角另算一遍再和射线法比，属于可选检查；表末几条管出图和文档。')

table(
    [u'脚本', u'做什么', u'主要输出'],
    [
        [u'01_prep.py ★', u'投影裁切到 CGCS2000 3度带 38带、30m，算坡度/坡向/曲率/晕渲', u'data/work/hys.gdb（dem30、slope…）'],
        [u'02_stats.py', u'栅格对齐与统计（高程、坡度、覆盖类型）', u'统计数（屏幕）'],
        [u'03_hydro.py ★', u'填洼、流向、汇流、河网、子流域、TWI、起伏度', u'rasters/*.tif'],
        [u'03b_align.py', u'WorldCover 对齐到 DEM 网格', u'rasters/wc_align.tif'],
        [u'04_units.py ★', u'正/反地形子流域取交 → 坡体单元', u'units.csv、units.tif'],
        [u'05_suscept.py ★', u'六因子打分加权 → 易发性 S', u'suscept.csv、S_unit.tif'],
        [u'06_runout.py ★', u'沿 D8 下坡追溯，三档行程统计暴露 E', u'runout.csv'],
        [u'07_units_poly.py', u'单元转面、挂属性', u'hys.gdb/slope_units'],
        [u'08_rank.py ★', u'归一化加权排序，多权重多情景稳定性', u'rank.csv'],
        [u'09_gnss.py ★', u'前五坡体的 GNSS 候选点与遮挡角', u'gnss.csv、gnss_pts'],
        [u'10_export.py', u'导出 npy/JSON 给 Python 3 画图', u'data/out/npy、vec'],
        [u'11_summary.py', u'汇总关键数字', u'data/out/summary.txt'],
        [u'12_mxd.py', u'生成 ArcMap 工程', u'成果/滑坡监测优先区.mxd'],
        [u'13_datatable.py', u'生成数据说明表', u'原始数据说明表_滑坡监测.xlsx'],
        [u'14_skyline.py', u'用 Skyline_3d 复核遮挡角', u'hys.gdb/skyline'],
        [u'15_skyline_check.py', u'射线法与 Skyline 逐点对比', u'屏幕统计'],
        [u'figs.py / charts.py / chart6.py', u'画专题图、稳定性图与流程图', u'figs/'],
        [u'md2docx.py', u'报告 Markdown 转 Word', u'研究报告….docx'],
    ],
    widths=[3.6, 7.4, 5.6], font_size=9.5)

para(u'脚本里普遍写着“输出已存在就跳过”（if not arcpy.Exists），本意是中途断了能接着跑，可改了参数重跑时也照样跳过。重跑前要先把对应的旧输出删掉，免得看着跑完了、用的还是上一次的数；拿不准删哪些，就把 data/work 整个删掉，从 01 重新跑。')
para(u'14、15 两步留作遮挡角的独立复核：Skyline_3d 要求观测点自带 Z（CreateFeatureclass 时 has_z=\'ENABLED\'，点用 arcpy.Point(x,y,z) 写），少了 Z 会报 null Z，卡住时先检查观测点是怎么建的。')

# ---------------- 四 ----------------
h(u'四、想改东西时改哪里')
para(u'常用的开关都在脚本开头的几行，见表2，改完哪一项就从那一步往后重跑；那一步如果有多个输出，把同一批旧结果一起删掉，免得新旧混在一起。')

table(
    [u'想改什么', u'改哪里'],
    [
        [u'研究区范围', u'01_prep.py 的 W, S, E, N（WGS84 经纬度）；raw 里的两个 tif 文件名'],
        [u'投影带', u'01_prep.py 的 SR = arcpy.SpatialReference(4526)（38带，中央经线 114°E）'],
        [u'易发性六因子的权重', u'05_suscept.py 第 13 行 W = dict(slope=0.28, relief=0.18, steep=0.18, twi=0.14, curv=0.12, cover=0.10)'],
        [u'因子的分级断点', u'05_suscept.py 里的 score_slope / score_relief / score_twi 等函数'],
        [u'下坡的行程与落差', u'06_runout.py 的 SCEN = [(\'S1\',300,100),(\'S2\',500,150),(\'S3\',800,200)]，LMAX、DMAX'],
        [u'综合时的 S/E 权重', u'08_rank.py 的 WEIGHTS = [0.3, 0.5, 0.7]'],
        [u'GNSS 候选点条件', u'09_gnss.py：高程三分位、坡度10°–28°、距建成区20m、36方位射线、600m 视距'],
    ],
    widths=[3.6, 13.0], font_size=10)

# ---------------- 五 ----------------
h(u'五、在 ArcMap 里手工走一遍')
para(u'不想写代码、想在界面上把流程点一遍，就照 手操手册_ArcMap.md 来，每一步的 ArcToolbox 路径和参数都在里面。练手用 成果/手操演示.mxd，里面只有 DEM 和演练产生的水文图层。主线的顺序是：Add Data → Slope → Fill → Flow Direction → Flow Accumulation → Raster Calculator → Raster to Polygon → 保存。')
para(u'实测时踩过几个坑。工具对话框里的输出路径一定要自己写，不写就默认落到 Documents\\ArcGIS\\Default.gdb，回 data/work 会找不到它；填完第一个字段别按回车，回车等于确定，对话框会直接关掉。这台机器的 DSH 窗口置顶，会盖住 ArcMap 的工具树，操作前先把它最小化。我们用鼠标键盘实点过一轮，记录在 手操实测记录.md，截图在 figs/handson/。')

# ---------------- 六 ----------------
h(u'六、改完报告和图之后')
para(u'报告正文写在 研究报告_黄杨山滑坡监测优先区.md 里，改完用 Python 3.12 跑 scripts\\md2docx.py，会重新生成同名 docx。Word 稿是脚本转的，手改 docx 下次一转就没了，要改就改 md。')
para(u'专题图由 scripts\\figs.py 生成，管图 1–5，改完重跑即可；脚本可以带参数只重画某几张，例如 python figs.py 3 4。排序稳定性图在 chart6.py，流程图在 charts.py，要动哪张就找对应的脚本。')
para(u'给组员的两份文档——《项目简介》和本手册——分别由 scripts\\make_intro_doc.py、scripts\\make_manual_doc.py 生成，文字都写在脚本里，改完重新跑脚本，docx 才会更新。')
para(u'重跑之后先看 data/out/summary.txt，正文里的数字要跟它对得上；如果前面动过脚本，先确认 summary 也是这次重跑出来的，再拿它去核对报告和图。')

# ---------------- 七 ----------------
h(u'七、改完怎么提交')
para(u'仓库在 https://github.com/Prqingyu/GIS-landslide-monitoring-site-selection ，是公开的，协议 AGPL-3.0。平时提交就这三步：')
para(u'git add -A')
para(u'git commit -m "说清楚改了什么、为什么"')
para(u'git push')
para(u'git 连 github.com 有时会不通，这个仓库的 local config 里设了 http.proxy=http://127.0.0.1:7890，FlClash 开着并且 7890 端口在监听时就能推上去；代理没开就先把它打开，或者向管理员报一声。')
para(u'提交前要记住两件事：data/raw、data/work、参考资料-请勿外传/ 都在 .gitignore 里，别硬塞进仓库；仓库是公开的，文件名和文档里不要出现真实姓名、学号，提交作者用 GitHub 账号名（user.name=Prqingyu）。')

# ---------------- 八 ----------------
h(u'八、常见的坑')
para(u'数据跑不通时先查坐标系和路径。WGS84 直接投影到 CGCS2000 会报 Undefined geographic transformation，两套基准之间没有现成的转换参数，要先用 Define Projection 把栅格标成 EPSG:4490 再投，01_prep.py 里就是这么做的；RasterToNumPyArray 遇到中文路径会崩（access violation），得先用 CopyRaster 放到 C:\\giswork 这种纯英文路径再读，lib.py 已经绕好了。')
para(u'栅格对齐别只靠 Resample：它不吸附 Snap Raster，重采样会多出一列，后面跟 DEM 逐像元对不上，所以 03b_align.py 改用 Con 之类的栅格代数把 WorldCover 对齐到 DEM 网格上。')
para(u'arcpy 的符号系统是只读的，10.8 也没有 CreateLegendElement，脚本在 ArcMap 里给专题图上色、加图例走不通，专题图是用 Python 的 Pillow 自己画的（mapdraw.py、figs.py）；在 ArcMap 里用 Copy_management 复制 .mxd 会报 Output Data Element，改用 shutil.copy。')
para(u'改脚本只用编辑器，别用 PowerShell 改写 .py 文件，它会把 UTF-8 中文弄成乱码，多行字符串还可能被折成一行，连语法都过不去。人口栅格这条路也没走通（GHSL、Overpass、OSM 都访问不了），目前拿建成区面积当暴露的代理指标，报告里写明了这一点。')

# ---------------- 九 ----------------
h(u'九、文件速查')
para(u'README.md 是全部文件的导航，项目简介.docx 是给组员看的科普版，研究报告_黄杨山滑坡监测优先区.docx 是完整报告，成果说明_2026-12-14.md 是一页纸摘要。')
para(u'界面操作看 手操手册_ArcMap.md 和 手操实测记录.md，全部分析脚本在 scripts/ 里、按编号读，结果表是 data/out/*.csv、summary.txt。')

doc.save(OUT)
print('saved', OUT, os.path.getsize(OUT))

# -*- coding: utf-8 -*-
"""生成《给组员的项目说明》Word 版：照 lab 报告版式（标题22pt黑体 / 节标题加粗 / 正文12pt 1.5倍 首行缩进
   图注10.5pt楷体加粗 / 无页眉页脚 / 无表格）。"""
import os
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(BASE, 'figs')
OUT = os.path.join(BASE, u'给组员的项目说明.docx')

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


def _set_east(run, name):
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
    _set_east(r, u'黑体')
    return p


def info(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text)
    r.font.size = Pt(11)
    return p


def h(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(8)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.5
    r = p.add_run(text)
    r.bold = True
    return p


def sub(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(6)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.5
    r = p.add_run(text)
    r.bold = True
    return p


def para(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Cm(0.85)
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
    _set_east(r, u'楷体')
    return p


def figure(fname, caption, width_cm):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(os.path.join(FIG, fname), width=Cm(width_cm))
    cap(caption)


# ---------------- 标题 ----------------
title(u'滑坡监测选址：风险与成本评估')
title(u'组员版说明：我们在做什么，用了哪些功能')
doc.add_paragraph()
info(u'地理信息系统原理小组大作业')
info(u'2026年12月15日')

# ---------------- 开头 ----------------
p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.5
r = p.add_run(u'【写在前面】')
r.font.size = Pt(14)
_set_east(r, u'楷体')
para(u'这份说明写给组里的同学：我们做的这个项目到底在做什么，目前做到哪一步，用了 ArcGIS 的哪些功能。不用先懂 GIS，从头顺着看就能明白；不熟的词在第六节有白话解释。')

# ---------------- 一 ----------------
h(u'一、项目要回答的问题')
para(u'这个项目要回答的问题就是：手上的 GNSS 监测设备数量有限，应该先装到哪些山坡上？')
para(u'GNSS 是卫星定位系统的统称，北斗、GPS 都算。在同一位置连续观测，它能测出毫米级的位移；把接收机固定在山坡上，如果它每天都在缓慢挪动，说明脚下的坡体在动。滑坡发生前通常有一段变形过程，所以这样的观测可以拿来预警。问题在于设备贵、数量也有限，一个区县能拿出来的往往只有几台，不可能每座山都装一台。')
para(u'所以这个项目做的其实是“先测哪里”的判断。我们把问题拆成两半：一块坡有多可能失稳，这是风险；要是它滑了，坡下多少房子会受影响、装一台要花多少钱，这是成本和暴露。目前做到的是用公开地形数据给每块坡打分，再把“会滑”和“会影响谁”合到一个排序里；成本只用坡下建成区的暴露面积作了代理，真正的钱还没算。')

# ---------------- 二 ----------------
h(u'二、我们走的四步')
para(u'我们用的数据是公开的 DEM（一格一格记着海拔的网格，30m一格）和地表覆盖 WorldCover（林地、草地、建成区这些类型）。DEM 用 Copernicus GLO-30，地表覆盖用 ESA WorldCover 2021。目前拿珠海市斗门区黄杨山一带（8.5km × 9.3km）当样区走了一遍。这里只是用来测试流程的样区（demo），不是项目最终的研究区，换一份数据就能重跑。')
para(u'第一步是划坡体单元。如果直接把格子当单元，坡就是一大堆散的数字。我们改成用地形本身来切：水往山谷汇、水面从山脊分开，用这两套线把山分成一块一块形状像叶子的区域，一块叫一个坡体单元。黄杨山样区切出439个单元，单个面积0.027–0.32km²，全区35.5km²。')
para(u'第二步，给每块坡打一个易发性分数。我们看六个地形与地表因子：平均坡度、起伏度（5×5窗口的最高减最低）、陡坡比例、地形湿度指数 TWI、剖面曲率、地表覆盖。每个因子按区间打分，再按权重加起来得到 S。权重最大的是平均坡度（0.28）和起伏度（0.18）。样区439块坡的 S 落在31.9–87.8分，均值56.5。')
para(u'第三步，算这块坡滑下去会波及谁。让 DEM 里每个格子沿“最陡的下坡方向”往下走，最多走300m、500m或800m，同时看累计落差。走过哪些建成区的格子，就按来源块的份额记下来，得到每块坡的暴露量 E。样区用500m这一档，被碰到的建成区有231.9公顷，占全区建成区的15.1%。')
para(u'第四步，排序，再算 GNSS 的点位条件。S 和 E 的单位不同（分和公顷），先各自缩到0–1（归一化），再按权重合成一个总分 P。对排在最前面五块坡，在上、中、下三个部位各选一个候选点，算每个点四周山体挡住天空的角度（遮挡角）——角度越小，天空越开阔，能收到的卫星越多。')

# ---------------- 三 ----------------
h(u'三、用到了哪些 ArcGIS 功能')
para(u'这一段按流程顺序说，括号里是工具名或脚本名。可以在 ArcToolbox 里找到同名工具复现，也可以直接跑 scripts/ 下的脚本。')

sub(u'把数据摆到同一个网格上')
para(u'原始 DEM 是 WGS84 经纬度，先用 Define Projection 标好坐标系，再用 Project Raster 投到 CGCS2000 3度带 38带（EPSG:4526），Clip 裁出研究区。WorldCover 是10m的，用 Resample 重采样到30m；ArcGIS 的 Resample 不吸附 Snap Raster，直接重采样会多出一列，我们用栅格代数 Con 生成对齐的网格（03b_align.py）。')

sub(u'地形因子')
para(u'3D Analyst 的 Slope 算坡度，Aspect 算坡向，Curvature 算曲率，Hillshade 出晕渲底图；起伏度用 Spatial Analyst 的 Focal Statistics 在5×5窗口里取最大值和最小值再相减。TWI 没有现成的工具，是用 Raster Calculator 的 Con、Ln、Tan 拼出来的：ln(汇流面积 / tan 坡度)。')

sub(u'水文与坡体单元')
para(u'Fill 填洼把 DEM 里的小坑填平，Flow Direction 算每个格子的最陡下坡方向（D8），Flow Accumulation 算汇流累积，Stream Link 和 Watershed 抓出子流域。把 DEM 反过来（用最大高程减高程）再做一遍水文，就得到“反地形”的子流域；正反两套子流域取交，再合并小碎块，就是坡体单元（04_units.py）。')

sub(u'属性、分级与排序')
para(u'Raster to Polygon 把单元栅格转成面，Polygon to Line 出边界线，再用属性表和脚本汇总每块的面积与得分。六个因子的分级打分和加权是在脚本里用 numpy 做的（等价于 Reclassify 加 Weighted Sum 的逻辑），归一化和加权排序也在这里（05_suscept.py、08_rank.py）。')

sub(u'下坡追溯')
para(u'这个没有现成的工具，是读 Flow Direction 栅格，从坡体的源格沿箭头逐格走（06_runout.py）。一条路径常被几个坡体共用，同一块建成区也可能被多条路径碰到，所以每一块被碰到的建成区按来源坡体的数量均分，避免重复计入。')

sub(u'GNSS 遮挡')
para(u'用高程栅格做36个方位的射线投射，逐点算最大遮挡仰角（09_gnss.py）；再用 3D Analyst 的 Skyline_3d 工具独立做一遍复核，两法平均只差0.14°、最大0.46°（14_skyline.py、15_skyline_check.py）。')

sub(u'出图与成文档')
para(u'arcpy.mapping 生成6个图层的 .mxd 工程并导出 PNG，专题图和流程图由 Python 的 Pillow 画（figs.py、mapdraw.py）；报告从 Markdown 转成 Word（md2docx.py）。')

# ---------------- 四 ----------------
h(u'四、样区跑出来的数字')
para(u'图1是整条流程：从数据准备开始，依次是地形因子、坡体单元、易发性 S、下坡追溯、暴露 E、综合排序，最后到 GNSS 选址。后面说的数字，都是在这张图的样区上跑出来的。')
figure('fig7_flow.png', u'图1  技术流程（数据准备 → 地形因子 → 坡体单元 → 易发性 S → 下坡追溯 → 暴露 E → 综合排序 → GNSS 选址）', 14.0)
para(u'图2是研究区的地形与建成区：晕渲底图叠了分层设色，红色是建成区，蓝色是水体。')
figure('fig1_terrain.png', u'图2  研究区地形与建成区分布（晕渲叠加分层设色，红色为建成区，蓝色为水体与无高程水面）', 14.5)
para(u'按25°以上算，样区里有13397个格子是陡坡，占16.8%，合12.1km²（图3）。这些格子构成了后面暴露追溯的源格。')
figure('fig2_slope.png', u'图3  坡度分级与坡体单元边界（25°以上格网13397个，占16.8%）', 14.5)
para(u'易发性 S 的分布见图4。439个单元 S 在31.9–87.8分之间，均值56.5。高值区在黄杨山主峰西南与北侧的高陡坡面，平均坡度多在25°以上、起伏度超过70m；低值区在山脚缓坡和孤立小山包，坡度不足15°。这和权重的设定对得上：坡度和起伏度两项加起来占了近一半权重（0.28+0.18）。')
figure('fig3_S.png', u'图4  坡体易发性 S 分级（439个单元，断点45/55/65/75），底图为浅灰晕渲', 14.5)
para(u'下坡这一头，500m的行程碰到的建成区有231.9公顷，占全区1536.6公顷建成区的15.1%（图5）。三档行程300/500/800m的结果是215.5、231.9、248.9公顷，只涨了15%——大部分暴露就在坡脚300m以内。对“监测点装在哪里”来说，这句话比后面的排名更直接：先看坡脚。')
figure('fig4_runout.png', u'图5  坡下影响区与建成区暴露（浅橙为500m情景影响范围，深红为被路径触及的建成区格，暗红框为前五坡体）', 14.5)
para(u'把 S 和 E 归一化后按各一半的权重相加，排在最前面的是 U231（0.709）、U220（0.682）、U241（0.646）、U244（0.644）和 U182（0.641）。它们都在黄杨山西北侧斗门镇后山，坡脚就是村道和民房（图6）。U182的易发性最高（85.4分），U244的暴露最大（6.83公顷），两种极端都进了前五。')
figure('fig5_priority.png', u'图6  优先坡体与 GNSS 候选点（U 编号为前五坡体，蓝点为15个候选点）', 14.5)
para(u'这个排名稳不稳，我们也试了：把易发性的权重从0.5调到0.3和0.7，再和三档行程组合成九种情形（图7）。前五这五块坡，每一块都在其中6种情形里仍排进前五——不是靠某一组参数才排上的。')
figure('fig6_rank.png', u'图7  排序稳定性（A：前8个坡体综合分；B：全部坡体易发性与暴露量的散点关系）', 14.5)
para(u'最后是 GNSS 的点位条件。前五块坡按高程分成上、中、下三个部位，各选一个候选格，共15个点（图6的蓝点）。它们的遮挡角在8.5°–32.1°之间，平均20.7°；这个角度越大，说明周围的山挡住天空越多。候选点还要求坡度在10°–28°、不在建成区和水体里、离最近的建成区不小于20m。这些数只是给现场踏勘一个起点，不等于已经定点了。')

# ---------------- 五 ----------------
h(u'五、现在的进度')
para(u'已经做完的：15个脚本的全流程，一份14页的研究报告，7张专题图与流程图，一个能直接打开的 ArcMap 工程（6个图层），还有一本把每一步 ArcToolbox 路径和参数写下来的手操手册。手操手册之外，我们还真的用鼠标键盘在 ArcMap 里点过一轮填洼、流向、汇流，记录在 手操实测记录.md 里。')
para(u'还没做的：计划书（12月16日截止）还没写；正式研究区没定，黄杨山只是样区；成本还没有真正建模，现在只用坡下暴露面积当代理，设备多少钱、施工和维护多少钱都没算；人口栅格没拿到（GHSL 下不了），拿建成区面积代替；也还没到现场看过任何一个点。所以现在的结果只是“优先调查的建议”，别把它当成施工方案。')

# ---------------- 六 ----------------
h(u'六、几个名词')
para(u'DEM——数字高程模型，一格一格记着海拔的网格。30m一格，就是一格代表地面30m×30m。')
para(u'坡体单元——用山脊线和山谷线把山切出来的小块“坡”，比一个个方格更像真实的地质单元。')
para(u'易发性 S——这块坡有多可能失稳的分数，只用地形和地表覆盖这些静态因子算，没有用历史灾害点。')
para(u'暴露 E——这块坡要是滑了，坡下多少建成区会被碰到。')
para(u'归一化——把不同单位的数按比例缩到0–1，这样不同来源的分数才能相加。')
para(u'流向（D8）——每个格子从8个邻居里选最低的那个流下去，一路走到河谷或平原。')
para(u'GNSS 遮挡角——站在候选点上看四周，山体把天空挡住的最大仰角。角度越大，可见的卫星越少。')
para(u'样区（demo）——用来测试流程的一小块地方。黄杨山就是样区，不是最终研究区。')

# ---------------- 七 ----------------
h(u'七、文件都在哪')
para(u'全部文件在 小组大作业/ 文件夹里，README.md 把每个文件的作用列成了表。想先看结果的，打开 研究报告_黄杨山滑坡监测优先区.docx（或 .md）；想先看上手步骤的，看 手操手册_ArcMap.md；只想快速知道结论的，看 成果说明_2026-12-14.md。要重跑，就按 scripts/ 里的编号从01到15依次跑。')
para(u'看完还有不明白的，直接在群里问；这份说明会跟着项目进度改。')

doc.save(OUT)
print('saved', OUT, os.path.getsize(OUT))

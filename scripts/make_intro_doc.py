# -*- coding: utf-8 -*-
"""生成《项目简介》Word 版：以“我们在做什么、我们的思路”为主，背景从简。
版式照 lab 报告：标题22pt黑体 / 正文12pt 1.5倍 首行缩进0.85cm / 图注10.5pt楷体加粗 / 无页眉页脚。"""
import os
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(BASE, 'figs')
OUT = os.path.join(BASE, u'项目简介.docx')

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


def sub(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(6)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.5
    p.add_run(text).bold = True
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


# ---------------- 标题 ----------------
title(u'滑坡监测选址：风险与成本评估')
title(u'项目简介：我们在做什么，我们的思路')
doc.add_paragraph()
info(u'地理信息系统原理小组大作业')
info(u'2026年12月15日')

p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.5
r = p.add_run(u'【写在前面】')
r.font.size = Pt(14)
_east(r, u'楷体')
para(u'这份简介写给组里的同学，重点说清项目在做什么、每一步怎样考虑。遇到不熟悉的术语，可以先看第五节的白话解释。')

# ---------------- 一 ----------------
h(u'一、我们在做什么')
para(u'我们做的这套选址模型以公开地形数据为输入，把山区划分为若干坡体单元，逐块计算得分，排出“先去看哪块坡”的踏勘清单；对排在前面的几个坡体，再挑出可以架设 GNSS 监测站的候选点，估算每个点四周有多少天空被山体挡住。')
para(u'野外踏勘的名额和经费有限，这张清单用来确定先去哪一块坡。模型把“坡有多危险”和“滑了会波及谁”放在同一尺度上比较，给出的是踏勘优先级；它不预测某块坡会在哪一天失稳，也还不能当作施工方案。')
para(u'整套方法已经在珠海市斗门区黄杨山一带（8.5km × 9.3km）的样区上试跑过一遍，用来检查流程能否走通、结果是否合理；换一份数据，按同样的步骤可以重跑。')

# ---------------- 二 ----------------
h(u'二、我们的思路')
para(u'整个方法由一条处理链串起来：先把山区划分为坡体单元，给每个单元计算易发性；再顺着水流向下追踪坡体失稳后可能触及的建成区，把易发性和暴露量合成为综合排序，并为排在前面的坡体评估 GNSS 候选点的条件。图1画出了这条链，下面按顺序说明每一步的考虑。')
figure('fig7_flow.png', u'图1  技术流程（数据准备 → 地形因子 → 坡体单元 → 易发性 S → 下坡追溯 → 暴露 E → 综合排序 → GNSS 选址）', 10.5)
para(u'样区的地形与建成区分布见图2：底图是叠加了分层设色的晕渲，红色表示建成区，蓝色表示水体。山地集中在西北部，平原向东南展开，山脚紧挨着建成区；这种坡上与坡下相邻的关系，也是后面做暴露追溯要利用的条件。')
figure('fig1_terrain.png', u'图2  研究区地形与建成区分布（晕渲叠加分层设色，红色为建成区，蓝色为水体与无高程水面）', 12.0)

sub(u'坡体单元：沿山脊和沟谷划分')
para(u'划分坡体单元时，我们依据地形的水文边界：水向山谷汇聚，也从山脊向两侧分开。我们先对 DEM 的正地形（原始高程）做水文分析，再用最大高程减去高程得到反地形，做同样的分析；两套子流域相交后，每一块就是一个坡体单元，面积太小的碎块再并入相邻单元。这样切出的边界贴着山脊和沟谷，每个单元对应一块相对完整的坡。')
para(u'30m 的栅格是人为划出的规则网格，常把一个滑坡的范围切到多个格子里；按格子统计难回答“先看哪一块坡”，结果也难以对应到实地的整块坡面。我们改用坡体单元统计，每个单元是一块相对完整的坡，排序结果也更容易落到实地位置。样区共划出 439 个单元，单个面积 0.027–0.32km²，合计 35.5km²。图3 叠加了坡度分级与单元边界：25°以上的陡坡有 13397 个栅格，占 16.8%，折合 12.1km²。这 13397 个是全区坡度超过 25°的栅格；后面暴露追溯用的源格还要落在坡体单元内并具有流向，共 13237 个。')
figure('fig2_slope.png', u'图3  坡度分级与坡体单元边界（25°以上格网13397个，占16.8%）', 12.0)

sub(u'易发性：六项因子的评分与加权')
para(u'易发性得分由六个因子加权得到：平均坡度、起伏度（5×5 窗口内最高减最低）、陡坡比例、地形湿度指数 TWI、剖面曲率和地表覆盖。各因子按区间打 0–1 分，加权求和后乘 100 得到 S。权重中平均坡度最高，为 0.28；起伏度为 0.18，陡坡比例为 0.18，之后依次是 TWI 0.14、剖面曲率 0.12、地表覆盖 0.10。')
para(u'样区里的历史滑坡记录很少，如果把这份记录也拿来给易发性打分，结果会偏向已知的灾害点，难以发现过去没有被记录过的坡，因此我们没有把它作为因子。权重目前按经验确定，为了检查排名是否稳定，又分别取 0.3、0.5、0.7 各跑了一遍（见后面排序一节）。')
para(u'样区 439 个单元的 S 介于 31.9–87.8 分，均值 56.5。高值集中在黄杨山主峰西南与北侧的高陡坡面，平均坡度多在 25°以上，起伏度超过 70m；山脚缓坡和孤立小山包则多为低值，坡度不到 15°（图4）。高值区对应着较大的坡度和起伏度，这与两项在权重中占比较高相一致。')
figure('fig3_S.png', u'图4  坡体易发性 S 分级（439个单元，断点45/55/65/75），底图为浅灰晕渲', 12.0)

sub(u'暴露：沿水流方向追踪坡下建成区')
para(u'暴露追溯没有现成的工具可调用，我们按水流方向从源格逐格计算。源格取坡体内坡度在 25°以上的栅格，共 13237 个；它们一旦失稳，物质会沿最陡的方向向下运动。DEM 的流向栅格（D8）给出了每个栅格的去向，追踪距离取 300m、500m、800m 三档，累计落差相应为 100m、150m、200m；路径经过的建成区栅格会被记录下来。')
para(u'下游路径常常来自几个坡体，同一块建成区也可能被多条路径碰到，直接把各条路径扫到的面积相加会重复计算。我们把每一块被碰到的建成区按“来源坡体数”均分，再分别记回各个坡体。这样全区的暴露面积合计不会超过实际被碰到的面积，不同坡体的暴露量 E 也有了一致的比较口径。')
para(u'三档行程是想试试坡脚多远的范围够用。300/500/800m 对应的暴露面积分别是 215.5、231.9、248.9 公顷，最远一档比最近一档只增加了 15%，大部分暴露已经包含在坡脚 300m 以内。这对“监测点装在哪里”有直接提示：先看坡脚。图5 是 500m 情景下的结果，浅橙是影响范围，深红是被路径碰到的建成区，暗红框是前五坡体。')
figure('fig4_runout.png', u'图5  坡下影响区与建成区暴露（浅橙为500m情景影响范围，深红为被路径触及的建成区格，暗红框为前五坡体）', 12.0)

sub(u'排序：易发性和暴露量的加权合成')
para(u'S 是 0–100 的得分，E 的单位是公顷，两个量直接相加没有意义。我们分别按极差把它们缩到 0–1（归一化），再按 w 和 1−w 加权，得到总分 P。基准情形取 w=0.5，表示“坡有多危险”和“影响多大”各占一半。')
para(u'0.5 这个权重带有主观性，为了看排名是否稳定，我们把易发性权重从 0.5 调到 0.3 和 0.7，与三档行程组合成九种情形（图6）。基准前五的每一个坡体，都在其中 6 种情形里仍然排在前五；如果名次随参数的小幅变化就大幅波动，这个排名就不适合用来下结论。')
para(u'基准情形下排在最前面的五个坡体是 U231（0.709）、U220（0.682）、U241（0.646）、U244（0.644）和 U182（0.641），它们都位于黄杨山西北侧的斗门镇后山，坡脚就是村道和民房。其中 U182 的易发性最高，为 85.4 分，U244 的暴露量最大，为 6.83 公顷，两种极端都进了前五。')
figure('fig6_rank.png', u'图6  排序稳定性（A：前8个坡体综合分；B：全部坡体易发性与暴露量的散点关系）', 12.0)

sub(u'GNSS 候选点：遮挡角估算')
para(u'排序回答的是“先查哪块坡”；若要在坡上进一步架设设备，还需要知道候选点四周有多少天空被山体挡住。我们在前五块坡内按高程分成上、中、下三个部位，各挑一个候选格，条件是坡度 10°–28°、不在建成区和水体内、离最近的建成区不小于 20m。对每个候选点，我们沿 36 个方位扫描，求出山体遮挡天空的最大仰角，即遮挡角。')
para(u'遮挡角越大，周围山体挡住的天空越多，候选点能接收到的卫星就越少。15 个候选点的遮挡角落在 8.5°–32.1°，平均 20.7°，对应图7 中的蓝点。这些点只是现场踏勘的起点，最终点位还需要结合实地情况确定。')
figure('fig5_priority.png', u'图7  优先坡体与 GNSS 候选点（U 编号为前五坡体，蓝点为15个候选点）', 12.0)

# ---------------- 三 ----------------
h(u'三、用到了哪些 ArcGIS 功能')
para(u'下面按流程顺序列出各环节用到的工具，括号内是工具名或脚本名。同名工具可在 ArcToolbox 里找到，也可以直接运行 scripts/ 下的脚本。')

sub(u'把数据摆到同一个网格上')
para(u'原始 DEM 采用 WGS84 经纬度坐标，我们先用 Define Projection 定义坐标系，再用 Project Raster 投影到 CGCS2000 3度带 38带（EPSG:4526），并用 Clip 裁出研究区。WorldCover 为 10m，需用 Resample 重采样到 30m；由于 ArcGIS 的 Resample 不吸附 Snap Raster，直接重采样会多出一列，我们改用栅格代数 Con 生成对齐的网格（03b_align.py）。')

sub(u'地形因子')
para(u'坡度、坡向和曲率分别由 3D Analyst 的 Slope、Aspect、Curvature 计算，Hillshade 用来生成晕渲底图；起伏度则借助 Spatial Analyst 的 Focal Statistics，在 5×5 窗口内取最大值和最小值后相减。TWI 没有现成的工具，我们用 Raster Calculator 的 Con、Ln、Tan 组合出 ln(汇流面积 / tan 坡度)。')

sub(u'水文与坡体单元')
para(u'Fill 负责把 DEM 里的小坑填平，Flow Direction 计算每个栅格的最陡下坡方向（D8），Flow Accumulation 计算汇流累积，Stream Link 和 Watershed 则用于提取子流域。把 DEM 翻转（用最大高程减高程）后再做一遍水文分析，可以得到“反地形”的子流域；两套子流域相交、再合并小碎块后，就得到坡体单元（04_units.py）。')

sub(u'属性、分级与排序')
para(u'单元栅格通过 Raster to Polygon 转为面，Polygon to Line 生成边界线，再用属性表和脚本汇总每个坡体的面积与得分。六个因子的分级、打分和加权都在脚本中用 numpy 完成，相当于 Reclassify 加 Weighted Sum 的逻辑；归一化和加权排序也在同一批脚本里（05_suscept.py、08_rank.py）。')

sub(u'下坡追溯')
para(u'下坡追溯没有现成的工具，我们读取 Flow Direction 栅格，从坡体的源格沿着箭头逐格追踪（06_runout.py）。一条路径常常来自几个坡体，同一块建成区也可能被多条路径碰到，所以每块被碰到的建成区按来源坡体的数量均分，以免重复计入。')

sub(u'GNSS 遮挡')
para(u'我们先在高程栅格上对 36 个方位做射线投射，逐点求最大遮挡仰角（09_gnss.py）；随后又用 3D Analyst 的 Skyline_3d 工具独立复核了一遍，两种方法的平均差为 0.14°，最大差为 0.46°（14_skyline.py、15_skyline_check.py）。')

sub(u'出图与成文档')
para(u'工程文件由 arcpy.mapping 生成，含 6 个图层的 .mxd 可导出 PNG；专题图和流程图由 Python 的 Pillow 绘制（figs.py、mapdraw.py），报告则由 Markdown 转成 Word（md2docx.py）。')

# ---------------- 四 ----------------
h(u'四、现在的进度')
para(u'目前已经跑完 15 个脚本组成的全流程，形成了一份 14 页的研究报告、7 张专题图与流程图，以及一个包含 6 个图层、可以直接打开的 ArcMap 工程；另有手操手册记录了每一步的 ArcToolbox 路径和参数。除了手册，我们也在 ArcMap 里用鼠标键盘实际点过一轮填洼、流向、汇流，过程记在 手操实测记录.md 里。')
para(u'尚未完成的有：计划书（12月16日截止）还没有写，正式研究区未定，黄杨山目前只作为样区。成本还没有建模，眼下用坡下暴露面积作代理，设备、施工和维护的费用都没有计入；人口栅格因为 GHSL 无法下载而没有拿到，暂用建成区面积代替。现场也还没有核查过任何点，所以现阶段的结果只能作为优先调查的建议，还不能当作施工方案。')

# ---------------- 五 ----------------
h(u'五、几个名词')
para(u'DEM——数字高程模型，用规则网格记录海拔；30m 一格，即一格对应地面 30m×30m。')
para(u'坡体单元——用山脊线和山谷线把山切出来的小块“坡”，由多个栅格组成，比单个方格更接近真实的地质单元。')
para(u'易发性 S——衡量一个坡体失稳可能性的分数，只用地形和地表覆盖等静态因子计算，没有使用历史灾害点。')
para(u'暴露 E——坡体一旦失稳，坡下可能被碰到的建成区面积。')
para(u'归一化——把不同单位的数值按比例缩到 0–1，不同来源的分数才能相加或比较。')
para(u'流向（D8）——每个栅格在 8 个相邻栅格中选高程最低的作为下游，水流沿这些方向走到河谷或平原。')
para(u'GNSS 遮挡角——从候选点向四周看，山体挡住天空的最大仰角；角度越大，能看到的卫星越少。')
para(u'样区（demo）——用来测试流程的一小块区域；黄杨山目前只是样区，正式研究区还没有确定。')

# ---------------- 六 ----------------
h(u'六、文件都在哪')
para(u'全部文件都在 小组大作业/ 文件夹里，README.md 用一张表说明每个文件的用途。想先看结果，可以打开 研究报告_黄杨山滑坡监测优先区.docx（或 .md）；要看上手步骤，参考 操作手册.docx 和 手操手册_ArcMap.md；只想快速了解结论，则看 成果说明_2026-12-14.md。重跑时按 scripts/ 里的编号从 01 到 15 依次执行。')
para(u'读完后还有不明白的地方，可以在群里问；这份简介会随项目进度更新。')

doc.save(OUT)
print('saved', OUT.encode('mbcs') if os.name == 'nt' else OUT, os.path.getsize(OUT))

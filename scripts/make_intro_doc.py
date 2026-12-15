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
para(u'这份简介写给组里的同学，重点说两件事：我们到底在做什么，以及每一步是怎么想出来的。不熟的词在第五节有白话解释。')

# ---------------- 一 ----------------
h(u'一、我们在做什么')
para(u'我们在做一个选址模型：拿公开地形数据，把一片山区切成一块一块的坡体单元，给每块算一个分，排出一张“先去看哪块坡”的清单；对排在最前面的几块，再挑出几个可以架 GNSS 监测站的候选点，算出每个点四周被山体挡了多少天空。')
para(u'这张清单是给野外踏勘排顺序用的。名额和经费有限，先看哪一块？它不预测哪一天哪块坡会滑，也不是施工方案，只是把“坡有多危险”和“滑了会波及谁”放到一把尺子上比大小。')
para(u'现在整套方法在珠海市斗门区黄杨山一带（8.5km × 9.3km）的样区上试跑过一遍。样区只是用来验证流程能不能走通、数看起来合不合理，换一份数据可以重跑。')

# ---------------- 二 ----------------
h(u'二、我们的思路')
para(u'整个方法是一条链：先把山切成坡体单元，再给每块坡算易发性（它有多像一个会滑的坡），然后顺着水流往下算这个坡滑了会碰到多少建成区，最后把两头合起来排序，给前几名算 GNSS 的点位条件。图1是这条链，下面按顺序说每一步为什么这么想。')
figure('fig7_flow.png', u'图1  技术流程（数据准备 → 地形因子 → 坡体单元 → 易发性 S → 下坡追溯 → 暴露 E → 综合排序 → GNSS 选址）', 10.5)
para(u'先看一眼样区：图2 是它的地形与建成区，晕渲底图叠了分层设色，红色是建成区，蓝色是水体。山在西北、平原在东南，山脚就贴着建成区——这种“坡上—坡下”的关系，是后面暴露追溯要利用的。')
figure('fig1_terrain.png', u'图2  研究区地形与建成区分布（晕渲叠加分层设色，红色为建成区，蓝色为水体与无高程水面）', 13.5)

sub(u'先把山切成一块一块的坡体，而不是一片一片的格子')
para(u'坡体单元不用方格来切，让地形自己切：水往山谷汇、水面从山脊分开。我们把 DEM 的正地形（原来的高程）和反地形（用最大高程减高程）各做一遍水文，把正、反两套子流域取交，交出来的每一块就是坡体单元；再把太小的碎块并到邻块。这样切的边界贴着山脊和沟谷，一块就是一块完整的坡。')
para(u'为什么不直接用 30m 的格子？因为格子是人为的网，一个滑坡不会只在一个格子里。用单元算，才能回答“先看哪一块坡”，结果也好落到实地。样区一共切出 439 块，每块 0.027–0.32km²，合起来 35.5km²。图3 是坡度分级和这些单元的边界：25°以上的陡坡有 13397 个格子，占 16.8%，合 12.1km²——这些格子也是后面暴露追溯的“源格”。')
figure('fig2_slope.png', u'图3  坡度分级与坡体单元边界（25°以上格网13397个，占16.8%）', 13.5)

sub(u'易发性：只用现在能看到的，不拿历史灾害点当答案')
para(u'给每块坡打分用了六个因子：平均坡度、起伏度（5×5窗口内最高减最低）、陡坡比例、地形湿度指数 TWI、剖面曲率、地表覆盖。每项按区间打分（0–1），加权加起来，再乘 100 得到 S。权重最大的是平均坡度（0.28）和起伏度（0.18），其余是陡坡比例 0.18、TWI 0.14、剖面曲率 0.12、地表覆盖 0.10。')
para(u'我们没有用历史滑坡记录：一是它少，二是一用就等于把答案拿去做题。评价要能找出过去没被记录过的坡，才有意义。权重是按经验定的，所以我们专门把易发性权重换 0.3、0.5、0.7 各跑了一遍，看排名稳不稳（见后面排序一节）。')
para(u'样区 439 块坡的 S 落在 31.9–87.8 分，均值 56.5。高值区在黄杨山主峰西南与北侧的高陡坡面，平均坡度多在 25°以上、起伏度超过 70m；低值区在山脚缓坡和孤立小山包，坡度不到 15°（图4）。分高的地方正是坡度和起伏度在起作用，跟我们给权重的想法对得上。')
figure('fig3_S.png', u'图4  坡体易发性 S 分级（439个单元，断点45/55/65/75），底图为浅灰晕渲', 13.5)

sub(u'暴露：顺着水流往下走，把危险接到人身上')
para(u'这是整个方法里最像“我们自己的东西”的一步。坡上坡度 25°以上的格子是源格（13237个）；它们如果动起来，会顺着最陡的坡往下走。DEM 的流向栅格（D8）已经告诉我们每个格子往哪走，我们就从源格开始一格一格往下追，最多走 300m、500m、800m（三档），累计落差 100m、150m、200m；走到建成区的格子就记下来。')
para(u'这里有个一定要处理的问题：一条路径常被几个坡体共用，一块建成区也可能被好几条路径碰到，直接相加就重复计了。我们的办法是把每一块被碰到的建成区按“来源坡体数”均分，再分别记回每个坡体。这样全区合计不会超过真实被碰到的面积，每块坡的暴露量 E 也互相可比。')
para(u'三档行程是想试“坡脚多远的范围够了”：结果 300/500/800m 分别是 215.5、231.9、248.9 公顷，只涨了 15%。也就是说大部分暴露就在坡脚 300m 以内。对“监测点装在哪里”来说，这个判断比排名本身还直接：先看坡脚。图5 是 500m 一趟的结果：浅橙是影响范围，深红是被路径碰到的建成区，暗红框是前五坡体。')
figure('fig4_runout.png', u'图5  坡下影响区与建成区暴露（浅橙为500m情景影响范围，深红为被路径触及的建成区格，暗红框为前五坡体）', 13.5)

sub(u'排序：两种量纲的东西怎么比')
para(u'S 是 0–100 的分，E 是公顷，直接相加没有意义。我们的做法是各自按极差缩到 0–1（归一化），再按 w 和 1−w 加权，得到总分 P。基准取 w=0.5，就是“坡有多危险”和“影响多大”一样重要。')
para(u'0.5 这个数是主观的，所以我们也换过：把易发性权重从 0.5 调到 0.3 和 0.7，再和三档行程组合成九种情形，看排名稳不稳（图6）。基准前五的每一块坡，都在其中 6 种情形里仍然排在前五。反过来，如果名次一换参数就飘，那就说明这个排名不能拿来下结论——这是我们给自己设的一道检查。')
para(u'基准情形下最前面五块是 U231（0.709）、U220（0.682）、U241（0.646）、U244（0.644）和 U182（0.641），都在黄杨山西北侧斗门镇后山，坡脚就是村道和民房。U182 的易发性最高（85.4分），U244 的暴露最大（6.83公顷），两种极端都进了前五。')
figure('fig6_rank.png', u'图6  排序稳定性（A：前8个坡体综合分；B：全部坡体易发性与暴露量的散点关系）', 13.5)

sub(u'GNSS 候选点：先看天空能不能看到')
para(u'排序给的是“先查哪块坡”；要再进一步在坡上架设备，就得看那个点四周的天空。我们在前五块坡里按高程分成上、中、下三个部位，各挑一个候选格，条件是坡度 10°–28°、不在建成区和水体里、离最近的建成区不小于 20m；再对每个候选点扫 36 个方位，找山体挡住天空的最大仰角，也就是遮挡角。')
para(u'这个角度越大，说明周围的山把天空挡得越多，能收到的卫星越少。15 个候选点的遮挡角落在 8.5°–32.1°，平均 20.7°（图7 的蓝点）。这些点只是给现场踏勘一个起点，不等于已经定点了。')
figure('fig5_priority.png', u'图7  优先坡体与 GNSS 候选点（U 编号为前五坡体，蓝点为15个候选点）', 13.5)

# ---------------- 三 ----------------
h(u'三、用到了哪些 ArcGIS 功能')
para(u'这一段按流程顺序说，括号里是工具名或脚本名。可以在 ArcToolbox 里找到同名工具复现，也可以直接跑 scripts/ 下的脚本。')

sub(u'把数据摆到同一个网格上')
para(u'原始 DEM 是 WGS84 经纬度，先用 Define Projection 标好坐标系，再用 Project Raster 投到 CGCS2000 3度带 38带（EPSG:4526），Clip 裁出研究区。WorldCover 是 10m 的，用 Resample 重采样到 30m；ArcGIS 的 Resample 不吸附 Snap Raster，直接重采样会多出一列，我们用栅格代数 Con 生成对齐的网格（03b_align.py）。')

sub(u'地形因子')
para(u'3D Analyst 的 Slope 算坡度，Aspect 算坡向，Curvature 算曲率，Hillshade 出晕渲底图；起伏度用 Spatial Analyst 的 Focal Statistics 在 5×5 窗口里取最大值和最小值再相减。TWI 没有现成的工具，是用 Raster Calculator 的 Con、Ln、Tan 拼出来的：ln(汇流面积 / tan 坡度)。')

sub(u'水文与坡体单元')
para(u'Fill 填洼把 DEM 里的小坑填平，Flow Direction 算每个格子的最陡下坡方向（D8），Flow Accumulation 算汇流累积，Stream Link 和 Watershed 抓出子流域。把 DEM 反过来（用最大高程减高程）再做一遍水文，就得到“反地形”的子流域；正反两套子流域取交，再合并小碎块，就是坡体单元（04_units.py）。')

sub(u'属性、分级与排序')
para(u'Raster to Polygon 把单元栅格转成面，Polygon to Line 出边界线，再用属性表和脚本汇总每块的面积与得分。六个因子的分级打分和加权是在脚本里用 numpy 做的（等价于 Reclassify 加 Weighted Sum 的逻辑），归一化和加权排序也在这里（05_suscept.py、08_rank.py）。')

sub(u'下坡追溯')
para(u'这个没有现成的工具，是读 Flow Direction 栅格，从坡体的源格沿箭头逐格走（06_runout.py）。一条路径常被几个坡体共用，同一块建成区也可能被多条路径碰到，所以每一块被碰到的建成区按来源坡体的数量均分，避免重复计入。')

sub(u'GNSS 遮挡')
para(u'用高程栅格做 36 个方位的射线投射，逐点算最大遮挡仰角（09_gnss.py）；再用 3D Analyst 的 Skyline_3d 工具独立做一遍复核，两法平均只差 0.14°、最大 0.46°（14_skyline.py、15_skyline_check.py）。')

sub(u'出图与成文档')
para(u'arcpy.mapping 生成 6 个图层的 .mxd 工程并导出 PNG，专题图和流程图由 Python 的 Pillow 画（figs.py、mapdraw.py）；报告从 Markdown 转成 Word（md2docx.py）。')

# ---------------- 四 ----------------
h(u'四、现在的进度')
para(u'已经做完的：15 个脚本的全流程，一份 14 页的研究报告，7 张专题图与流程图，一个能直接打开的 ArcMap 工程（6 个图层），还有一本把每一步 ArcToolbox 路径和参数写下来的手操手册。手操手册之外，我们还真的用鼠标键盘在 ArcMap 里点过一轮填洼、流向、汇流，记录在 手操实测记录.md 里。')
para(u'还没做的：计划书（12月16日截止）还没写；正式研究区没定，黄杨山只是样区；成本还没有真正建模，现在只用坡下暴露面积当代理，设备多少钱、施工和维护多少钱都没算；人口栅格没拿到（GHSL 下不了），拿建成区面积代替；也还没到现场看过任何一个点。所以现在的结果只是“优先调查的建议”，别把它当成施工方案。')

# ---------------- 五 ----------------
h(u'五、几个名词')
para(u'DEM——数字高程模型，一格一格记着海拔的网格。30m 一格，就是一格代表地面 30m×30m。')
para(u'坡体单元——用山脊线和山谷线把山切出来的小块“坡”，比一个个方格更像真实的地质单元。')
para(u'易发性 S——这块坡有多可能失稳的分数，只用地形和地表覆盖这些静态因子算，没有用历史灾害点。')
para(u'暴露 E——这块坡要是滑了，坡下多少建成区会被碰到。')
para(u'归一化——把不同单位的数按比例缩到 0–1，这样不同来源的分数才能相加。')
para(u'流向（D8）——每个格子从 8 个邻居里选最低的那个流下去，一路走到河谷或平原。')
para(u'GNSS 遮挡角——站在候选点上看四周，山体把天空挡住的最大仰角。角度越大，可见的卫星越少。')
para(u'样区（demo）——用来测试流程的一小块地方。黄杨山就是样区，不是最终研究区。')

# ---------------- 六 ----------------
h(u'六、文件都在哪')
para(u'全部文件在 小组大作业/ 文件夹里，README.md 把每个文件的作用列成了表。想先看结果的，打开 研究报告_黄杨山滑坡监测优先区.docx（或 .md）；想先看上手步骤的，看 操作手册.docx 和 手操手册_ArcMap.md；只想快速知道结论的，看 成果说明_2026-12-14.md。要重跑，就按 scripts/ 里的编号从 01 到 15 依次跑。')
para(u'看完还有不明白的，直接在群里问；这份简介会跟着项目进度更新。')

doc.save(OUT)
print('saved', OUT.encode('mbcs') if os.name == 'nt' else OUT, os.path.getsize(OUT))

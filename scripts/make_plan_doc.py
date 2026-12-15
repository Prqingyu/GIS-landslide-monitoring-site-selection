# -*- coding: utf-8 -*-
"""生成 GIS 大作业计划书 Word 版（正文小四宋体/Times，含技术流程图）。"""
import os
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(BASE, 'figs')
OUT = os.path.join(BASE, u'计划书_滑坡监测GNSS选址.docx')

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


def title(text, size=22):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(size)
    _east(r, u'黑体')
    return p


def center(text, size=12, bold=False, font=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.4
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text)
    r.bold = bold
    r.font.size = Pt(size)
    if font:
        _east(r, font)
    return p


def h(text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(8)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.5
    pf.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(12)
    _east(r, u'黑体')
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


title(u'GIS 大作业计划书')
center(u'项目名称：基于 GIS 的滑坡监测 GNSS 选址初筛——以珠海市斗门区黄杨山一带为例', 12, True)
center(u'第____小组　填表时间：2026 年 12 月 15 日', 11)

h(u'一、选题意义')
para(u'黄杨山主峰 581 m，是珠海市域相对高差最大的山体，西北和东侧紧邻斗门镇、井岸镇的建成区，坡脚就是村道与民房。强降雨后坡面一旦失稳，影响会直接落到居民点上；全市在册的滑坡、崩塌点很少，靠历史灾害点排监测顺序，样本不足以支撑判断。')
para(u'设备和踏勘名额都有限：GNSS 监测站不可能满山布设，一个小组两周也走不了几座山。要把资源用在“坡本身不稳、坡下又有人”的位置，就需要先把山坡切成可以相互比较的单元，分别评价单元自身的危险程度与失稳后的影响范围，再合成一份有先后的清单。')
para(u'对课程学习来说，这件事把 DEM 地形分析、水文分析、栅格重分类与加权叠加、分区统计、可视性分析这些操作串成一条完整链条，落到一个能解释的结果上；研究区选黄杨山，是因为范围适中、数据公开、山城关系清楚，方法可迁移。')

h(u'二、研究目标')
para(u'（1）用正、反地形子流域取交划分坡体单元，使边界贴着山脊和沟谷；')
para(u'（2）用平均坡度、起伏度、陡坡比例、TWI、剖面曲率和地表覆盖六项因子评价易发性；')
para(u'（3）沿 D8 流向追溯坡下影响，在 300/500/800 m 三档行程下统计建成区暴露；')
para(u'（4）把易发性和暴露归一化加权，排出优先坡体清单；对前五坡体筛 GNSS 候选点、估算遮挡角。')

h(u'三、实验流程')
para(u'流程在 ArcGIS 10.8 中完成，工具都能在 ArcToolbox 里找到，步骤见图1。')
figure('fig_flow_full.png', u'图1  技术流程（数据准备至 GNSS 选址）', 15.5)
para(u'（1）数据与预处理。DEM 用 Copernicus GLO-30（30 m），地表覆盖用 ESA WorldCover 2021（10 m）；定义坐标系后投影到 CGCS2000 3 度带第 38 带，按研究区裁剪，WorldCover 重采样到 30 m，以 DEM 为捕捉栅格对齐。')
para(u'（2）地形与水文因子。Slope、Aspect、Curvature 算坡度、坡向、曲率，Focal Statistics 在 5×5 窗口求起伏度；Fill 填洼后用 Flow Direction 与 Flow Accumulation 求流向和汇流，再用栅格计算器算 TWI = ln((FlowAcc+1)×30 / tan 坡度)。')
para(u'（3）坡体单元。对 DEM 和反地形分别提河网（Stream Link）和子流域（Watershed），两套子流域取交（Intersect），小碎块并入相邻单元，得到 439 个坡体。')
para(u'（4）易发性。六项因子按固定阈值 Reclassify 成 0–1 分，按 0.28、0.18、0.18、0.14、0.12、0.10 加权叠加，Zonal Statistics 汇总到单元，乘 100 得 S。')
para(u'（5）暴露。坡体内 25° 以上格网作源格，沿 Flow Direction 逐格下溯，控制行程与落差，记录被触及的建成区格网；同一块建成区被多条路径触及时按来源坡体数均分，汇总到单元得 E。')
para(u'（6）排序。S 与 E 分别归一化，按 P = w·S +（1−w）·E 合成，基准取 w = 0.5；再取 0.3 和 0.7，与三档行程组合成九种情形，检查前五名是否稳定。')
para(u'（7）GNSS 点位。前五坡体按高程分上、中、下三个部位，各取一个候选格，条件为坡度 10°–28°、不在建成区和水体内、距建成区不小于 20 m；用 3D Analyst 的 Skyline 算各方位最大遮挡仰角。')
para(u'（8）成图并整理数据表，写入报告。')

h(u'四、可行性分析')
para(u'数据方面，两套数据都是公开数据，研究区对应的 N22E113、N21E111 瓦片已经下载并处理过；30 m 网格约 9 万个，普通笔记本几分钟就能算完。人口栅格 GHSL 下载不通，用建成区面积代替居民点暴露，这一点会在报告里写明。')
para(u'操作方面，上述步骤都能用 ArcGIS 10.8 自带工具完成：Spatial Analyst 提供坡度、曲率、填洼、流向、汇流、分水岭、重分类、加权叠加和分区统计，3D Analyst 提供 Skyline 与视线分析。Lab3 练过坐标系与投影，Lab7 练过缓冲、叠置与栅格加权，Lab9 练过填洼、流向、汇流、子流域与可视性，需要的能力课程都覆盖过，不必依赖外部程序库。')
para(u'进度方面，计划书 12 月 16 日交，汇报 12 月 28 日，书面报告 1 月 3 日；先在黄杨山样区跑通全流程，再用同一套模型换到正式研究区，中间留出处理数据和补图的时间。')
para(u'风险方面，30 m 的 DSM 把树冠和建筑算进了地形，坡度会偏大、遮挡角会偏保守；全区在册滑坡只有 2 处，无法做命中率检验，结论的适用范围只能用权重与行程的敏感性来说明。这些限制会在报告中交代，不把初筛结果当作灾害范围。')

doc.save(OUT)
print('saved', OUT.encode('mbcs') if os.name == 'nt' else OUT, os.path.getsize(OUT))

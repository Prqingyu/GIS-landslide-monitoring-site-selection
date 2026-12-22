# 滑坡监测选址：风险与成本评估（小组大作业）

地理信息系统原理课程小组大作业。目标是评估滑坡可能发生位置的风险与成本，最终给出 GNSS 布设的建议区域。

当前进度：整套方法已经在 ArcGIS Desktop 10.8 里跑通，并用**珠海市斗门区黄杨山一带**（8.5 km × 9.3 km）当测试样区（demo）验证过一遍——先用公开地形数据划分坡体单元、评价易发性，再沿 D8 流向追溯坡下建成区暴露，归一化加权排序，给出前五坡体的 GNSS 观测遮挡参数。**黄杨山只是验证方法用的样区，不是项目的研究对象**；方法换一个地区也能重跑。

## v2 主方案（2026-12-20 新增，先读）

**先读** [v2_易发性与运动模型_开发与对照报告_2026-12-20.md](v2_易发性与运动模型_开发与对照报告_2026-12-20.md)：4 因子（坡度、距 1:4M 断裂距离、TWI>7 面积占比、真平面曲率）AHP（自构矩阵，λmax=4.0458、CR=0.0170）→ CRITIC → 乘性组合 → A–D 四组路径/行程对照（原始 D8+固定距离；D8+SFLM；多方向+SFLM；多方向+proportional惯性+SFLM）→ 乘性相对监测优先指数 R。最终前五（D_φ25 + S_COMBO_MUL 的 R）：**U297、U249、U275、U274、U353**；新 GNSS 初选 13 点见 `data/v2/out/gnss_v2.csv`。

> **更正（很关键）**：v1 `data/out/runout.csv` 的暴露 E、`rank.csv`、`gnss.csv` 用了 311×290 旧 WC 数组的 `.flat` 跨行错位（旧 E2 231.93 ha = 2577 格×0.09；当前 311×289 WC 对旧 `runout_S2.tif` 掩膜为 630 格=56.70 ha）。旧 E/排名/前五不能再用；v1 的 S 与已保存的 `runout_S2/S3` 掩膜仍可用。v1 文件保留未改；v2 的 A 是按 v1 06 原始规则+正确 WC 的重算对照值。另：`gdb/PLAN` 并非真平面曲率（第4参数只是剖面输出名），v2 另算真平面。详见 v2 报告 §1、§13。

v2 文件：`scripts/v2/`（`16_v2_curvature.py`、`v2_motion.py`、`v2_factors.py`、`v2_ahp.py`、`v2_models.py`、`v2_risk.py`、`v2_ahp_sensitivity.py`、`v2_motion_sensitivity.py`、`v2_case_study.py`、`v2_gnss.py`、`v2_inertia_check.py`、`v2_figs.py`）；输出 `data/v2/out/` 与 `figs/v2_01`–`v2_06`；来源附录 `v2_文献核实_2026-12-20.md`、`v2_地质数据补查_2026-12-20.md`（`data/v2/geo/` 只收入小体积单元汇总，不收入 geo3al/CN-faults 栅格或 shp）。重跑顺序见报告 §7.2。

## v3 基础算法调试（2026-12-22，先读）

**v3 坡度窗口校准**：[v3_坡度窗口校准_调试报告_2026-12-22.md](v3_坡度窗口校准_调试报告_2026-12-22.md) 与 [调试图](figs/v3_01_slope_window_debug.png)。用户指出关键机制：滑坡在 30–50°最易发生，过陡（>50°）更像崩落而不是滑动。v2 的坡度因子用 `slope_mean` 单调 +1，确实不符合这个机制；v3 候选把像元坡度改成 0–30°线性上升、30–50°平台、50–60°回落的隶属度，再对单元取均值（AHP 权重沿用 v2，CRITIC 重算）。主方案 S 前五变为 U109、U80、U58、U353、U45；用原 E 诊断的 R 前五仍是 U297、U249、U275、U274、U353（分值略变）。**这次只写 `data/v3/out/`，没有覆盖下面四层的 v2 成果；四层现在仍是 v2 单调坡度基线，待确认坡度窗口形状后再写回 Stage 1→3→4。** 另外三篇本地论文（刘红岩 2022、赵勇 2026、喻嘉成等）是运动距离/流动模型/流槽试验，原文没有直接给出 30–50°易发性阈值；30–50°按用户约束采用，不能错误归因给这三篇。当前 DEM 最高像元坡度 47.52°，没有 >50°像元，因此 >50°回落分支在黄杨山数据里无法验证。13/13 项调试校验通过。

## 分层推进：四层全部跑通（Stage 1 静态风险 → Stage 2 物理运动/箭头 → Stage 3 综合风险分 → Stage 4 GNSS 可用区）

按“先风险图层 → 再物理模拟运动层 → 再综合风险分 → 最后 GNSS 监测点可用区层”的顺序逐层推进并分别实拍、独立校验。**四层现在都已落盘；Stage 4 是 GNSS 初选可用区，不是建站批准或最终监测网。**

### Stage 1：静态易发风险 S（已完成）
- 图层本体与字段说明：[layers/risk/README.md](layers/risk/README.md)；数据：`layers/risk/v2_risk_units.shp`、`layers/risk/v2_risk_static_30m.tif`、调色板显示栅格 `layers/risk/v2_risk_display.tif`、工程 `layers/risk/v2_risk_layer.mxd`。
- 成图预览（连续 `RdYlBu_r` 色带：冷蓝低 → 浅黄 → 深红高，右侧大色带/大刻度）：[layers/risk/v2_risk_layer_preview.png](layers/risk/v2_risk_layer_preview.png)。
- 自动操作实拍（电脑操作 + 中途截图，全分辨率）：[runs/stage1_risk_2026-12-21/README.md](automation/runs/stage1_risk_2026-12-21/README.md)、[实拍总览](automation/runs/stage1_risk_2026-12-21/evidence_board.png)，独立校验 59/59 通过。

### Stage 2：物理模拟运动层（已完成）
- 运动层本体与字段说明：[layers/motion/README.md](layers/motion/README.md)；主值栅格 `layers/motion/v2_motion_reach_count_30m.tif`（每格可到达的来源坡体数 1–12，17,943 格 / 16.149 km²）、平均最短路径 `layers/motion/v2_motion_meandist_30m.tif`、运动/暴露坡体面 `layers/motion/v2_motion_units.shp`、显示层 `layers/motion/v2_motion_display.tif`、工程 `layers/motion/v2_motion_layer.mxd`。
- 成图预览（连续热色带：浅金=少来源 → 橙 → 深酒红=多来源；2026-12-21 增加 **23 支运动方向箭头**，每个到达建成区的坡体一支，青=暴露前五、白=其余暴露单元；大色带明显）：[layers/motion/v2_motion_layer_preview.png](layers/motion/v2_motion_layer_preview.png)。D_phi25 触及建成区 64 格 = 5.76 ha，23 个单元 E>0，单坡体最大 E=1.08 ha（U249）；这是运动/暴露，不含 S 乘积。
- 自动操作实拍与校验：[runs/stage2_motion_2026-12-21/README.md](automation/runs/stage2_motion_2026-12-21/README.md)、[实拍总览](automation/runs/stage2_motion_2026-12-21/evidence_board.png)，独立校验 57/57 通过。
- 运动方向箭头修订（2026-12-21）：箭头版预览、`motion_direction_arrows.csv`、`v2_motion_arrows.shp`（23 条真实源→暴露质心线）、`v2_motion_display_arrows.tif` 与 `v2_motion_layer_arrows.mxd`；真实 ArcMap 实拍与 48/48 校验见 [runs/stage2_motion_arrows_2026-12-21/README.md](automation/runs/stage2_motion_arrows_2026-12-21/README.md)、[实拍总览](automation/runs/stage2_motion_arrows_2026-12-21/evidence_board.png)。

### Stage 3：综合风险分（已完成）
- 综合风险分与字段说明：[layers/composite/README.md](layers/composite/README.md)；公式 `S_n = min-max(S_COMBO_MUL)`、`E_n = E_ha/1.08`、`R = S_n × E_n`、显示分 `100R`。数据：`layers/composite/v2_composite_units.shp`、`layers/composite/v2_composite_score_30m.tif`、显示栅格 `layers/composite/v2_composite_display.tif`、工程 `layers/composite/v2_composite_layer.mxd`。
- 结果：439 个单元中 23 个正分（2,197 个 30m 格）、416 个 E=0 零分。综合风险前五 **U297 42.19、U249 32.80、U275 29.93、U274 26.52、U353 23.15**（R×100）；与冻结 v2 主方案 D_phi25 + S_COMBO_MUL 的 R/排名逐单元一致。R=0 只是未暴露，不代表无易发性；这不是概率或最终站址。
- 成图预览（连续 magma-like 色带：深靛紫低 → 紫红 → 珊瑚橙 → 亮金高，仅正暴露单元着色；大色带 + 前五列表/编号）：[layers/composite/v2_composite_layer_preview.png](layers/composite/v2_composite_layer_preview.png)。
- 自动操作实拍与校验：[runs/stage3_composite_2026-12-21/README.md](automation/runs/stage3_composite_2026-12-21/README.md)、[实拍总览](automation/runs/stage3_composite_2026-12-21/evidence_board.png)，独立校验 64/64 通过。
- 自动化与截图工具链：[automation/README.md](automation/README.md)（`cua/kit.mjs`、`cua/stage1_risk.mjs`、`cua/stage2_motion.mjs`、`cua/stage3_composite.mjs`、`bin/capture.py` 等）。

### Stage 4：GNSS 监测点可用区层（已完成，初选级）
- 可用区说明、公式口径与未测项：[layers/gnss/README.md](layers/gnss/README.md)。范围：只筛 Stage 3 的 23 个 `R>0` 坡体（2,197 格）；先按 30 m DEM 36 方位/600 m/+2 m 双线性射线要求遮挡≤15°、坡度 10–28°、非建成/水体，再以建成区/永久水体格心距离 ≥200 m 作为代理缓冲分出 **A 优先可用区 44 格 3.96 ha**（缓冲通过）与 **B 条件可用区 108 格 9.72 ha**（近缓冲须现场核），合计 **152 格 13.68 ha、38 个连续区块**。
- 文件：`layers/gnss/v2_gnss_usable_class_30m.tif`（0/1/2）、`v2_gnss_occlusion_deg_30m.tif`、`v2_gnss_usable_zones.shp`、`v2_gnss_usable_cells.shp`、`v2_gnss_recommended_points.shp`（前五坡体各 1 个推荐核查点：U297 A 7.73°、U249 B 7.56°、U275 B 0.00°、U274 B 0.73°、U353 A 9.33°）、`v2_gnss_display.tif`、`v2_gnss_layer.mxd`。
- 成图预览（绿色 A / 金色 B，白色晕圈仅助定位不计面积；深紫为综合风险正单元、深边为前五）：[layers/gnss/v2_gnss_layer_preview.png](layers/gnss/v2_gnss_layer_preview.png)。
- 自动操作实拍与校验：[runs/stage4_gnss_2026-12-21/README.md](automation/runs/stage4_gnss_2026-12-21/README.md)、[实拍总览](automation/runs/stage4_gnss_2026-12-21/evidence_board.png)，独立校验 70/70 通过。
- 必须一起读的边界：DZ/T 0460-2023 的高压线/微波≥50 m、大功率无线电/电视台>200 m、树冠/建筑高度多路径<0.5 m、24 h 可用率>85%、年沉降<2 mm 等，现有数据无法计算；A/B 仅是可计算口径的踏勘优先级，**必须现场核查，不能当建站审批**。

## 先看哪份

| 文件 | 作用 |
|---|---|
| [项目简介.docx](项目简介.docx) | **面向组员的简介**（9页、7张图）：我们在做什么、我们的思路（每一步的设计理由）、用到的 ArcGIS 功能、进度与名词 |
| [计划书_滑坡监测GNSS选址.docx](计划书_滑坡监测GNSS选址.docx) | **大作业计划书**（3页、1485字、1图）：选题意义、研究目标、实验流程、可行性分析 |
| [开发文档.md](开发文档.md) | **算法与开发文档**（2026-12-18 第2版）：现流程每步的公式、判定条件、参数与伪代码（预处理→地形水文→坡体单元→S→E→P→GNSS 遮挡角），以后可加的 FR/IV/CF/LR/RF 与验证、数据契约、扩展接口、已知缺陷与路线图 |
| [开发文档_可视化版.docx](开发文档_可视化版.docx) | **算法图解 Word 版**（13页、5张图）：同一套算法的公式、判定条件与伪代码，配 4 张算法示意图 + 总览图；含 2026-12-18 因子评审（起伏度→岩性、总曲率→平面曲率、TWI 改高分位、覆盖→工程扰动）与后续模型选择 |
| [文献阅读笔记_2026-12-17.md](文献阅读笔记_2026-12-17.md) | 算法（FR/IV/CF/LR/RF、单元、验证）与 GNSS 站址规范、广东/珠海实践、粤规院关联的阅读笔记 |
| [地质数据与文献调研.md](地质数据与文献调研.md) | 地质类数据源（1:20万/1:250万地质图、GLiM、断层、隐患点）与方法文献（斜坡单元、信息量/CF/LR/RF）及下一步建议 |
| [操作手册.docx](操作手册.docx) | **后续操作指引**：重跑顺序、改参数改哪里、ArcMap 手操、提交与常见坑 |
| [成果说明_2026-12-14.md](成果说明_2026-12-14.md) | 一页纸交接：做了什么、关键数字、怎么复现、待办 |
| [研究报告_黄杨山滑坡监测优先区.md](研究报告_黄杨山滑坡监测优先区.md) / `.docx` | 完整的样区研究报告（12 页、约 5100 字、7 图 4 表） |
| [手操手册_ArcMap.md](手操手册_ArcMap.md) | 在 ArcMap 里一步步点：ArcToolbox 路径、参数、实测的坑 |
| [手操实测记录.md](手操实测记录.md) | 用鼠标键盘实点一轮（填洼 → 流向 → 汇流）的记录与截图 |

## 文件一览

**文档**

| 文件 | 作用 |
|---|---|
| `项目交接.md` | GPT 前置研究的原始交接：选题、斗门小样区试算、数据验证 |
| `滑坡监测选址与数据验证.md` | 前期小样区的试算记录，研究目标由它定下来 |
| `开发文档_2026-12-14_初版试算.md` | 最早的 Python 试算步骤（UTM 49N 等旧口径，历史留档；现行见 `开发文档.md`） |
| `下一步_数据需求与指数扩展_2026-12-17.md` | 是否补数据、补哪些（研究区/隐患点/地质/DEM/降雨/人口建筑道路）与加法的顺序 |
| `26秋GIS小组大作业说明文档_wx.pdf` | 老师发的课程作业要求（原件） |
| `25秋GIS第n小组原始数据说明表.xlsx` | 老师给的数据说明表模板 |
| `原始数据说明表_滑坡监测.xlsx` | 按课程模板填好的本项目数据说明 |
| `doumen-check.png` | 最早斗门小样区的试算图 |

**成果**

| 文件 | 作用 |
|---|---|
| `成果/滑坡监测优先区.mxd` | ArcMap 工程，8 个图层，相对路径（2026-12-18 叠加展示用坡度与卫星影像；原 6 层保留，其中 Runout S2、Hillshade、DEM 默认关） |
| `成果/手操演示.mxd` | 手操演示工程（只有 DEM 和演练产生的水文图层） |
| `成果/展示数据/` | 展示用 Esri World Imagery 卫星影像（约 2.2 m/像元）与 30 m DEM 重采样 10 m 后重算的**展示**坡度（不是真高精度坡度）；`README.md`、`来源说明.md` 在里面 |
| `figs/fig0–fig7` | 专题图与流程图 |
| `figs/fig_algo_units.png` `fig_algo_share.png` `fig_algo_occlusion.png` `fig_algo_models.png` | 算法示意图 4 张（坡体单元划分、暴露均分、遮挡角、以后选模型的决策树），2400 px 宽 |
| `figs/展示_卫星影像叠加坡度.png` | mxd 展示配置的数据框预览（2000×1400，无图例/比例尺） |
| `figs/handson/` | 手操实点时的界面截图（01–13） |
| `data/out/units.csv` `suscept.csv` | 坡体单元属性表、六因子得分与易发性 S |
| `data/out/runout.csv` `rank.csv` `gnss.csv` | 坡下暴露、综合排序、GNSS 候选点与遮挡角 |
| `data/out/summary.txt` | 写作要用到的关键数字汇总 |

**脚本**（`scripts/`，python 2.7 + arcpy，按编号顺序跑）

| 脚本 | 作用 |
|---|---|
| `01_prep.py` | 投影、裁切、重采样到 CGCS2000 30 m 网格 |
| `02_stats.py` | 栅格对齐与统计（高程、坡度、覆盖类型） |
| `03_hydro.py` | 填洼、流向、汇流、河网、子流域、TWI、起伏度 |
| `03b_align.py` | 用栅格代数把 WorldCover 对齐到 DEM 网格 |
| `04_units.py` | 正/反地形子流域取交 → 坡体单元 |
| `05_suscept.py` | 六因子打分加权 → 易发性 S |
| `06_runout.py` | D8 下坡追溯，三档行程（300/500/800 m）统计建成区暴露 E |
| `07_units_poly.py` | 单元转面，挂属性和得分 |
| `08_rank.py` | 归一化加权排序，多情景/多权重稳定性 |
| `09_gnss.py` | 前五坡体的 GNSS 候选点，射线法算遮挡角 |
| `10_export.py` | 栅格→npy、矢量→JSON，供 Python 3 绘图 |
| `11_summary.py` | 汇总关键数字 → `data/out/summary.txt` |
| `12_mxd.py` | 用脚本生成 ArcMap 工程 |
| `13_datatable.py` | 生成原始数据说明表 |
| `14_skyline.py` `15_skyline_check.py` | 用 3D Analyst 的 Skyline 工具复核遮挡角并逐点对比 |
| `figs.py` `charts.py` `chart6.py` `mapdraw.py` | 画专题图、统计图与流程图（Pillow） |
| `md2docx.py` | Markdown 报告转 Word |
| `make_intro_doc.py` | 生成《项目简介》Word 版（python-docx，版式同 lab 报告） |
| `make_plan_doc.py` | 生成《计划书》Word 版（python-docx，小四宋体/Times） |
| `make_manual_doc.py` | 生成《操作手册》Word 版 |
| `make_algo_doc.py` | 生成《开发文档_可视化版》Word（python-docx；5 张图、13 页） |
| `make_flow_full.py` | 生成《计划书》的全流程彩色路线图 `figs/fig_flow_full.png`（2026-12-18 已把“剖面曲率”改为“曲率”） |
| `lib.py` | 公共小工具：栅格读取、对齐等 |

## 复现

解释器 `C:\Python27\ArcGIS10.8\python.exe`，工作目录为本文件夹，按编号顺序运行 `scripts/01_prep.py` → `13_datatable.py`。绘图用内置 Python 3.12：`figs.py`、`chart6.py`、`charts.py`、`md2docx.py`；《开发文档_可视化版》由 `make_algo_doc.py` 生成（需 `figs/` 里的 `fig_flow_full.png` 与四张 `fig_algo_*.png`）。

原始数据（`data/raw/`）与派生库（`data/work/`）不入库，按 `成果说明` 第 4 节重新下载/重算；`data/out/npy`、`data/out/vec` 是绘图中间件，同样不入库。

**v2 复现**：工作目录同上。先 `C:\Python27\ArcGIS10.8\python.exe scripts\v2\16_v2_curvature.py`（以后可跳过，若 `data/work/v2/plan_curv.tif` 已存在），再用内置 Python 3.12 依次 `scripts\v2\v2_factors.py` → `v2_ahp.py` → `v2_models.py` → `v2_risk.py` → `v2_ahp_sensitivity.py` → `v2_motion_sensitivity.py` → `v2_case_study.py` → `v2_gnss.py` → `v2_inertia_check.py` → `v2_figs.py`。完整命令/输出表/参数依据见 v2 报告 §7。v2 依赖 `data/v2/geo/unit_fault.csv` 等单元汇总表；它已随仓库保留（仅课程内部使用，许可提醒见报告 §2.1）。

## 许可

[LICENSE](LICENSE) — **GNU Affero General Public License v3.0（AGPL-3.0）**。在 OSI 认可的开源许可证里，这是对使用者约束最强的一种：分发或通过网络提供服务时都要以同一许可证公开全部衍生源码。

课程说明文档、往届参考资料等第三方材料版权归原作者，不在 AGPL-3.0 的授权范围内（`参考资料-请勿外传/` 未入库）；源数据（Copernicus GLO-30、ESA WorldCover、OpenStreetMap）按各自的许可使用，也未随仓库分发（见 `.gitignore`）。v2 使用的 USGS geo3al 与 CAFD v2023 只作课程内部科研用途；它们的栅格/断层 shp 未入库，`data/v2/geo/` 仅保留单元级汇总表。

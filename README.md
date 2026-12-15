# 滑坡监测选址：风险与成本评估（小组大作业）

地理信息系统原理课程小组大作业。目标是评估滑坡可能发生位置的风险与成本，最终给出 GNSS 布设的建议区域。

当前进度：整套方法已经在 ArcGIS Desktop 10.8 里跑通，并用**珠海市斗门区黄杨山一带**（8.5 km × 9.3 km）当测试样区（demo）验证过一遍——先用公开地形数据划分坡体单元、评价易发性，再沿 D8 流向追溯坡下建成区暴露，归一化加权排序，给出前五坡体的 GNSS 观测遮挡参数。**黄杨山只是验证方法用的样区，不是项目的研究对象**；方法换一个地区也能重跑。

## 先看哪份

| 文件 | 作用 |
|---|---|
| [项目简介.docx](项目简介.docx) | **面向组员的简介**（9页、7张图）：我们在做什么、我们的思路（每一步的设计理由）、用到的 ArcGIS 功能、进度与名词 |
| [计划书_滑坡监测GNSS选址.docx](计划书_滑坡监测GNSS选址.docx) | **大作业计划书**（3页、1485字、1图）：选题意义、研究目标、实验流程、可行性分析 |
| [地质数据与文献调研.md](地质数据与文献调研.md) | 地质类数据源（1:20万/1:250万地质图、GLiM、断层、隐患点）与方法文献（斜坡单元、信息量/CF/LR/RF）及下一步建议 |
| [操作手册.docx](操作手册.docx) | **后续操作指引**：重跑顺序、改参数改哪里、ArcMap 手操、提交与常见坑 |
| [成果说明_2026-12-14.md](成果说明_2026-12-14.md) | 一页纸交接：做了什么、关键数字、怎么复现、待办 |
| [研究报告_黄杨山滑坡监测优先区.md](研究报告_黄杨山滑坡监测优先区.md) / `.docx` | 完整的样区研究报告（14 页、约 4700 字、7 图 4 表） |
| [手操手册_ArcMap.md](手操手册_ArcMap.md) | 在 ArcMap 里一步步点：ArcToolbox 路径、参数、实测的坑 |
| [手操实测记录.md](手操实测记录.md) | 用鼠标键盘实点一轮（填洼 → 流向 → 汇流）的记录与截图 |

## 文件一览

**文档**

| 文件 | 作用 |
|---|---|
| `项目交接.md` | GPT 前置研究的原始交接：选题、斗门小样区试算、数据验证 |
| `滑坡监测选址与数据验证.md` | 前期小样区的试算记录，研究目标由它定下来 |
| `开发文档.md` | 早期 Python 试算步骤与复现说明 |
| `26秋GIS小组大作业说明文档_wx.pdf` | 老师发的课程作业要求（原件） |
| `25秋GIS第n小组原始数据说明表.xlsx` | 老师给的数据说明表模板 |
| `原始数据说明表_滑坡监测.xlsx` | 按课程模板填好的本项目数据说明 |
| `doumen-check.png` | 最早斗门小样区的试算图 |

**成果**

| 文件 | 作用 |
|---|---|
| `成果/滑坡监测优先区.mxd` | ArcMap 工程，6 个图层，相对路径 |
| `成果/手操演示.mxd` | 手操演示工程（只有 DEM 和演练产生的水文图层） |
| `figs/fig0–fig7` | 专题图与流程图 |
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
| `lib.py` | 公共小工具：栅格读取、对齐等 |

## 复现

解释器 `C:\Python27\ArcGIS10.8\python.exe`，工作目录为本文件夹，按编号顺序运行 `scripts/01_prep.py` → `13_datatable.py`。绘图用内置 Python 3.12：`figs.py`、`chart6.py`、`charts.py`、`md2docx.py`。

原始数据（`data/raw/`）与派生库（`data/work/`）不入库，按 `成果说明` 第 4 节重新下载/重算；`data/out/npy`、`data/out/vec` 是绘图中间件，同样不入库。

## 许可

[LICENSE](LICENSE) — **GNU Affero General Public License v3.0（AGPL-3.0）**。在 OSI 认可的开源许可证里，这是对使用者约束最强的一种：分发或通过网络提供服务时都要以同一许可证公开全部衍生源码。

课程说明文档、往届参考资料等第三方材料版权归原作者，不在 AGPL-3.0 的授权范围内（`参考资料-请勿外传/` 未入库）；源数据（Copernicus GLO-30、ESA WorldCover、OpenStreetMap）按各自的许可使用，也未随仓库分发（见 `.gitignore`）。

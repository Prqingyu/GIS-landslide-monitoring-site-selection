# 自动化操作与截图工具链（Stage 1–4 已全部运行）

这套工具链在黄杨山样区按顺序做了**静态易发风险图层**（Stage 1）、**物理模拟运动层**（Stage 2，2026-12-21 加运动方向箭头修订）、**综合风险分**（Stage 3）与 **GNSS 监测点可用区层**（Stage 4，初选级），每层都验证了“真实桌面操作 → 中途截图 → 图层落盘 → 独立校验”的整条链路。后续设计院的模型/数据到达时按阶段替换输入。

当前阶段边界：

| 阶段 | 内容 | 状态 |
|---|---|---|
| 基础设施 | CUA 的健壮 UI 操作、窗口处置、全分辨率截图、运行清单、截图校验 | **已完成并在 Stage 1 实跑** |
| Stage 1 | 静态风险图层：`S_COMBO_MUL` 的 439 个坡体单元风险层 | **已完成**（59/59 校验），产物在 `layers/risk/` |
| Stage 2 | 物理模拟运动层（D_phi25 SFLM 到达重叠、暴露与行程；2026-12-21 增加暴露坡体运动方向箭头修订） | **已完成**（原版 57/57；箭头修订 48/48），产物在 `layers/motion/` |
| Stage 3 | 综合风险分（`S_n × E_n`，439 单元中 23 个正分、前五 U297/U249/U275/U274/U353） | **已完成**（64/64 校验），产物在 `layers/composite/` |
| Stage 4 | GNSS 监测点初选可用区层（R>0 的 23 个坡体；遮挡≤15°、坡度10–28°、200m 建成区/水体代理；A 44格+B 108格=152格/13.68ha，38个连续区块，5个推荐核查点） | **已完成（初选级）**（70/70 校验），产物在 `layers/gnss/`；不是建站审批 |

Stage 1 的实际运行记录：[`runs/stage1_risk_2026-12-21/README.md`](runs/stage1_risk_2026-12-21/README.md)、清单 [`manifest.json`](runs/stage1_risk_2026-12-21/manifest.json)、校验 [`validation_report.json`](runs/stage1_risk_2026-12-21/validation_report.json)（59/59 通过）、实拍总览 [`evidence_board.png`](runs/stage1_risk_2026-12-21/evidence_board.png)。图层本体说明见 [`layers/risk/README.md`](../layers/risk/README.md)。

Stage 2 的实际运行记录：[`runs/stage2_motion_2026-12-21/README.md`](runs/stage2_motion_2026-12-21/README.md)、清单 [`manifest.json`](runs/stage2_motion_2026-12-21/manifest.json)、校验 [`validation_report.json`](runs/stage2_motion_2026-12-21/validation_report.json)（57/57 通过）、实拍总览 [`evidence_board.png`](runs/stage2_motion_2026-12-21/evidence_board.png)。图层本体说明见 [`layers/motion/README.md`](../layers/motion/README.md)。

Stage 2 运动方向箭头修订（用户视觉反馈）：[`runs/stage2_motion_arrows_2026-12-21/README.md`](runs/stage2_motion_arrows_2026-12-21/README.md)、校验 [`validation_report.json`](runs/stage2_motion_arrows_2026-12-21/validation_report.json)（48/48 通过）、实拍总览 [`evidence_board.png`](runs/stage2_motion_arrows_2026-12-21/evidence_board.png)。箭头版预览 `layers/motion/v2_motion_layer_preview.png`（无箭头底图 `v2_motion_layer_preview_plain.png` 保留）；箭头数据 `motion_direction_arrows.csv`、`v2_motion_arrows.shp`；ArcMap 箭头版 `v2_motion_display_arrows.tif`、`v2_motion_layer_arrows.mxd`。数值栅格与运动属性未改。

Stage 3 的实际运行记录：[`runs/stage3_composite_2026-12-21/README.md`](runs/stage3_composite_2026-12-21/README.md)、清单 [`manifest.json`](runs/stage3_composite_2026-12-21/manifest.json)、校验 [`validation_report.json`](runs/stage3_composite_2026-12-21/validation_report.json)（64/64 通过）、实拍总览 [`evidence_board.png`](runs/stage3_composite_2026-12-21/evidence_board.png)。图层本体说明见 [`layers/composite/README.md`](../layers/composite/README.md)。

Stage 4 的实际运行记录：[`runs/stage4_gnss_2026-12-21/README.md`](runs/stage4_gnss_2026-12-21/README.md)、清单 [`manifest.json`](runs/stage4_gnss_2026-12-21/manifest.json)、校验 [`validation_report.json`](runs/stage4_gnss_2026-12-21/validation_report.json)（70/70 通过）、实拍总览 [`evidence_board.png`](runs/stage4_gnss_2026-12-21/evidence_board.png)。图层本体说明见 [`layers/gnss/README.md`](../layers/gnss/README.md)。

## 组成

| 文件 | 作用 |
|---|---|
| `bin/build_risk_stage1.py` | Python 3 / NumPy / Pandas / Pillow。把冻结的 v2 `S_COMBO_MUL` 绑定到 439 个 uid；写属性表、单波段 Float32 值栅格、调色板 GeoTIFF 显示栅格、连续色带预览；色带是 `RdYlBu_r`（冷蓝低 → 浅黄 → 橙 → 深红高），范围 25.06–70.39，主刻度每 5 分。 |
| `bin/build_risk_arcpy.py` | ArcGIS 10.8 Python 2.7 / ArcPy。把源 `slope_units`（595 面，uid 重复）按 uid 融合成 439 个多部件面，写 EPSG:4526（源 gdb 无 SR，需显式定义）。写空白风险工程壳 `v2_risk_layer.mxd`。 |
| `bin/verify_stage1.py` | 独立复核 59 项：CUA 运行状态、截图哈希/尺寸、属性 CSV、独立 DBF 解析、S 值与 v2 对账、ColorMap/GeoTIFF 标签、单波段值与单元值逐像元一致、`.prj`、MXD 增长、输出哈希。 |
| `bin/build_run_report.py` | 用清单与校验结果生成运行 README、深色像素风实拍总览 `evidence_board.png`、`layers/risk/manifest.json` 与图层 README。 |
| `bin/build_motion_stage2.py` | Python 3 / NumPy / Pandas / Pillow。读冻结 `D_phi25.npz` 与 `model_units_metrics.csv`；把到达来源数 nsrc（1–12）写为 UInt16 单波段值栅格，按 439 个来源单元重算到达计数核对，并算像元平均最短路径（Float32，未到达 -9999）；写 439 行运动/暴露属性表、浅金→琥珀→红→深酒红（YlOrRd-like）连续热色带调色板显示栅格、大色带预览、`v2_motion_layer_info.json`。**不乘 S，不出综合分**。 |
| `bin/build_motion_arcpy.py` | ArcGIS 10.8 / ArcPy：融合 439 个运动坡体面，定义 EPSG:4526，写运动/暴露字段（`e_ha`、`reach_cel`、`reach_km2`、`dmax_m`、`dmean_m`、`lowext_m`、`states`、`expanded`、`area_km2`；没有 S 字段）；写空白 `v2_motion_layer.mxd` 壳。 |
| `bin/verify_stage2.py` | 独立复核 57 项：CUA 运行/截图哈希与尺寸、439 行属性与 v2 D_phi25 源表逐项相等、E 合计 5.76ha/23 单元、到达栅格逐像元等于冻结 nsrc、分布与最大来源数、平均最短路径有效域、显示栅格 ColorMap/调色板层级/低高颜色、DBF 独立解析、CRS、MXD 增长与输出哈希；同时检查运动表没有 S/composite 字段。 |
| `bin/build_motion_report.py` | 生成 Stage 2 的运行 README、深色像素风 `evidence_board.png`、`layers/motion/manifest.json` 与 `layers/motion/README.md`。 |
| `bin/build_motion_arrows.py` | 视觉修订：重跑 23 个 E>0 坡体的 D_phi25，取源格质心→到达建成区加权质心，输出 23 支净方向箭头的 CSV/说明；在无箭头底图上画青（E 前五）/白（其余暴露单元）箭头并加箭头图例，生成 30 m 箭头版显示调色板 `v2_motion_display_arrows.tif`（索引 202/203/204，仅显示，不改数值）。`build_motion_stage2.py` 末尾会自动调用它。 |
| `bin/build_motion_arrows_arcpy.py` | 写 23 条真实源→暴露质心折线 `v2_motion_arrows.shp`（字段 uid/e_ha/azimuth/len_m/top5_e/nsrc/nbuilt，EPSG:4526）并生成空白箭头版工程 `v2_motion_layer_arrows.mxd`。 |
| `bin/verify_motion_arrows.py` | 独立复核 48 项：23 支箭头与 E>0 坡体一一对应、由 D_phi25 重算质心（≤0.0005 m）、方位角/距离/显示尾部 400 m 规则、Top5 E 青色、箭头 shapefile/DBF/CRS、箭头版显示栅格覆盖索引且其他像素与原显示一致、数值栅格未变、原工程与综合产物未动、CUA 截图与哈希。 |
| `bin/build_motion_arrows_report.py` | 生成箭头修订运行 README、像素风实拍总览，并刷新 `layers/motion/manifest.json`（含箭头文件）。 |
| `bin/build_composite_stage3.py` | Python 3。只读已验证的 Stage 1 `risk_layer_attributes.csv`（S_COMBO_MUL）与 Stage 2 `motion_unit_attributes.csv`（E_ha）：`S_n=min-max`、`E_n=E/1.08`、`R=S_n×E_n`、`risk_score=100R`；与冻结 v2 final R/rank 逐单元对齐后写 439 行综合表、Float32 评分栅格、岩浆色带调色板显示栅格和带前五列表/徽标的大色带预览。**不碰 GNSS，不出站址**。 |
| `bin/build_composite_arcpy.py` | ArcGIS 10.8 / ArcPy：融合 439 面，定义 EPSG:4526，写字段 `uid, area_km2, s_combo, s_norm, e_ha, e_norm, risk_R, risk_score, rank_R, prio_rank, top5`；写空白 `v2_composite_layer.mxd` 壳。 |
| `bin/verify_stage3.py` | 独立复核 64 项：CUA/截图、从 Stage 1/2 重算 R 并逐单元对齐冻结 v2 的 R/rank、23 个正分/416 个零分、前五与分值、评分栅格逐像元、显示栅格 ColorMap/岩浆调色板低高端点、DBF 独立解析、`.prj`、前两层工程未被改动、MXD 增长与哈希；检查没有加性/其他分数混入、信息声明不含 GNSS。 |
| `bin/build_composite_report.py` | 生成 Stage 3 的运行 README、深色像素风 `evidence_board.png`、`layers/composite/manifest.json` 与 `layers/composite/README.md`。 |
| `bin/build_gnss_stage4.py` | Python 3：对 Stage 3 的 23 个 R>0 坡体（2,197 格）用 36 方位/600m/+2m/30m 双线性 DEM 射线算最大遮挡角；坡度10–28°、非 WorldCover 50/80；遮挡≤15°后按距建成区/水体格心≥200m 分 A/B。输出 UInt8 分类 0/1/2、Float32 遮挡栅格、显示调色板（白晕圈仅定位）、预览、可用格/区块/单元统计/推荐点 CSV 与信息 JSON。 |
| `bin/build_gnss_arcpy.py` | ArcPy：把 152 个可用格写成 30m 方形面 `v2_gnss_usable_cells.shp`、按 zone_id 融合为 38 个连续可用区块 `v2_gnss_usable_zones.shp`、写 5 个推荐核查点 `v2_gnss_recommended_points.shp`（均 EPSG:4526），保存空白 `v2_gnss_layer.mxd`。 |
| `bin/verify_stage4.py` | 独立复核 70 项：重写射线与距离计算重判 943 候选→152 通过/44A/108B，CSV/分类栅格/遮挡栅格/分区/单元统计/推荐点选择规则一致；三类 shapefile DBF、CRS；显示调色板与晕圈索引；Info 中未测项；CUA 截图与哈希；Stage1–3 工程未被改动。 |
| `bin/build_gnss_report.py` | 生成 Stage 4 运行 README、深色像素风 `evidence_board.png`、`layers/gnss/README.md` 与 `layers/gnss/manifest.json`。 |
| `cua/kit.mjs` | 可复用 Operation/Capture 层：单实例启动、等待并关闭迟到的 Getting Started、关闭浮动工具条、Open 对话框、Add Data 对话框、UIA 树读取、RunLog（步骤/事件/截图/校验/清单）。 |
| `cua/stage1_risk.mjs` | 第一阶段场景：启动 ArcMap → 打开空白工程（截 01）→ Add Data（截 02 对话框）→ 确认，风险色带渲染（截 03）→ 保存工程（截 04）→ 写 `manifest.json`。 |
| `cua/stage2_motion.mjs` | 第二阶段场景：同一套单实例启动/迟到 Getting Started 处置，打开空白运动工程（截 01）→ Add Data 填 `v2_motion_display.tif`（截 02）→ 渲染到达热色带（截 03）→ 保存（截 04）→ 写 Stage 2 的 `manifest.json`。 |
| `cua/stage2_motion_arrows.mjs` | 第二阶段箭头修订场景：打开空白箭头版工程（截 01）→ Add Data 填 `v2_motion_display_arrows.tif`（截 02）→ 到达热色带+方向箭头渲染（截 03）→ 保存（截 04）→ 写箭头修订 manifest。 |
| `cua/stage3_composite.mjs` | 第三阶段场景：单实例 ArcMap，打开空白综合工程（截 01）→ Add Data 填 `v2_composite_display.tif`（截 02）→ 岩浆色带综合分渲染（截 03）→ 保存（截 04）→ 写 Stage 3 的 `manifest.json`。 |
| `cua/stage4_gnss.mjs` | 第四阶段场景：打开空白 GNSS 工程（截 01）→ Add Data 填 `v2_gnss_display.tif`（截 02）→ 可用区层渲染（截 03）→ 保存（截 04）→ 写 Stage 4 的 `manifest.json`。 |
| `bin/capture.py` | DPI 感知、临时隐藏 DSH/桌宠覆盖窗、把目标窗口置前、抓 3840×2160 桌面并裁窗口，检查非空白、写 SHA-256。 |

## 重跑 Stage 1

先关闭所有 ArcMap 窗口（本工具链为安全起见不会接管已打开的 ArcMap；`cua.getApp()` 本身会在未运行时启动一个实例，不要再调用 `app.launch()`，否则会有两个实例和迟到的 Getting Started 弹窗）。

```powershell
cd "C:\Users\sango\Desktop\地理信息系统\小组大作业"
$py3 = "C:\Users\sango\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
& $py3 automation\bin\build_risk_stage1.py
& C:\Python27\ArcGIS10.8\python.exe automation\bin\build_risk_arcpy.py
```

然后在 DSH 的 `cua_run_code` 中运行（模块是纯 ES module，`cua` 由调用方显式传入）：

```js
const {pathToFileURL} = await import('node:url');
const {runStage1Risk} = await import(pathToFileURL(
  'C:/Users/sango/Desktop/地理信息系统/小组大作业/automation/cua/stage1_risk.mjs').href);
await runStage1Risk(cua, {runId: 'stage1_risk_2026-12-21'});
```

再验证并生成报告：

```powershell
& $py3 automation\bin\verify_stage1.py --run stage1_risk_2026-12-21
& $py3 automation\bin\build_run_report.py --run stage1_risk_2026-12-21
```

重跑会重新创建 `layers/risk/v2_risk_units.shp`、调色板显示栅格和空白 `v2_risk_layer.mxd`；`cua_run_code` 场景再把它填好并保存。`build_run_report.py` 写入的 `manifest.json` 记录当时各文件 SHA-256。

## 重跑 Stage 2

```powershell
cd "C:\Users\sango\Desktop\地理信息系统\小组大作业"
$py3 = "C:\Users\sango\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
& $py3 automation\bin\build_motion_stage2.py
& C:\Python27\ArcGIS10.8\python.exe automation\bin\build_motion_arcpy.py
```

先关闭已有 ArcMap，然后在 `cua_run_code` 中：

```js
const {pathToFileURL} = await import('node:url');
const {runStage2Motion} = await import(pathToFileURL(
  'C:/Users/sango/Desktop/地理信息系统/小组大作业/automation/cua/stage2_motion.mjs').href);
await runStage2Motion(cua, {runId: 'stage2_motion_2026-12-21'});
```

再验证并生成报告：

```powershell
& $py3 automation\bin\verify_stage2.py --run stage2_motion_2026-12-21
& $py3 automation\bin\build_motion_report.py --run stage2_motion_2026-12-21
```

Stage 2 的到达计数不是概率：`nsrc`（到达某格的来源坡体数）按 1–12 的连续热色带显示，浅金少、深酒红多；主值栅格是 `v2_motion_reach_count_30m.tif`，辅助 `v2_motion_meandist_30m.tif` 是平均最短路径；E 只在触及的 64 个建成区像元按来源数均分，合计 5.76 ha。显示栅格只为 ArcMap 读图，不用于后续计算。

### 运动方向箭头修订（Stage 2，2026-12-21）

`build_motion_stage2.py` 现在先生成无箭头底图 `v2_motion_layer_preview_plain.png` 和原显示 `v2_motion_display.tif`，随后自动调用 `build_motion_arrows.py`，按 23 个暴露坡体的源区质心→到达建成区加权质心方向画出箭头（不足 400 m 沿同方向延长到 400 m，仅作视觉最小长度；真实坐标/长度在 CSV，真线段在 `v2_motion_arrows.shp`）。若要重跑箭头版完整流程：

```powershell
& $py3 automation\bin\build_motion_stage2.py
& C:\Python27\ArcGIS10.8\python.exe automation\bin\build_motion_arcpy.py
& C:\Python27\ArcGIS10.8\python.exe automation\bin\build_motion_arrows_arcpy.py
```

先关闭已有 ArcMap，在 `cua_run_code` 中调用 `automation/cua/stage2_motion_arrows.mjs` 的 `runStage2MotionArrows(cua)`；然后 `verify_motion_arrows.py --run stage2_motion_arrows_2026-12-21`（48 项）与 `build_motion_arrows_report.py`。原版无箭头场景 `stage2_motion.mjs` 与 `verify_stage2.py` 保留可复现。

## 重跑 Stage 3

先确认 Stage 1、Stage 2 的图层和自己前面的验证仍通过，再运行：

```powershell
cd "C:\Users\sango\Desktop\地理信息系统\小组大作业"
$py3 = "C:\Users\sango\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
& $py3 automation\bin\build_composite_stage3.py
& C:\Python27\ArcGIS10.8\python.exe automation\bin\build_composite_arcpy.py
```

先关闭已有 ArcMap，然后在 `cua_run_code` 中：

```js
const {pathToFileURL} = await import('node:url');
const {runStage3Composite} = await import(pathToFileURL(
  'C:/Users/sango/Desktop/地理信息系统/小组大作业/automation/cua/stage3_composite.mjs').href);
await runStage3Composite(cua, {runId: 'stage3_composite_2026-12-21'});
```

再验证并生成报告：

```powershell
& $py3 automation\bin\verify_stage3.py --run stage3_composite_2026-12-21
& $py3 automation\bin\build_composite_report.py --run stage3_composite_2026-12-21
```

综合风险分 = `100 × min-max(S_COMBO_MUL) × (E_ha/1.08)`；23 个正分、416 个零分；主值栅格 `v2_composite_score_30m.tif`（Float32，单元外 -9999），面 `v2_composite_units.shp`，显示 `v2_composite_display.tif`（深靛紫→紫红→珊瑚橙→亮金，仅正暴露单元着色）。前五 U297 42.19、U249 32.80、U275 29.93、U274 26.52、U353 23.15；与冻结 v2 的 `v2_final_rank.csv` 一致（`rank_R`、`priority_rank` 全等）。这不是概率、不是最终站址。

## 重跑 Stage 4

Stage 4 读取已通过验证的 `layers/composite/composite_unit_attributes.csv`、30 m DEM/slope/WorldCover，在 23 个 R>0 坡体内筛选。规则和边界见 [`layers/gnss/README.md`](../layers/gnss/README.md)：地形遮挡≤15°、坡度10–28°、非 WorldCover 50/80；A 另需距建成区与永久水体格心均≥200m；B 为地形通过但缓冲不足。未测项（高压线/微波/无线电、树冠多路径、24h 可用率、沉降）全部留给现场核查，A/B 不是审批结论。

```powershell
cd "C:\Users\sango\Desktop\地理信息系统\小组大作业"
$py3 = "C:\Users\sango\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
& $py3 automation\bin\build_gnss_stage4.py
& C:\Python27\ArcGIS10.8\python.exe automation\bin\build_gnss_arcpy.py
```

先关闭已有 ArcMap，然后在 `cua_run_code` 中：

```js
const {pathToFileURL} = await import('node:url');
const {runStage4Gnss} = await import(pathToFileURL(
  'C:/Users/sango/Desktop/地理信息系统/小组大作业/automation/cua/stage4_gnss.mjs').href);
await runStage4Gnss(cua, {runId: 'stage4_gnss_2026-12-21'});
```

再验证并生成报告：

```powershell
& $py3 automation\bin\verify_stage4.py --run stage4_gnss_2026-12-21
& $py3 automation\bin\build_gnss_report.py --run stage4_gnss_2026-12-21
```

本层交付：分类 `v2_gnss_usable_class_30m.tif`（0 不适宜/范围外，1 B 条件，2 A 优先）；遮挡角 `v2_gnss_occlusion_deg_30m.tif`；152 个可用格面、38 个连续区块面、5 个推荐核查点；工程 `v2_gnss_layer.mxd`、显示 `v2_gnss_display.tif`（绿 A / 金 B，白晕圈仅定位不计面积）与预览 `v2_gnss_layer_preview.png`。`build_gnss_arcpy.py` 才建矢量与空工程壳；重跑后需重新 CUA 保存。

## 操作与截图的经验规则

1. **ArcMap 工具对话框的 UIA 树极慢/会挂**（`getAccessibilityTree` 曾让模态窗 60 秒无响应）。常规主窗口、文件对话框、Add Data 对话框用 UIA 语义动作即可；工具参数窗和渲染结果用**截图与坐标/键盘**，不要在 ArcGIS 工具参数对话框上整树读取。
2. **Add Data 必须走 ArcMap 界面**加入调色板 GeoTIFF。ArcPy 的 `AddLayer` 在工程里写死的默认拉伸不理解 TIFF 的 ColorMap，会画成蓝色渐变。实际 CUA 调 `Add Data` 对话框后，ArcMap 会自动按调色板画出连续风险色带并写进 MXD。
3. **`cua.getApp` 会自己启动未运行的 ArcMap**；再调一次 `launch()` 会起两个进程。本机上一度出现一个在打开工程后弹 Getting Started 盖住截图。现在 `stage1_risk.mjs` 先等该迟到的模态窗出现（最长 22 s），语义 Invoke `Cancel`，再检查两次无窗，确认单实例后才开工程。
4. **窗口抓图不能用 `all_screens=True`**（本机 150% 缩放返回 6400×4320 错误虚拟桌面）。`capture.py` 用主屏 grab（3840×2160），再按 DPI 感知的 DWM 边框裁窗口；同时临时隐藏 DSH 主窗、桌宠 `dsh-pet`、`DSH window border` 和桌宠的 `H-SMILE-FRAME` 小挂件，抓完最终恢复。浮动 `Layout`/`Geostatistical Analyst` 工具条由 UIA 的 Close 关掉。
5. **截图是证据，不是示意图**：每张落盘 PNG 都记录 hwnd、标题、前景是否为目标窗、裁切框、尺寸、均值/标准差、SHA-256；01–04 是真实窗口像素。输入数据栅格才承担数值存储，颜色/地形背景只写在显示栅格里。
6. **坐标系要显式**：v1 的 `data/work/hys.gdb/slope_units` 属性可读但没有 SR（`Unknown`），所以融合后 `DefineProjection_management` 定义为 EPSG:4526，生成 `.prj`；核验时 `.prj` 为 CGCS2000 3 度带 38（Gauss-Kruger，中央经线 114°，假东距 38,500,000）。
7. **ArcPy 保存工程用 `saveACopy`**（10.8 Python 2.7 没有 `saveAs`）；`activeView='data'` 在空数据框上会报 `Active view specified not found`，不阻断。
8. **截图质量检查**：主窗信息窗截图 `width≥3000`、`height≥1500` 且 `foreground_target=true`，均值/标准差高于空白色阈值；对话框等小窗单独设下限。这样“截到空白窗口/被遮住”会作为失败被拦住。

## 与下一阶段/设计院数据的接口

Stage 1 的接口先冻结：

- 输入值表：439 行（`uid`、`s_ahp`、`s_critic`、`s_combo`）及单元面积。新数据到达时替换 `data/v2/out/v2_final_rank.csv`/`units_v2.csv` 的对应列，或在 `build_risk_stage1.py` 中换数据位置，保留 `uid` 与 `s_combo` 字段。
- Stage 2 运动层已落盘：439 个单元的 `motion_unit_attributes.csv` / `v2_motion_units.shp`（`e_ha`、`reach_cel` 等，不含 S）和格网 `v2_motion_reach_count_30m.tif`（UInt16 1–12）、`v2_motion_meandist_30m.tif`（Float32，未到达 -9999）。**不要把 `v2_motion_display*.tif` 当数值输入**。方向箭头是 23 个暴露坡体的净方向汇总（`motion_direction_arrows.csv`；`v2_motion_arrows.shp` 为真线段），不是数值流场，也不能定量测距；设计院若给来更真实的流向/流场，可替换这些箭头与质心定义。
- Stage 3 综合风险分已落盘（`layers/composite/`）：`composite_unit_attributes.csv` / `v2_composite_units.shp` 含 `s_combo, s_norm, e_ha, e_norm, risk_R, risk_score, rank_R, prio_rank, top5`，另有 `v2_composite_score_30m.tif`（Float32，E=0 单元为 0，单元外 -9999）。Stage 4 已读本层 `risk_R>0` 的 23 个坡体并落盘 GNSS 初选可用区，不要直接在综合分上再乘 S/E（会重复计权）。
- Stage 4 GNSS 可用区层（`layers/gnss/`）：`v2_gnss_usable_class_30m.tif`（0/1/2）、`v2_gnss_occlusion_deg_30m.tif`、`v2_gnss_usable_zones.shp`、`v2_gnss_usable_cells.shp`、`v2_gnss_recommended_points.shp`（均 EPSG:4526）与显示/工程。设计院若提供高精度 DEM/DSM、建筑/树冠高度、高压线、微波/无线电发射塔、土地权属或现场观测数据，可替换/补充条件重算 A/B 与推荐点；保留字段 `uid, zone_id, tier, occ_deg, slope_deg, db_m, dw_m, risk_sc, prio_rank`。
- 设计院若提供独立模型：按其输入准备中间表/栅格，给 `capture.py` 和 `RunLog` 同样的“步骤 → 截图 → 校验 → 清单”约束；新增场景放 `automation/cua/stageN_*.mjs`，不要覆写 Stage 1–3 的产物。

## 当前边界与没有做

- 四层（Stage 1 静态易发、Stage 2 运动/暴露与方向箭头、Stage 3 综合风险分、Stage 4 GNSS 初选可用区）都已落盘、可重跑、有 CUA 截图/清单与独立验证。Stage 4 只是现有数据下的可计算筛选：**不是建站批准或最终监测网**，高压线/微波/无线电、树冠多路径、24h 可用率>85%、多路径<0.5m、沉降<2mm、权属/供电通信等未测，须现场核查。没有设计院正式数据/模型，当前是黄杨山研究样区的冻结 v2 + 四阶段 CUA 链路。
- 没有替换设计院数据/模型；样本仍是黄杨山 2026-12-20 的冻结 v2 输出。
- 没有把 `v2_automation` 做成独立于 DSH 的 exe/MCP 服务；目前 `cua_run_code` 是操作执行器，`kit.mjs` 是库。若需要脱离 DSH 的服务，应先把 UIA 操作层移植为独立进程（注意本机 CUA 的窗口级输入和截屏许可边界）。

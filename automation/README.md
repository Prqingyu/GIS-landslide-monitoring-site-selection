# 自动化操作与截图工具链（Stage 1 已运行）

这套工具链先在黄杨山样区用已经冻结的 v2 结果做了**静态易发风险图层**，验证了“真实桌面操作 → 中间截图 → 图层落盘 → 独立校验”的整条链路。后续设计院的模型/数据到达时按阶段替换输入，不在这一轮提前做最终结果。

当前阶段边界：

| 阶段 | 内容 | 状态 |
|---|---|---|
| 基础设施 | CUA 的健壮 UI 操作、窗口处置、全分辨率截图、运行清单、截图校验 | **已完成并在 Stage 1 实跑** |
| Stage 1 | 静态风险图层：`S_COMBO_MUL` 的 439 个坡体单元风险层 | **已完成**，产物在 `layers/risk/` |
| Stage 2 | 物理模拟运动层（SFLM / 到达、暴露） | 待做，接口先留好 |
| Stage 3 | 综合风险分（风险层 × 运动层） | 待做 |
| Stage 4 | GNSS 监测点可用区层（结合前文约束与现场条件） | 待做 |

Stage 1 的实际运行记录：[`runs/stage1_risk_2026-12-21/README.md`](runs/stage1_risk_2026-12-21/README.md)、清单 [`manifest.json`](runs/stage1_risk_2026-12-21/manifest.json)、校验 [`validation_report.json`](runs/stage1_risk_2026-12-21/validation_report.json)（59/59 通过）、实拍总览 [`evidence_board.png`](runs/stage1_risk_2026-12-21/evidence_board.png)。图层本体说明见 [`layers/risk/README.md`](../layers/risk/README.md)。

## 组成

| 文件 | 作用 |
|---|---|
| `bin/build_risk_stage1.py` | Python 3 / NumPy / Pandas / Pillow。把冻结的 v2 `S_COMBO_MUL` 绑定到 439 个 uid；写属性表、单波段 Float32 值栅格、调色板 GeoTIFF 显示栅格、连续色带预览；色带是 `RdYlBu_r`（冷蓝低 → 浅黄 → 橙 → 深红高），范围 25.06–70.39，主刻度每 5 分。 |
| `bin/build_risk_arcpy.py` | ArcGIS 10.8 Python 2.7 / ArcPy。把源 `slope_units`（595 面，uid 重复）按 uid 融合成 439 个多部件面，写 EPSG:4526（源 gdb 无 SR，需显式定义）。写空白风险工程壳 `v2_risk_layer.mxd`。 |
| `bin/verify_stage1.py` | 独立复核 59 项：CUA 运行状态、截图哈希/尺寸、属性 CSV、独立 DBF 解析、S 值与 v2 对账、ColorMap/GeoTIFF 标签、单波段值与单元值逐像元一致、`.prj`、MXD 增长、输出哈希。 |
| `bin/build_run_report.py` | 用清单与校验结果生成运行 README、深色像素风实拍总览 `evidence_board.png`、`layers/risk/manifest.json` 与图层 README。 |
| `cua/kit.mjs` | 可复用 Operation/Capture 层：单实例启动、等待并关闭迟到的 Getting Started、关闭浮动工具条、Open 对话框、Add Data 对话框、UIA 树读取、RunLog（步骤/事件/截图/校验/清单）。 |
| `cua/stage1_risk.mjs` | 第一阶段场景：启动 ArcMap → 打开空白工程（截 01）→ Add Data（截 02 对话框）→ 确认，风险色带渲染（截 03）→ 保存工程（截 04）→ 写 `manifest.json`。 |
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
- Stage 2 运动层可直接读两个数值产物：439 个单元的属性表 + **`v2_risk_static_30m.tif`**（Float32，坡体像元为 S，其余 -9999；要不带颜色的数据）或 `v2_risk_units.shp` 的属性。不要把 `v2_risk_display.tif` 当数值输入。
- Stage 3 综合风险分只在 Stage 1/2 各自验证通过后组合；Stage 4 的 GNSS 可用区再结合 DZ/T 0460-2023、前文 15°/50 m 的筛选口径（只作量级参考，非编码停机律）与地形/遮挡/建成区条件。
- 设计院若提供独立模型：按其输入准备中间表/栅格，给 `capture.py` 和 `RunLog` 同样的“步骤 → 截图 → 校验 → 清单”约束；新增场景放 `automation/cua/stageN_*.mjs`，不要覆写 Stage 1 的产物。

## 本轮没有做

- 没有物理运动层、暴露、综合风险分或 GNSS 可用区层；这些是后续阶段。Stage 1 的 `S` 不是概率，也不是最终监测优先排序。
- 没有替换设计院数据/模型；样本仍是黄杨山 2026-12-20 的冻结 v2 输出。
- 没有把 `v2_automation` 做成独立于 DSH 的 exe/MCP 服务；目前 `cua_run_code` 是操作执行器，`kit.mjs` 是库。若需要脱离 DSH 的服务，应先把 UIA 操作层移植为独立进程（注意本机 CUA 的窗口级输入和截屏许可边界）。

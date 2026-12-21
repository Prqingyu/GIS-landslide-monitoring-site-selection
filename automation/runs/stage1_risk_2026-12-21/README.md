# 阶段 1 运行记录：静态风险图层在 ArcMap 中的自动加载与截图

运行号 `stage1_risk_2026-12-21` · 状态 **OK** · 独立验证 **59/59 项通过**。

![阶段 1 自动操作实拍](evidence_board.png)

本轮只做用户指定的第一层——**静态易发性风险图层**。它用已冻结的 v2 主方案 `S_COMBO_MUL`，图层值域 25.06–70.39（0–100 相对指数），覆盖 439 个坡体单元，合计约 35.53 km²。运动、暴露、综合风险分和 GNSS 可用区均未在本轮提前生成。

## 这轮实际用电脑完成了什么

先由分析脚本固定输入与色带，再用 CUA 在真实 ArcMap 10.8 桌面完成以下操作，并在关键步骤前后抓取全分辨率截图：

1. 启动 ArcMap 10.8、关闭 Getting Started、清理浮动工具条（ok）。
2. 通过 Open 对话框打开空白风险图层工程（ok）。
3. 用 Add Data 对话框读入 v2 连续色带显示栅格（ok）。
4. 确认 Add，验证风险栅格进入内容列表并按 ColorMap 渲染（ok）。
5. 保存工程并确认 MXD 已写回文件（ok）。

中途截图包括：刚打开空工程的画面、Add Data 对话框已填入 `v2_risk_display.tif` 的画面、确认 Add 后图层按嵌入色表渲染的画面，以及保存后的工程画面。所有整屏截图 3840×2088，来自窗口前景化后的桌面抓取，不是脚本另画的示意图。

## 风险图层本身

- 主值：`S_COMBO_MUL`，来自 `data/v2/out/v2_final_rank.csv`（v2 4 因子 AHP×CRITIC 乘性组合）。
- 空间单元：439 个坡体单元；几何来自 `slope_units` 按 `uid` 融合，写入 shapefile 时显式定义了 EPSG:4526。
- 色带：连续 `RdYlBu_r`，低值为冷蓝、高值为暖红，不是 5 个离散色块；色带右轴主刻度每 5 分一格，并配大字号刻度和“高/低”端标。等频五分位断点只在色带旁用细黑线作参考，不是分类阈值。
- 单波段数据栅格保留原始 S 值（像元内单元有效，共 39,475 个坡体像元，其余为 -9999），不烘焙颜色；显示栅格仅用于肉眼读图和 ArcMap 截图。

静态 S 最高的五个单元：U80（70.39）、U109（69.45）、U181（69.30）、U45（68.12）、U204（68.00）。这一名单只代表静态易发性，不是最终监测优先名单。

## 截图与证据

- `01_blank_risk_project`：01｜干净工程：study_area 空数据框，尚无风险图层。 落盘 `automation/runs/stage1_risk_2026-12-21/screenshots/01_blank_risk_project.png`，3840×2088，SHA-256 `8908e13f48e027c7…`。
- `02_add_data_dialog`：02｜Add Data 对话框：Name 框内是 v2_risk_display.tif 的完整路径。 落盘 `automation/runs/stage1_risk_2026-12-21/screenshots/02_add_data_dialog.png`，739×501，SHA-256 `3785afef6e234313…`。
- `03_risk_layer_rendered`：03｜风险图层已加入数据框：冷色蓝=低 S，暖色红=高 S；彩色边界为 439 个坡体单元。 落盘 `automation/runs/stage1_risk_2026-12-21/screenshots/03_risk_layer_rendered.png`，3840×2088，SHA-256 `ad8b5c7d023f5d8f…`。
- `04_saved_risk_project`：04｜保存后：工程保持静态风险图层可见，等待下一阶段再叠加运动层。 落盘 `automation/runs/stage1_risk_2026-12-21/screenshots/04_saved_risk_project.png`，3840×2088，SHA-256 `bf7de257cfba1041…`。

逐步操作时间与 UIA 动作在 `manifest.json` 的 `steps/events/checks`；独立验证在 `validation_report.json`（包括 439 行、DBF 独立解析、GeoTIFF 的 ColorMap 标签、单波段值与 S 对账、顶端 S 值、地图投影、工程增长与全部截图哈希）。

## 已知边界

- 本阶段只做静态易发性风险层 S；无运动、无暴露、无综合风险分。
- S 是 0–100 相对指数，不是概率；5 个等频分位断点仅作参考，不是阈值。
- 显示色带为连续 RdYlBu_r（蓝低→黄中→红高）；单位边界线只是显示提示。
- 主显示栅格为 30 m 网格的制图显示；后续运动/风险计算读取单波段 v2_risk_static_30m.tif 与 v2_risk_units.shp。
- v2 静态 S 来自 2026-12-20 的冻结输出；底图/坡体几何沿用 v1 的 439 单元，不是设计院新数据。

下一阶段（尚未做）：物理模拟运动层。设计院数据到达后，先替换静态风险层的输入表/参数，再运动层；本轮工具链只把“风险层”跑通、验证并留下可重放的截图记录。

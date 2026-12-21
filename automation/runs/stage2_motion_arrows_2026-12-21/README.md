# 阶段 2 修订运行记录：为运动层加上坡体运动方向箭头

运行号 `stage2_motion_arrows_2026-12-21` · 状态 **OK** · 独立验证 **48/48 项通过**。

![运动方向箭头版自动操作实拍](evidence_board.png)

这是对 Stage 2 运动层预览图与工程显示层的**视觉修订**，数值层没有改：原 `v2_motion_reach_count_30m.tif`、`v2_motion_meandist_30m.tif`、`v2_motion_units.shp` 与原始显示栅格 `v2_motion_display.tif` 保持原样。应视觉要求，把每个真正到达建成区的滑坡体（D_phi25 中 E>0 的 23 个坡体）的净运动方向用箭头标在到达重叠热色带上。

## 箭头是怎么来的

对每个 E>0 的坡体，重新运行同一套 D_phi25（多方向 + proportional 惯性 + SFLM，φ=25°、e0=0、Vmax=20 m/s）后：起点是**该坡体所有源格（坡度≥25° 的启动格）的质心**；终点是**它能到达的建成区像片的加权质心**，权重为该格到达来源数的倒数 `1/n(c)`（与暴露 E 的均分口径一致）；箭头方向就是这两个质心的净向量。独立校验用 D_phi25 重算这 23 组质心，坐标误差最大 0.0005 m，复算 E 与运动表一致。

地图中为读图清楚，质心距离不足 400 m 的箭头沿**同一方向**拉长到 400 m（约 86 px），箭头固定指向建成区质心、尾部向后拉；23 支中有 22 支这样处理，只有 U415 的实际质心距 457.8 m 超过 400 m 保持原起终点。**箭头长度只是视觉标识，不是行程比例**；真实源→暴露质心线段与数值保存在 `motion_direction_arrows.csv` 和 `v2_motion_arrows.shp`（23 条线，EPSG:4526）。

## 颜色与读法

- **底色（连续热色带）仍是到达重叠来源数**：浅金 1 个 → 橙 → 深酒红 12 个；不是概率、未乘易发 S。
- **青色箭头 = 暴露 E 前五**：U249（1.08 ha）、U297（0.81 ha）、U275（0.63 ha）、U244（0.54 ha）、U331（0.54 ha）。
- **白色箭头 = 其余 18 个暴露坡体**，每个 E>0 的坡体都有一支自己的箭头。
- 灰色未暴露的 416 个坡体不画箭头（避免 439 支方向线把热色带完全遮住）；它们仍保留在到达热色带和 439 行属性表里。

箭头方向来自模拟质心，不是手绘：例如 U415 的净方向约 350°（偏北），U297 约 43°（东北），U249 约 337°（北北西），U106 约 197°（南南西），完整 23 个坡体的方位角在 CSV 的 `azimuth_deg_clockwise_from_north`（自北顺时针）。

## 真实 ArcMap 操作

1. 启动 ArcMap 10.8、关闭迟到的 Getting Started、清理浮动工具条（ok）。
2. 通过 Open 对话框打开空白箭头版运动工程（ok）。
3. 用 Add Data 对话框读入带箭头的运动显示栅格（ok）。
4. 确认 Add，验证带箭头的运动层进入内容列表并按嵌入色表渲染（ok）。
5. 保存箭头版运动工程并确认 MXD 写回文件（ok）。

箭头以调色板覆盖形式烧进 30 m 显示栅格 `v2_motion_display_arrows.tif`（新增索引 202 深色轮廓、203 白箭头、204 青箭头；数值栅格不改），这样在 ArcMap 里用 Add Data 对话框读入时就会和热色带一起显示；独立工程 `v2_motion_layer_arrows.mxd` 由 CUA 打开空白壳、Add Data、保存并截图。四张截图 3840×2088（对话框 739×501）、哈希和窗口信息在 `manifest.json`。

## 文件
- 更新后的成图：`layers/motion/v2_motion_layer_preview.png`（箭头版）；无箭头底图保留为 `v2_motion_layer_preview_plain.png`。
- 箭头数据：`motion_direction_arrows.csv`（23 行，质心/显示尾首坐标/方位角/长度/top5 标记）、`v2_motion_arrows.shp`（23 条真实源→暴露质心线）。
- ArcMap 箭头版：`v2_motion_display_arrows.tif`、`v2_motion_layer_arrows.mxd`；原 `v2_motion_layer.mxd` 与 `v2_motion_display.tif` 保留为无箭头版本。
- 说明：`layers/motion/README.md` 的“运动方向箭头”一节；信息 `motion_direction_arrows_info.json`。

## 边界

- 箭头只标 23 个 E>0 的暴露坡体；其余 416 个坡体 E=0，不画箭头，避免 439 支箭头遮挡。它们仍显示在到达热色带背景中。
- 箭头方向 = 源格质心 → 按 1/n(c) 加权的到达建成区质心；不是单条流线，也不表示每个分支的方向。
- 为读图清楚，实际质心距不足 400 m 的箭头沿同一方向延长到 400 m 视觉长度，箭头端固定在建成区质心、尾向后拉；箭头长度不是行程/距离比例。真值见 motion_direction_arrows.csv 与 v2_motion_arrows.shp（真实源→暴露质心线段）。
- 青色 = 暴露 E_ha 前五（U249、U297、U275、U244、U331）；白色 = 其余 18 个暴露坡体。
- ArcMap 显示用的是把箭头烧进 30 m 调色板栅格 v2_motion_display_arrows.tif 的版本；原 v2_motion_display.tif 与数值栅格未被改动。显示栅格新增调色板索引 202 轮廓、203 白箭头、204 青箭头。
- 本修订仍只是运动/暴露层，未乘静态 S，不含综合风险分与 GNSS 可用区；综合分和 GNSS 的既有产物不改。
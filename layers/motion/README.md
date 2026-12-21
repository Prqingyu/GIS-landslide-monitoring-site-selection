# 阶段 2 图层：物理模拟运动层（D_phi25 到达与暴露）

> 按用户指定顺序的第二层：物理模拟运动。**不含**静态易发 S 的乘积、综合风险分或 GNSS 可用区；这些在后续阶段做。

![物理模拟运动层预览：到达重叠热色带与方向箭头](v2_motion_layer_preview.png)

## 这层回答什么

静态易发层只说坡体“容易不容易滑”；这一层沿 v2 的 D_phi25 运动模型回答滑出物能走到哪里、几个来源会在这里叠加，以及哪些建成区被触及。每个坡体从满足条件的源格起步，沿八个方向按坡度和上一步方向分配传播权重，用剩余能量高度判断能否继续越过；能到达同一像元的来源坡体越多，格子的热色越深。

模型参数固定在 v2 主运动情景 D_phi25：φ=25°、`e0=0`、`Vmax=20 m/s`（`e_max≈20.39 m`）、Holmgren 坡度权重 x=4、Flow-R proportional 方向记忆、`p_min=0.02`、每状态最多 4 个方向、上坡 `up_eps=0.02`、原 DEM 高程、无断裂能量损失。它是情景模拟，不是现场实测速度、体积或概率。

## 怎么读色带

连续热色带（浅金 → 琥珀/橙 → 红 → 深酒红）表达**每格能到达它的来源坡体数**，不是风险 S，也不是概率。浅金 1 个、橙黄 2–4 个、橙红 5–7 个、深红/酒红 8–12 个；大色带右上“多”、右下“少”，旁边标 2、4、6、8、10 的主刻度，完整范围写在“来源坡体数 · 1–12”。灰色地形和深灰坡体边界只作位置参照，不参加数值。

到达并集 17,943 格（16.149 km²），均值 1.507、最大 12。分布：1 源 12,639 格，2 源 3,162，3 源 1,257，4 源 462，5 源 231，6 源 106，7 源 59，8 源 9，9 源 3，10 源 4，11 源 8，12 源 3。多数地方只有一条路径的单一来源覆盖，高重叠只集中在少数坡体源/谷道交汇处，所以图中热色热点很少但很集中。

## 运动方向箭头（2026-12-21 视觉修订）

应视觉要求，成图上增加了 23 支净运动方向箭头。它们不是手绘的：D_phi25 中有 23 个坡体真正到达了建成区（E>0），每个这样的“滑坡体”各有一支箭头——尾部是该坡体**全部源格的质心**，头部是它**所到达建成区格按 `1/n(c)` 加权的质心**，方向为两点净向量。独立复算的质心坐标误差最大 0.0005 m。青色箭头是暴露 E 前五：U249、U297、U275、U244、U331；白色箭头是其余 18 个暴露坡体。其余 416 个 E=0 的坡体没有箭头（否则 439 支箭头会把底色完全遮住），但仍保留在到达热色带与 439 行运动表里。

为了在整幅图上看得清，实际质心距不足 400 m 的箭头沿**同一方向**拉长到 400 m（约 86 px）：箭头仍指向建成区质心，尾部沿反方向后退；23 支中有 22 支这样处理，只有 U415 的真实质心距 457.8 m 超过 400 m 保持原起终点。**箭头长度只是视觉标识，不是行程/距离比例**；真实差值在 CSV 的 `source_to_exposed_m` 与 `azimuth_deg_clockwise_from_north`（自北顺时针，范围 11.8–359.6°），`tail_is_source=0` 表示显示尾部已后移。真实源→暴露质心的直线段保存在 `v2_motion_arrows.shp`（23 条线，EPSG:4526）。

ArcMap 中也要看得到箭头：`v2_motion_display_arrows.tif` 把箭头烧进 30 m 调色板显示栅格（索引 202 深色轮廓、203 白箭头、204 青箭头），只影响显示，不改任何数值栅格；配套工程为 `v2_motion_layer_arrows.mxd`。原 `v2_motion_display.tif`、`v2_motion_layer.mxd` 与无箭头底图 `v2_motion_layer_preview_plain.png` 保留。箭头版实拍与 48/48 校验见 [arrow run README](../../automation/runs/stage2_motion_arrows_2026-12-21/README.md)。

## 到达与暴露

运动触及的建成区（WorldCover 50）共 64 格 = **5.76 ha**。被多个来源同时到达的建成区只有 7 格（≥2 源）和 2 格（≥3 源）；E 按每格到达单位数 `900 m²/n(c)` 均分给各来源坡体，不重复计面积。439 个坡体中 23 个单元 E>0，E 最大 1.08 ha。暴露最高的五个：U249（1.08 ha）、U297（0.81 ha）、U275（0.63 ha）、U244（0.54 ha）、U331（0.54 ha）。注意这只是**运动触及/暴露**，不含易发权重，不能当作最终监测排序。

## 文件用途

| 文件 | 用途 |
|---|---|
| `v2_motion_reach_count_30m.tif` | **主值栅格**，单波段 UInt16，0=没有来源到达、1–12=可到达该格的来源坡体数；30 m，EPSG:4526，全图 311×289。 |
| `v2_motion_units.shp` | 439 个坡体面的运动/暴露属性：`e_ha` 暴露面积，`reach_cel` 到达格数，`reach_km2` 到达面积，`dmax_m` 最大行程，`dmean_m` 平均行程，`lowext_m` 低势能延伸，`states`/`expanded` 能量状态数与扩展数，`area_km2`。没有 `s_combo` 或最终风险分。 |
| `v2_motion_meandist_30m.tif` | 辅助 Float32 栅格：到达格上各来源单元最短路径的均值（m），源格为 0；未到达 -9999。 |
| `v2_motion_display.tif` | 原调色板显示 GeoTIFF（无箭头），仅为 ArcMap Add Data 显示热色带；不用于数值计算。 |
| `v2_motion_display_arrows.tif` | **推荐显示的箭头版**：同一显示底图 + 索引 202/203/204 箭头覆盖（30 m 网格），只用于 ArcMap 读图。 |
| `v2_motion_layer.mxd` | 原无箭头运动工程。 |
| `v2_motion_layer_arrows.mxd` | **推荐工程的箭头版**：自动 Add Data 并保存 `v2_motion_display_arrows.tif`。 |
| `v2_motion_layer_preview.png` | **箭头版成图**：热色带 + 23 支方向箭头 + 大色带/图例；`v2_motion_layer_preview_plain.png` 为无箭头底图。 |
| `motion_direction_arrows.csv` | 23 个暴露坡体的方向真值：源/暴露质心坐标、实际距离、方位角、显示尾/首坐标、`top5_e`、`tail_is_source`、源格/建成格数。 |
| `v2_motion_arrows.shp`（及 `.dbf/.prj` 等） | 23 条真实源→暴露质心折线；字段 `uid, e_ha, azimuth, len_m, top5_e, nsrc, nbuilt`；EPSG:4526。 |
| `motion_direction_arrows_info.json` | 箭头定义、颜色、最小显示长度、Top5、边界说明。 |
| `motion_unit_attributes.csv` | 439 行运动/暴露属性表，对应 shapefile。 |
| `v2_motion_layer_info.json` / `manifest.json` | 模型参数、到达/暴露/距离统计、色带 stops、文件 SHA-256。 |

## 重做与下一阶段

1. `python automation/bin/build_motion_stage2.py`：读冻结的 D_phi25 掩膜与单元表，重算核对到达计数与平均最短路径，写数值栅格/显示/属性表与无箭头底图；随后自动调用 `build_motion_arrows.py` 生成 23 支箭头的 CSV、箭头版预览与 `v2_motion_display_arrows.tif`。
2. `C:\Python27\ArcGIS10.8\python.exe automation/bin/build_motion_arcpy.py` 与 `automation/bin/build_motion_arrows_arcpy.py`：分别融合 439 面写运动属性/空工程壳、写 23 条箭头折线与箭头版空白工程壳（均在 EPSG:4526）。
3. 先关闭 ArcMap，在 `cua_run_code` 中运行 `automation/cua/stage2_motion.mjs` 的 `runStage2Motion(cua)`（原版无箭头 57/57）或 `automation/cua/stage2_motion_arrows.mjs` 的 `runStage2MotionArrows(cua)`（箭头版 48/48）；两者都用 Add Data 对话框读入显示栅格、保存与截图。
4. `verify_stage2.py` 与 `verify_motion_arrows.py` 复核；`build_motion_report.py`（原运行）与 `build_motion_arrows_report.py`（箭头修订）生成图和 README/manifest。

Stage 3（已另存在 `layers/composite/`）把本层与 Stage 1 静态 S 组合成综合风险分；本层只提供到达/暴露数值，保留设计院模型替换接口：新的到达来源数与 E 表保留 `nsrc`/`reach_cel`/`e_ha` 语义即可重做；设计院新运动模型的流场则可替换箭头 CSV/质心定义。

## 限制
- 不含静态 S 乘积与综合风险分；到达计数不是概率/体积/速度。
- 模型为 30 m D_phi25 情景，物理参数为文献上界/假设，未用现场运动参数或事件记录标定。
- E 只是 WorldCover 建成区像元面积按来源数均分，不含建筑价值/人口/易损性权重。
- 辅助平均最短路径是模型最短累计路径，不代表真实流动时间或流速分布。
- 源与方向矩阵沿用 v2 的 439 单元和原 DEM；源 gdb 无 SR 的问题已在导出面时显式定义 EPSG:4526。
- 箭头是每个暴露坡体“源区质心→暴露质心”的**净方向汇总**，不是一条真实流线或所有分支方向；若一个坡体有多个相背的流动分支，一支箭头不能表达分流。箭头长度最短 400 m 仅为读图，不能量距。

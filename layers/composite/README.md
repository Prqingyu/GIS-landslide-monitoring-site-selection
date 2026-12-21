# 阶段 3 图层：综合风险分（S_n × E_n）

> 第三层：把 Stage 1 的静态易发 S 与 Stage 2 的物理运动/暴露 E 乘性合成。**不含 GNSS 约束、可用区或最终站址**。

![综合风险分预览：岩浆色带、前五徽标与分值色带](v2_composite_layer_preview.png)

## 公式与直观含义

`S_n = (S_COMBO_MUL − S_min)/(S_max − S_min)`（0–1），`E_n = E_ha / 1.08 ha`（0–1），`R = S_n × E_n`，显示分 `risk_score = 100 R`。它保留 v2 主方案（D_phi25 + S_COMBO_MUL）的决策：易发性和建成区暴露要同时出现才有综合分，任一项为 0 时乘积为 0，所以高易发但没到达建成区的坡体不会挤进优先名单。R 是**相对监测优先指数**，不是概率、人员伤亡或货币损失。

## 排序结果

439 个坡体单元中 23 个正分单元、416 个零分单元。综合风险前五（与冻结 v2 主方案一致）：

| 名次 | 单元 | S_COMBO_MUL | S_n | E_ha | E_n | R×100 |
|---|---|---|---|---|---|---|
| 1 | U297 | 50.561 | 0.5626 | 0.81 | 0.7500 | **42.19** |
| 2 | U249 | 39.929 | 0.3280 | 1.08 | 1.0000 | **32.80** |
| 3 | U275 | 48.321 | 0.5132 | 0.63 | 0.5833 | **29.93** |
| 4 | U274 | 53.917 | 0.6366 | 0.45 | 0.4167 | **26.52** |
| 5 | U353 | 67.041 | 0.9261 | 0.27 | 0.2500 | **23.15** |

为什么是这个顺序：U297 的易发 S（50.56）比 U249（39.93）高，虽然暴露略少（0.81 vs 1.08 ha），乘积 R 仍最高；U353 的 S_n 达 0.926，靠两项相乘拿到 23.15 进入第五。静态 S 的前五（U80/U109/U181/U45/U204）都因 E=0 得 R=0；运动 E 的前五中 U244/U331 因 S 较低也排在综合前五之后。这说明综合分不是任何单层排名的复制。R=0 的 416 个单元只是没有到达并触及建成区，不代表没有易发性。

## 怎么读图

色带是连续 **magma-like**：低正分深靛紫，向紫红、珊瑚橙过渡，高分亮金。只有 23 个 R>0 的单元着色，其余 416 个 E=0 的单元保持灰色地形并保留深灰边界；它们不是缺失值。大色带标 5、10、15、20、25、30、35、40（按 R×100），顶部“高”、底部“低”；色带下面的“综合风险前五”用同样的色块列出名次、单元号和分值，图上的 1–5 号深色徽标标出对应单元质心。

## 文件用途

| 文件 | 用途 |
|---|---|
| `v2_composite_units.shp` | 439 个坡体面；字段 `uid`、`area_km2`、`s_combo`、`s_norm`、`e_ha`、`e_norm`、`risk_R`（0–1）、`risk_score`（100R）、`rank_R`（并列同秩）、`prio_rank`（1–439 唯一顺序，仅前 23 个正分有实质意义）、`top5`（1=前五）。CRS EPSG:4526。 |
| `v2_composite_score_30m.tif` | Float32 30 m 栅格：单元内每像元取该单元的 `risk_score`（无暴露单元为 0），单元外 -9999；用于后续空间叠加/查询。 |
| `v2_composite_display.tif` | 调色板 GeoTIFF，仅用于 ArcMap 用 Add Data 直接显示岩浆连续色带；深色单元边界与灰色背景只是制图。 |
| `v2_composite_layer.mxd` | 自动通过 Add Data 加入并保存的综合风险工程（只含这一综合显示层）。 |
| `v2_composite_layer_preview.png` | 带大色带、前五列表/徽标、比例尺和指北针的成图预览。 |
| `composite_unit_attributes.csv` | 439 行综合属性表（公式结果），可用于核对或再导入。 |
| `v2_composite_layer_info.json` / `manifest.json` | 公式、归一化参数、前五/前十、冻结 v2 对照、色带 stops、文件 SHA-256。 |

## 重做与下一阶段

1. `python automation/bin/build_composite_stage3.py`：读 Stage 1 的 `risk_layer_attributes.csv` 与 Stage 2 的 `motion_unit_attributes.csv`，归一化相乘，校验冻结 v2 排名，写属性表、评分栅格、显示栅格和预览。
2. `C:\Python27\ArcGIS10.8\python.exe automation/bin/build_composite_arcpy.py`：融合 439 个坡体面、定义 EPSG:4526、写综合属性与空白工程壳。
3. 先关闭已有 ArcMap，在 `cua_run_code` 中调用 `automation/cua/stage3_composite.mjs` 的 `runStage3Composite(cua)`；Add Data 对话框读入显示栅格、保存工程、截图和清单。
4. `python automation/bin/verify_stage3.py` 独立复核（64/64 通过），再运行 `build_composite_report.py` 生成本说明和图。

Stage 4 才把综合风险分用于 GNSS 监测点的可用区搜索与优先排序；现在本层只为下一步提供单元优先顺序与空间评分。设计院新数据到来时，保留 `uid/risk_R/risk_score/rank_R/prio_rank/top5` 契约即可重做本层。

## 限制
- 仅坡体单元级综合分，不是最终选址；没有 GNSS 遮挡、反射体、高压线、土地权属、可达性等约束。
- S 是 2026-12-20 冻结 v2 主方案 4 因子 AHP×CRITIC 的乘性组合；E 来自 D_phi25 情景下到达建成区按来源数均分的 5.76 ha 暴露。二者都受 v2 报告的假设与数据限制（30 m DEM、WorldCover 50 等），不能当实测风险概率。
- 乘性公式对“高水平两项”最敏感，零值会归零；本层没有混入加性 P05 或别的敏感性分数。
- R=0 的 416 个单元不是无易发；只是没有触及建成区，若换运动参数或补给条件应重算 E。

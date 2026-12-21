# 阶段 1 图层：静态风险图层（v2 易发性 S）

> 这是用户指定顺序中的第一层：静态易发风险。**不含**运动、暴露、综合风险分或 GNSS 可用区。

![静态风险图层预览：连续色带](v2_risk_layer_preview.png)

## 怎么看

图层主值是 v2 主方案 `S_COMBO_MUL`，为 0–100 相对易发性指数，不是概率。值域 25.06–70.39，共 439 个坡体单元，面积合计 35.53 km²。空间上呈明显的坡体间分异：西北部高值连片，向西南和沟谷方向总体降低。

颜色使用连续 `RdYlBu_r` 色带：冷蓝是低值、浅黄和橙是中间、深红是高值；色带右轴的白色横线每 5 分一格，旁边的大字号数字为 S 值。等频 20/40/60/80% 断点（41.95、46.71、51.44、56.66）只用细黑线标在色带旁作参考，字段 `s_class` 也只是参考分位，**不是风险分级阈值**。

静态 S 最高的五个单元：U80（70.39）、U109（69.45）、U181（69.30）、U45（68.12）、U204（68.00）。它是静态易发性的前五，不是最终监测优先名单；后面叠加运动与暴露后名次会变。

## 文件用途

| 文件 | 用途 |
|---|---|
| `v2_risk_units.shp`（同名 .shx/.dbf/.prj/.cpg） | 439 个坡体矢量面；字段 `uid`、`s_ahp`、`s_critic`、`s_combo`、`s_norm`、`s_class`、`rank_s`、`area_km2`；CRS EPSG:4526，`s_combo` 可直接用于叠置/分区统计。 |
| `v2_risk_static_30m.tif` | 30 m Float32 单波段值栅格：坡体像元为 S，其余 -9999；供下一阶段运动/风险计算读取。 |
| `v2_risk_display.tif` | 调色板 GeoTIFF（嵌入 ColorMap），只为在 ArcMap 用 Add Data 打开时直接呈现连续色带；不用于数值计算。 |
| `v2_risk_layer.mxd` | 用 CUA 在 ArcMap 10.8 里打开空壳、通过 Add Data 加显示栅格并保存的工程。 |
| `v2_risk_layer_preview.png` | 带大色带、主标题、图例注记和指北针的成图预览。 |
| `risk_layer_attributes.csv` | 与 shapefile 对应的属性表；单位面积等检查用。 |
| `v2_risk_layer_info.json` / `manifest.json` | 色带停靠点、参考分位、值域和文件哈希。 |

## 重做与下一阶段

1. `python automation/bin/build_risk_stage1.py`（内置 Python 3.12）：冻结 v2 S、生成数据栅格、调色板显示栅格和预览图。
2. `C:\Python27\ArcGIS10.8\python.exe automation/bin/build_risk_arcpy.py`：融合坡体几何为 439 个面、定义 EPSG:4526、写出空白风险工程壳。
3. 先关闭所有 ArcMap，再在 `cua_run_code` 中导入 `automation/cua/stage1_risk.mjs` 运行 `runStage1Risk(cua)`；它会重开 ArcMap、用 Add Data 对话框加入显示栅格、保存 `v2_risk_layer.mxd` 并把 4 张截图和清单写进 `automation/runs/stage1_risk_2026-12-21/`。
4. `python automation/bin/verify_stage1.py` 复核；只有 59/59 通过才保留本次运行。

设计院的下一次输入到达时，替换 `data/v2/out/v2_final_rank.csv` 对应单元值或新的单元表，保留 `uid` 与 S 字段契约即可重做本层；工具链不会动下一阶段文件。

## 本层限制
- 仅静态易发性 S；不含运动的到达/暴露，也不是综合风险分。
- 坡体单元几何是 v1 的 439 个单元（源 gdb 的 `slope_units` 空间参考未知，本层导出时已明确定义为 EPSG:4526）。
- 显示栅格烘焙了颜色与背景地形；数值用途请读取单波段 `v2_risk_static_30m.tif` 或 shapefile。
- 30 m DSM 底图与共线因子限制沿用 v2 报告 §8，不重复展开。

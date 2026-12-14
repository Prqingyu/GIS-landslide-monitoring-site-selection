# ArcMap 10.8 手操手册｜黄杨山滑坡监测优先区

> 配套 `scripts\*.py`（arcpy 全流程）与 `成果\滑坡监测优先区.mxd`。
> 下面每一步都是 ArcMap 10.8 ArcToolbox 里能直接点开的工具，参数与脚本完全一致，改完参数重跑即可复现。
> 环境设置（**每次开新工程先设**）：Geoprocessing → Environments → 勾 `Snap Raster` = dem30、`Cell Size` = dem30、`Extent` = dem30、`Mask` = dem30。不设的话坡度和单元边界会错半个像元。

## 0 数据与坐标系

| 步骤 | 工具（ArcToolbox 路径） | 关键参数 | 备注 |
|---|---|---|---|
| 0.1 | Data Management Tools → Raster → Raster Processing → **Clip** | 矩形 `113.233333 22.183333 113.316667 22.266667`，坐标系 WGS 1984 | 先在经纬度下裁小，再投影，省时间 |
| 0.2 | Data Management Tools → Projections and Transformations → **Define Projection** | `GCS_China_Geodetic_Coordinate_System_2000` | **必须先做这一步**。WGS84→CGCS2000 在 10.8 里没有基准转换参数，直接投影会报 `Undefined geographic transformation` |
| 0.3 | Data Management Tools → Projections and Transformations → Raster → **Project Raster** | 输出坐标系 `CGCS2000 3 Degree GK Zone 38`（EPSG:4526），像元 30，DEM 用 BILINEAR、WorldCover 用 MAJORITY | 带号 38 的东坐标是 38,4xx,xxx m，制图时省略前两位 |
| 0.4 | Spatial Analyst → Extraction → **Extract by Mask**（可选） | mask = dem30 | 让 WorldCover 与 DEM 网格严格对齐；比 Resample 可靠（Resample 不吸附 Snap Raster） |

## 1 地形因子

| 步骤 | 工具 | 参数 |
|---|---|---|
| 1.1 | 3D Analyst → Raster Surface → **Slope** | 输出单位 DEGREE，Z factor 1 |
| 1.2 | 3D Analyst → Raster Surface → **Aspect** | 默认 |
| 1.3 | 3D Analyst → Raster Surface → **Curvature** | 输出曲率类型分别取 PROFILE / PLAN |
| 1.4 | Spatial Analyst → Neighborhood → **Focal Statistics** | 邻域 3×3（起伏度再用 5×5），统计类型 RANGE |

## 2 水文（坡体单元的骨架）

| 步骤 | 工具 | 参数 |
|---|---|---|
| 2.1 | Spatial Analyst → Hydrology → **Fill** | 默认；记录填洼前后差值 |
| 2.2 | Hydrology → **Flow Direction** | 默认 |
| 2.3 | Hydrology → **Flow Accumulation** | 输出 FLOAT |
| 2.4 | Spatial Analyst → Map Algebra → **Raster Calculator** | `Con("facc" > 100, 1)`，得到河网 |
| 2.5 | Hydrology → **Stream Link** | 输入 2.4 结果 + 2.2 流向 |
| 2.6 | Hydrology → **Watershed** | pour point = 2.5 的 Stream Link，得到**沟谷单元** |
| 2.7 | 反地形：Raster Calculator | `(576.4 + 1) - "dem30"`（576.4 为 DEM 最大值），然后重复 2.1–2.6，得到**山脊单元** |

## 3 坡体单元

| 步骤 | 工具 | 参数 |
|---|---|---|
| 3.1 | Raster Calculator | `"basin_gully" * 1000 + "basin_ridge"`，把两套子流域编码合成唯一编号 |
| 3.2 | Data Management → Generalization → **Eliminate** | 勾 `Eliminate polygon smaller than`，面积 20000 m²；或转面后在 Editor → Merge 手工并小斑块 |
| 3.3 | Conversion Tools → From Raster → **Raster to Polygon** | 不勾 Simplify，字段 VALUE |
| 3.4 | Add Field + **Calculate Geometry** | 面积（m²），转 km² |
| 3.5 | Spatial Analyst → Zonal → **Zonal Statistics as Table** | zone = 3.3，value = slope，统计 MAX / MEAN；再按 `Mean ≥ 8°` 或 `陡坡像元占比 ≥ 5%` 筛 |
| 3.6 | Analysis → Overlay → **Spatial Join** | 把统计值挂回单元面 |

> 判据：单元面积 ≥ 0.02 km² 且单元内 ≥25° 像元占比 ≥ 5%。本区最终保留 **439 个**坡体单元，覆盖 35.5 km²。

## 4 易发性 S

| 步骤 | 工具 | 参数 |
|---|---|---|
| 4.1 | Spatial Analyst → Reclass → **Reclassify** | 坡度：`<12/18/24/30` → 0.15/0.35/0.60/0.80/1.00；起伏度：`<35/50/65/85` → 0.20/0.40/0.60/0.80/1.00；陡坡比例：`<0.15/0.30/0.50/0.70` → 0.20/0.40/0.60/0.80/1.00；TWI：`<5.4/5.8/6.2/7.0` → 0.20/0.40/0.60/0.80/1.00；剖面曲率：`<-0.10/-0.03/0.03/0.10` → 0.85/0.65/0.50/0.35/0.20；覆盖：林地 0.80、灌 0.90、草 0.90、耕地 0.50、建成 0.20、裸地 1.00 |
| 4.2 | Spatial Analyst → Overlay → **Weighted Sum** | 权重 0.28 / 0.18 / 0.18 / 0.14 / 0.12 / 0.10，得到 0–1 的 S |
| 4.3 | Zonal Statistics as Table | 单元内 S 均值 × 100，即单元易发性 |

## 5 下坡影响区（两种做法，结果不同，报告里要写清）

**做法 A（可手工复现，近似）**
1. Flow Accumulation > 100 提河网 → Hydrology → **Stream to Feature**；
2. Analysis → Proximity → **Buffer**，50 m；
3. 与建成区 **Intersect**，统计面积。

**做法 B（脚本 `06_runout.py`，精确到格网）**
- 读 Flow Direction 栅格的 D8 编码（1/2/4/8/16/32/64/128），从每个 ≥25° 且位于坡体内的源格出发，沿最陡方向逐格走；
- 终止条件：路径长度 ≥ 500 m、累计落差 ≥ 150 m、进入 NoData、或无下游；
- 记录每个格网被哪些坡体触及，建成区格按 `1/来源数` 分摊回坡体。
- 情景：S1 = 300 m/100 m、S2 = 500 m/150 m、S3 = 800 m/200 m。

## 6 暴露与排序

| 步骤 | 工具 | 参数 |
|---|---|---|
| 6.1 | Analysis → Overlay → **Intersect** | 影响区 × 建成区（WorldCover 50） |
| 6.2 | Analysis → Statistics → **Summary Statistics** | 按 uid 求和面积 |
| 6.3 | 字段计算器 | `P = 0.5 * S_norm + 0.5 * E_norm`，S_norm、E_norm 为 0–1 归一化 |
| 6.4 | 排序 | 按 P 降序；再改权重 0.3 / 0.7 与三组情景重算，统计前五出现次数 |

## 7 GNSS 候选点与遮挡

| 步骤 | 工具 | 参数 |
|---|---|---|
| 7.1 | 按单元高程三分位取上/中/下部，各选 1 个候选格 | 坡度 10–28°、非建成区/水体、距建成区 ≥ 20 m |
| 7.2 | 3D Analyst → Visibility → **Skyline** | 观测点 + 地表（DEM）→ 天际线，属性表 `VERT_ANGLE` 取最大值即最大遮挡仰角 |
| 7.3 | 3D Analyst → Visibility → **Viewshed** / **Line of Sight** | 辅助判断近处树冠、山脊遮挡 |

> 脚本 `09_gnss.py` 用 36 个方位、30 m 步长、600 m 视距、2 m 观测高计算，结果与 Skyline 同量级。
> 已实测：把 15 个候选点写成带 Z 的点（观测高 +2 m），Skyline（`max_horizon_radius` = 600 m）输出 15 条天际线，顶点换算仰角后与脚本结果平均差 **0.14°**、最大 0.46°（`scripts/14_skyline.py`、`15_skyline_check.py`）。这一步可以作为「arcpy 够不够用」的实证：三维视线类工具在 10.8 里同样可脚本化。

## 8 常见坑（本机实测）

1. **投影报 Undefined geographic transformation**：先 Define Projection 成 CGCS2000 再 Project Raster（见 0.2）。
2. **Resample 不吸附 Snap Raster**（输出比 DEM 多 1 列）：改用 Raster Calculator / Extract by Mask。
3. **Python 2.7 读 gdb 栅格会崩**（access violation）：统计前先 Copy Raster 到纯英文路径，再 `RasterToNumPyArray`。
4. **中文路径 + arcpy**：`Copy_management` 复制 .mxd 会报 `Output Data Element`，改用 `shutil.copy`；非 ASCII 文件名要用 `u'…'.encode('mbcs')`。
5. **ArcMap 图层符号系统不能用脚本改**（`arcpy.mapping` 只读），要调色就手工双击图层设置，或用 .lyr 模板。
6. **DEM 在河口/水面为 NoData**（本区 11.2%），流向会在水边中断，做汇流前先确认掩膜。
7. **默认输出路径**：工具对话框里 Output 不填，结果会写进 `C:\Users\<用户>\Documents\ArcGIS\Default.gdb`（如 `Slope_tif1`），TOC 里看得见但目录里找不到。每跑一个工具都先把 Output 写成明确路径。
8. 手操实测的界面截图与踩坑记录见 [手操实测记录.md](手操实测记录.md)。

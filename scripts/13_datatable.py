# -*- coding: utf-8 -*-
"""生成原始数据说明表（在课程模板表头基础上填写本项目数据）。"""
import os
import shutil

import openpyxl

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(BASE, '25秋GIS第n小组原始数据说明表.xlsx')
OUT = os.path.join(BASE, '原始数据说明表_滑坡监测.xlsx')

shutil.copy(TPL, OUT)
wb = openpyxl.load_workbook(OUT)
ws = wb.worksheets[0]
ws.delete_rows(2, ws.max_row)

rows = [
    ('CopDem_N22E113.tif', 'Copernicus GLO-30 高程瓦片 N22E113（含植被冠层与建筑的地表模型）', '2021', '栅格 GeoTIFF',
     '30 m（1 弧秒）', 'GCS_WGS_1984', '无（后续投影到 CGCS2000 3 度带 38 带）'),
    ('WorldCover_N21E111.tif', 'ESA WorldCover 2021 v200 土地覆盖瓦片 N21E111', '2021', '栅格 GeoTIFF',
     '10 m', 'GCS_WGS_1984', '无'),
    ('data/work/hys.gdb/dem30', '研究区裁剪、投影后的 30 m DEM', '2021（派生）', '栅格（文件地理数据库）',
     '30 m', 'CGCS2000', 'CGCS2000 3 Degree GK Zone 38（EPSG:4526）'),
    ('data/work/rasters/wc_align.tif', '对齐到 DEM 网格的土地覆盖（众数重采样）', '2021（派生）', '栅格 GeoTIFF',
     '30 m', 'CGCS2000', 'CGCS2000 3 Degree GK Zone 38'),
    ('data/work/hys.gdb/slope 等', '坡度、坡向、剖面/平面曲率、3×3 与 5×5 起伏度', '2021（派生）', '栅格',
     '30 m', 'CGCS2000', 'CGCS2000 3 Degree GK Zone 38'),
    ('data/work/rasters/facc.tif、twi.tif', '填洼、流向、汇流累积量与地形湿度指数', '2021（派生）', '栅格 GeoTIFF',
     '30 m', 'CGCS2000', 'CGCS2000 3 Degree GK Zone 38'),
    ('data/work/rasters/units.tif', '坡体单元栅格（439 个单元编号）', '派生', '栅格 GeoTIFF',
     '30 m', 'CGCS2000', 'CGCS2000 3 Degree GK Zone 38'),
    ('data/work/hys.gdb/slope_units', '坡体单元面（含面积、S、暴露量等属性）', '派生', '矢量 Polygon',
     '—', 'CGCS2000', 'CGCS2000 3 Degree GK Zone 38'),
    ('data/work/rasters/S_unit.tif', '单元易发性 S（0–100）', '派生', '栅格 GeoTIFF',
     '30 m', 'CGCS2000', 'CGCS2000 3 Degree GK Zone 38'),
    ('data/work/rasters/runout_S2.tif', '下坡影响区（500 m / 150 m 情景）', '派生', '栅格 GeoTIFF',
     '30 m', 'CGCS2000', 'CGCS2000 3 Degree GK Zone 38'),
    ('data/work/hys.gdb/gnss_pts', 'GNSS 候选点（15 个，含遮挡角、坡度、距建成区距离）', '派生', '矢量 Point',
     '—', 'CGCS2000', 'CGCS2000 3 Degree GK Zone 38'),
    ('参考资料/珠海市地质灾害防治规划', '附表 1 地质灾害隐患点，截至 2020 年底全市滑坡 2 处、崩塌 16 处', '2020', 'PDF 表格',
     '—', '—', '—（仅作背景对照，未参与空间运算）'),
]

for r in rows:
    ws.append(r)

widths = [34, 46, 16, 22, 18, 18, 34]
for i, w in enumerate(widths, 1):
    ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
    for c in row:
        c.alignment = openpyxl.styles.Alignment(wrap_text=True, vertical='top')

wb.save(OUT)
print('saved', OUT, ws.max_row)

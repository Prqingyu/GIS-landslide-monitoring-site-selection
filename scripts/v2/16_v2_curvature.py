# -*- coding: utf-8 -*-
"""16_v2_curvature.py —— 用 ArcGIS 10.8 正确计算 v2 的真剖面/真平面曲率。

v1 的 01_prep.py 只传入 Curvature_3d 的第 4 个位置参数（out_profile_curve_raster），
所以 gdb/curv_prof、curv_plan、PROFILE、PLAN 其实都是剖面曲率（PROFILE 与 PLAN
平等；没有生成真平面曲率）。v2 为不覆盖 v1，另把两种输出写到 data/work/v2/。
用法（在项目根目录，ArcGIS Python 2.7）：
  C:\Python27\ArcGIS10.8\python.exe scripts\v2\16_v2_curvature.py
输出：
  data/work/v2/plan_curv.tif    真平面曲率（平面曲率均值用于 v2 因子）
  data/work/v2/profile_curv.tif 真剖面曲率（仅存档对照）
  data/work/v2/total_curv.tif   总曲率
"""
import os
import arcpy

base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
outdir = os.path.join(base, 'data', 'work', 'v2')
if not os.path.isdir(outdir):
    os.makedirs(outdir)
arcpy.env.overwriteOutput = True
dem = os.path.join(gdb, 'dem30')
total = os.path.join(outdir, 'total_curv.tif')
profile = os.path.join(outdir, 'profile_curv.tif')
plan = os.path.join(outdir, 'plan_curv.tif')
# ArcGIS 10.8 Curvature_3d 签名：
# Curvature_3d(in_raster, out_curvature_raster, {z_factor},
#              {out_profile_curve_raster}, {out_plan_curve_raster})
arcpy.Curvature_3d(dem, total, 1, profile, plan)
print('wrote', plan)
print('extent', arcpy.Describe(plan).extent, 'cell', arcpy.Describe(plan).meanCellWidth)

# -*- coding: utf-8 -*-
"""02 栅格对齐与统计：WorldCover 对齐到 DEM 网格，统计高程/坡度/覆盖类型。"""
import arcpy, os, time
import numpy as np

arcpy.env.overwriteOutput = True
base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
arcpy.env.workspace = gdb
arcpy.CheckOutExtension('Spatial')

dem = os.path.join(gdb, 'dem30')
slope = os.path.join(gdb, 'slope')
wc30 = os.path.join(gdb, 'wc30')

arcpy.env.snapRaster = dem
arcpy.env.cellSize = dem
arcpy.env.extent = dem
wc_align = os.path.join(gdb, 'wc_align')
if not arcpy.Exists(wc_align):
    arcpy.Resample_management(wc30, wc_align, 30, 'MAJORITY')
    print('resampled wc -> %sx%s' % (arcpy.Describe(wc_align).width, arcpy.Describe(wc_align).height))

d = arcpy.RasterToNumPyArray(dem, nodata_to_value=-9999)
s = arcpy.RasterToNumPyArray(slope, nodata_to_value=-9999)
w = arcpy.RasterToNumPyArray(wc_align, nodata_to_value=0)
print('grid', d.shape)
valid = d > -9999
print('elev', np.nanmin(d[valid]), np.nanmax(d[valid]), np.nanmean(d[valid]))
for th in (5, 15, 25, 30, 35):
    print('slope >= %d: %d cells (%.1f%% of valid)' % (th, (s[valid] >= th).sum(), 100.0 * (s[valid] >= th).sum() / valid.sum()))
print('slope max %.1f mean %.1f' % (s[valid].max(), s[valid].mean()))
vals, cnts = np.unique(w, return_counts=True)
names = {10: 'Tree', 20: 'Shrub', 30: 'Grass', 40: 'Crop', 50: 'Built', 60: 'Bare',
         70: 'Snow', 80: 'Water', 90: 'Wetland', 95: 'Mangrove', 100: 'Moss'}
for v, c in zip(vals, cnts):
    print('LC %3d %-10s %7d %5.1f%%' % (v, names.get(int(v), '?'), c, 100.0 * c / w.size))

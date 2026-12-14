# -*- coding: utf-8 -*-
"""03b WorldCover 对齐到 DEM 网格（用栅格代数触发 snapRaster，避免 Resample 不吸附）。"""
import arcpy, os
from arcpy.sa import Con, Raster
base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
rast = os.path.join(base, 'data', 'work', 'rasters')
arcpy.env.overwriteOutput = True
arcpy.CheckOutExtension('Spatial')
dem = os.path.join(gdb, 'dem30')
arcpy.env.snapRaster = dem
arcpy.env.cellSize = dem
arcpy.env.extent = dem
out = os.path.join(rast, 'wc_align.tif')
if not arcpy.Exists(out):
    Con(Raster(dem) > -9000, Raster(os.path.join(gdb, 'wc30'))).save(out)
d = arcpy.Describe(out)
print 'wc_align %sx%s' % (d.width, d.height)

# -*- coding: utf-8 -*-
"""03 水文与地形分析：填洼、流向、汇流、河网、子流域（正/反地形）、TWI、起伏度。
   输出统一放在 data\work\rasters\*.tif，供坡体单元划分与易发性计算使用。
"""
import arcpy, os, time
import numpy as np
from arcpy.sa import (Fill, FlowDirection, FlowAccumulation, Con, StreamLink,
                      Watershed, Raster, Ln, Tan, FocalStatistics, NbrRectangle)

t0 = time.time()
arcpy.env.overwriteOutput = True
base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
rast = os.path.join(base, 'data', 'work', 'rasters')
if not os.path.isdir(rast):
    os.makedirs(rast)
arcpy.CheckOutExtension('Spatial')
arcpy.CheckOutExtension('3D')

dem = os.path.join(gdb, 'dem30')
arcpy.env.snapRaster = dem
arcpy.env.cellSize = dem
arcpy.env.extent = dem
arcpy.env.mask = dem


def out(name):
    return os.path.join(rast, name + '.tif')


def step(msg):
    print('[%5.1fs] %s' % (time.time() - t0, msg))


# 1 填洼与流向
if not arcpy.Exists(out('fill')):
    Fill(dem).save(out('fill'))
    step('fill')
if not arcpy.Exists(out('fdir')):
    FlowDirection(out('fill'), 'NORMAL').save(out('fdir'))
    step('fdir')
if not arcpy.Exists(out('facc')):
    FlowAccumulation(out('fdir'), '', 'FLOAT').save(out('facc'))
    step('facc')

# 2 河网与子流域（正向：沟谷单元）
THRESH = 100  # 约 0.09 km2
if not arcpy.Exists(out('stream')):
    Con(Raster(out('facc')) > THRESH, 1).save(out('stream'))
    step('stream')
if not arcpy.Exists(out('slink')):
    StreamLink(Raster(out('stream')), Raster(out('fdir'))).save(out('slink'))
    step('streamlink')
if not arcpy.Exists(out('basin_gully')):
    Watershed(Raster(out('fdir')), Raster(out('slink'))).save(out('basin_gully'))
    step('basin_gully')

# 3 反地形（山脊单元）
if not arcpy.Exists(out('dem_inv')):
    top = float(arcpy.GetRasterProperties_management(dem, 'MAXIMUM').getOutput(0))
    Con(~((Raster(dem) > 0)), 0, (top + 1.0) - Raster(dem)).save(out('dem_inv'))
    step('dem_inv top=%.1f' % top)
if not arcpy.Exists(out('fill_inv')):
    Fill(out('dem_inv')).save(out('fill_inv'))
    step('fill_inv')
if not arcpy.Exists(out('fdir_inv')):
    FlowDirection(out('fill_inv'), 'NORMAL').save(out('fdir_inv'))
    step('fdir_inv')
if not arcpy.Exists(out('facc_inv')):
    FlowAccumulation(out('fdir_inv'), '', 'FLOAT').save(out('facc_inv'))
    step('facc_inv')
if not arcpy.Exists(out('stream_inv')):
    Con(Raster(out('facc_inv')) > THRESH, 1).save(out('stream_inv'))
    step('stream_inv')
if not arcpy.Exists(out('slink_inv')):
    StreamLink(Raster(out('stream_inv')), Raster(out('fdir_inv'))).save(out('slink_inv'))
    step('streamlink_inv')
if not arcpy.Exists(out('basin_ridge')):
    Watershed(Raster(out('fdir_inv')), Raster(out('slink_inv'))).save(out('basin_ridge'))
    step('basin_ridge')

# 4 地形湿度指数 TWI 与起伏度
if not arcpy.Exists(out('twi')):
    slope = Raster(os.path.join(gdb, 'slope'))
    srad = slope * 0.0174532925199433
    twi = Ln((Raster(out('facc')) + 1.0) * 30.0 / Tan(Con(srad < 0.001, 0.001, srad)))
    twi.save(out('twi'))
    step('twi')
if not arcpy.Exists(out('relief')):
    FocalStatistics(dem, NbrRectangle(3, 3, 'CELL'), 'RANGE').save(out('relief'))
    step('relief')
if not arcpy.Exists(out('relief5')):
    FocalStatistics(dem, NbrRectangle(5, 5, 'CELL'), 'RANGE').save(out('relief5'))
    step('relief5')

print('DONE %.1fs' % (time.time() - t0))

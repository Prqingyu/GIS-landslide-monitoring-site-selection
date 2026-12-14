# -*- coding: utf-8 -*-
"""共用工具：栅格 <-> numpy（中文路径经 ASCII 中转），栅格重采样对齐。"""
import arcpy, os, hashlib
import numpy as np

TMP = r'C:\giswork'
if not os.path.isdir(TMP):
    os.makedirs(TMP)


def np_read(path, nodata=-9999):
    """读取栅格为 numpy 数组。中文路径下 RasterToNumPyArray 会崩，先 CopyRaster 到 ASCII 目录。"""
    if not os.path.isabs(path):
        path = os.path.abspath(path)
    try:
        mt = os.path.getmtime(path)
    except Exception:
        mt = 0
    key = hashlib.md5(path + str(mt)).hexdigest()[:12]
    tif = os.path.join(TMP, 'r_%s.tif' % key)
    if not arcpy.Exists(tif):
        arcpy.CopyRaster_management(path, tif)
    return arcpy.RasterToNumPyArray(tif, nodata_to_value=nodata)


def np_write(arr, ref, out_path):
    """按参考栅格的网格写入 numpy 数组（先写 ASCII 临时文件再复制到目标）。"""
    d = arcpy.Describe(ref)
    ext = d.extent
    cs = d.meanCellWidth
    arr = np.asarray(arr)
    tmp = os.path.join(TMP, 'w_%s.tif' % hashlib.md5(str(np.random.rand()).encode()).hexdigest()[:12])
    ras = arcpy.NumPyArrayToRaster(arr, arcpy.Point(ext.XMin, ext.YMin), cs, cs, -9999)
    ras.save(tmp)
    if arcpy.Exists(out_path):
        arcpy.Delete_management(out_path)
    arcpy.CopyRaster_management(tmp, out_path)
    arcpy.Delete_management(tmp)
    return out_path


def flat(arr, nodata=-9999):
    return arr[arr > nodata]


def pct(arr, qs=(5, 25, 50, 75, 95, 99)):
    return np.percentile(flat(arr), qs)

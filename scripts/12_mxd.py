# -*- coding: utf-8 -*-
"""12 生成 ArcMap 工程：把分析成果组织到一个 mxd（相对路径），供小组在 ArcMap 中查看/继续编辑。"""
import arcpy, os, shutil

base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
rast = os.path.join(base, 'data', 'work', 'rasters')
res = os.path.join(base, u'\u6210\u679c'.encode('mbcs'))          # 成果
if not os.path.isdir(res):
    os.makedirs(res)
tpl = r'D:\ARCGIS\Desktop10.8\MapTemplates\Standard Page Sizes\ISO (A) Page Sizes\ISO A4 Landscape.mxd'
mxd_path = os.path.join(res, u'\u6ed1\u5761\u76d1\u6d4b\u4f18\u5148\u533a.mxd'.encode('mbcs'))
if os.path.exists(mxd_path):
    os.remove(mxd_path)
shutil.copy(tpl, mxd_path)

mxd = arcpy.mapping.MapDocument(mxd_path)
df = arcpy.mapping.ListDataFrames(mxd)[0]
df.name = 'study_area'
df.extent = arcpy.Describe(os.path.join(gdb, 'dem30')).extent

LAYERS = [
    ('GNSS points', os.path.join(gdb, 'gnss_pts'), 0),
    ('Slope unit boundary', os.path.join(gdb, 'units_line'), 0),
    ('Runout zone S2', os.path.join(rast, 'runout_S2.tif'), 65),
    ('Susceptibility S', os.path.join(rast, 'S_unit.tif'), 45),
    ('Hillshade', os.path.join(gdb, 'hillshd'), 35),
    ('DEM 30m', os.path.join(gdb, 'dem30'), 0),
]
for name, path, trans in LAYERS:
    if not arcpy.Exists(path):
        print 'MISSING', path
        continue
    lyr = arcpy.mapping.Layer(path)
    lyr.name = name
    arcpy.mapping.AddLayer(df, lyr, 'BOTTOM')
    arcpy.mapping.ListLayers(mxd, name, df)[0].transparency = trans

mxd.relativePaths = True
mxd.save()
print 'saved ok'
for l in arcpy.mapping.ListLayers(mxd):
    print '  %-22s broken=%s' % (l.name, l.isBroken)

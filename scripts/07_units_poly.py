# -*- coding: utf-8 -*-
"""07 单元面化与属性挂接：units.tif -> slope_units 面，挂 S 与暴露量，生成 display 用线层。"""
import arcpy, os, csv
base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
rast = os.path.join(base, 'data', 'work', 'rasters')
outdir = os.path.join(base, 'data', 'out')
arcpy.env.overwriteOutput = True
arcpy.env.workspace = gdb
arcpy.env.snapRaster = os.path.join(gdb, 'dem30')

fc = os.path.join(gdb, 'slope_units')
if not arcpy.Exists(fc):
    tmp = os.path.join(gdb, 'units_poly_raw')
    arcpy.RasterToPolygon_conversion(os.path.join(rast, 'units.tif'), tmp, 'NO_SIMPLIFY', 'VALUE')
    # 去掉背景（0）
    arcpy.MakeFeatureLayer_management(tmp, 'lyr_tmp', 'gridcode > 0')
    arcpy.CopyFeatures_management('lyr_tmp', fc)
    print 'polygons', int(arcpy.GetCount_management(fc).getOutput(0))
else:
    print 'exists', int(arcpy.GetCount_management(fc).getOutput(0))

fields = [('uid', 'LONG'), ('area_km2', 'DOUBLE'), ('S', 'DOUBLE'),
          ('exp_S1', 'DOUBLE'), ('exp_S2', 'DOUBLE'), ('exp_S3', 'DOUBLE'),
          ('slope_m', 'DOUBLE'), ('relief_m', 'DOUBLE'), ('steep_f', 'DOUBLE')]
have = set(f.name for f in arcpy.ListFields(fc))
for n, t in fields:
    if n not in have:
        arcpy.AddField_management(fc, n, t)

sus = {int(r['uid']): r for r in csv.DictReader(open(os.path.join(outdir, 'suscept.csv')))}
run = {int(r['uid']): r for r in csv.DictReader(open(os.path.join(outdir, 'runout.csv')))}

cur = arcpy.UpdateCursor(fc)
cnt = 0
for row in cur:
    uid = int(row.getValue('gridcode'))
    row.setValue('uid', uid)
    s = sus.get(uid)
    if s:
        row.setValue('area_km2', float(s['area_km2']))
        row.setValue('S', float(s['S']))
        row.setValue('slope_m', float(s['slope_mean']))
        row.setValue('relief_m', float(s['relief5_mean']))
        row.setValue('steep_f', float(s['steep_frac']))
    r = run.get(uid)
    if r:
        row.setValue('exp_S1', float(r['exp_S1_ha']))
        row.setValue('exp_S2', float(r['exp_S2_ha']))
        row.setValue('exp_S3', float(r['exp_S3_ha']))
    cur.updateRow(row)
    cnt += 1
del cur
print 'updated', cnt

line = os.path.join(gdb, 'units_line')
if not arcpy.Exists(line):
    arcpy.PolygonToLine_management(fc, line)
    print 'line ok'
print 'DONE'

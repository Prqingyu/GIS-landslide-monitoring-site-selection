# -*- coding: utf-8 -*-
"""用 3D Analyst 的 Skyline 复核脚本算出的最大遮挡角。"""
import arcpy, os, csv

base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
outdir = os.path.join(base, 'data', 'out')
arcpy.env.overwriteOutput = True
arcpy.CheckOutExtension('3D')

rows = list(csv.DictReader(open(os.path.join(outdir, 'gnss.csv'))))
sr = arcpy.Describe(os.path.join(gdb, 'dem30')).spatialReference

fcz = os.path.join(gdb, 'gnss_z')
if arcpy.Exists(fcz):
    arcpy.Delete_management(fcz)
arcpy.CreateFeatureclass_management(gdb, 'gnss_z', 'POINT', '', 'DISABLED', 'ENABLED', sr)
arcpy.AddField_management(fcz, 'uid', 'LONG')
arcpy.AddField_management(fcz, 'band', 'TEXT', '', '', 8)
arcpy.AddField_management(fcz, 'elev', 'DOUBLE')
cur = arcpy.InsertCursor(fcz)
for r in rows:
    p = arcpy.Point(float(r['x']), float(r['y']), float(r['elev']) + 2.0)  # 观测高 2 m
    row = cur.newRow()
    row.shape = p
    row.setValue('uid', int(r['uid']))
    row.setValue('band', r['band'])
    row.setValue('elev', float(r['elev']))
    cur.insertRow(row)
del cur
print '3D points:', int(arcpy.GetCount_management(fcz).getOutput(0))

sky = os.path.join(gdb, 'skyline')
if arcpy.Exists(sky):
    arcpy.Delete_management(sky)
arcpy.Skyline_3d(fcz, sky, os.path.join(gdb, 'dem30'), None, None, None, None,
                 None, None, None, '600 Meters')
print 'skyline features:', int(arcpy.GetCount_management(sky).getOutput(0))
print 'fields:', [f.name for f in arcpy.ListFields(sky)]

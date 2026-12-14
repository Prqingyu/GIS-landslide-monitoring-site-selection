# -*- coding: utf-8 -*-
"""01 ????????????????? CGCS2000 3??? 38 ???CM 114E???30 m ???????????????????opernicus DEM / WorldCover ??WGS84??? CGCS2000 ?????????????????      ?????CGCS2000 ?????efineProjection ??????????????????????"""
import arcpy, os, sys, time

t0 = time.time()
arcpy.env.overwriteOutput = True
base = os.path.abspath('.')
raw = os.path.join(base, 'data', 'raw')
work = os.path.join(base, 'data', 'work')
gdb = os.path.join(work, 'hys.gdb')
if not arcpy.Exists(gdb):
    arcpy.CreateFileGDB_management(work, 'hys.gdb')
arcpy.env.workspace = gdb
arcpy.env.scratchWorkspace = gdb

SR = arcpy.SpatialReference(4526)
IN_SR = arcpy.SpatialReference(4490)
print('SR: %s  CM=%s' % (SR.name, SR.centralMeridian))

# 研究区：以黄杨山为中心 5' x 5'（约 8.5 km x 9.3 km）
W, S, E, N = 113.2333333, 22.1833333, 113.3166667, 22.2666667
rect = '%f %f %f %f' % (W, S, E, N)
print('study rect(WGS84):', rect)

dem_ll = os.path.join(gdb, 'dem_ll')
wc_ll = os.path.join(gdb, 'wc_ll')
if not arcpy.Exists(dem_ll):
    arcpy.Clip_management(os.path.join(raw, 'CopDem_N22E113.tif'), rect, dem_ll, '', 'ClippingGeometry')
    print('clipped dem %.1fs' % (time.time() - t0))
if not arcpy.Exists(wc_ll):
    arcpy.Clip_management(os.path.join(raw, 'WorldCover_N21E111.tif'), rect, wc_ll, '', 'ClippingGeometry')
    print('clipped worldcover %.1fs' % (time.time() - t0))
for p in (dem_ll, wc_ll):
    if arcpy.Describe(p).spatialReference.factoryCode != 4490:
        arcpy.DefineProjection_management(p, IN_SR)
        print('redefined %s' % os.path.basename(p))

dem = os.path.join(gdb, 'dem30')
if not arcpy.Exists(dem):
    arcpy.ProjectRaster_management(dem_ll, dem, SR, 'BILINEAR', '30')
    print('projected dem %.1fs' % (time.time() - t0))

arcpy.env.snapRaster = dem
arcpy.env.cellSize = dem
wc = os.path.join(gdb, 'wc30')
if not arcpy.Exists(wc):
    arcpy.ProjectRaster_management(wc_ll, wc, SR, 'MAJORITY', '30')
    print('projected worldcover %.1fs' % (time.time() - t0))

products = [
    ('slope', lambda o: arcpy.Slope_3d(dem, o, 'DEGREE')),
    ('aspect', lambda o: arcpy.Aspect_3d(dem, o)),
    ('curv', lambda o: arcpy.Curvature_3d(dem, o)),
    ('curv_prof', lambda o: arcpy.Curvature_3d(dem, o, 1, 'PROFILE')),
    ('curv_plan', lambda o: arcpy.Curvature_3d(dem, o, 1, 'PLAN')),
    ('hillshd', lambda o: arcpy.sa.Hillshade(dem, 315, 45).save(o)),
]
for name, fn in products:
    out = os.path.join(gdb, name)
    if not arcpy.Exists(out):
        fn(out)
        print('made %s %.1fs' % (name, time.time() - t0))

for f in ['dem30', 'slope', 'wc30']:
    p = os.path.join(gdb, f)
    d = arcpy.Describe(p)
    print('%-8s %sx%s cell=%.2f' % (f, d.width, d.height, d.meanCellWidth))
    if f in ('dem30', 'slope'):
        for prop in ('MINIMUM', 'MAXIMUM', 'MEAN'):
            print('   %s=%s' % (prop, arcpy.GetRasterProperties_management(p, prop).getOutput(0)[:8]))
print('done %.1fs' % (time.time() - t0))


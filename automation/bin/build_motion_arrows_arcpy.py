# -*- coding: utf-8 -*-
"""ArcGIS 10.8 / Python 2.7: true direction-vector shapefile for 23 exposed units
and a clean arrow display shell project.

  * v2_motion_arrows.shp: 23 straight polylines from each exposed unit's
    source-cell centroid to its exposure-weighted reached-built-up centroid
    (true segment, EPSG:4526).  Fields: uid, e_ha, azimuth (deg clockwise from
    north), len_m (true centroid distance), top5_e, nsrc (source cells), nbuilt
    (reached built-up cells).
  * v2_motion_layer_arrows.mxd: blank shell for CUA to add
    v2_motion_display_arrows.tif through the real Add Data dialog.

Run from the repository root:
  C:\Python27\ArcGIS10.8\python.exe automation\bin\build_motion_arrows_arcpy.py
"""
from __future__ import unicode_literals
import csv
import io
import os

import arcpy

BASE = os.path.abspath('.')
MOTION = os.path.join(BASE, 'layers', 'motion')
SHP = os.path.join(MOTION, 'v2_motion_arrows.shp')
ARROWS_CSV = os.path.join(MOTION, 'motion_direction_arrows.csv')
DISPLAY = os.path.join(MOTION, 'v2_motion_display_arrows.tif')
TEMPLATE = os.path.join(BASE, '成果', '滑坡监测优先区.mxd')
MXD_OUT = os.path.join(MOTION, 'v2_motion_layer_arrows.mxd')


def main():
    if not os.path.isfile(ARROWS_CSV):
        raise RuntimeError('run build_motion_arrows.py first: missing ' + ARROWS_CSV)
    if not os.path.isfile(DISPLAY):
        raise RuntimeError('run build_motion_arrows.py first: missing ' + DISPLAY)
    arcpy.env.overwriteOutput = True
    rows = []
    with io.open(ARROWS_CSV, 'r', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            rows.append(row)
    if len(rows) != 23:
        raise RuntimeError('expected 23 exposed-unit arrows, got %d' % len(rows))
    sr = arcpy.SpatialReference(4526)
    if arcpy.Exists(SHP):
        arcpy.Delete_management(SHP)
    arcpy.CreateFeatureclass_management(MOTION, 'v2_motion_arrows.shp', 'POLYLINE', spatial_reference=sr)
    for name, ftype in [('uid', 'LONG'), ('e_ha', 'DOUBLE'), ('azimuth', 'DOUBLE'),
                        ('len_m', 'DOUBLE'), ('top5_e', 'SHORT'), ('nsrc', 'LONG'), ('nbuilt', 'LONG')]:
        arcpy.AddField_management(SHP, name, ftype)
    fields = ['uid', 'e_ha', 'azimuth', 'len_m', 'top5_e', 'nsrc', 'nbuilt', 'SHAPE@']
    with arcpy.da.InsertCursor(SHP, fields) as cur:
        for a in rows:
            p0 = arcpy.Point(float(a['source_east_m']), float(a['source_north_m']))
            p1 = arcpy.Point(float(a['exposed_east_m']), float(a['exposed_north_m']))
            geom = arcpy.Polyline(arcpy.Array([p0, p1]), sr)
            cur.insertRow([int(a['uid']), float(a['e_ha']), float(a['azimuth_deg_clockwise_from_north']),
                           float(a['source_to_exposed_m']), int(a['is_top5_e']),
                           int(a['n_source_cells']), int(a['n_exposed_built_cells']), geom])
    n = int(arcpy.GetCount_management(SHP).getOutput(0))
    if n != 23:
        raise RuntimeError('arrow shapefile has %d features (expected 23)' % n)
    print('arrow shapefile written: %d polylines; fields %s' % (n, [str(f.name) for f in arcpy.ListFields(SHP)]))

    mxd = arcpy.mapping.MapDocument(TEMPLATE)
    df = arcpy.mapping.ListDataFrames(mxd)[0]
    for layer in list(arcpy.mapping.ListLayers(mxd, '', df)):
        arcpy.mapping.RemoveLayer(df, layer)
    try:
        mxd.relativePaths = True
    except Exception as exc:
        print('relativePaths warning:', exc)
    if os.path.isfile(MXD_OUT):
        os.remove(MXD_OUT)
    mxd.saveACopy(MXD_OUT)
    print('blank motion-arrows mxd shell saved:', MXD_OUT)
    del mxd


if __name__ == '__main__':
    main()

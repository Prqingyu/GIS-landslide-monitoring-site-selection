# -*- coding: utf-8 -*-
"""ArcGIS 10.8 / Python 2.7 companion for the Stage-3 composite risk layer.

  * dissolve slope_units to 439 multipart polygons and write the Stage-3
    integrated risk attributes from composite_unit_attributes.csv;
  * define EPSG:4526 explicitly;
  * save a clean ArcMap shell layers/composite/v2_composite_layer.mxd which the
    CUA scenario then completes through the real Add Data dialog.

Stage boundary: composite unit-level risk score only; no GNSS usable area.
Run from repository root:
  C:\Python27\ArcGIS10.8\python.exe automation\bin\build_composite_arcpy.py
"""
from __future__ import unicode_literals
import csv
import io
import os

import arcpy

BASE = os.path.abspath('.')
COMP = os.path.join(BASE, 'layers', 'composite')
GDB = os.path.join(BASE, 'data', 'work', 'hys.gdb')
SHP = os.path.join(COMP, 'v2_composite_units.shp')
TEMPLATE = os.path.join(BASE, '成果', '滑坡监测优先区.mxd')
MXD_OUT = os.path.join(COMP, 'v2_composite_layer.mxd')
ATTRS = os.path.join(COMP, 'composite_unit_attributes.csv')
DISPLAY = os.path.join(COMP, 'v2_composite_display.tif')


def main():
    if not os.path.isfile(ATTRS):
        raise RuntimeError('run build_composite_stage3.py first: missing ' + ATTRS)
    if not os.path.isfile(DISPLAY):
        raise RuntimeError('run build_composite_stage3.py first: missing ' + DISPLAY)
    arcpy.env.overwriteOutput = True
    attrs = {}
    with io.open(ATTRS, 'r', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            attrs[int(row['uid'])] = row
    if len(attrs) != 439:
        raise RuntimeError('expected 439 composite uid rows, got %d' % len(attrs))

    if arcpy.Exists(SHP):
        arcpy.Delete_management(SHP)
    arcpy.Dissolve_management(os.path.join(GDB, 'slope_units'), SHP, 'uid', '', 'MULTI_PART')
    n_units = int(arcpy.GetCount_management(SHP).getOutput(0))
    if n_units != 439:
        raise RuntimeError('dissolve produced %d features (expected 439)' % n_units)
    arcpy.DefineProjection_management(SHP, arcpy.SpatialReference(4526))

    field_defs = [('area_km2', 'DOUBLE'), ('s_combo', 'DOUBLE'), ('s_norm', 'DOUBLE'),
                  ('e_ha', 'DOUBLE'), ('e_norm', 'DOUBLE'), ('risk_R', 'DOUBLE'),
                  ('risk_score', 'DOUBLE'), ('rank_R', 'LONG'), ('prio_rank', 'LONG'),
                  ('top5', 'SHORT')]
    existing = set([str(f.name).lower() for f in arcpy.ListFields(SHP)])
    for name, ftype in field_defs:
        if name.lower() not in existing:
            arcpy.AddField_management(SHP, name, ftype)
    fields = ['uid', 'area_km2', 's_combo', 's_norm', 'e_ha', 'e_norm', 'risk_R',
              'risk_score', 'rank_R', 'prio_rank', 'top5']
    seen = 0
    with arcpy.da.UpdateCursor(SHP, fields) as cur:
        for row in cur:
            uid = int(row[0])
            a = attrs.get(uid)
            if a is None:
                raise RuntimeError('uid %s has no stage-3 composite attributes' % uid)
            row[1] = float(a['area_km2'])
            row[2] = float(a['s_combo'])
            row[3] = float(a['s_norm'])
            row[4] = float(a['e_ha'])
            row[5] = float(a['e_norm'])
            row[6] = float(a['risk_R'])
            row[7] = float(a['risk_score'])
            row[8] = int(a['rank_R'])
            row[9] = int(a['priority_rank'])
            row[10] = int(a['top5'])
            cur.updateRow(row)
            seen += 1
    if seen != 439:
        raise RuntimeError('updated %d rows (expected 439)' % seen)
    print('composite shapefile written: %d features; fields %s' % (seen, [str(f.name) for f in arcpy.ListFields(SHP)]))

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
    print('blank composite mxd shell saved:', MXD_OUT)
    del mxd


if __name__ == '__main__':
    main()

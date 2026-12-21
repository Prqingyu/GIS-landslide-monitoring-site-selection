# -*- coding: utf-8 -*-
"""ArcGIS 10.8 / Python 2.7 companion for the stage-2 physical motion layer.

  * dissolve the original slope_units to one multipart polygon per uid (439)
    and write only motion/exposure attributes (no S, no composite R);
  * define EPSG:4526 explicitly (source gdb has Unknown SR);
  * save a clean ArcMap shell to layers/motion/v2_motion_layer.mxd.  The staged
    CUA run then adds v2_motion_display.tif via the real Add Data dialog so the
    embedded ColorMap is honoured.

Run from the repository root:
  C:\Python27\ArcGIS10.8\python.exe automation\bin\build_motion_arcpy.py
"""
from __future__ import unicode_literals
import csv
import io
import os

import arcpy

BASE = os.path.abspath('.')
MOTION = os.path.join(BASE, 'layers', 'motion')
GDB = os.path.join(BASE, 'data', 'work', 'hys.gdb')
SHP = os.path.join(MOTION, 'v2_motion_units.shp')
TEMPLATE = os.path.join(BASE, '成果', '滑坡监测优先区.mxd')
MXD_OUT = os.path.join(MOTION, 'v2_motion_layer.mxd')
ATTRS = os.path.join(MOTION, 'motion_unit_attributes.csv')
DISPLAY = os.path.join(MOTION, 'v2_motion_display.tif')


def main():
    if not os.path.isfile(ATTRS):
        raise RuntimeError('run build_motion_stage2.py first: missing ' + ATTRS)
    if not os.path.isfile(DISPLAY):
        raise RuntimeError('run build_motion_stage2.py first: missing ' + DISPLAY)
    arcpy.env.overwriteOutput = True
    attrs = {}
    with io.open(ATTRS, 'r', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            attrs[int(row['uid'])] = row
    if len(attrs) != 439:
        raise RuntimeError('expected 439 motion uid rows, got %d' % len(attrs))

    if arcpy.Exists(SHP):
        arcpy.Delete_management(SHP)
    arcpy.Dissolve_management(os.path.join(GDB, 'slope_units'), SHP, 'uid', '', 'MULTI_PART')
    n_units = int(arcpy.GetCount_management(SHP).getOutput(0))
    if n_units != 439:
        raise RuntimeError('dissolve produced %d features (expected 439)' % n_units)
    arcpy.DefineProjection_management(SHP, arcpy.SpatialReference(4526))

    field_defs = [('e_ha', 'DOUBLE'), ('reach_cel', 'LONG'), ('reach_km2', 'DOUBLE'),
                  ('dmax_m', 'DOUBLE'), ('dmean_m', 'DOUBLE'), ('lowext_m', 'DOUBLE'),
                  ('states', 'LONG'), ('expanded', 'LONG'), ('area_km2', 'DOUBLE')]
    existing = set([str(f.name).lower() for f in arcpy.ListFields(SHP)])
    for name, ftype in field_defs:
        if name.lower() not in existing:
            arcpy.AddField_management(SHP, name, ftype)
    fields = ['uid', 'e_ha', 'reach_cel', 'reach_km2', 'dmax_m', 'dmean_m',
              'lowext_m', 'states', 'expanded', 'area_km2']
    seen = 0
    with arcpy.da.UpdateCursor(SHP, fields) as cur:
        for row in cur:
            uid = int(row[0])
            a = attrs.get(uid)
            if a is None:
                raise RuntimeError('uid %s has no stage-2 motion attributes' % uid)
            row[1] = float(a['e_ha'])
            row[2] = int(a['reach_cells'])
            row[3] = float(a['reach_km2'])
            row[4] = float(a['dmax_m'])
            row[5] = float(a['dmean_m'])
            row[6] = float(a['lowext_m'])
            row[7] = int(a['states'])
            row[8] = int(a['expanded'])
            row[9] = float(a['area_km2'])
            cur.updateRow(row)
            seen += 1
    if seen != 439:
        raise RuntimeError('updated %d rows (expected 439)' % seen)
    print('motion shapefile written: %d features; fields %s' % (seen, [str(f.name) for f in arcpy.ListFields(SHP)]))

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
    print('blank motion mxd shell saved:', MXD_OUT)
    del mxd


if __name__ == '__main__':
    main()

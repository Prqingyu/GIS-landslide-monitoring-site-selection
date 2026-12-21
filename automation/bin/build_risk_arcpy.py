# -*- coding: utf-8 -*-
"""ArcGIS 10.8 / Python 2.7 companion for the stage-1 risk layer.

  * dissolve the original 595 slope_units polygons to one multipart feature per
    uid (439) and write the v2 risk attributes to a shapefile;
  * save a clean ArcMap shell (the existing map layout with its original layers
    removed) to layers/risk/v2_risk_layer.mxd.  The staged CUA run then adds the
    display GeoTIFF through ArcMap's real Add Data dialog, so ArcMap recognises
    its embedded ColorMap and draws the continuous risk ramp; ArcPy's
    AddLayer alone would force the default blue stretch renderer instead.

Run from the repository root:
  C:\Python27\ArcGIS10.8\python.exe automation\bin\build_risk_arcpy.py
"""
from __future__ import unicode_literals
import csv
import io
import json
import os
import sys

import arcpy

BASE = os.path.abspath('.')
RISK = os.path.join(BASE, 'layers', 'risk')
GDB = os.path.join(BASE, 'data', 'work', 'hys.gdb')
SHP = os.path.join(RISK, 'v2_risk_units.shp')
TEMPLATE = os.path.join(BASE, '成果', '滑坡监测优先区.mxd')
MXD_OUT = os.path.join(RISK, 'v2_risk_layer.mxd')
ATTRS = os.path.join(RISK, 'risk_layer_attributes.csv')
DISPLAY = os.path.join(RISK, 'v2_risk_display.tif')


def main():
    if not os.path.isfile(ATTRS):
        raise RuntimeError('run build_risk_stage1.py first: missing ' + ATTRS)
    if not os.path.isfile(DISPLAY):
        raise RuntimeError('run build_risk_stage1.py first: missing ' + DISPLAY)
    arcpy.env.overwriteOutput = True
    attrs = {}
    with io.open(ATTRS, 'r', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            attrs[int(row['uid'])] = row
    if len(attrs) != 439:
        raise RuntimeError('expected 439 uid rows, got %d' % len(attrs))

    if arcpy.Exists(SHP):
        arcpy.Delete_management(SHP)
    arcpy.Dissolve_management(os.path.join(GDB, 'slope_units'), SHP, 'uid', '', 'MULTI_PART')
    n_units = int(arcpy.GetCount_management(SHP).getOutput(0))
    if n_units != 439:
        raise RuntimeError('dissolve produced %d features (expected 439)' % n_units)
    # The v1 source slope_units feature class in hys.gdb has an unknown spatial
    # reference (data audit 2026-12-20).  Define the study grid CRS explicitly on
    # the derived shapefile so .prj exists and overlays with the RGB GeoTIFF
    # (EPSG:4526, CGCS2000 / 3-degree GK zone 38) are unambiguous.
    arcpy.DefineProjection_management(SHP, arcpy.SpatialReference(4526))

    field_defs = [('s_ahp', 'DOUBLE'), ('s_critic', 'DOUBLE'), ('s_combo', 'DOUBLE'),
                  ('s_norm', 'DOUBLE'), ('s_class', 'SHORT'), ('rank_s', 'LONG'),
                  ('area_km2', 'DOUBLE')]
    existing = set([str(f.name).lower() for f in arcpy.ListFields(SHP)])
    for name, ftype in field_defs:
        if name.lower() not in existing:
            arcpy.AddField_management(SHP, name, ftype)
    fields = ['uid', 's_ahp', 's_critic', 's_combo', 's_norm', 's_class', 'rank_s', 'area_km2']
    seen = 0
    with arcpy.da.UpdateCursor(SHP, fields) as cur:
        for row in cur:
            uid = int(row[0])
            a = attrs.get(uid)
            if a is None:
                raise RuntimeError('uid %s has no v2 risk attributes' % uid)
            row[1] = float(a['s_ahp'])
            row[2] = float(a['s_critic'])
            row[3] = float(a['s_combo'])
            row[4] = float(a['s_norm'])
            row[5] = int(round(float(a['s_class'])))
            row[6] = int(a['rank_s'])
            row[7] = float(a['area_km2'])
            cur.updateRow(row)
            seen += 1
    if seen != 439:
        raise RuntimeError('updated %d rows (expected 439)' % seen)
    print('shapefile written: %d features; fields %s' % (seen, [str(f.name) for f in arcpy.ListFields(SHP)]))

    # Build a clean shell from the existing map layout, stripping its original
    # layers. The desktop run adds the palette display raster via Add Data.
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
    print('blank mxd shell saved:', MXD_OUT)
    del mxd


if __name__ == '__main__':
    main()

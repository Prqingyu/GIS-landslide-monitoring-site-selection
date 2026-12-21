# -*- coding: utf-8 -*-
"""ArcGIS 10.8 / Python 2.7: GNSS usable-area vector layers + clean MXD shell.

  * v2_gnss_usable_cells.shp : 152 usable 30 m cells as square polygons
    (uid, zone_id, tier, occ_deg, slope_deg, db_m, dw_m, risk_sc, prio_rank)
  * v2_gnss_usable_zones.shp : 38 8-connected contiguous zones dissolved from
    the cells (zone_id, uid, tier, n_cells, area_ha, occ_min/mean/max,
    db_min, dw_min, risk_sc, prio_rank)
  * v2_gnss_recommended_points.shp : 5 screening points (one per top-5 unit)
    with uid, prio_rank, tier, occ_deg, slope_deg, db_m, dw_m, risk_sc.
  * v2_gnss_layer.mxd : blank shell for CUA to Add Data v2_gnss_display.tif.
All vector layers use EPSG:4526.  No approval/field compliance is implied.
"""
from __future__ import unicode_literals
import csv
import io
import os
import shutil

import arcpy

BASE = os.path.abspath('.')
GNSS = os.path.join(BASE, 'layers', 'gnss')
CELLS_CSV = os.path.join(GNSS, 'gnss_zone_cells.csv')
ZONES_CSV = os.path.join(GNSS, 'gnss_usable_zones.csv')
REC_CSV = os.path.join(GNSS, 'gnss_recommended_points.csv')
CELLS_SHP = os.path.join(GNSS, 'v2_gnss_usable_cells.shp')
ZONES_SHP = os.path.join(GNSS, 'v2_gnss_usable_zones.shp')
REC_SHP = os.path.join(GNSS, 'v2_gnss_recommended_points.shp')
DISPLAY = os.path.join(GNSS, 'v2_gnss_display.tif')
TEMPLATE = os.path.join(BASE, '成果', '滑坡监测优先区.mxd')
MXD_OUT = os.path.join(GNSS, 'v2_gnss_layer.mxd')


def read_csv(path):
    # Python 2.7 csv needs byte strings; decode each cell explicitly so the
    # Chinese note column in gnss_recommended_points.csv is handled safely.
    with open(path, 'rb') as f:
        r = csv.reader(f)
        rows = [[c.decode('utf-8') for c in row] for row in r]
    header = rows[0]
    return [dict(zip(header, row)) for row in rows[1:]]


def add_fields(shp, defs):
    existing = set([str(f.name).lower() for f in arcpy.ListFields(shp)])
    for name, ftype in defs:
        if name.lower() not in existing:
            arcpy.AddField_management(shp, name, ftype)


def main():
    for p in (CELLS_CSV, ZONES_CSV, REC_CSV, DISPLAY):
        if not os.path.isfile(p):
            raise RuntimeError('run build_gnss_stage4.py first: missing ' + p)
    arcpy.env.overwriteOutput = True
    sr = arcpy.SpatialReference(4526)
    cells = read_csv(CELLS_CSV)
    zones = read_csv(ZONES_CSV)
    recs = read_csv(REC_CSV)
    if len(cells) != 152 or len(zones) != 38 or len(recs) != 5:
        raise RuntimeError('unexpected row counts cells=%d zones=%d recs=%d' % (len(cells), len(zones), len(recs)))

    # Usable cells as 30 m square polygons.
    if arcpy.Exists(CELLS_SHP):
        arcpy.Delete_management(CELLS_SHP)
    arcpy.CreateFeatureclass_management(GNSS, 'v2_gnss_usable_cells.shp', 'POLYGON', spatial_reference=sr)
    add_fields(CELLS_SHP, [('zone_id', 'LONG'), ('uid', 'LONG'), ('tier', 'SHORT'), ('occ_deg', 'DOUBLE'),
                           ('slope_deg', 'DOUBLE'), ('db_m', 'DOUBLE'), ('dw_m', 'DOUBLE'),
                           ('risk_sc', 'DOUBLE'), ('prio_rank', 'LONG')])
    fields = ['zone_id', 'uid', 'tier', 'occ_deg', 'slope_deg', 'db_m', 'dw_m', 'risk_sc', 'prio_rank', 'SHAPE@']
    with arcpy.da.InsertCursor(CELLS_SHP, fields) as cur:
        for a in cells:
            x, y = float(a['x']), float(a['y'])
            ring = arcpy.Array([arcpy.Point(x - 15.0, y - 15.0), arcpy.Point(x + 15.0, y - 15.0),
                                arcpy.Point(x + 15.0, y + 15.0), arcpy.Point(x - 15.0, y + 15.0),
                                arcpy.Point(x - 15.0, y - 15.0)])
            geom = arcpy.Polygon(ring, sr)
            cur.insertRow([int(float(a['zone_id'])), int(float(a['uid'])), int(float(a['tier'])), float(a['occlusion_deg']),
                           float(a['slope_deg']), float(a['dist_built_m']), float(a['dist_water_m']),
                           float(a['risk_score']), int(float(a['priority_rank'])), geom])
    n = int(arcpy.GetCount_management(CELLS_SHP).getOutput(0))
    if n != 152:
        raise RuntimeError('usable cell polygons %d != 152' % n)
    print('usable cells shapefile:', n, 'polygons')

    # Dissolve cells by zone_id -> contiguous zone polygons.
    if arcpy.Exists(ZONES_SHP):
        arcpy.Delete_management(ZONES_SHP)
    arcpy.Dissolve_management(CELLS_SHP, ZONES_SHP, 'zone_id', '', 'MULTI_PART')
    add_fields(ZONES_SHP, [('uid', 'LONG'), ('tier', 'SHORT'), ('n_cells', 'LONG'), ('area_ha', 'DOUBLE'),
                           ('occ_min', 'DOUBLE'), ('occ_mean', 'DOUBLE'), ('occ_max', 'DOUBLE'),
                           ('db_min', 'DOUBLE'), ('dw_min', 'DOUBLE'), ('risk_sc', 'DOUBLE'), ('prio_rank', 'LONG')])
    zmap = {}
    for z in zones:
        zmap[int(float(z['zone_id']))] = z
    zfields = ['zone_id', 'uid', 'tier', 'n_cells', 'area_ha', 'occ_min', 'occ_mean', 'occ_max',
               'db_min', 'dw_min', 'risk_sc', 'prio_rank']
    seen = 0
    with arcpy.da.UpdateCursor(ZONES_SHP, zfields) as cur:
        for row in cur:
            z = zmap.get(int(row[0]))
            if z is None:
                raise RuntimeError('zone_id %s not in zones CSV' % row[0])
            row[1] = int(float(z['uid'])); row[2] = int(float(z['tier'])); row[3] = int(float(z['n_cells']))
            row[4] = float(z['area_ha']); row[5] = float(z['occ_min']); row[6] = float(z['occ_mean'])
            row[7] = float(z['occ_max']); row[8] = float(z['dist_built_min']); row[9] = float(z['dist_water_min'])
            row[10] = float(z['risk_score']); row[11] = int(float(z['priority_rank']))
            cur.updateRow(row)
            seen += 1
    if seen != 38:
        raise RuntimeError('zones updated %d != 38' % seen)
    print('usable zones shapefile: 38 dissolved zone polygons')

    # Recommended screening points.
    if arcpy.Exists(REC_SHP):
        arcpy.Delete_management(REC_SHP)
    arcpy.CreateFeatureclass_management(GNSS, 'v2_gnss_recommended_points.shp', 'POINT', spatial_reference=sr)
    add_fields(REC_SHP, [('uid', 'LONG'), ('prio_rank', 'LONG'), ('tier', 'SHORT'), ('occ_deg', 'DOUBLE'),
                         ('slope_deg', 'DOUBLE'), ('db_m', 'DOUBLE'), ('dw_m', 'DOUBLE'), ('risk_sc', 'DOUBLE')])
    rfields = ['uid', 'prio_rank', 'tier', 'occ_deg', 'slope_deg', 'db_m', 'dw_m', 'risk_sc', 'SHAPE@']
    with arcpy.da.InsertCursor(REC_SHP, rfields) as cur:
        for a in recs:
            geom = arcpy.PointGeometry(arcpy.Point(float(a['x']), float(a['y'])), sr)
            cur.insertRow([int(float(a['uid'])), int(float(a['priority_rank'])), int(float(a['tier'])), float(a['occlusion_deg']),
                           float(a['slope_deg']), float(a['dist_built_m']), float(a['dist_water_m']),
                           float(a['risk_score']), geom])
    print('recommended points shapefile: 5 points')

    # Blank shell for CUA Add Data.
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
    print('blank GNSS mxd shell saved:', MXD_OUT)
    del mxd


if __name__ == '__main__':
    main()

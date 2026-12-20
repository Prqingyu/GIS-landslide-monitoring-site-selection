# -*- coding: utf-8 -*-
"""Quick QA probe: polygon intersection areas with the target rectangle; list clipped faults."""
import arcpy
import io
import os
import sys
import json

WORK = r'C:\giswork\v2geo\work'
OUT = r'C:\giswork\v2geo\out'
W, S, E, N = 113.2333333, 22.1833333, 113.3166667, 22.2666667


def u8(x):
    if isinstance(x, unicode):
        return x.encode('utf-8')
    return x


def main():
    arcpy.env.overwriteOutput = True
    units = arcpy.Raster(os.path.join(WORK, 'units.tif'))
    e = units.extent
    sr = arcpy.SpatialReference(4526)
    arr = arcpy.Array([arcpy.Point(e.XMin, e.YMin), arcpy.Point(e.XMin, e.YMax),
                       arcpy.Point(e.XMax, e.YMax), arcpy.Point(e.XMax, e.YMin),
                       arcpy.Point(e.XMin, e.YMin)])
    rect = arcpy.Polygon(arr, sr)
    print('target rectangle area m2=%.1f' % rect.area)
    fc = os.path.join(WORK, 'geo3al_local_4526.shp')
    fields = ['SRC_ID', 'TYPE_TXT', 'GLG_TXT', 'GEN_GLG', 'RAW_CODE', 'GRP_CODE', 'SHAPE@']
    with arcpy.da.SearchCursor(fc, fields) as cur:
        for row in cur:
            shp = row[-1]
            try:
                inter = shp.intersect(rect, 4)
                ia = inter.area if inter is not None else 0.0
            except Exception as ex:
                ia = -1.0
                print('  intersect error', ex)
            print('lith src=%s TYPE=%r GLG=%r GEN=%r raw=%s grp=%s fc_area_m2=%.1f intersect_area_m2=%.1f' %
                  (row[0], u8(row[1]), u8(row[2]), u8(row[3]),
                   row[4], row[5], shp.area, ia))

    fc2 = os.path.join(OUT, 'fault_lines.shp')
    print('--- fault_lines.shp ---')
    n = 0
    with arcpy.da.SearchCursor(fc2, ['SRC_ID', 'NAME_CH', 'NAME_EN', 'FEAT_EN', 'AGE', 'REF_SRC', 'SHAPE@']) as cur:
        for row in cur:
            n += 1
            shp = row[-1]
            print('%2d src=%s NAME_CH=%s | NAME_EN=%s | FEAT=%s | AGE=%s | REF=%s | len_m=%.0f' %
                  (n, row[0], u8(row[1]), u8(row[2]), u8(row[3]), u8(row[4]), u8(row[5]), shp.length))


if __name__ == '__main__':
    main()

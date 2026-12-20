# -*- coding: utf-8 -*-
"""03_verify_arcpy.py  (ArcGIS 10.8 / Python 2.7)

Independently re-open the delivered rasters in C:\\giswork\\v2geo\\out with
ArcPy and record CRS, NoData, extent, pixel type and size.  Writes
out/qa_arcpy.json (copied to _work/v2/geo/qa_arcpy.json by run_all.ps1).
"""
import arcpy
import io
import json
import os
import sys

ROOT = r'C:\giswork\v2geo'
OUT = os.path.join(ROOT, 'out')
WORK = os.path.join(ROOT, 'work')


def rinfo(p):
    r = arcpy.Raster(p)
    e = r.extent
    d = arcpy.Describe(p)
    try:
        pt = d.pixelType
    except Exception:
        pt = None
    try:
        srname = r.spatialReference.name
        code = r.spatialReference.factoryCode
    except Exception:
        srname = None
        code = None
    return {
        'width': int(r.width), 'height': int(r.height),
        'cell_size_x': float(r.meanCellWidth), 'cell_size_y': float(r.meanCellHeight),
        'extent_xmin': float(e.XMin), 'extent_ymin': float(e.YMin),
        'extent_xmax': float(e.XMax), 'extent_ymax': float(e.YMax),
        'spatial_reference': srname, 'epsg': code,
        'no_data_value': float(r.noDataValue) if r.noDataValue is not None else None,
        'pixel_type': pt, 'band_count': int(r.bandCount)
    }


def main():
    arcpy.env.overwriteOutput = True
    out = {}
    files = ['lith_raw.tif', 'lith_group.tif', 'dist_fault_m.tif']
    u = rinfo(os.path.join(WORK, 'units.tif'))
    out['units_reference'] = u
    for f in files:
        info = rinfo(os.path.join(OUT, f))
        e = info
        info['extent_equals_units'] = bool(
            abs(e['extent_xmin'] - u['extent_xmin']) < 1e-6 and
            abs(e['extent_ymin'] - u['extent_ymin']) < 1e-6 and
            abs(e['extent_xmax'] - u['extent_xmax']) < 1e-6 and
            abs(e['extent_ymax'] - u['extent_ymax']) < 1e-6)
        info['size_equals_units'] = bool(e['width'] == u['width'] and e['height'] == u['height'])
        out[f] = info
    shp = os.path.join(OUT, 'fault_lines.shp')
    d = arcpy.Describe(shp)
    e = d.extent
    out['fault_lines.shp'] = {
        'shape_type': d.shapeType, 'spatial_reference': d.spatialReference.name,
        'epsg': d.spatialReference.factoryCode, 'feature_count': int(arcpy.GetCount_management(shp).getOutput(0)),
        'extent_xmin': float(e.XMin), 'extent_ymin': float(e.YMin),
        'extent_xmax': float(e.XMax), 'extent_ymax': float(e.YMax),
        'fields': [f.name for f in arcpy.ListFields(shp)]
    }
    # attribute spot-check via SearchCursor
    names = []
    with arcpy.da.SearchCursor(shp, ['SRC_ID', 'NAME_CH', 'NAME_EN', 'FEAT_EN', 'AGE']) as cur:
        for row in cur:
            names.append([int(row[0]), row[1], row[2], row[3], row[4]])
    out['fault_lines_attributes'] = names
    out['all_expected_good'] = bool(
        all(out[f]['extent_equals_units'] and out[f]['size_equals_units'] and
            out[f]['epsg'] == 4526 and out[f]['band_count'] == 1
            for f in files) and
        out['fault_lines.shp']['epsg'] == 4526 and
        all(abs(out[f]['no_data_value'] - (-9999.0)) < 1e-3 for f in files)
    )
    p = os.path.join(OUT, 'qa_arcpy.json')
    with io.open(p, 'w', encoding='utf-8') as fh:
        fh.write(unicode(json.dumps(out, ensure_ascii=False, indent=2)))
    print('wrote %s all_expected_good=%s' % (p, out['all_expected_good']))
    for f in files:
        print(f, 'size', out[f]['width'], out[f]['height'],
              'epsg', out[f]['epsg'], 'nodata', out[f]['no_data_value'],
              'pixel_type', out[f]['pixel_type'], 'extent_ok', out[f]['extent_equals_units'])
    print('fault_lines.shp', out['fault_lines.shp']['feature_count'], 'features; epsg',
          out['fault_lines.shp']['epsg'])
    if not out['all_expected_good']:
        sys.exit(1)


if __name__ == '__main__':
    main()

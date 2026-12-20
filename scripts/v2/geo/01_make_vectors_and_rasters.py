# -*- coding: utf-8 -*-
"""
01_make_vectors_and_rasters.py  (ArcGIS Desktop 10.8 / Python 2.7 / arcpy)

Build local geo3al lithology polygons and CN-faults (CAFD 2023, 1:4M) polylines
from the GMT files, project to CGCS2000 3-degree GK zone 38 (EPSG:4526), and
rasterize them on exactly the units.tif grid:

  out/lith_raw.tif          int32 raw classes (TYPE + GLG pair of geo3al)
  out/lith_group.tif        int32 engineering-geology group codes
  out/dist_fault_m.tif      float32 Euclidean distance (m) to fault lines
  out/fault_lines.shp       faults clipped to a 30 km buffer around the grid

All working data live under C:\\giswork\\v2geo (ASCII paths) because RasterToNumPyArray
is unstable on the Chinese repository path.  Inputs are staged there by 00_stage.ps1.

Notes
-----
* geo3al.gmt is distributed in WGS 84 by gmt-china.  For this local exercise its
  coordinates are labelled CGCS2000 geographic (EPSG:4490); the WGS84<->CGCS2000
  datum difference is at the sub-metre level and negligible against a 30 m grid
  (documented in the report).
* Fault distance is measured from cell centres to the nearest fault line using
  ArcGIS EuclideanDistance with the units.tif extent/snap raster.
"""
import arcpy
import io
import json
import os
import sys
import time
import traceback

ROOT = r'C:\giswork\v2geo'
SRC = os.path.join(ROOT, 'extract', 'geo3al_v040', 'china-geospatial-data-UTF8')
WORK = os.path.join(ROOT, 'work')
OUT = os.path.join(ROOT, 'out')

W, S, E, N = 113.2333333, 22.1833333, 113.3166667, 22.2666667
LITH_MARGIN = 0.10      # degrees, selection bbox for polygons
FAULT_MARGIN = 0.70     # degrees (~75 km), selection bbox for faults
BUFFER_M = 30000.0      # clip buffer for delivered fault_lines.shp
CELL = 30.0

# (TYPE, GLG) -> raw code; codes only describe source attributes, no reclass.
# Only the attribute pairs actually present in the source polygons selected
# around the sample are listed (i|JK, blank|Q, blank|H2O); unknown pairs -> 0.
RAW_ORDER = [(u'i', u'JK'), (u'', u'Q'), (u'', u'H2O')]
RAW_KEYS = dict(((t, g), i + 1) for i, (t, g) in enumerate(RAW_ORDER))


def parse_gmt(path):
    """Parse an OGR/GMT file into features: [{D:[...], rings:[[(x,y),...],...]}]."""
    feats = []
    cur = None
    f = io.open(path, 'r', encoding='utf-8', errors='replace')
    try:
        for line in f:
            line = line.rstrip(u'\r\n')
            if line.startswith(u'>'):
                if cur is not None:
                    feats.append(cur)
                cur = {'D': None, 'rings': []}
                continue
            if cur is None:
                continue
            if line.startswith(u'# @D'):
                cur['D'] = line[4:].split(u'|')
            elif line.startswith(u'# @P'):
                cur['rings'].append([])
            elif line.startswith(u'#'):
                continue
            elif line.strip():
                parts = line.split()
                if len(parts) < 2:
                    continue
                try:
                    x, y = float(parts[0]), float(parts[1])
                except ValueError:
                    continue
                if not cur['rings']:
                    cur['rings'].append([])
                cur['rings'][-1].append((x, y))
    finally:
        f.close()
    if cur is not None:
        feats.append(cur)
    return feats


def feat_bbox(f):
    xs = []
    ys = []
    for ring in f['rings']:
        for x, y in ring:
            xs.append(x)
            ys.append(y)
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def bbox_hits(bb, w, s, e, n):
    if bb is None:
        return False
    return not (bb[2] < w or bb[0] > e or bb[3] < s or bb[1] > n)


def clean(s):
    if s is None:
        return u''
    s = s.strip()
    if len(s) >= 2 and s[0] == u'"' and s[-1] == u'"':
        s = s[1:-1]
    return s


def array_from_rings(rings):
    """ArcPy Array of Arrays. Rings are closed explicitly."""
    arr = arcpy.Array()
    for ring in rings:
        if len(ring) < 3:
            continue
        pts = arcpy.Array()
        for x, y in ring:
            pts.add(arcpy.Point(x, y))
        x0, y0 = ring[0]
        x1, y1 = ring[-1]
        if abs(x0 - x1) > 1e-10 or abs(y0 - y1) > 1e-10:
            pts.add(arcpy.Point(x0, y0))
        arr.add(pts)
    return arr


def add_fields(fc, spec):
    for name, ftype, length in spec:
        if ftype == 'TEXT':
            arcpy.AddField_management(fc, name, 'TEXT', field_length=length)
        else:
            arcpy.AddField_management(fc, name, ftype)


def create_lith_fc(features, fc):
    sr = arcpy.SpatialReference(4490)
    if arcpy.Exists(fc):
        arcpy.Delete_management(fc)
    arcpy.CreateFeatureclass_management(os.path.dirname(fc), os.path.basename(fc),
                                        'POLYGON', spatial_reference=sr)
    spec = [('SRC_ID', 'LONG', 0), ('AREA_M2', 'DOUBLE', 0), ('PERIM_M', 'DOUBLE', 0),
            ('TYPE_TXT', 'TEXT', 16), ('GLG_TXT', 'TEXT', 16), ('GEN_GLG', 'TEXT', 16),
            ('RAW_KEY', 'TEXT', 20), ('RAW_CODE', 'LONG', 0), ('GRP_CODE', 'LONG', 0),
            ('GRP_EN', 'TEXT', 40)]
    add_fields(fc, spec)
    fields = ['SHAPE@'] + [s[0] for s in spec]
    with arcpy.da.InsertCursor(fc, fields) as cur:
        for src_id, f in enumerate(features):
            d = f['D'] or []
            d = list(d) + [u''] * (5 - len(d))
            typ = clean(d[2])
            glg = clean(d[3])
            gen = clean(d[4])
            key = (typ, glg)
            raw_code = RAW_KEYS.get(key, 0)
            grp_code, grp_en = lith_group_for(typ, glg)
            try:
                area = float(d[0]) if d[0] else 0.0
                peri = float(d[1]) if d[1] else 0.0
            except ValueError:
                area = peri = 0.0
            shape = arcpy.Polygon(array_from_rings(f['rings']), sr)
            cur.insertRow([shape, src_id, area, peri, typ, glg, gen,
                           u'%s|%s' % (typ, glg), raw_code, grp_code, grp_en])
    print('  wrote %s (%d features)' % (fc, len(features)))


def lith_group_for(typ, glg):
    """Engineering-geology group: based on lithology (TYPE) first, then spread."""
    if typ.lower() == 'i':
        return 1, 'intrusive_undifferentiated'
    if typ == u'' and glg == u'Q':
        return 2, 'quaternary_unconsolidated'
    if typ == u'' and glg == u'H2O':
        return 3, 'surface_water'
    return 0, 'unknown_undifferentiated'


def create_fault_fc(features, fc):
    sr = arcpy.SpatialReference(4490)
    if arcpy.Exists(fc):
        arcpy.Delete_management(fc)
    arcpy.CreateFeatureclass_management(os.path.dirname(fc), os.path.basename(fc),
                                        'POLYLINE', spatial_reference=sr)
    spec = [('SRC_ID', 'LONG', 0), ('NAME_CH', 'TEXT', 100), ('NAME_EN', 'TEXT', 120),
            ('FEAT_EN', 'TEXT', 24), ('AGE', 'TEXT', 16), ('REF_SRC', 'TEXT', 80)]
    add_fields(fc, spec)
    fields = ['SHAPE@'] + [s[0] for s in spec]
    with arcpy.da.InsertCursor(fc, fields) as cur:
        for src_id, f in enumerate(features):
            d = list(f['D'] or [])
            d = d + [u''] * (11 - len(d))
            name_ch = clean(d[2]) or clean(d[4])
            name_en = clean(d[3]) or clean(d[5])
            feat_en = clean(d[7])
            age = clean(d[8])
            ref = clean(d[10])
            parts = arcpy.Array()
            for ring in f['rings']:
                if len(ring) < 2:
                    continue
                pts = arcpy.Array()
                for x, y in ring:
                    pts.add(arcpy.Point(x, y))
                parts.add(pts)
            if parts.count == 0:
                continue
            cur.insertRow([arcpy.Polyline(parts, sr), src_id, name_ch, name_en,
                           feat_en, age, ref])
    print('  wrote %s (%d features)' % (fc, len(features)))


def make_rect_fc(fc, rect, sr):
    if arcpy.Exists(fc):
        arcpy.Delete_management(fc)
    arcpy.CreateFeatureclass_management(os.path.dirname(fc), os.path.basename(fc),
                                        'POLYGON', spatial_reference=sr)
    xmin, ymin, xmax, ymax = rect
    arr = arcpy.Array([arcpy.Point(xmin, ymin), arcpy.Point(xmin, ymax),
                       arcpy.Point(xmax, ymax), arcpy.Point(xmax, ymin),
                       arcpy.Point(xmin, ymin)])
    with arcpy.da.InsertCursor(fc, ['SHAPE@']) as cur:
        cur.insertRow([arcpy.Polygon(arr, sr)])


def raster_info(path):
    r = arcpy.Raster(path)
    return {'width': r.width, 'height': r.height,
            'extent': [r.extent.XMin, r.extent.YMin, r.extent.XMax, r.extent.YMax],
            'cell': r.meanCellWidth}


def main():
    t0 = time.time()
    arcpy.env.overwriteOutput = True
    arcpy.env.workspace = WORK
    try:
        arcpy.CheckOutExtension('Spatial')
    except Exception:
        print('  WARN: CheckOutExtension(Spatial) not confirmed: %s' % sys.exc_info()[1])
    arcpy.env.parallelProcessingFactor = '0'

    if not os.path.isdir(OUT):
        os.makedirs(OUT)

    units_tif = os.path.join(WORK, 'units.tif')
    ur = arcpy.Raster(units_tif)
    uext = ur.extent
    print('units raster: %dx%d cell=%s SR=%s' %
          (ur.width, ur.height, ur.meanCellWidth, ur.spatialReference.name))
    print('units extent: %.6f %.6f %.6f %.6f' %
          (uext.XMin, uext.YMin, uext.XMax, uext.YMax))
    ROWSC, COLS = ur.height, ur.width

    # ------------------------------------------------------------------ decode
    print('parsing geo3al.gmt ...')
    geo = parse_gmt(os.path.join(SRC, 'geo3al.gmt'))
    print('  features=%d' % len(geo))
    sel_lith = []
    for i, f in enumerate(geo):
        bb = feat_bbox(f)
        if bbox_hits(bb, W - LITH_MARGIN, S - LITH_MARGIN, E + LITH_MARGIN, N + LITH_MARGIN):
            f['_src_id'] = i
            sel_lith.append(f)
    print('  selected polygons (bbox +-%.2f deg)=%d' % (LITH_MARGIN, len(sel_lith)))
    keys = {}
    for f in sel_lith:
        d = list(f['D'] or []) + [u''] * 5
        key = (clean(d[2]), clean(d[3]))
        keys[key] = keys.get(key, 0) + 1
    for key in sorted(keys):
        print('  LITH KEY TYPE=%r GLG=%r n=%d raw_code=%s' %
              (key[0].encode('utf-8'), key[1].encode('utf-8'), keys[key],
               RAW_KEYS.get(key, 0)))

    print('parsing CN-faults.gmt ...')
    fl = parse_gmt(os.path.join(SRC, 'CN-faults.gmt'))
    print('  features=%d' % len(fl))
    sel_f = []
    for i, f in enumerate(fl):
        bb = feat_bbox(f)
        if bbox_hits(bb, W - FAULT_MARGIN, S - FAULT_MARGIN, E + FAULT_MARGIN, N + FAULT_MARGIN):
            f['_src_id'] = i
            sel_f.append(f)
    print('  selected faults (bbox +-%.2f deg)=%d' % (FAULT_MARGIN, len(sel_f)))

    # ------------------------------------------------------------ make GCS FCs
    lith_src = os.path.join(WORK, 'geo3al_local_gcs.shp')
    fault_src = os.path.join(WORK, 'cnfaults_local_gcs.shp')
    create_lith_fc(sel_lith, lith_src)
    create_fault_fc(sel_f, fault_src)

    # --------------------------------------------------------------- project
    sr_proj = arcpy.SpatialReference(4526)
    print('target SR: %s factoryCode=%s' % (sr_proj.name, sr_proj.factoryCode))
    lith_prj = os.path.join(WORK, 'geo3al_local_4526.shp')
    fault_prj = os.path.join(WORK, 'cnfaults_local_4526.shp')
    for src, dst in [(lith_src, lith_prj), (fault_src, fault_prj)]:
        if arcpy.Exists(dst):
            arcpy.Delete_management(dst)
        arcpy.Project_management(src, dst, sr_proj)
        print('  projected -> %s' % dst)

    # -------------------------------------------------- fault clip + distance
    xmin, ymin, xmax, ymax = uext.XMin, uext.YMin, uext.XMax, uext.YMax
    rect = (xmin - BUFFER_M, ymin - BUFFER_M, xmax + BUFFER_M, ymax + BUFFER_M)
    clip_fc = os.path.join(WORK, 'fault_clip_buffer_30km_4526.shp')
    make_rect_fc(clip_fc, rect, sr_proj)
    fault_lines = os.path.join(OUT, 'fault_lines.shp')
    if arcpy.Exists(fault_lines):
        arcpy.Delete_management(fault_lines)
    arcpy.Clip_analysis(fault_prj, clip_fc, fault_lines)
    n_clip = int(arcpy.GetCount_management(fault_lines).getOutput(0))
    print('fault_lines.shp clipped to 30 km buffer: %d features' % n_clip)

    arcpy.env.extent = uext
    arcpy.env.snapRaster = units_tif
    arcpy.env.cellSize = CELL
    arcpy.env.outputCoordinateSystem = sr_proj
    arcpy.env.mask = ''

    import numpy as np

    def write_clean(arr, out_tif, is_float):
        """Write a clean single-band TIFF: int32 with reserved NoData -9999, or float32."""
        if arcpy.Exists(out_tif):
            arcpy.Delete_management(out_tif)
        pnt = arcpy.Point(uext.XMin, uext.YMin)
        if is_float:
            rr = arcpy.NumPyArrayToRaster(np.asarray(arr, dtype='float32'), pnt, CELL, CELL, -9999.0)
        else:
            rr = arcpy.NumPyArrayToRaster(np.asarray(arr, dtype='int32'), pnt, CELL, CELL, -9999)
        rr.save(out_tif)
        del rr
        arcpy.DefineProjection_management(out_tif, sr_proj)
        # ArcGIS 10.8 raster projection lives in the TIFF metadata; also write a
        # conventional ESRI WKT .prj sidecar for non-ArcGIS consumers.
        wkt = sr_proj.exportToString()
        if isinstance(wkt, str):
            wkt = wkt.decode('utf-8', 'replace')
        fh = io.open(os.path.splitext(out_tif)[0] + '.prj', 'w', encoding='utf-8')
        fh.write(wkt)
        fh.close()

    # Distance: ArcGIS 10.8's arcpy.sa.EucDistance signature is
    # (in_source_data, maximum_distance, cell_size, ...), DIFFERENT from the
    # EuclideanDistance tool in newer releases.  Use a generous 100 km cap so
    # every cell in the 9 km grid gets a value.
    dist0 = os.path.join(WORK, 'dist_fault_0.tif')
    if arcpy.Exists(dist0):
        arcpy.Delete_management(dist0)
    dist_tif = os.path.join(OUT, 'dist_fault_m.tif')
    print('running EuclideanDistance ...')
    from arcpy.sa import EucDistance
    euc = EucDistance(fault_lines, 100000, CELL)
    euc.save(dist0)
    del euc
    print('  ->', raster_info(dist0))
    darr0 = arcpy.RasterToNumPyArray(dist0)
    darr = np.asarray(darr0, dtype='float32')
    print('  raw distance array dtype=%s min=%.4f max=%.4f' %
          (darr.dtype, float(np.nanmin(darr)), float(np.nanmax(darr))))
    if float(np.nanmin(darr)) < 0:
        raise RuntimeError('unexpected negative/NoData distance values')
    write_clean(darr, dist_tif, True)

    # ----------------------------------------------------------- lith rasters
    print('PolygonToRaster raw ...')
    raw_tif = os.path.join(OUT, 'lith_raw.tif')
    grp_tif = os.path.join(OUT, 'lith_group.tif')
    raw0 = os.path.join(WORK, 'lith_raw_0.tif')
    grp0 = os.path.join(WORK, 'lith_group_0.tif')
    for tif in (raw0, grp0):
        if arcpy.Exists(tif):
            arcpy.Delete_management(tif)
    arcpy.env.extent = uext
    arcpy.env.snapRaster = units_tif
    arcpy.env.cellSize = CELL
    arcpy.env.outputCoordinateSystem = sr_proj
    arcpy.PolygonToRaster_conversion(lith_prj, 'RAW_CODE', raw0,
                                     'CELL_CENTER', 'NONE', CELL)
    print('  ->', raster_info(raw0))
    arcpy.PolygonToRaster_conversion(lith_prj, 'GRP_CODE', grp0,
                                     'CELL_CENTER', 'NONE', CELL)
    print('  ->', raster_info(grp0))
    raw_arr = np.asarray(arcpy.RasterToNumPyArray(raw0, nodata_to_value=-9999), dtype='int32')
    grp_arr = np.asarray(arcpy.RasterToNumPyArray(grp0, nodata_to_value=-9999), dtype='int32')
    print('  raw temp counts: %s' % dict(zip(*[x.tolist() for x in np.unique(raw_arr, return_counts=True)])))
    print('  raw temp nodata cells: %d' % int((raw_arr == -9999).sum()))
    if not np.array_equal(raw_arr == -9999, grp_arr == -9999):
        raise RuntimeError('raw/group NoData masks differ')
    write_clean(raw_arr, raw_tif, False)
    write_clean(grp_arr, grp_tif, False)

    # -------------------------------------------------------- sanity checks
    for name, p in [('units', units_tif), ('lith_raw', raw_tif), ('lith_group', grp_tif),
                    ('dist_fault_m', dist_tif)]:
        r = arcpy.Raster(p)
        ok = (r.width == COLS and r.height == ROWSC)
        print('QA size %-12s %sx%s ok=%s' % (name, r.width, r.height, ok))
        if not ok:
            raise RuntimeError('grid mismatch for %s: %dx%d vs %dx%d' %
                               (name, r.width, r.height, COLS, ROWSC))

    arr = np.asarray(arcpy.RasterToNumPyArray(raw_tif, nodata_to_value=-9999), dtype='int32')
    vals, cnts = np.unique(arr, return_counts=True)
    print('QA lith_raw counts: %s' % dict(zip(vals.tolist(), cnts.tolist())))
    array_grp = np.asarray(arcpy.RasterToNumPyArray(grp_tif, nodata_to_value=-9999), dtype='int32')
    vals2, cnts2 = np.unique(array_grp, return_counts=True)
    print('QA lith_group counts: %s' % dict(zip(vals2.tolist(), cnts2.tolist())))
    darr = np.asarray(arcpy.RasterToNumPyArray(dist_tif), dtype='float32')
    print('QA dist_fault min=%.3f max=%.3f mean=%.3f' %
          (float(np.nanmin(darr)), float(np.nanmax(darr)), float(np.nanmean(darr))))
    if not np.array_equal(arr[arr != -9999], raw_arr[raw_arr != -9999]):
        raise RuntimeError('lith_raw array changed during clean rewrite')
    if not np.array_equal(array_grp[array_grp != -9999], grp_arr[grp_arr != -9999]):
        raise RuntimeError('lith_group array changed during clean rewrite')

    # confirm extents identical at full precision (as repr)
    for name, p in [('lith_raw', raw_tif), ('lith_group', grp_tif), ('dist_fault_m', dist_tif)]:
        r = arcpy.Raster(p)
        e = r.extent
        print('QA extent %-12s %.9f %.9f %.9f %.9f cell=%s sr=%s' %
              (name, e.XMin, e.YMin, e.XMax, e.YMax, r.meanCellWidth, r.spatialReference.name))

    # dump class/run info (consumed by the Python 3 QA/stat script)
    meta = {'raw_order': [[t, g, i + 1] for i, (t, g) in enumerate(RAW_ORDER)],
            'raw_counts': dict((str(int(k)), int(v)) for k, v in zip(vals, cnts)),
            'group_counts': dict((str(int(k)), int(v)) for k, v in zip(vals2, cnts2)),
            'dist_min': float(np.nanmin(darr)), 'dist_max': float(np.nanmax(darr)),
            'dist_mean': float(np.nanmean(darr)),
            'n_faults_selected_bbox': len(sel_f), 'n_faults_clipped': n_clip,
            'n_lith_selected_bbox': len(sel_lith),
            'units_extent': [uext.XMin, uext.YMin, uext.XMax, uext.YMax],
            'rows': ROWSC, 'cols': COLS, 'cell': CELL,
            'dist_cap_m': 100000,
            'nodata_cells_lith': int((arr == -9999).sum()),
            'fault_buffer_m': BUFFER_M}
    with io.open(os.path.join(OUT, 'arcpy_run_info.json'), 'w', encoding='utf-8') as fh:
        fh.write(unicode(json.dumps(meta, ensure_ascii=False, indent=1)))
    print('DONE in %.1f s' % (time.time() - t0))


if __name__ == '__main__':
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)

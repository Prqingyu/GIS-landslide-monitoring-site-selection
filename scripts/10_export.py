# -*- coding: utf-8 -*-
"""10 导出制图数据：栅格 -> .npy，矢量 -> JSON（含属性），供 Python 3 端绘图。
"""
import arcpy, os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
rast = os.path.join(base, 'data', 'work', 'rasters')
out = os.path.join(base, 'data', 'out')
npy = os.path.join(out, 'npy')
vec = os.path.join(out, 'vec')
for d in (npy, vec):
    if not os.path.isdir(d):
        os.makedirs(d)

dem_ref = os.path.join(gdb, 'dem30')
d = arcpy.Describe(dem_ref)
meta = dict(xmin=d.extent.XMin, ymin=d.extent.YMin, xmax=d.extent.XMax, ymax=d.extent.YMax,
            cell=d.meanCellWidth, rows=d.height, cols=d.width,
            sr=d.spatialReference.factoryCode, srname=d.spatialReference.name)
json.dump(meta, open(os.path.join(npy, 'meta.json'), 'w'), indent=1)
print 'meta', meta

RASTERS = {
    'dem': (dem_ref, -9999),
    'hillshd': (os.path.join(gdb, 'hillshd'), -9999),
    'slope': (os.path.join(gdb, 'slope'), -9999),
    'aspect': (os.path.join(gdb, 'aspect'), -9999),
    'S_unit': (os.path.join(rast, 'S_unit.tif'), -9999),
    'units': (os.path.join(rast, 'units.tif'), 0),
    'runout2': (os.path.join(rast, 'runout_S2.tif'), 0),
    'runout3': (os.path.join(rast, 'runout_S3.tif'), 0),
    'wc': (os.path.join(rast, 'wc_align.tif'), 0),
    'facc': (os.path.join(rast, 'facc.tif'), -9999),
    'stream': (os.path.join(rast, 'stream.tif'), 0),
}
for name, (path, nd) in RASTERS.items():
    a = lib.np_read(path, nd)
    np.save(os.path.join(npy, name + '.npy'), a.astype(np.float32))
    print 'saved', name, a.shape


def geom_json(shape):
    if shape.type == 'point':
        p = shape.firstPoint
        return [[[round(p.X, 2), round(p.Y, 2)]]]
    parts = []
    for i in range(shape.partCount):
        part = shape.getPart(i)
        pts = []
        p = part.next()
        while p:
            pts.append([round(p.X, 2), round(p.Y, 2)])
            p = part.next()
        if len(pts) > 2:
            parts.append(pts)
    return parts


def export_fc(fc, fields, outname):
    feats = []
    flds = [f.name for f in arcpy.ListFields(fc)]
    cur = arcpy.SearchCursor(fc)
    for row in cur:
        shp = row.shape
        if shp is None:
            continue
        props = {}
        for f in fields:
            if f in flds:
                v = row.getValue(f)
                if isinstance(v, unicode):
                    v = v.encode('utf-8')
                props[f] = v
        gtype = 'Point' if shp.type == 'point' else ('LineString' if shp.type == 'polyline' else 'Polygon')
        feats.append({'geom': geom_json(shp), 'type': gtype, 'props': props})
    del cur
    json.dump({'count': len(feats), 'features': feats}, open(os.path.join(vec, outname + '.json'), 'w'))
    print outname, len(feats)


export_fc(os.path.join(gdb, 'slope_units'),
          ['uid', 'S', 'area_km2', 'exp_S2', 'slope_m', 'relief_m'], 'units_poly')
export_fc(os.path.join(gdb, 'units_line'), [], 'units_line')
if arcpy.Exists(os.path.join(gdb, 'gnss_pts')):
    export_fc(os.path.join(gdb, 'gnss_pts'), ['uid', 'band', 'occ', 'slope', 'elev', 'dist_b'], 'gnss_pts')
print 'DONE'

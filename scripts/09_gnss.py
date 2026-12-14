# -*- coding: utf-8 -*-
"""09 GNSS 候选点：对综合排序前 5 的坡体，按上/中/下部各选 1 个候选格，
   计算 36 方位最大遮挡仰角、坡度、坡向、覆盖、与建成区最近距离。
   输出 out\gnss.csv 与 hys.gdb\gnss_pts 点层。
"""
import arcpy, os, sys, csv, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
rast = os.path.join(base, 'data', 'work', 'rasters')
outdir = os.path.join(base, 'data', 'out')

TOPN = 5
EYE = 2.0     # 观测高度 m
RMAX = 600.0  # 视线最远距离 m
STEP = 30.0
NAZ = 36

dem = lib.np_read(os.path.join(gdb, 'dem30'))
slope = lib.np_read(os.path.join(gdb, 'slope'))
aspect = lib.np_read(os.path.join(gdb, 'aspect'))
unit = lib.np_read(os.path.join(rast, 'units.tif'), 0).astype(np.int32)
wc = lib.np_read(os.path.join(rast, 'wc_align.tif'), 0).astype(np.int32)
rank = list(csv.DictReader(open(os.path.join(outdir, 'rank.csv'))))[:TOPN]
H, Wd = dem.shape
CELL = 30.0
DEM = dem.astype(np.float64)
ext = arcpy.Describe(os.path.join(gdb, 'dem30')).extent

BR, BC = np.where(wc == 50)


def sample(x, y):
    x0, y0 = int(math.floor(x)), int(math.floor(y))
    if x0 < 0 or y0 < 0 or x0 >= Wd - 1 or y0 >= H - 1:
        return None
    fx, fy = x - x0, y - y0
    z = (DEM[y0, x0] * (1 - fx) * (1 - fy) + DEM[y0, x0 + 1] * fx * (1 - fy) +
         DEM[y0 + 1, x0] * (1 - fx) * fy + DEM[y0 + 1, x0 + 1] * fx * fy)
    return z if z > -9000 else None


def occlusion(r, c):
    z0 = DEM[r, c] + EYE
    best, baz = 0.0, 0
    for k in range(NAZ):
        az = k * 360.0 / NAZ
        rad = math.radians(az)
        dx, dy = math.sin(rad), -math.cos(rad)
        ang = 0.0
        dist = STEP
        while dist <= RMAX:
            z = sample(c + dx * dist / CELL, r + dy * dist / CELL)
            if z is None:
                break
            a = math.degrees(math.atan2(z - z0, dist))
            if a > ang:
                ang = a
            dist += STEP
        if ang > best:
            best, baz = ang, az
    return best, baz


def dist_built(r, c):
    if BR.size == 0:
        return 9999.0
    d = np.sqrt((BR - r) ** 2.0 + (BC - c) ** 2.0) * CELL
    return float(d.min())


rows = []
for rec in rank:
    uid = int(rec['uid'])
    rr, cc = np.where(unit == uid)
    zs = DEM[rr, cc]
    q1, q2 = np.percentile(zs, [33, 66])
    bands = [('下', zs <= q1), ('中', (zs > q1) & (zs <= q2)), ('上', zs > q2)]
    for bname, bm in bands:
        idx = np.where(bm)[0]
        if idx.size == 0:
            continue
        best = None
        for i in idx[::8][:40]:
            r, c = rr[i], cc[i]
            sl = slope[r, c]
            if sl < 10 or sl > 28:
                continue
            if wc[r, c] in (50, 80):
                continue
            db = dist_built(r, c)
            if db < 20:
                continue
            occ, baz = occlusion(r, c)
            if best is None or occ < best[0]:
                best = (occ, r, c, baz, sl, db)
        if best is None:
            continue
        occ, r, c, baz, sl, db = best
        x = ext.XMin + (c + 0.5) * CELL
        y = ext.YMax - (r + 0.5) * CELL
        rows.append(dict(uid=uid, band=bname, x=round(x, 1), y=round(y, 1),
                         elev=round(float(DEM[r, c]), 1), slope=round(float(sl), 1),
                         aspect=round(float(aspect[r, c]), 0), lc=int(wc[r, c]),
                         occ=round(occ, 1), occ_az=int(baz), dist_built=round(db, 1),
                         S=rec['S'], E2=rec['E2'], rank=rec['rank']))
    print 'uid %d done' % uid

with open(os.path.join(outdir, 'gnss.csv'), 'wb') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow(r)

fc = os.path.join(gdb, 'gnss_pts')
if arcpy.Exists(fc):
    arcpy.Delete_management(fc)
sr = ext.spatialReference
arcpy.CreateFeatureclass_management(gdb, 'gnss_pts', 'POINT', '', '', '', sr)
for n, t in [('uid', 'LONG'), ('band', 'TEXT'), ('occ', 'DOUBLE'), ('slope', 'DOUBLE'),
             ('elev', 'DOUBLE'), ('dist_b', 'DOUBLE')]:
    arcpy.AddField_management(fc, n, t, '', '', 8 if n == 'band' else None)
cur = arcpy.InsertCursor(fc)
for r in rows:
    row = cur.newRow()
    row.shape = arcpy.Point(r['x'], r['y'])
    row.setValue('uid', r['uid'])
    row.setValue('band', r['band'])
    row.setValue('occ', r['occ'])
    row.setValue('slope', r['slope'])
    row.setValue('elev', r['elev'])
    row.setValue('dist_b', r['dist_built'])
    cur.insertRow(row)
del cur
print 'points', len(rows)
for r in rows:
    print '  uid%3d %s occ=%4.1f az=%3d slope=%4.1f elev=%5.1f distB=%5.0f' % (
        r['uid'], r['band'], r['occ'], r['occ_az'], r['slope'], r['elev'], r['dist_built'])

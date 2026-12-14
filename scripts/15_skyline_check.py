# -*- coding: utf-8 -*-
"""15 Skyline 复核：把天际线顶点换算成垂直仰角，与 09_gnss.py 的射线法结果逐点对比。"""
import arcpy, os, csv, math

base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
outdir = os.path.join(base, 'data', 'out')
arcpy.env.overwriteOutput = True

def bcode(b):
    if isinstance(b, unicode):
        b = b.encode('utf-8')
    for k, v in ((u'\u4e0b', 'D'), (u'\u4e2d', 'M'), (u'\u4e0a', 'U')):
        if b == k.encode('utf-8'):
            return v
    return str(b)


obs = {}
for row in arcpy.SearchCursor(os.path.join(gdb, 'gnss_z')):
    p = row.shape.firstPoint
    obs[row.getValue('OBJECTID')] = (int(row.getValue('uid')), bcode(row.getValue('band')),
                                     p.X, p.Y, p.Z)

ray = {}
for r in csv.DictReader(open(os.path.join(outdir, 'gnss.csv'))):
    ray[(int(r['uid']), bcode(r['band']))] = float(r['occ'])

print '%-5s %-4s %7s %8s %7s' % ('uid', 'band', 'ray', 'skyline', 'diff')
diffs = []
for row in arcpy.SearchCursor(os.path.join(gdb, 'skyline')):
    oid = row.getValue('OBSV_PT_ID')
    shp = row.shape
    if shp is None or oid not in obs:
        continue
    uid, band, x0, y0, z0 = obs[oid]
    best = -90.0
    for i in range(shp.partCount):
        part = shp.getPart(i)
        p = part.next()
        while p:
            d = math.hypot(p.X - x0, p.Y - y0)
            if d > 1:
                ang = math.degrees(math.atan2(p.Z - z0, d))
                if ang > best:
                    best = ang
            p = part.next()
    rv = ray.get((uid, band))
    if rv is None:
        continue
    diffs.append(abs(rv - best))
    print '%-5d %-4s %7.1f %8.1f %+7.1f' % (uid, band, rv, best, best - rv)

print 'n=%d  mean |diff| = %.2f deg  max = %.2f' % (
    len(diffs), sum(diffs) / len(diffs), max(diffs))

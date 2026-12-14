# -*- coding: utf-8 -*-
"""06 涓嬪潯褰卞搷涓庢毚闇诧細鎸?ArcGIS 娴佸悜锛圖8锛変粠鍗曞厓鍐呴櫋鍧℃簮鏍煎悜涓嬫父杩借釜锛?   璁板綍娌块€旀牸缃戙€佽矾寰勯暱搴︿笌钀藉樊锛屾寜 3 缁勮绋嬫儏鏅粺璁″潯涓嬪缓鎴愬尯鏆撮湶闈㈢Н銆?   杈撳嚭 out\runout.csv銆乺asters\runout_S2.tif锛堟儏鏅?2 褰卞搷鏍肩綉锛?"""
import arcpy, os, sys, csv, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
rast = os.path.join(base, 'data', 'work', 'rasters')
outdir = os.path.join(base, 'data', 'out')

SCEN = [('S1', 300.0, 100.0), ('S2', 500.0, 150.0), ('S3', 800.0, 200.0)]
LMAX, DMAX = 800.0, 200.0
CELL = 30.0

dem = lib.np_read(os.path.join(gdb, 'dem30'))
slope = lib.np_read(os.path.join(gdb, 'slope'))
fdir = lib.np_read(os.path.join(rast, 'fdir.tif'), 0).astype(np.int32)
unit = lib.np_read(os.path.join(rast, 'units.tif'), 0).astype(np.int32)
wc = lib.np_read(os.path.join(rast, 'wc_align.tif'), 0).astype(np.int32)

H, Wd = dem.shape
built = (wc == 50)
src = (unit > 0) & (slope >= 25) & (dem > -9000) & (fdir > 0)
print 'source cells', src.sum()

# D8: 1E 2SE 4S 8SW 16W 32NW 64N 128NE
STEP = {1: (0, 1), 2: (1, 1), 4: (1, 0), 8: (1, -1),
        16: (0, -1), 32: (-1, -1), 64: (-1, 0), 128: (-1, 1)}
DIAG = (2, 8, 32, 128)

reached = {}
ys, xs = np.where(src)
for y0, x0 in zip(ys, xs):
    uid = int(unit[y0, x0])
    z0 = float(dem[y0, x0])
    y, x, d = y0, x0, 0.0
    for _ in range(40):
        code = int(fdir[y, x])
        if code not in STEP:
            break
        dy, dx = STEP[code]
        ny, nx = y + dy, x + dx
        if ny < 0 or ny >= H or nx < 0 or nx >= Wd:
            break
        if dem[ny, nx] < -9000:
            break
        d += CELL * (1.41421356 if code in DIAG else 1.0)
        drop = z0 - float(dem[ny, nx])
        if drop <= 0 or drop > DMAX or d > LMAX:
            break
        k = ny * Wd + nx
        rec = reached.get(k)
        if rec is None:
            reached[k] = {uid: (d, drop)}
        else:
            old = rec.get(uid)
            if old is None or d < old[0]:
                rec[uid] = (d, drop)
        y, x = ny, nx
print 'reached cells %d' % len(reached)

# 鍦烘櫙缁熻
unit_ids = np.unique(unit[unit > 0])
res = {}
for name, L, D in SCEN:
    exp = {}
    cells = []
    for k, rec in reached.items():
        best = [(u, v) for u, v in rec.items() if v[0] <= L and v[1] <= D]
        if not best:
            continue
        cells.append(k)
        share = 900.0 / len(best)
        for u, _ in best:
            exp[u] = exp.get(u, 0.0) + (share if built.flat[k] else 0.0)
    res[name] = (exp, cells)
    tot = sum(1 for k in cells if built.flat[k])
    print '%s: cells %d, built cells %d, built area %.2f ha, units with exposure %d' % (
        name, len(cells), tot, tot * 900.0 / 1e4, len([1 for v in exp.values() if v > 0]))

# 褰卞搷鏍呮牸锛堟儏鏅?2锛?mask = np.zeros(dem.shape, np.uint8)
for k in res['S2'][1]:
    mask.flat[k] = 1
lib.np_write(mask.astype(np.int32), os.path.join(gdb, 'dem30'),
             os.path.join(rast, 'runout_S2.tif'))
mask3 = np.zeros(dem.shape, np.uint8)
for k in res['S3'][1]:
    mask3.flat[k] = 1
lib.np_write(mask3.astype(np.int32), os.path.join(gdb, 'dem30'),
             os.path.join(rast, 'runout_S3.tif'))

with open(os.path.join(outdir, 'runout.csv'), 'wb') as f:
    w = csv.writer(f)
    w.writerow(['uid', 'exp_S1_ha', 'exp_S2_ha', 'exp_S3_ha'])
    for u in unit_ids:
        w.writerow([int(u)] + ['%.4f' % (res[n][0].get(int(u), 0.0) / 1e4) for n, _, _ in SCEN])
print 'exposure rows %d' % len(unit_ids)

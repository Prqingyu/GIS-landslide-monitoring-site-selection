# -*- coding: utf-8 -*-
"""04 鍧′綋鍗曞厓鍒掑垎锛氭/鍙嶅湴褰㈠瓙娴佸煙鍙栦氦 -> 灏忓崟鍏冨苟鍏ラ偦鍩?-> 鍧′綋绛涢€?-> 鍗曞厓灞炴€ц〃銆?   杈撳嚭锛歳asters\units.tif銆乭ys.gdb\slope_units锛堥潰锛夈€乷ut\units.csv
"""
import arcpy, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

t0 = time.time()
arcpy.env.overwriteOutput = True
base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
rast = os.path.join(base, 'data', 'work', 'rasters')
outdir = os.path.join(base, 'data', 'out')
if not os.path.isdir(outdir):
    os.makedirs(outdir)
arcpy.CheckOutExtension('Spatial')

MIN_AREA = 0.02     # km2
STEEP_FRAC = 0.05   # 鍗曞厓鍐?>=25 搴︽牸缃戞瘮渚嬩笅闄?
bg = lib.np_read(os.path.join(rast, 'basin_gully.tif'), 0).astype(np.int32)
br = lib.np_read(os.path.join(rast, 'basin_ridge.tif'), 0).astype(np.int32)
dem = lib.np_read(os.path.join(gdb, 'dem30'))
slope = lib.np_read(os.path.join(gdb, 'slope'))
relief = lib.np_read(os.path.join(rast, 'relief.tif'))
relief5 = lib.np_read(os.path.join(rast, 'relief5.tif'))
twi = lib.np_read(os.path.join(rast, 'twi.tif'))
curv = lib.np_read(os.path.join(gdb, 'curv'))
wc = lib.np_read(os.path.join(rast, 'wc_align.tif'), 0)

land = (dem > -9000) & (slope > -9000)
print 'valid cells', land.sum()

combo = bg * 1000 + br
combo[~land] = 0
ids, counts = np.unique(combo[combo > 0], return_counts=True)
print 'raw units', len(ids)

# --- 灏忓崟鍏冨苟鍏ュ叡浜竟鐣屾渶闀跨殑閭诲煙 ---
lab = combo.copy()
small_ids = ids[counts * 900.0 / 1e6 < MIN_AREA]
print 'small units to merge', len(small_ids)
small = set(int(x) for x in small_ids)
rounds = 0
while small and rounds < 12:
    rounds += 1
    changed = 0
    for s in list(small):
        m = lab == s
        if not m.any():
            small.discard(s)
            continue
        nb = []
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            sh = np.roll(np.roll(lab, dy, axis=0), dx, axis=1)
            nb.append(sh[m])
        nb = np.concatenate(nb)
        nb = nb[(nb > 0) & (nb != s)]
        if nb.size == 0:
            continue
        tgt = np.bincount(nb).argmax()
        lab[m] = tgt
        small.discard(s)
        changed += 1
    # 鍚堝苟鍚庡彲鑳戒骇鐢熸柊鐨勫皬鍗曞厓
    ids2, cnt2 = np.unique(lab[lab > 0], return_counts=True)
    new_small = set(int(x) for x in ids2[cnt2 * 900.0 / 1e6 < MIN_AREA])
    small = new_small - small
    print '  round %d merged %d, remaining small %d' % (rounds, changed, len(new_small))
    if not new_small:
        break
print 'merge done %.1fs' % (time.time() - t0)

# --- 閲嶆柊缂栧彿骞剁瓫閫夊潯浣?---
ids2, cnt2 = np.unique(lab[lab > 0], return_counts=True)
area = cnt2 * 900.0 / 1e6
lut = np.zeros(lab.max() + 1, np.int32)
lut[ids2] = np.arange(len(ids2))
ci = lut[lab]

steep = (slope >= 25) & land
n = len(ids2)
cnt = np.bincount(ci[land], minlength=n).astype(np.float64)
st = np.bincount(ci[steep], minlength=n).astype(np.float64)
steep_frac = st / np.maximum(cnt, 1)
sum_slope = np.bincount(ci[land], weights=slope[land], minlength=n)
mean_slope = sum_slope / np.maximum(cnt, 1)

keep = (area >= MIN_AREA) & (steep_frac >= STEEP_FRAC)
print 'kept units %d, area %.1f km2' % (keep.sum(), area[keep].sum())
print 'steep_frac pct of kept', np.percentile(steep_frac[keep], [5, 25, 50, 75, 95]).round(2)

uid = np.zeros(n, np.int32)
uid[keep] = np.arange(1, keep.sum() + 1)
unit = uid[ci]
unit[~land] = 0
lib.np_write(unit.astype(np.int32), os.path.join(gdb, 'dem30'),
             os.path.join(rast, 'units.tif'))
print 'unit raster written %.1fs' % (time.time() - t0)

# --- 鍗曞厓灞炴€э紙numpy 缁熻锛?---
m = keep
forest = (wc == 10) | (wc == 20)
built = (wc == 50)

def agg(a, mask=None):
    src = a[land] if mask is None else a[land & mask]
    return src

rows = []
for k in range(1, keep.sum() + 1):
    sel = (unit == k) & land
    if not sel.any():
        continue
    sl = slope[sel]
    rows.append((k, sel.sum() * 900.0 / 1e6, sl.mean(), sl.max(),
                 (sl >= 25).mean(), relief5[sel].mean(), twi[sel].mean(),
                 curv[sel].mean(), dem[sel].min(), dem[sel].max(), dem[sel].mean(),
                 forest[sel].mean(), built[sel].mean()))

import csv
with open(os.path.join(outdir, 'units.csv'), 'wb') as f:
    w = csv.writer(f)
    w.writerow(['uid', 'area_km2', 'slope_mean', 'slope_max', 'steep_frac',
                'relief5_mean', 'twi_mean', 'curv_mean', 'elev_min', 'elev_max',
                'elev_mean', 'forest_frac', 'built_frac'])
    for r in rows:
        w.writerow(['%.4f' % v if isinstance(v, float) else v for v in r])
print 'csv rows', len(rows)
print 'DONE %.1fs' % (time.time() - t0)

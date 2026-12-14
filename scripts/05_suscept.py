# -*- coding: utf-8 -*-
"""05 鍧′綋鏄撳彂鎬э細鍗曞厓绾у洜瀛愭墦鍒?+ 鍔犳潈姹傚拰銆?   杈撳嚭 out\suscept.csv锛堝悇鍥犲瓙寰楀垎涓?S锛夈€乺asters\S_unit.tif锛堝崟鍏冨垎鍊硷紝鐢ㄤ簬鍒跺浘锛?"""
import arcpy, os, sys, csv
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib

base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
rast = os.path.join(base, 'data', 'work', 'rasters')
outdir = os.path.join(base, 'data', 'out')

W = dict(slope=0.28, relief=0.18, steep=0.18, twi=0.14, curv=0.12, cover=0.10)


def score_slope(v):
    for th, s in ((12, 0.15), (18, 0.35), (24, 0.60), (30, 0.80)):
        if v < th:
            return s
    return 1.0


def score_relief(v):
    for th, s in ((35, 0.20), (50, 0.40), (65, 0.60), (85, 0.80)):
        if v < th:
            return s
    return 1.0


def score_steep(v):
    for th, s in ((0.15, 0.20), (0.30, 0.40), (0.50, 0.60), (0.70, 0.80)):
        if v < th:
            return s
    return 1.0


def score_twi(v):
    for th, s in ((5.4, 0.20), (5.8, 0.40), (6.2, 0.60), (7.0, 0.80)):
        if v < th:
            return s
    return 1.0


def score_curv(v):
    # 鍓栭潰鏇茬巼锛氳礋鍊间负鍑瑰舰锛堟眹姘淬€佹槗绉按锛夛紝鍒嗗€奸珮
    if v < -0.10:
        return 0.85
    if v < -0.03:
        return 0.65
    if v < 0.03:
        return 0.50
    if v < 0.10:
        return 0.35
    return 0.20


COVER = {10: 0.80, 20: 0.90, 30: 0.90, 40: 0.50, 50: 0.20, 60: 1.00, 80: 0.0, 90: 0.0, 95: 0.0}

rows = list(csv.DictReader(open(os.path.join(outdir, 'units.csv'))))
wc = lib.np_read(os.path.join(rast, 'wc_align.tif'), 0)
unit = lib.np_read(os.path.join(rast, 'units.tif'), 0)
out = []
for r in rows:
    uid = int(r['uid'])
    sel = unit == uid
    vals = wc[sel]
    cover = float(np.mean([COVER.get(int(v), 0.5) for v in vals])) if vals.size else 0.5
    fs = [score_slope(float(r['slope_mean'])), score_relief(float(r['relief5_mean'])),
          score_steep(float(r['steep_frac'])), score_twi(float(r['twi_mean'])),
          score_curv(float(r['curv_mean'])), cover]
    S = (W['slope'] * fs[0] + W['relief'] * fs[1] + W['steep'] * fs[2] +
         W['twi'] * fs[3] + W['curv'] * fs[4] + W['cover'] * fs[5])
    out.append(dict(uid=uid, area_km2=r['area_km2'], slope_mean=r['slope_mean'],
                    relief5_mean=r['relief5_mean'], steep_frac=r['steep_frac'],
                    twi_mean=r['twi_mean'], curv_mean=r['curv_mean'],
                    cover=round(cover, 3), f_slope=fs[0], f_relief=fs[1], f_steep=fs[2],
                    f_twi=fs[3], f_curv=fs[4], S=round(S * 100, 1)))

with open(os.path.join(outdir, 'suscept.csv'), 'wb') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    for r in out:
        w.writerow(r)

S = np.array([r['S'] for r in out])
print 'S mean %.1f  pct' % S.mean(), np.percentile(S, [5, 25, 50, 75, 95]).round(1)

# 鍗曞厓鍒嗗€兼爡鏍硷紙鍒跺浘鐢級
su = np.zeros(unit.shape, np.float32) - 9999
for r in out:
    su[unit == r['uid']] = r['S']
lib.np_write(su, os.path.join(gdb, 'dem30'), os.path.join(rast, 'S_unit.tif'))
print 'wrote S_unit.tif; units=%d' % len(out)

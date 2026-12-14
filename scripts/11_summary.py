# -*- coding: utf-8 -*-
"""汇总写作要用的关键数字，输出 data\out\summary.txt"""
import csv, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib, arcpy

base = os.path.abspath('.')
gdb = os.path.join(base, 'data', 'work', 'hys.gdb')
rast = os.path.join(base, 'data', 'work', 'rasters')
out = os.path.join(base, 'data', 'out')

dem = lib.np_read(os.path.join(gdb, 'dem30'))
slope = lib.np_read(os.path.join(gdb, 'slope'))
wc = lib.np_read(os.path.join(rast, 'wc_align.tif'), 0)
unit = lib.np_read(os.path.join(rast, 'units.tif'), 0)
lines = []
lines.append('grid %dx%d total %d' % (dem.shape[0], dem.shape[1], dem.size))
valid = dem > -9000
lines.append('valid %d (%.1f%%), nodata %d (%.1f%%)' % (
    valid.sum(), 100.0 * valid.sum() / dem.size, (~valid).sum(), 100.0 * (~valid).sum() / dem.size))
lines.append('elev min %.1f max %.1f mean %.1f median %.1f' % (
    dem[valid].min(), dem[valid].max(), dem[valid].mean(), np.median(dem[valid])))
for th in (8, 15, 25, 35):
    m = (slope >= th) & valid
    lines.append('slope>=%d: %d cells %.1f%% %.1f km2' % (th, m.sum(), 100.0 * m.sum() / valid.sum(),
                                                         m.sum() * 900.0 / 1e6))
lines.append('slope mean %.1f max %.1f' % (slope[valid].mean(), slope[valid].max()))
cls = {10: 'Tree', 20: 'Shrub', 30: 'Grass', 40: 'Crop', 50: 'Built', 60: 'Bare', 80: 'Water',
       90: 'Wetland', 95: 'Mangrove'}
for k, n in cls.items():
    m = wc == k
    if m.sum():
        lines.append('LC %-8s %6d cells %5.1f%% %6.1f ha' % (n, m.sum(), 100.0 * m.sum() / wc.size,
                                                             m.sum() * 900.0 / 1e4))
nu = len(np.unique(unit[unit > 0]))
lines.append('units %d, total area %.1f km2' % (nu, (unit > 0).sum() * 900.0 / 1e6))

sus = list(csv.DictReader(open(os.path.join(out, 'suscept.csv'))))
S = np.array([float(r['S']) for r in sus])
lines.append('S mean %.1f min %.1f max %.1f' % (S.mean(), S.min(), S.max()))
for k in ('f_slope', 'f_relief', 'f_steep', 'f_twi', 'f_curv', 'cover'):
    v = np.array([float(r[k]) for r in sus])
    lines.append('  factor %-9s mean %.3f sd %.3f' % (k, v.mean(), v.std()))

rank = list(csv.DictReader(open(os.path.join(out, 'rank.csv'))))
lines.append('units with E2>0: %d' % sum(1 for r in rank if float(r['E2']) > 0))
E = np.array([float(r['E2']) for r in rank])
lines.append('E2 total %.1f ha, max %.2f, p50(nonzero) %.2f' % (
    E.sum(), E.max(), np.median(E[E > 0])))
lines.append('--- top10 ---')
for r in rank[:10]:
    lines.append('uid%-4s S=%5.1f E2=%5.2f P=%.3f freq=%s area=%s slope=%s relief=%s' % (
        r['uid'], float(r['S']), float(r['E2']), float(r['P']), r['top5freq'], r['area'],
        r['slope'], r['relief']))

g = list(csv.DictReader(open(os.path.join(out, 'gnss.csv'))))
lines.append('--- gnss ---')
for r in g:
    lines.append('uid%-4s %s occ=%5.1f az=%3s slope=%5.1f elev=%6.1f distB=%5.0f' % (
        r['uid'], r['band'], float(r['occ']), r['occ_az'], float(r['slope']),
        float(r['elev']), float(r['dist_built'])))
occ = np.array([float(r['occ']) for r in g])
lines.append('occ mean %.1f min %.1f max %.1f' % (occ.mean(), occ.min(), occ.max()))

txt = '\n'.join(lines)
open(os.path.join(out, 'summary.txt'), 'w').write(txt)
print txt

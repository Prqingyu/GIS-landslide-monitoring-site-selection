# -*- coding: utf-8 -*-
"""v2 GNSS 候选点筛选（与 v1 09_gnss.py 的规则一致，但用于 v2 风险前五、并改为全候选遍历）。

输入：v2_final_rank.csv（按 R 排序的 439 单元）、units/slope/aspect/wc/dem 的 npy。
规则：对每个优先坡体按高程 33/66 分位分 下/中/上 三带；每带枚举全部候选格：
  10<=slope<=28°, wc not in (50,80), 距最近建成区格中心>=20m；
  在 600m 视距、36 方位、30m 步长、DEM 双线性、观测高度+2m 下算 max 遮挡仰角，
  选遮挡角最小者。不做 RC/测量结论，仅 GNSS 初选。
输出：data/v2/out/gnss_v2.csv
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / 'data' / 'v2' / 'out'
NPY = BASE / 'data' / 'out' / 'npy'

EYE = 2.0
RMAX = 600.0
STEP = 30.0
NAZ = 36
CELL = 30.0


def main():
    meta = json.loads((NPY / 'meta.json').read_text(encoding='utf-8'))
    DEM = np.load(NPY / 'dem.npy').astype('float64')
    SLOPE = np.load(NPY / 'slope.npy').astype('float64')
    ASPECT = np.load(NPY / 'aspect.npy').astype('float64')
    UNIT = np.load(NPY / 'units.npy').astype('int32')
    WC = np.load(NPY / 'wc.npy').astype('int32')
    H, W = DEM.shape
    BR, BC = np.where(WC == 50)
    ext_xmin = meta['xmin']; ext_ymax = meta['ymax']

    def sample(x, y):
        x0 = int(math.floor(x)); y0 = int(math.floor(y))
        if x0 < 0 or y0 < 0 or x0 >= W - 1 or y0 >= H - 1:
            return None
        fx = x - x0; fy = y - y0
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
        d = np.sqrt((BR.astype(float) - r) ** 2.0 + (BC.astype(float) - c) ** 2.0) * CELL
        return float(d.min())

    rank = pd.read_csv(OUT / 'v2_final_rank.csv').sort_values('priority_rank').head(5)
    rows = []
    t0 = time.time()
    for _, rec in rank.iterrows():
        uid = int(rec['uid'])
        rr, cc = np.where(UNIT == uid)
        zs = DEM[rr, cc]
        q1, q2 = np.percentile(zs, [33, 66])
        bands = [('下', zs <= q1), ('中', (zs > q1) & (zs <= q2)), ('上', zs > q2)]
        for bname, bm in bands:
            idx = np.where(bm)[0]
            elig = 0
            best = None
            for i in idx:
                r, c = int(rr[i]), int(cc[i])
                sl = SLOPE[r, c]
                if sl < 10 or sl > 28:
                    continue
                if WC[r, c] in (50, 80):
                    continue
                db = dist_built(r, c)
                if db < 20:
                    continue
                elig += 1
                occ, baz = occlusion(r, c)
                if best is None or (occ, r, c) < (best[0], best[1], best[2]):
                    best = (occ, r, c, baz, sl, db)
            if best is None:
                print('no eligible cell', uid, bname, 'band n', len(idx), flush=True)
                continue
            occ, r, c, baz, sl, db = best
            x = ext_xmin + (c + 0.5) * CELL
            y = ext_ymax - (r + 0.5) * CELL
            rows.append(dict(uid=uid, band=bname, x=round(x, 1), y=round(y, 1),
                             elev=round(float(DEM[r, c]), 1), slope=round(float(sl), 1),
                             aspect=round(float(ASPECT[r, c]), 0), lc=int(WC[r, c]),
                             occ=round(occ, 1), occ_az=int(baz), dist_built=round(db, 1),
                             S=round(float(rec['S_used']), 2), E_ha=round(float(rec['E_ha']), 3),
                             R=round(float(rec['R']), 3), priority_rank=int(rec['priority_rank']),
                             n_eligible=int(elig), occ_le15=bool(occ <= 15.0)))
            print('uid', uid, bname, 'elig', elig, 'occ', round(occ, 1),
                  'elev', round(float(DEM[r, c]), 1), 'slope', round(float(sl), 1), flush=True)
    g = pd.DataFrame(rows)
    g.to_csv(OUT / 'gnss_v2.csv', index=False, encoding='utf-8')
    print('points', len(g), 'time', round(time.time() - t0, 1))
    print(g.to_string(index=False))


if __name__ == '__main__':
    main()

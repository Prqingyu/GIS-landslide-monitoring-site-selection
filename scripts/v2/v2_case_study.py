# -*- coding: utf-8 -*-
"""典型坡体 U376 的路径轨迹与 A–D 同源路径剖面数据。

选择 U376 是因为它不在最终前五（只作机理示例），但在 D 下出现“沿陡坡保持方向→
坡折进入缓坡→延伸约 30 m”的典型过程，C/D 与 B 的主路径在坡折后不同。
输出：data/v2/out/case_U376_paths.csv, case_U376_summary.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import v2_motion as M

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / 'data' / 'v2' / 'out'
UID = 376
PHI = 25.0
MU = math.tan(math.radians(PHI))
VMAX = 20.0
EMAX = VMAX * VMAX / (2.0 * 9.81)
E0 = 0.0


def energy_of(e, c, nb, k):
    dz = G.zf[c] - G.zf[nb]
    en = e + dz - MU * float(M.DIST[k])
    if en <= 0:
        return None
    return min(en, EMAX)


def weight_of(c, e, pd, k, use_inertia):
    nb = int(G.nb[c, k])
    if nb < 0:
        return None
    en = energy_of(e, c, nb, k)
    if en is None:
        return None
    dz = G.zf[c] - G.zf[nb]
    L = float(M.DIST[k])
    if dz > 0:
        ws = (dz / L) ** 4.0
    elif e > 0:
        ws = 0.02 * (max(en, 1e-12) / max(e, 1e-12)) ** 4.0
    else:
        ws = 0.0
    if ws <= 0:
        return None
    wi = 1.0
    if use_inertia and pd != 8:
        delta = abs(k - pd) % 8
        delta = min(delta, 8 - delta)
        wi = float(M.PERSIST['proportional'][delta])
    w = ws * wi
    if w <= 0:
        return None
    return w, int(nb), en, L


def greedy(source, use_inertia):
    c = int(source); e = E0; pd = 8; dist = 0.0
    rows = [dict(step=0, dist=0.0, row=c // G.W, col=c % G.W,
                 elev=float(G.zf[c]), slope=float(G.sf[c]), energy=0.0)]
    while True:
        choices = []
        for k in range(8):
            r = weight_of(c, e, pd, k, use_inertia)
            if r is not None:
                w, nb, en, L = r
                choices.append((w, k, nb, en, L))
        if not choices:
            break
        sw = sum(x[0] for x in choices)
        kept = [x for x in choices if x[0] / sw >= 0.02]
        if not kept:
            kept = [max(choices, key=lambda x: x[0])]
        kept = sorted(kept, key=lambda x: -x[0])[:4]
        w, k, nb, en, L = kept[0]
        dist += L; c = nb; e = en; pd = k
        rows.append(dict(step=len(rows), dist=dist, row=c // G.W, col=c % G.W,
                         elev=float(G.zf[c]), slope=float(G.sf[c]), energy=float(e)))
    return rows


def d8_sflm(source):
    c = int(source); e = E0; dist = 0.0
    rows = [dict(step=0, dist=0.0, row=c // G.W, col=c % G.W,
                 elev=float(G.zf[c]), slope=float(G.sf[c]), energy=0.0)]
    for _ in range(100):
        k = M.D8.get(int(G.fdirf[c]), -1)
        if k < 0:
            break
        nb = int(G.nb[c, k])
        if nb < 0:
            break
        en = energy_of(e, c, nb, k)
        if en is None:
            break
        e = en; dist += float(M.DIST[k]); c = nb
        rows.append(dict(step=len(rows), dist=dist, row=c // G.W, col=c % G.W,
                         elev=float(G.zf[c]), slope=float(G.sf[c]), energy=float(e)))
    return rows


def d8_fixed_S2(source):
    c = int(source); z0 = G.zf[c]; dist = 0.0
    rows = [dict(step=0, dist=0.0, row=c // G.W, col=c % G.W,
                 elev=float(G.zf[c]), slope=float(G.sf[c]), energy=np.nan)]
    for _ in range(40):
        k = M.D8.get(int(G.fdirf[c]), -1)
        if k < 0:
            break
        nb = int(G.nb[c, k])
        if nb < 0:
            break
        dist2 = dist + float(M.DIST[k])
        drop = z0 - G.zf[nb]
        if drop <= 0 or drop > 200.0 or dist2 > 800.0:
            break
        # 在 A_S2 情景的 500m/150m 约束内仅画到首个越界点
        if dist2 > 500.0 or drop > 150.0:
            break
        dist = dist2; c = nb
        rows.append(dict(step=len(rows), dist=dist, row=c // G.W, col=c % G.W,
                         elev=float(G.zf[c]), slope=float(G.sf[c]), energy=np.nan))
    return rows


G = M.Grid()


def main():
    src = G.src_by_uid[UID]
    # 以 D 的最长主路径源格为共同起点
    best = None
    for s in src:
        r = greedy(s, True)
        if best is None or r[-1]['dist'] > best[1][-1]['dist']:
            best = (int(s), r)
    source = best[0]
    paths = {
        'A_S2': d8_fixed_S2(source),
        'B_phi25': d8_sflm(source),
        'C_phi25': greedy(source, False),
        'D_phi25': best[1],
    }
    # 把 row/col 加 x/y
    meta = json.loads((BASE / 'data/out/npy/meta.json').read_text(encoding='utf-8'))
    allrows = []
    for mod, rr in paths.items():
        for r in rr:
            r = dict(r)
            r['x'] = round(meta['xmin'] + (r['col'] + 0.5) * meta['cell'], 2)
            r['y'] = round(meta['ymax'] - (r['row'] + 0.5) * meta['cell'], 2)
            r['model'] = mod
            allrows.append(r)
    df = pd.DataFrame(allrows)
    df.to_csv(OUT / 'case_U376_paths.csv', index=False, encoding='utf-8')

    # 单位全源指纹(到达像元数) + 起点信息
    A = M.d8_fixed(G, UID, 500.0, 150.0)
    B = M.d8_sflm(G, UID, PHI, e0=0.0, vmax=VMAX)
    C = M.mfd(G, UID, PHI, e0=0.0, vmax=VMAX, use_inertia=False)
    D = M.mfd(G, UID, PHI, e0=0.0, vmax=VMAX, use_inertia=True)
    summ = {
        'uid': UID, 'source_cell_flat': source,
        'source_rc': [int(source // G.W), int(source % G.W)],
        'source_elev_m': round(float(G.zf[source]), 1),
        'source_slope_deg': round(float(G.sf[source]), 1),
        'paths': {k: {'n_steps': len(v), 'dist_m': round(float(v[-1]['dist']), 1),
                       'end_elev_m': round(float(v[-1]['elev']), 1),
                       'end_slope_deg': round(float(v[-1]['slope']), 1),
                       'energy_end': (None if np.isnan(v[-1]['energy']) else round(float(v[-1]['energy']), 2)),
                       'lowest_slope_deg': round(float(min(x['slope'] for x in v)), 1)}
                  for k, v in paths.items()},
        'whole_unit': {'A_S2_reach_cells': int(len(A['reached'])),
                       'B_phi25_reach_cells': int(len(B['reached'])),
                       'C_phi25_reach_cells': int(len(C['reached'])),
                       'D_phi25_reach_cells': int(len(D['reached']))},
    }
    # low-slope extension along same-source D path: first slope<=15 and last distance
    d = paths['D_phi25']
    idx = [i for i, x in enumerate(d) if x['slope'] <= 15.0]
    summ['D_from_this_source_low_ext_m'] = round(float(d[-1]['dist'] - d[idx[0]]['dist']), 1) if idx else 0.0
    summ['D_energy_peak_m'] = round(float(max(x['energy'] for x in d)), 2)
    with open(OUT / 'case_U376_summary.json', 'w', encoding='utf-8') as f:
        json.dump(summ, f, ensure_ascii=False, indent=2)
    print(json.dumps(summ, ensure_ascii=False, indent=2))
    print(df.groupby('model').tail(1)[['model','step','dist','elev','slope','energy']].to_string(index=False))


if __name__ == '__main__':
    main()

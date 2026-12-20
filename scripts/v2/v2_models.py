# -*- coding: utf-8 -*-
"""v2 A–D 四组路径/行程模型的全量对照（439 单元 × 3 情景），并算暴露 E。

A = 原始 D8 + 固定 300/500/800 m 与 100/150/200 m 落差（复刻 v1 06_runout.py 的规则）；
B = D8 + SFLM 能量高度；C = 多方向 + SFLM（无惯性）；D = 多方向 + Flow-R 持续性 + SFLM。
B/C/D 默认 e0=0（V0=0，Flow-R 原文未给初始速度，此为本研究明确假设），Vmax=15 m/s，
x=4，persistence=proportional，p_min=0.02，topk=4，up_eps=0.02，break_loss=0。
所有能量 Δh 用原始 DEM 高程，不用填洼高程。
运行：python scripts/v2/v2_models.py   （先用 scripts/v2/16_v2_curvature.py 生成本地曲率）
"""
from __future__ import annotations

import json
import math
import time
import tracemalloc
from pathlib import Path

import numpy as np
import pandas as pd

import v2_motion as M

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / 'data' / 'v2' / 'out'
MASK_DIR = OUT / 'masks'
MASK_DIR.mkdir(parents=True, exist_ok=True)

A_SCEN = [('A_S1', 300.0, 100.0), ('A_S2', 500.0, 150.0), ('A_S3', 800.0, 200.0)]
PHI_SCEN = [('phi30', 30.0), ('phi25', 25.0), ('phi20', 20.0)]
COMMON = dict(e0=0.0, vmax=20.0, x=4.0, persistence='proportional', p_min=0.02,
              topk=4, up_eps=0.02, break_loss=0.0)

MODEL_LABEL = {
    'A': 'A：D8 + 固定行程/落差',
    'B': 'B：D8 + SFLM',
    'C': 'C：多方向 + SFLM（无惯性）',
    'D': 'D：多方向 + Flow-R 持续性 + SFLM',
}


def startable_source_count(G, phi_deg, model):
    mu = math.tan(math.radians(phi_deg))
    n = 0
    for c in np.where(G.src)[0]:
        ok = False
        for k in range(8):
            nb = int(G.nb[c, k])
            if nb < 0:
                continue
            dz = G.zf[c] - G.zf[nb]
            if dz - mu * float(M.DIST[k]) > 0:
                if model == 'B':
                    # B 只允许沿 D8 方向，看 D8 的方向是否可行
                    kd = M.D8.get(int(G.fdirf[c]), -1)
                    if k != kd:
                        continue
                ok = True
                break
        n += int(ok)
    return n


def run_one(G, uids, model, scen, runner):
    t0 = time.perf_counter()
    tracemalloc.start()
    results = {}
    for u in uids:
        results[u] = {'x': runner(u)}
    t1 = time.perf_counter()
    expo = M.exposure_from_results(G, results, ['x'], uids)
    t2 = time.perf_counter()
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    rows = []
    for u in uids:
        r = results[u]['x']
        rows.append({
            'uid': int(u), 'model': model, 'scenario': scen,
            'E_ha': expo[u]['E_x_ha'], 'reach_cells': expo[u]['reach_x_cells'],
            'reach_km2': expo[u]['reach_x_km2'],
            'dmax_m': round(float(r['dmax']), 2),
            'dmean_m': round(float(r['dmean']), 2),
            'lowext_m': round(float(r['lowext']), 2),
            'states': int(r['states']), 'expanded': int(r['expanded']),
        })
    # union mask / per-cell source-unit overlap
    count = np.zeros(G.N, dtype='int16')
    for u in uids:
        count[results[u]['x']['reached']] += 1
    union = count > 0
    np.savez_compressed(MASK_DIR / f'{model}_{scen}.npz', union=union.reshape(G.H, G.W),
                        nsrc=count.reshape(G.H, G.W).astype('int16'))
    g = expo['__global__']['x']
    dfm = pd.DataFrame(rows)
    summary = {
        'model': model, 'model_label': MODEL_LABEL[model], 'scenario': scen,
        'n_units': len(uids),
        'union_cells': int(g['union_cells']),
        'union_area_km2': g['union_area_km2'],
        'built_touched_cells': g['built_touched_cells'],
        'E_total_ha': g['E_total_ha'],
        'n_units_with_E': int((dfm['E_ha'] > 0).sum()),
        'E_max_ha': round(float(dfm['E_ha'].max()), 3),
        'E_mean_ha': round(float(dfm['E_ha'].mean()), 3),
        'reach_sum_cells': int(dfm['reach_cells'].sum()),
        'unit_reach_mean_cells': round(float(dfm['reach_cells'].mean()), 1),
        'dmax_mean_m': round(float(dfm['dmax_m'].mean()), 1),
        'dmax_p50_m': round(float(dfm['dmax_m'].median()), 1),
        'dmax_p90_m': round(float(dfm['dmax_m'].quantile(0.9)), 1),
        'dmax_max_m': round(float(dfm['dmax_m'].max()), 1),
        'dmean_mean_m': round(float(dfm['dmean_m'].mean()), 1),
        'lowext_mean_m': round(float(dfm['lowext_m'].mean()), 1),
        'lowext_max_m': round(float(dfm['lowext_m'].max()), 1),
        'n_units_lowext>0': int((dfm['lowext_m'] > 0).sum()),
        'units_union_ge2': int((count >= 2).sum()),
        'units_union_ge3': int((count >= 3).sum()),
        'mean_units_per_union_cell': round(float(count[union].mean()), 2),
        'max_units_per_union_cell': int(count.max()),
        'built_cells_ge2': int(((count >= 2) & (G.wcf == 50)).sum()),
        'built_cells_ge3': int(((count >= 3) & (G.wcf == 50)).sum()),
        'mean_units_per_built_touched': round(float(count[(union) & (G.wcf == 50)].mean()), 2),
        'runtime_s': round(t2 - t0, 2),
        'compute_s': round(t1 - t0, 2),
        'exposure_s': round(t2 - t1, 2),
        'peak_traced_mb': round(peak / 1024 / 1024, 1),
    }
    return rows, summary


def main():
    G = M.Grid()
    uids = sorted(G.src_by_uid)
    # 与 v1 输出对齐：源格数
    print('sources', int(G.src.sum()), 'units with source', len(uids))
    allrows, summaries = [], []
    for model in ['A', 'B', 'C', 'D']:
        if model == 'A':
            for scen, L, D in A_SCEN:
                rows, s = run_one(G, uids, model, scen,
                                  lambda u, L=L, D=D: M.d8_fixed(G, u, L, D))
                s['parameter'] = f'Lmax={L:g}m, Dmax={D:g}m'
                allrows += rows; summaries.append(s); print(s)
        else:
            for scen, phi in PHI_SCEN:
                if model == 'B':
                    runner = lambda u, phi=phi: M.d8_sflm(G, u, phi, **COMMON)
                elif model == 'C':
                    runner = lambda u, phi=phi: M.mfd(G, u, phi, use_inertia=False, **COMMON)
                else:
                    runner = lambda u, phi=phi: M.mfd(G, u, phi, use_inertia=True, **COMMON)
                rows, s = run_one(G, uids, model, scen, runner)
                s['parameter'] = f'phi={phi:g}°, e0=0m, Vmax=20m/s'
                # 0 初始能量下可启动源格：只统计，不改传播
                s['startable_src_cells'] = int(startable_source_count(G, phi, model))
                s['startable_src_frac'] = round(s['startable_src_cells'] / int(G.src.sum()), 4)
                allrows += rows; summaries.append(s); print(s)

    pd.DataFrame(allrows).to_csv(OUT / 'model_units_metrics.csv', index=False, encoding='utf-8')
    sd = pd.DataFrame(summaries)
    sd.to_csv(OUT / 'model_scenario_summary.csv', index=False, encoding='utf-8')
    print('wrote', len(allrows), 'rows')


if __name__ == '__main__':
    main()

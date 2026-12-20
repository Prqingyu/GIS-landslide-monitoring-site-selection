# -*- coding: utf-8 -*-
"""D 模型（多方向+proportional惯性+SFLM，φ=25°）的 OAT 参数敏感性。
基准：e0=0, Vmax=20, x=4, persistence=proportional, p_min=.02, topk=4,
      up_eps=.02, break_loss=0（主方案 D_phi25）。
TWI/断层/AHP 权重的敏感性见 v2_ahp_sensitivity.py；φ 三情景见 model_scenario_summary。
输出 v2_motion_sensitivity.csv, v2_motion_sensitivity_summary.json
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

import v2_motion as M
import v2_models as VM

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / 'data' / 'v2' / 'out'

BASE_KW = dict(e0=0.0, vmax=20.0, x=4.0, persistence='proportional', p_min=0.02,
               topk=4, up_eps=0.02, break_loss=0.0)
PHI = 25.0

VARIANTS = [
    ('e0', 'e0=1.0 m', dict(e0=1.0)),
    ('e0', 'e0=3.4 m', dict(e0=3.4)),
    ('vmax', 'Vmax=10 m/s', dict(vmax=10.0)),
    ('vmax', 'Vmax=15 m/s', dict(vmax=15.0)),
    ('vmax', 'Vmax=25 m/s', dict(vmax=25.0)),
    ('x', 'x=2', dict(x=2.0)),
    ('x', 'x=6', dict(x=6.0)),
    ('persistence', 'cosines', dict(persistence='cosines')),
    ('persistence', 'gamma', dict(persistence='gamma')),
    ('p_min', 'p_min=0.005', dict(p_min=0.005)),
    ('p_min', 'p_min=0.05', dict(p_min=0.05)),
    ('topk', 'topk=3', dict(topk=3)),
    ('topk', 'topk=6', dict(topk=6)),
    ('up_eps', 'up_eps=0.01', dict(up_eps=0.01)),
    ('up_eps', 'up_eps=0.05', dict(up_eps=0.05)),
    ('break_loss', 'break_loss=0.1 (break_deg=10)', dict(break_loss=0.1)),
    ('break_loss', 'break_loss=0.2 (break_deg=10)', dict(break_loss=0.2)),
]


def summarize_run(G, uids, kw):
    t0 = time.perf_counter()
    results = {u: {'x': M.mfd(G, u, PHI, **kw)} for u in uids}
    expo = M.exposure_from_results(G, results, ['x'], uids)
    df = pd.DataFrame({
        'uid': uids,
        'E_ha': [expo[u]['E_x_ha'] for u in uids],
        'reach_cells': [expo[u]['reach_x_cells'] for u in uids],
    })
    g = expo['__global__']['x']
    return df, g, time.perf_counter() - t0


def main():
    G = M.Grid()
    uids = sorted(G.src_by_uid)
    susc = pd.read_csv(OUT / 'suscept_v2_scores.csv')[['uid', 'S_COMBO_MUL']]
    base = pd.read_csv(OUT / 'v2_final_rank.csv')[['uid', 'R']].rename(columns={'R': 'R_base'})
    # freeze the baseline S min/max so variant normalized scores remain comparable in spirit
    S = susc.set_index('uid')['S_COMBO_MUL']

    rows = []
    for cat, label, changes in VARIANTS:
        kw = dict(BASE_KW); kw.update(changes)
        df, g, elapsed = summarize_run(G, uids, kw)
        d = df.merge(susc, on='uid')
        d['S_n'] = (d['S_COMBO_MUL'] - d['S_COMBO_MUL'].min()) / (d['S_COMBO_MUL'].max() - d['S_COMBO_MUL'].min())
        d['E_n'] = d['E_ha'] / d['E_ha'].max() if d['E_ha'].max() > 0 else 0.0
        d['R'] = d['S_n'] * d['E_n']
        baseR = base.set_index('uid')['R_base'].reindex(d['uid']).to_numpy()
        sp = float(np.corrcoef(pd.Series(d['R']).rank(), pd.Series(baseR).rank())[0, 1])
        pos = (d['R'].to_numpy() > 0) | (baseR > 0)
        sp_pos = float(np.corrcoef(pd.Series(d['R'][pos]).rank(), pd.Series(baseR[pos]).rank())[0, 1])
        top = d.nlargest(5, 'R')['uid'].tolist()
        base_top = base.nlargest(5, 'R_base')['uid'].tolist()
        simple_start = None
        if 'e0' in changes:
            # 与 e0 相关的启动数（e0>0时需加上 e0 的阈值；粗算：所有源格中至少在初始能量下可走的）
            simple_start = int(VM.startable_source_count(G, PHI, 'D')) if changes.get('e0', 0) == 0 else None
        rows.append({
            'category': cat, 'variant': label, 'parameter_changes': json.dumps(changes, ensure_ascii=False),
            'union_area_km2': round(float(g['union_area_km2']), 3),
            'E_total_ha': round(float(g['E_total_ha']), 2),
            'n_units_with_E': int((d['E_ha'] > 0).sum()),
            'top5_R': ';'.join(map(str, top)),
            'top5_overlap_vs_base': round(len(set(top) & set(base_top)) / 5.0, 2),
            'spearman_R_vs_base': round(sp, 4),
            'spearman_R_vs_base_positive_union': round(sp_pos, 4),
            'runtime_s': round(elapsed, 2),
        })
        print(cat, label, rows[-1], flush=True)
        # 大敏感项保存 per-unit，用于后续画图/复核 (不存 R=0 的所有)
        if cat in ('e0', 'vmax', 'break_loss') and label in ('e0=3.4 m', 'Vmax=10 m/s', 'Vmax=15 m/s', 'break_loss=0.1 (break_deg=10)'):
            d[['uid', 'E_ha', 'reach_cells', 'R']].to_csv(
                OUT / ('sensitivity_units_' + label.split()[0].replace('=', '_').replace('/', '_') + '.csv'),
                index=False, encoding='utf-8')
    pd.DataFrame(rows).to_csv(OUT / 'v2_motion_sensitivity.csv', index=False, encoding='utf-8')
    baseE = float(pd.read_csv(OUT / 'v2_final_rank.csv')['E_ha'].sum())
    summ = {
        'base': 'D phi25 e0=0 Vmax20 x4 proportional p_min.02 topk4 up_eps.02 break_loss0',
        'n_variants': len(rows),
        'min_spearman_R': round(float(pd.DataFrame(rows)['spearman_R_vs_base'].min()), 3),
        'min_top5_overlap': float(pd.DataFrame(rows)['top5_overlap_vs_base'].min()),
        'largest_E_change': sorted(rows, key=lambda r: -abs(r['E_total_ha'] - baseE))[:3],
    }
    with open(OUT / 'v2_motion_sensitivity_summary.json', 'w', encoding='utf-8') as f:
        json.dump(summ, f, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()

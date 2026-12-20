# -*- coding: utf-8 -*-
"""v2 易发性敏感性：
  1) TWI 统计量、距断层统计量替代 → 重新跑 CRITIC+组合，比较 S 排序；
  2) AHP / CRITIC / 组合 / 分级组合 / v1 S 的 top5 与秩相关；
  3) 组合权重的 OAT ±20% 扰动（AHP 或 CRITIC 一侧扰动）与线性 α。
输出：suscept_twi_alternatives.csv, suscept_fault_alternatives.csv,
      suscept_variant_top5.csv, suscept_weight_sensitivity.csv, ahp_sensitivity_summary.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import v2_ahp as A

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / 'data' / 'v2' / 'out'


def top5(series_uid, values, k=5):
    d = pd.DataFrame({'uid': series_uid, 'v': values})
    return d.nlargest(k, 'v')['uid'].astype(int).tolist()


def spearman(a, b):
    return float(np.corrcoef(pd.Series(a).rank(), pd.Series(b).rank())[0, 1])


def alt_U(df, twi_col, fault_col):
    cols = [('slope', 'slope_mean', 1), ('fault', fault_col, -1),
            ('twi', twi_col, 1), ('plan', 'plan_curv_mean', -1)]
    return np.column_stack([A.standardized(df[c].to_numpy(dtype=float), d)
                            for _, c, d in cols])


def alt_scores(df, twi_col, fault_col):
    U = alt_U(df, twi_col, fault_col)
    wa = A.ahp_weights(A.AHP_MATRIX)[0]['weight'].to_numpy()
    cd = A.critic_weights(U, A.FACTOR_ORDER)
    wc = cd['weight'].to_numpy()
    wm = np.sqrt(wa * wc)
    wm = wm / wm.sum()
    s = 100.0 * (U @ wm)
    return s, wm, wc


def main():
    df = pd.read_csv(OUT / 'units_v2.csv')
    s = pd.read_csv(OUT / 'suscept_v2_scores.csv')
    base = s['S_COMBO_MUL'].to_numpy()
    uid = s['uid'].to_numpy()

    # --- TWI alternatives（保持其它因子与主方案一致）
    twi_rows = []
    for col, label in A.TWI_ALTERNATIVES.items():
        sv, wm, wc = alt_scores(df, col, 'fault_mean_m')
        twi_rows.append({
            'twi_column': col, 'label': label,
            'spearman_S_vs_main': round(spearman(sv, base), 4),
            'top5_S': ';'.join(map(str, top5(uid, sv))),
            'top5_overlap_vs_main': round(len(set(top5(uid, sv)) & set(top5(uid, base))) / 5.0, 2),
            'w_CRITIC_slope': round(wc[0], 3), 'w_CRITIC_fault': round(wc[1], 3),
            'w_CRITIC_twi': round(wc[2], 3), 'w_CRITIC_plan': round(wc[3], 3),
            'w_COMBO_MUL_twi': round(wm[2], 3),
            'mean': round(float(df[col].mean()), 3), 'sd': round(float(df[col].std()), 3),
        })
    twi_df = pd.DataFrame(twi_rows).sort_values('twi_column')
    twi_df.to_csv(OUT / 'suscept_twi_alternatives.csv', index=False, encoding='utf-8')

    # --- fault statistics alternatives
    fault_rows = []
    for col, label in A.FAULT_ALTERNATIVES.items():
        if col not in df.columns:
            continue
        sv, wm, wc = alt_scores(df, 'twi_frac70', col)
        fault_rows.append({
            'fault_column': col, 'label': label,
            'spearman_S_vs_main': round(spearman(sv, base), 4),
            'top5_S': ';'.join(map(str, top5(uid, sv))),
            'top5_overlap_vs_main': round(len(set(top5(uid, sv)) & set(top5(uid, base))) / 5.0, 2),
            'w_CRITIC_fault': round(wc[1], 3),
            'w_COMBO_MUL_fault': round(wm[1], 3),
            'mean': round(float(df[col].mean()), 1), 'sd': round(float(df[col].std()), 1),
        })
    fault_df = pd.DataFrame(fault_rows).sort_values('fault_column')
    fault_df.to_csv(OUT / 'suscept_fault_alternatives.csv', index=False, encoding='utf-8')

    # --- susceptibility variant top5/Spearman
    tags = ['S_AHP', 'S_CRITIC', 'S_COMBO_LIN', 'S_COMBO_MUL',
            'S_AHP_grade', 'S_CRITIC_grade', 'S_COMBO_MUL_grade', 'S_v1']
    base_set = set(top5(uid, base))
    v_rows = []
    for t in tags:
        vals = s[t].to_numpy()
        v_rows.append({
            'variant': t,
            'top5_S': ';'.join(map(str, top5(uid, vals))),
            'top5_overlap_vs_COMBO_MUL': round(len(set(top5(uid, vals)) & base_set) / 5.0, 2),
            'spearman_S_vs_COMBO_MUL': round(spearman(vals, base), 4),
            'min': round(float(vals.min()), 2), 'max': round(float(vals.max()), 2),
        })
    pd.DataFrame(v_rows).to_csv(OUT / 'suscept_variant_top5.csv', index=False, encoding='utf-8')

    # --- combined weight sensitivity (AHP and CRITIC sides separately)
    U = np.column_stack([A.standardized(df[A.FACTOR_META[k]['col']].to_numpy(float),
                                         A.FACTOR_META[k]['direction']) for k in A.FACTOR_ORDER])
    wa0 = A.ahp_weights(A.AHP_MATRIX)[0]['weight'].to_numpy()
    wc0 = A.critic_weights(U, A.FACTOR_ORDER)['weight'].to_numpy()
    wm0 = np.sqrt(wa0 * wc0); wm0 /= wm0.sum()
    wl0 = 0.5 * wa0 + 0.5 * wc0; wl0 /= wl0.sum()
    rows = []
    for delta in (0.2, -0.2):
        for j, k in enumerate(A.FACTOR_ORDER):
            wa = wa0.copy(); wa[j] *= (1 + delta); wa /= wa.sum()
            wc = wc0.copy()
            wm = np.sqrt(wa * wc); wm /= wm.sum()
            sv = 100 * U @ wm
            rows.append({'side': 'AHP', 'factor': k, 'delta': delta,
                         'spearman_S_vs_base': round(spearman(sv, base), 4),
                         'top5_overlap': round(len(set(top5(uid, sv)) & base_set) / 5, 2),
                         'weights': ';'.join(f'{x:.3f}' for x in wm)})
            wc2 = wc0.copy(); wc2[j] *= (1 + delta); wc2 /= wc2.sum()
            wm2 = np.sqrt(wa0 * wc2); wm2 /= wm2.sum()
            sv2 = 100 * U @ wm2
            rows.append({'side': 'CRITIC', 'factor': k, 'delta': delta,
                         'spearman_S_vs_base': round(spearman(sv2, base), 4),
                         'top5_overlap': round(len(set(top5(uid, sv2)) & base_set) / 5, 2),
                         'weights': ';'.join(f'{x:.3f}' for x in wm2)})
    # linear alpha
    for alpha in (0.25, 0.5, 0.75, 0.0, 1.0):
        w = alpha * wa0 + (1 - alpha) * wc0
        w /= w.sum()
        sv = 100 * U @ w
        rows.append({'side': 'linear_alpha', 'factor': f'alpha={alpha}', 'delta': 0,
                     'spearman_S_vs_base': round(spearman(sv, base), 4),
                     'top5_overlap': round(len(set(top5(uid, sv)) & base_set) / 5, 2),
                     'weights': ';'.join(f'{x:.3f}' for x in w)})
    ws = pd.DataFrame(rows)
    ws.to_csv(OUT / 'suscept_weight_sensitivity.csv', index=False, encoding='utf-8')

    summ = {
        'base_twi': 'twi_frac70',
        'base_fault': 'fault_mean_m',
        'base_weights_AHP': dict(zip(A.FACTOR_ORDER, map(float, wa0))),
        'base_weights_CRITIC': dict(zip(A.FACTOR_ORDER, map(float, wc0))),
        'base_weights_COMBO_MUL': dict(zip(A.FACTOR_ORDER, map(float, wm0))),
        'base_top5_S': top5(uid, base),
        'twi_min_spearman': round(float(twi_df['spearman_S_vs_main'].min()), 3),
        'fault_min_spearman': round(float(fault_df['spearman_S_vs_main'].min()), 3),
        'weight_perturb_min_spearman': round(float(ws[ws.delta != 0]['spearman_S_vs_base'].min()), 3),
        'weight_perturb_min_top5_overlap': float(ws[ws.delta != 0]['top5_overlap'].min()),
        'weight_perturb_max_abs_top5_shift': int(round(float((5 * (1 - ws[ws.delta != 0]['top5_overlap'])).max()))),
    }
    with open(OUT / 'ahp_sensitivity_summary.json', 'w', encoding='utf-8') as f:
        json.dump(summ, f, ensure_ascii=False, indent=2)

    print('TWI alternatives'); print(twi_df[['twi_column','spearman_S_vs_main','top5_S','w_COMBO_MUL_twi']].to_string(index=False))
    print('fault alternatives'); print(fault_df[['fault_column','spearman_S_vs_main','top5_S','w_COMBO_MUL_fault']].to_string(index=False))
    print('variants'); print(pd.DataFrame(v_rows)[['variant','top5_S','spearman_S_vs_COMBO_MUL']].to_string(index=False))
    print('weight sensitivity summary', json.dumps(summ, ensure_ascii=False))
    print(ws.groupby('side')[['spearman_S_vs_base','top5_overlap']].agg(['min','mean']).round(3))


if __name__ == '__main__':
    main()

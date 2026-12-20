# -*- coding: utf-8 -*-
"""v2 风险/监测优先指数：
  S_n = min-max(S_COMBO_MUL); E_n = E / max(E)
  旧式加权求和 P05 = .5 S_n + .5 E_n
  乘性相对监测优先指数 R = S_n * E_n（主方案）
比较 12 个模型/情景、S 的变体、加性/乘性、旧 v1（仅作审计）。
输出：v2_final_rank.csv、risk_model_scenario_summary.csv、risk_summary.json
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / 'data' / 'v2' / 'out'

MAIN_MODEL = 'D'
MAIN_SCEN = 'phi25'
MAIN_S = 'S_COMBO_MUL'

MODEL_SCEN = [(m, s) for m in ['A', 'B', 'C', 'D']
              for s in (['A_S1', 'A_S2', 'A_S3'] if m == 'A' else ['phi30', 'phi25', 'phi20'])]


def norm_minmax(s):
    s = pd.Series(s, dtype=float)
    return (s - s.min()) / (s.max() - s.min())


def norm_e(e):
    e = pd.Series(e, dtype=float)
    return e / e.max()


def build_risk(metrics, susc, model, scen, s_col=MAIN_S):
    d = metrics[(metrics['model'] == model) & (metrics['scenario'] == scen)].copy()
    d = d.merge(susc[['uid', s_col]], on='uid', how='left')
    if len(d) != 439:
        raise RuntimeError((model, scen, len(d)))
    d['S_used'] = d[s_col]
    d['S_n'] = norm_minmax(d[s_col])
    d['E_n'] = norm_e(d['E_ha'])
    d['P05'] = 0.5 * d['S_n'] + 0.5 * d['E_n']
    d['P03'] = 0.3 * d['S_n'] + 0.7 * d['E_n']
    d['P07'] = 0.7 * d['S_n'] + 0.3 * d['E_n']
    d['R'] = d['S_n'] * d['E_n']
    d['rank_R'] = d['R'].rank(ascending=False, method='min').astype(int)
    d['rank_P05'] = d['P05'].rank(ascending=False, method='min').astype(int)
    d['rank_S'] = d['S_used'].rank(ascending=False, method='min').astype(int)
    return d


def spearman(a, b):
    return float(np.corrcoef(pd.Series(a).rank(), pd.Series(b).rank())[0, 1])


def main():
    susc = pd.read_csv(OUT / 'suscept_v2_scores.csv')
    metrics = pd.read_csv(OUT / 'model_units_metrics.csv')
    # S_v1 仅作对照：用 uid merge 读 v1 suscept，防止顺序误对
    v1s = pd.read_csv(BASE / 'data/out/suscept.csv')[['uid', 'S']].rename(columns={'S': 'S_v1'})
    chk = susc[['uid','S_v1']].merge(v1s, on='uid', suffixes=('_in_v2','_v1'))
    if len(chk) != 439 or not np.allclose(chk['S_v1_in_v2'], chk['S_v1_v1']):
        susc = susc.drop(columns=['S_v1']).merge(v1s, on='uid', how='left')
    print('S_v1 aligned maxdiff', float(np.max(np.abs(chk['S_v1_in_v2'] - chk['S_v1_v1']))))

    final = build_risk(metrics, susc, MAIN_MODEL, MAIN_SCEN, MAIN_S)
    final = final.merge(susc[['uid', 'S_AHP', 'S_CRITIC', 'S_COMBO_LIN',
                               'S_COMBO_MUL_grade', 'S_v1']], on='uid', how='left')
    # 注：suscept_v2_scores.csv 已经含 S_v1；若名字冲突则用两列检查
    if 'S_v1_x' in final.columns:
        final['S_v1'] = final['S_v1_y']

    # 主表列名更明确
    final['E_ha'] = final['E_ha']
    final['R_pct'] = (final['R'] * 100).round(2)
    final = final.sort_values(['R', 'uid'], ascending=[False, True]).reset_index(drop=True)
    final['priority_rank'] = np.arange(1, len(final) + 1)
    final['top5_R'] = final['priority_rank'] <= 5
    final['top5_P05'] = final['rank_P05'] <= 5
    final.to_csv(OUT / 'v2_final_rank.csv', index=False, encoding='utf-8')

    # 12 组模型情景对照
    rows = []
    full_R = {}
    for model, scen in MODEL_SCEN:
        d = build_risk(metrics, susc, model, scen, MAIN_S)
        full_R[(model, scen)] = d[['uid', 'R']].set_index('uid')['R']
        row = {'model': model, 'scenario': scen}
        row['top5_R'] = ';'.join(map(str, d.nlargest(5, 'R')['uid'].tolist()))
        row['top5_P05'] = ';'.join(map(str, d.nlargest(5, 'P05')['uid'].tolist()))
        row['E_total_ha'] = round(float(d['E_ha'].sum()), 2)
        row['n_units_E>0'] = int((d['E_ha'] > 0).sum())
        row['n_units_R>0'] = int((d['R'] > 0).sum())
        row['R_max'] = round(float(d['R'].max()), 4)
        rows.append(row)
    rdf = pd.DataFrame(rows)
    # 以 A_S2（旧路径+固定行程，修正 wc 后的同 S 对照）为基准
    ref = build_risk(metrics, susc, 'A', 'A_S2', MAIN_S)
    ref_r = ref.set_index('uid')['R']
    ref_P = ref.set_index('uid')['P05']
    ref_top = set(ref.nlargest(5, 'R')['uid'])
    f_top = set(final.nlargest(5, 'R')['uid'])
    for i, row in rdf.iterrows():
        d = build_risk(metrics, susc, row['model'], row['scenario'], MAIN_S).set_index('uid')
        top = set(row['top5_R'].split(';'))
        top = set(map(int, top))
        rdf.loc[i, 'top5_R_overlap_A_S2'] = len(top & ref_top) / 5.0
        rdf.loc[i, 'spearman_R_vs_A_S2'] = round(spearman(d['R'], ref_r.reindex(d.index)), 3)
        # 大量 R=0 会把全样本 Spearman 拉高；仅在该情景或 A_S2 有暴露的并集上另算
        idx_pos = d.index[(d['R'] > 0) | (ref_r.reindex(d.index).fillna(0) > 0)]
        rdf.loc[i, 'spearman_R_vs_A_S2_positive_union'] = round(
            spearman(d.loc[idx_pos, 'R'], ref_r.reindex(idx_pos)), 3)
        idx_common = d.index[(d['R'] > 0) & (ref_r.reindex(d.index).fillna(0) > 0)]
        rdf.loc[i, 'spearman_R_vs_A_S2_common_positive'] = (
            round(spearman(d.loc[idx_common, 'R'], ref_r.reindex(idx_common)), 3)
            if len(idx_common) > 2 else np.nan)
        t5p = set(map(int, row['top5_P05'].split(';')))
        rdf.loc[i, 'top5_P05_overlap_A_S2'] = len(t5p & set(ref.nlargest(5, 'P05')['uid'])) / 5.0
        rdf.loc[i, 'spearman_P05_vs_A_S2'] = round(spearman(d['P05'], ref_P.reindex(d.index)), 3)
        rdf.loc[i, 'top5_R_overlap_v2final'] = len(top & f_top) / 5.0
        rdf.loc[i, 'spearman_R_vs_v2final'] = round(spearman(d['R'], final.set_index('uid')['R'].reindex(d.index)), 3)
        idx_pos2 = d.index[(d['R'] > 0) | (final.set_index('uid')['R'].reindex(d.index).fillna(0) > 0)]
        rdf.loc[i, 'spearman_R_vs_v2final_positive_union'] = round(
            spearman(d.loc[idx_pos2, 'R'], final.set_index('uid')['R'].reindex(idx_pos2)), 3)
    rdf.to_csv(OUT / 'risk_model_scenario_summary.csv', index=False, encoding='utf-8')

    # 主模型下 S 变体：AHP / CRITIC / 线性组合 / 分级组合 / v1S，都用 D phi25 的 E
    var_rows = []
    baseR = final.set_index('uid')['R']
    for col in ['S_AHP', 'S_CRITIC', 'S_COMBO_LIN', 'S_COMBO_MUL', 'S_COMBO_MUL_grade', 'S_v1']:
        dd = metrics[(metrics['model'] == MAIN_MODEL) & (metrics['scenario'] == MAIN_SCEN)].merge(
            susc[['uid', col]], on='uid', how='left')
        # v1 S 为旧权重，另两个不含我们的 4 因子；仅作排序稳健性参考
        dd['S_n'] = norm_minmax(dd[col])
        dd['E_n'] = norm_e(dd['E_ha'])
        dd['R'] = dd['S_n'] * dd['E_n']
        pos = dd[dd['R'] > 0]
        var_rows.append({
            'susceptibility_variant': col,
            'top5_R': ';'.join(map(str, dd.nlargest(5, 'R')['uid'].tolist())),
            'top5_overlap_with_main': round(len(set(dd.nlargest(5, 'R')['uid']) & f_top) / 5.0, 2),
            'spearman_vs_main': round(spearman(dd.set_index('uid')['R'], baseR.reindex(dd['uid'])), 3),
            'spearman_vs_main_positive': round(
                spearman(pos.set_index('uid')['R'], baseR.reindex(pos['uid'])), 3) if len(pos) > 2 else np.nan,
            'n_units_R>0': int(len(pos)),
            'max_R': round(float(dd['R'].max()), 4),
        })
    pd.DataFrame(var_rows).to_csv(OUT / 'risk_S_variant_summary.csv', index=False, encoding='utf-8')

    # 加性与乘性在主模型下对比
    add_top = set(final.nlargest(5, 'P05')['uid'])
    mul_top = f_top
    comp = {
        'main_model': MAIN_MODEL, 'main_scenario': MAIN_SCEN, 'main_S': MAIN_S,
        'n_units': int(len(final)),
        'S_min_max': [round(float(susc[MAIN_S].min()), 3), round(float(susc[MAIN_S].max()), 3)],
        'E_max_ha': round(float(final['E_ha'].max()), 3),
        'top5_R': final.nlargest(5, 'R')['uid'].astype(int).tolist(),
        'top5_P05': final.nlargest(5, 'P05')['uid'].astype(int).tolist(),
        'top5_R_vs_P05_overlap': round(len(mul_top & add_top) / 5.0, 2),
        'spearman_R_vs_P05': round(spearman(final['R'], final['P05']), 4),
        'spearman_R_vs_P05_positive': round(
            spearman(final.loc[final['R'] > 0, 'R'], final.loc[final['R'] > 0, 'P05']), 4),
        'R_top5_values': final.nlargest(5, 'R')[['uid','S_n','E_n','R','E_ha','S_used']].round(4).to_dict('records'),
        'P05_top5_values': final.nlargest(5, 'P05')[['uid','S_n','E_n','P05','E_ha','S_used']].round(4).to_dict('records'),
        'mean_abs_rank_change': round(float((final['rank_R'] - final['rank_P05']).abs().mean()), 2),
        'max_abs_rank_change': int((final['rank_R'] - final['rank_P05']).abs().max()),
        'n_units_R>0': int((final['R'] > 0).sum()),
    }
    with open(OUT / 'risk_summary.json', 'w', encoding='utf-8') as f:
        json.dump(comp, f, ensure_ascii=False, indent=2, default=str)

    # 旧 v1 结果仅审计：top5/P/相关性
    old = pd.read_csv(BASE / 'data/out/rank.csv')
    old_top = old.sort_values('P', ascending=False)['uid'].head(5).astype(int).tolist()
    comp['old_v1_top5_from_rank_csv'] = old_top
    comp['old_v1_top5_vs_final_overlap'] = round(len(set(old_top) & f_top) / 5.0, 2)
    with open(OUT / 'risk_summary.json', 'w', encoding='utf-8') as f:
        json.dump(comp, f, ensure_ascii=False, indent=2, default=str)

    print('FINAL top5 R', comp['top5_R'])
    print('FINAL top5 P05', comp['top5_P05'])
    print('overlap', comp['top5_R_vs_P05_overlap'], 'spearman', comp['spearman_R_vs_P05'])
    print('top5 full detail')
    print(final.nlargest(5, 'R')[['uid','S_AHP','S_CRITIC','S_COMBO_MUL','S_used','S_n','E_ha','E_n','R','rank_R']].round(3).to_string(index=False))
    print('model summary')
    print(rdf[['model','scenario','top5_R','top5_R_overlap_A_S2','spearman_R_vs_A_S2','E_total_ha']].to_string(index=False))
    print('variant summary')
    print(pd.DataFrame(var_rows).to_string(index=False))


if __name__ == '__main__':
    main()

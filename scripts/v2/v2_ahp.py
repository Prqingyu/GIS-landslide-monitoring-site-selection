# -*- coding: utf-8 -*-
"""v2 易发性 S：因子审查 → AHP (自构判断矩阵) → CRITIC → 组合赋权。

口径：
  * u_j 是连续因子的“方向修正后 min–max 标准化值”（高=高易发），用于主方案
    S_AHP / S_CRITIC / S_COMBO；CRITIC 的 σ 与冲突性来自实际分布，不来自分级。
  * 同时保留 1–5 等频分级（断点为 20/40/60/80 分位）及分级方案 S_*_grade，
    用于回答“分级赋分依据”而不把阈值切分当作“客观”。
  * AHP 矩阵 4×4 是本研究自构（文献做定性锚点），不是专家问卷结果。
  * 组合主方案为乘性归一化 w_mul ∝ sqrt(w_AHP*w_CRITIC)；线性 0.5:0.5
    为对照。所有表落盘 data/v2/out；不触碰 v1。
运行：python scripts/v2/v2_ahp.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / 'data' / 'v2' / 'out'

FACTOR_ORDER = ['slope', 'fault', 'twi', 'plan']
TWI_ALTERNATIVES = {
    'twi_mean': '单元平均 TWI',
    'twi_p90': '单元 TWI 90 分位',
    'twi_frac62': 'TWI>6.2 面积占比',
    'twi_frac70': 'TWI>7 面积占比（主方案）',
}
FAULT_ALTERNATIVES = {
    'fault_mean_m': '单元平均距断裂距离（主方案）',
    'fault_min_m': '单元最近距断裂距离',
    'fault_median_m': '单元距断裂距离中位数',
    'fault_p10_m': '单元距断裂距离 10 分位',
}
FACTOR_META = {
    'slope': {'col': 'slope_mean', 'label': '平均坡度 / °', 'direction': 1,
              'basis': '坡度越高，滑坡启动与加速的势能条件越强；也是三个案例中权重最高的因子。'},
    'fault': {'col': 'fault_mean_m', 'label': '单元平均距断裂距离 / m', 'direction': -1,
              'basis': '距断裂越近，结构面/岩体破碎与地下水通道的潜在影响越大；1:4M 推测断层，置信度低—中。'},
    'twi': {'col': 'twi_frac70', 'label': 'TWI>7 的面积占比', 'direction': 1,
            'basis': '高 TWI 面积占比反映单元内汇水/湿润部位，而不是把单元平均数当湿润程度。'},
    'plan': {'col': 'plan_curv_mean', 'label': '平面曲率均值', 'direction': -1,
             'basis': '平面曲率越负（凹形）越利于汇流/物质聚集；正值凸形相对稳定。'},
}

# 4×4 正互反矩阵（顺序 slope, fault, twi, plan）。自构，非专家问卷：
# 坡度>距断裂>TWI>平面曲率；参考南澳 6 因子权重相对次序、珠海鹤洲的坡度/坡形/构造量级。
AHP_MATRIX = np.array([
    [1.0,  2.0, 3.0, 4.0],
    [0.5,  1.0, 2.0, 2.0],
    [1/3,  0.5, 1.0, 2.0],
    [0.25, 0.5, 0.5, 1.0],
], dtype=float)
RI_BY_N = {2: 0.0, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45}


def quantile_classes(v, k=5):
    v = np.asarray(v, dtype=float)
    breaks = np.percentile(v, np.linspace(100.0 / k, 100 * (k - 1) / k, k - 1))
    br = []
    for b in breaks:
        if not br or b > br[-1]:
            br.append(float(b))
    score = 1 + np.searchsorted(np.array(br), v, side='right')
    return score.astype(int), br


def standardized(values, direction):
    v = np.asarray(values, dtype=float)
    lo, hi = float(v.min()), float(v.max())
    if hi == lo:
        return np.zeros_like(v)
    u = (v - lo) / (hi - lo)
    if direction < 0:
        u = 1.0 - u
    return u


def ahp_weights(A, order=FACTOR_ORDER):
    n = A.shape[0]
    w, v = np.linalg.eig(A)
    idx = int(np.argmax(w.real))
    lam = float(w.real[idx])
    vec = np.abs(v[:, idx].real)
    vec = vec / vec.sum()
    ci = (lam - n) / (n - 1) if n > 1 else 0.0
    ri = RI_BY_N.get(n, float('nan'))
    cr = ci / ri if (n > 2 and ri) else 0.0
    return pd.DataFrame({'factor': order, 'weight': vec}), {
        'n': n, 'lambda_max': lam, 'CI': ci, 'RI': ri, 'CR': cr,
        'consistent_CR_lt_0.1': bool(cr < 0.1),
    }


def critic_weights(F, factor_names):
    F = np.asarray(F, dtype=float)
    sd = F.std(axis=0, ddof=1)
    r = np.corrcoef(F, rowvar=False)
    conflict = (1.0 - r).sum(axis=1)
    C = sd * conflict
    w = C / C.sum()
    return pd.DataFrame({'factor': factor_names, 'std': sd, 'conflict_sum': conflict,
                         'C': C, 'weight': w})


def main():
    df = pd.read_csv(OUT / 'units_v2.csv')
    n = len(df)
    U = np.empty((n, 4), dtype=float)
    C = np.empty((n, 4), dtype=float)
    breaks = {}
    for i, k in enumerate(FACTOR_ORDER):
        m = FACTOR_META[k]
        v = df[m['col']].to_numpy(dtype=float)
        U[:, i] = standardized(v, m['direction'])
        sc, br = quantile_classes(v, 5)
        if m['direction'] < 0:
            sc = 6 - sc
        C[:, i] = (sc - 1) / 4.0
        breaks[k] = {'column': m['col'], 'label': m['label'], 'direction': m['direction'],
                     'quantile_breaks_20_40_60_80': br,
                     'score_1_low_to_5_high': sorted(set(sc.tolist()))}
        df['s_' + k] = sc
        df['u_' + k] = U[:, i]
        df['c_' + k] = C[:, i]

    wa_df, cons = ahp_weights(AHP_MATRIX)
    wa = wa_df['weight'].to_numpy()
    cd = critic_weights(U, FACTOR_ORDER)       # 主方案：连续标准化
    cdg = critic_weights(C, FACTOR_ORDER)      # 对照：1–5 分级标准化
    wc = cd['weight'].to_numpy()
    wcg = cdg['weight'].to_numpy()
    w_lin = 0.5 * wa + 0.5 * wc
    w_mul = np.sqrt(wa * wc)
    w_mul = w_mul / w_mul.sum()
    w_lin = w_lin / w_lin.sum()
    w_lin_g = 0.5 * wa + 0.5 * wcg
    w_mul_g = np.sqrt(wa * wcg)
    w_mul_g = w_mul_g / w_mul_g.sum()

    out = df[['uid']].copy()
    out['S_v1'] = pd.read_csv(BASE / 'data/out/suscept.csv')['S'].to_numpy()
    for tag, w in [('AHP', wa), ('CRITIC', wc), ('COMBO_LIN', w_lin), ('COMBO_MUL', w_mul)]:
        out['S_' + tag] = 100.0 * (U @ w)
    for tag, w in [('AHP_grade', wa), ('CRITIC_grade', wcg),
                   ('COMBO_LIN_grade', w_lin_g), ('COMBO_MUL_grade', w_mul_g)]:
        out['S_' + tag] = 100.0 * (C @ w)
    out['S_mean'] = 100.0 * U.mean(axis=1)
    out.to_csv(OUT / 'suscept_v2_scores.csv', index=False, encoding='utf-8')
    fac = df[['uid'] + ['s_' + k for k in FACTOR_ORDER] + ['u_' + k for k in FACTOR_ORDER]].copy()
    fac.to_csv(OUT / 'v2_factor_scores.csv', index=False, encoding='utf-8')

    wa_df.to_csv(OUT / 'ahp_weights.csv', index=False, encoding='utf-8')
    pd.DataFrame(AHP_MATRIX, index=FACTOR_ORDER, columns=FACTOR_ORDER).to_csv(
        OUT / 'ahp_judgment_matrix.csv', encoding='utf-8')
    cd.to_csv(OUT / 'critic_weights.csv', index=False, encoding='utf-8')
    cdg.to_csv(OUT / 'critic_weights_grade.csv', index=False, encoding='utf-8')
    pd.DataFrame({
        'factor': FACTOR_ORDER, 'label': [FACTOR_META[k]['label'] for k in FACTOR_ORDER],
        'w_AHP': wa, 'w_CRITIC': wc, 'w_COMBO_LIN': w_lin, 'w_COMBO_MUL': w_mul,
        'w_CRITIC_grade': wcg, 'w_COMBO_MUL_grade': w_mul_g,
    }).to_csv(OUT / 'v2_combined_weights.csv', index=False, encoding='utf-8')
    with open(OUT / 'v2_scoring_breaks.json', 'w', encoding='utf-8') as f:
        json.dump(breaks, f, ensure_ascii=False, indent=2)
    with open(OUT / 'ahp_consistency.json', 'w', encoding='utf-8') as f:
        json.dump(cons, f, ensure_ascii=False, indent=2)

    # 排序稳定性
    tags = ['S_AHP', 'S_CRITIC', 'S_COMBO_LIN', 'S_COMBO_MUL',
            'S_AHP_grade', 'S_CRITIC_grade', 'S_COMBO_MUL_grade', 'S_v1']
    corr = pd.DataFrame(index=tags, columns=tags, dtype=float)
    for a in tags:
        for b in tags:
            corr.loc[a, b] = np.corrcoef(out[a].rank(), out[b].rank())[0, 1]
    corr.to_csv(OUT / 'suscept_rank_correlation.csv', encoding='utf-8')

    # 顶层单元对照
    top = out[['uid','S_AHP','S_CRITIC','S_COMBO_MUL','S_COMBO_MUL_grade','S_v1']].sort_values(
        'S_COMBO_MUL', ascending=False).head(10)
    print('AHP consistency', cons)
    print('weights main'); print(pd.DataFrame({'factor': FACTOR_ORDER, 'AHP': wa.round(3),
          'CRITIC': wc.round(3), 'COMBO_LIN': w_lin.round(3), 'COMBO_MUL': w_mul.round(4)}))
    print('CRITIC main'); print(cd.round(3))
    print('S describe'); print(out[['S_AHP','S_CRITIC','S_COMBO_MUL','S_AHP_grade','S_COMBO_MUL_grade','S_v1']].describe().round(2))
    print('rank corr subset'); print(corr.loc[['S_AHP','S_CRITIC','S_COMBO_MUL','S_COMBO_MUL_grade','S_v1'], ['S_AHP','S_CRITIC','S_COMBO_MUL','S_COMBO_MUL_grade','S_v1']].round(3))
    print('top10 by combo'); print(top.round(1).to_string(index=False))
    print('top5 combo', out.sort_values('S_COMBO_MUL', ascending=False)['uid'].head(5).tolist())
    print('top5 v1', out.sort_values('S_v1', ascending=False)['uid'].head(5).tolist())

    # 因子得分与走向的汇总
    fsum = pd.DataFrame({
        'factor': FACTOR_ORDER,
        'label': [FACTOR_META[k]['label'] for k in FACTOR_ORDER],
        'direction': [FACTOR_META[k]['direction'] for k in FACTOR_ORDER],
        'min': [df[FACTOR_META[k]['col']].min() for k in FACTOR_ORDER],
        'mean': [df[FACTOR_META[k]['col']].mean() for k in FACTOR_ORDER],
        'max': [df[FACTOR_META[k]['col']].max() for k in FACTOR_ORDER],
        'sd': [df[FACTOR_META[k]['col']].std() for k in FACTOR_ORDER],
    })
    fsum.to_csv(OUT / 'v2_factor_summary.csv', index=False, encoding='utf-8')


if __name__ == '__main__':
    main()

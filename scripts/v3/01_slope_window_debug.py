# -*- coding: utf-8 -*-
"""v3 base-algorithm debug: replace the monotonic slope factor with a 30-50 deg
landslide slope window and quantify the effect before touching the four-layer
v2 pipeline.

Key correction (user-provided domain knowledge):
    landslides are most frequent on 30-50 deg slopes; slopes >50 deg are more
    likely to collapse/rockfall than to slide.  The old v2 slope factor used
    slope_mean with a monotone +1 direction, which keeps rewarding steeper
    slopes without any upper roll-off.

Primary v3 slope membership (cell level, then averaged within a unit):
    g(s) = s / 30                 for 0 <= s < 30
         = 1                       for 30 <= s <= 50
         = (60 - s) / 10           for 50 < s < 60
         = 0                       for s >= 60
The plateau 30-50 deg is the user's key constraint.  The linear 0-30 ramp and
the 50-60 roll-off are explicit working assumptions for debugging; sensitivity
variants with lower ramp start 10/20 deg and pure frac(30-50) are also run.

Important data fact: in this Huangyangshan 30 m grid the maximum slope is
47.52 deg (there are no cells >50 deg).  Therefore the >50 deg roll-off cannot
be exercised by this dataset; only the 30 deg plateau/ramp changes current
values.  The upper branch is implemented for future/higher-resolution data.

The four-layer v2 products are NOT overwritten.  This script writes only
data/v3/out/ and a diagnostic figure; v3 is a candidate for confirmation.
"""
from __future__ import unicode_literals

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
V2 = ROOT / 'data' / 'v2' / 'out'
OUT = ROOT / 'data' / 'v3' / 'out'
FIG = ROOT / 'figs'
OUT.mkdir(parents=True, exist_ok=True)
FIG.mkdir(exist_ok=True)


def g_window(s, ramp_start=0.0, plateau_lo=30.0, plateau_hi=50.0, zero_hi=60.0):
    """Cell-level landslide slope membership; peak plateau 30-50 deg."""
    s = np.asarray(s, dtype=float)
    out = np.zeros_like(s)
    out[(s >= plateau_lo) & (s <= plateau_hi)] = 1.0
    m = (s > ramp_start) & (s < plateau_lo)
    out[m] = (s[m] - ramp_start) / (plateau_lo - ramp_start)
    m = (s > plateau_hi) & (s < zero_hi)
    out[m] = (zero_hi - s[m]) / (zero_hi - plateau_hi)
    return out


def standardize(v):
    v = np.asarray(v, dtype=float)
    return (v - v.min()) / (v.max() - v.min())


def critic(F):
    sd = F.std(axis=0, ddof=1)
    r = np.corrcoef(F, rowvar=False)
    conflict = (1.0 - r).sum(axis=1)
    C = sd * conflict
    return C / C.sum(), sd, conflict, C


def spearman(a, b):
    return float(np.corrcoef(pd.Series(a).rank(), pd.Series(b).rank())[0, 1])


def main():
    units = np.load(ROOT / 'data' / 'out' / 'npy' / 'units.npy').astype('int32')
    slope = np.load(ROOT / 'data' / 'out' / 'npy' / 'slope.npy').astype('float64')
    dem = np.load(ROOT / 'data' / 'out' / 'npy' / 'dem.npy').astype('float64')
    fdir = np.array(Image.open(ROOT / 'data' / 'work' / 'rasters' / 'fdir.tif')).astype('int32')
    df = pd.read_csv(V2 / 'units_v2.csv')
    fac = pd.read_csv(V2 / 'v2_factor_scores.csv')
    base_s = pd.read_csv(V2 / 'suscept_v2_scores.csv')
    base_r = pd.read_csv(V2 / 'v2_final_rank.csv')
    ahp = pd.read_csv(V2 / 'ahp_weights.csv')
    if df['uid'].tolist() != fac['uid'].tolist() or df['uid'].tolist() != base_s['uid'].tolist():
        raise RuntimeError('v2 uid order mismatch')
    uids = df['uid'].astype(int).to_numpy()
    Ubase = fac[['u_slope', 'u_fault', 'u_twi', 'u_plan']].to_numpy(dtype=float)
    wa = ahp['weight'].to_numpy(dtype=float)
    wc_base, sd0, conf0, C0 = critic(Ubase)
    wmul_base = np.sqrt(wa * wc_base)
    wmul_base /= wmul_base.sum()
    e = base_r.set_index('uid').reindex(uids)['E_ha'].to_numpy(dtype=float)
    e_n = e / e.max()
    base_R = base_r.set_index('uid').reindex(uids)['R'].to_numpy(dtype=float)
    base_S = base_s['S_COMBO_MUL'].to_numpy(dtype=float)

    def unit_mean(g):
        return np.array([g(slope[units == uid]).mean() for uid in uids], dtype=float)

    # main cell-level slopes facts
    cell_slope = slope[units > 0]
    source_base = (units > 0) & (slope >= 25) & (dem > -9000) & (fdir > 0)
    source_25_50 = source_base & (slope <= 50)
    source_30_50 = (units > 0) & (slope >= 30) & (slope <= 50) & (dem > -9000) & (fdir > 0)
    source_gt50 = source_base & (slope > 50)
    slope_audit = {
        'unit_cells': int((units > 0).sum()),
        'cell_slope_min_deg': round(float(cell_slope.min()), 3),
        'cell_slope_max_deg': round(float(cell_slope.max()), 3),
        'cell_slope_p50_deg': round(float(np.percentile(cell_slope, 50)), 3),
        'cell_slope_p95_deg': round(float(np.percentile(cell_slope, 95)), 3),
        'cell_slope_p99_deg': round(float(np.percentile(cell_slope, 99)), 3),
        'cells_ge30_lt50': int(((cell_slope >= 30) & (cell_slope < 50)).sum()),
        'cells_gt50': int((cell_slope > 50).sum()),
        'unit_mean_slope_min_deg': round(float(df['slope_mean'].min()), 3),
        'unit_mean_slope_max_deg': round(float(df['slope_mean'].max()), 3),
        'units_mean_slope_ge30': int((df['slope_mean'] >= 30).sum()),
        'source_cells_v2_slope_ge25': int(source_base.sum()),
        'source_cells_slope_25_50': int(source_25_50.sum()),
        'source_cells_slope_30_50': int(source_30_50.sum()),
        'source_cells_slope_gt50': int(source_gt50.sum()),
        'source_note': 'v2 source = unit>0 & slope>=25 & dem>-9000 & fdir>0. In this grid max slope=47.52, so upper cap 50 removes 0 cells. Restricting lower bound to 30 would drop sources from 13,237 to 5,265; that is a separate motion-model decision and is NOT applied here.',
    }

    # Variants for sensitivity
    variants = [
        ('v2_monotonic_slope_mean', 'baseline: standardized slope_mean (direction +1)', None, None),
        ('v3_primary_ramp0_30_50_60', 'primary: cell g(s) ramp 0-30, plateau 30-50, fall 50-60, unit mean', 'window', (0.0, 30.0, 50.0, 60.0)),
        ('v3_ramp10_30_50_60', 'sensitivity: lower ramp starts 10 deg', 'window', (10.0, 30.0, 50.0, 60.0)),
        ('v3_ramp20_30_50_60', 'sensitivity: lower ramp starts 20 deg', 'window', (20.0, 30.0, 50.0, 60.0)),
        ('v3_frac_30_50', 'sensitivity: area share of cells in 30-50 deg only', 'frac', None),
        ('v3_primary_upper55', 'sensitivity: upper roll-off ends at 55 deg (not exercised: max slope 47.52)', 'window', (0.0, 30.0, 50.0, 55.0)),
        ('v3_primary_upper65', 'sensitivity: upper roll-off ends at 65 deg (not exercised: max slope 47.52)', 'window', (0.0, 30.0, 50.0, 65.0)),
    ]
    out_fac = pd.DataFrame({'uid': uids, 'slope_mean': df['slope_mean'].to_numpy(dtype=float)})
    variant_rows = []
    variant_details = {}
    for name, label, kind, par in variants:
        if kind is None:
            vals = None
            unew = Ubase[:, 0].copy()
            U = Ubase.copy()
        elif kind == 'window':
            vals = unit_mean(lambda s: g_window(s, *par))
            out_fac[name + '_w'] = vals
            unew = standardize(vals)
            U = Ubase.copy(); U[:, 0] = unew
        elif kind == 'frac':
            vals = unit_mean(lambda s: ((s >= 30) & (s <= 50)).astype(float))
            out_fac[name + '_frac'] = vals
            unew = standardize(vals)
            U = Ubase.copy(); U[:, 0] = unew
        wc, sd, conf, C = critic(U)
        wmul = np.sqrt(wa * wc); wmul = wmul / wmul.sum()
        S_ahp = 100.0 * (U @ wa)
        S_critic = 100.0 * (U @ wc)
        S_combo = 100.0 * (U @ wmul)
        S_n = standardize(S_combo)
        R = S_n * e_n
        variant_details[name] = {'U': U, 'wc': wc, 'wmul': wmul, 'S_ahp': S_ahp, 'S_critic': S_critic,
                                 'S_combo': S_combo, 'R': R}
        topS = np.argsort(-S_combo)[:5]
        topR = np.argsort(-R)[:5]
        variant_rows.append({
            'variant': name, 'rule': label,
            'w_slope_AHP': round(float(wa[0]), 4), 'w_slope_CRITIC': round(float(wc[0]), 4),
            'w_slope_COMBO_MUL': round(float(wmul[0]), 4),
            'S_mean': round(float(S_combo.mean()), 3), 'S_sd': round(float(S_combo.std(ddof=1)), 3),
            'S_min': round(float(S_combo.min()), 2), 'S_max': round(float(S_combo.max()), 2),
            'spearman_S_vs_v2': round(spearman(base_S, S_combo), 4),
            'spearman_R_vs_v2': round(spearman(base_R, R), 4),
            'top5_S': ';'.join(str(int(uids[i])) for i in topS),
            'top5_S_scores': ';'.join('%.2f' % S_combo[i] for i in topS),
            'top5_R_with_E_v2': ';'.join(str(int(uids[i])) for i in topR),
            'top5_R_scores': ';'.join('%.2f' % (100 * R[i]) for i in topR),
            'positive_R_units': int((R > 0).sum()),
        })
    variant_summary = pd.DataFrame(variant_rows)
    variant_summary.to_csv(OUT / 'v3_sensitivity_summary.csv', index=False, encoding='utf-8')

    # Primary table and weights
    prim = variant_details['v3_primary_ramp0_30_50_60']
    primary_w = pd.DataFrame({
        'factor': ['slope', 'fault', 'twi', 'plan'],
        'w_AHP_v2_kept': wa,
        'w_CRITIC_v2': wc_base,
        'w_CRITIC_v3': prim['wc'],
        'w_COMBO_MUL_v2': wmul_base,
        'w_COMBO_MUL_v3': prim['wmul'],
    })
    primary_w['delta_w_COMBO_MUL'] = primary_w['w_COMBO_MUL_v3'] - primary_w['w_COMBO_MUL_v2']
    primary_w.to_csv(OUT / 'v3_weights.csv', index=False, encoding='utf-8')
    S_v3 = prim['S_combo']
    R_v3 = prim['R'] * 100.0
    rk3 = pd.Series(S_v3).rank(ascending=False, method='min').astype(int).to_numpy()
    rk2 = pd.Series(base_S).rank(ascending=False, method='min').astype(int).to_numpy()
    primary = pd.DataFrame({
        'uid': uids, 'slope_mean': df['slope_mean'].to_numpy(dtype=float),
        'w_v3_slope_window': np.round(out_fac['v3_primary_ramp0_30_50_60_w'].to_numpy(), 6),
        'frac_30_50': np.round(out_fac['v3_frac_30_50_frac'].to_numpy(), 6),
        'frac_gt50': np.round(np.array([(slope[units == uid] > 50).mean() for uid in uids]), 6),
        'S_AHP_v3': np.round(prim['S_ahp'], 3), 'S_CRITIC_v3': np.round(prim['S_critic'], 3),
        'S_COMBO_MUL_v3': np.round(S_v3, 3), 'S_COMBO_MUL_v2': np.round(base_S, 3),
        'delta_S_v3_minus_v2': np.round(S_v3 - base_S, 3),
        'rank_S_v3': rk3, 'rank_S_v2': rk2, 'rank_change': rk2 - rk3,
    }).sort_values('rank_S_v3')
    primary.to_csv(OUT / 'v3_susceptibility_primary.csv', index=False, encoding='utf-8')
    out_fac.to_csv(OUT / 'slope_window_unit_factors.csv', index=False, encoding='utf-8')
    diag = pd.DataFrame({
        'uid': uids, 'S_v2_COMBO_MUL': base_S, 'S_v3_COMBO_MUL': S_v3,
        'S_norm_v3': standardize(S_v3), 'E_ha_v2': e, 'E_norm_v2': e_n,
        'R_v2': base_R, 'R_v3_with_E_v2': R_v3 / 100.0,
        'R_v2_pct': base_R * 100, 'R_v3_pct': R_v3,
        'rank_R_v2': base_r.set_index('uid').reindex(uids)['priority_rank'].to_numpy(dtype=int),
        'rank_R_v3': pd.Series(R_v3).rank(ascending=False, method='first').astype(int).to_numpy(),
    }).sort_values('rank_R_v3')
    diag.to_csv(OUT / 'v3_composite_diagnostic.csv', index=False, encoding='utf-8')

    # diagnostic figure: membership curve + top-12 S change
    W, H = 1600, 1000
    im = Image.new('RGB', (W, H), (247, 246, 241)); d = ImageDraw.Draw(im)
    def font(sz, bold=False):
        return ImageFont.truetype(r'C:\Windows\Fonts\msyhbd.ttc' if bold else r'C:\Windows\Fonts\msyh.ttc', sz)
    d.text((54, 40), '坡度窗口调试：30–50°为平台，>50°为崩落风险', font=font(40, True), fill=(25, 29, 33))
    d.text((56, 98), '橙线：v2 单调平均坡度（标准化值）；蓝线：v3 单元内 g(slope) 均值', font=font(22), fill=(82, 87, 90))
    # left plot
    x0, y0, x1, y1 = 80, 220, 760, 800
    d.rectangle([x0, y0, x1, y1], outline=(60, 64, 68), width=2)
    for i in range(0, 61, 10):
        xx = x0 + (x1 - x0) * i / 60.0
        d.line([(xx, y0), (xx, y1)], fill=(220, 220, 214), width=1)
        d.text((xx, y1 + 10), '%d°' % i, font=font(20), fill=(70, 75, 78), anchor='mt')
    for f in [0, 0.25, 0.5, 0.75, 1.0]:
        yy = y1 - (y1 - y0) * f
        d.line([(x0, yy), (x1, yy)], fill=(220, 220, 214), width=1)
        d.text((x0 - 12, yy), '%.2f' % f, font=font(19), fill=(70, 75, 78), anchor='rm')
    pts = []
    for k in range(601):
        s = k / 10.0
        pts.append((x0 + (x1 - x0) * s / 60.0, y1 - (y1 - y0) * float(g_window(s))))
    d.line(pts, fill=(32, 120, 180), width=5)
    # baseline standardized slope_mean mapping for the 439 units
    xs = df['slope_mean'].to_numpy(float); ys = Ubase[:, 0]
    pts2 = sorted([(x0 + (x1 - x0) * float(x) / 60.0, y1 - (y1 - y0) * float(y)) for x, y in zip(xs, ys)])
    d.line(pts2, fill=(190, 90, 45), width=3)
    d.text((x0 + 10, y0 + 12), '纵轴：蓝线为 g(s) 原值，橙线为 v2 标准化值', font=font(19), fill=(70, 75, 78))
    d.text((x0 + 315, y0 + 50), '30–50° 平台', font=font(24, True), fill=(32, 120, 180))
    # right: top-12 S bars, v2 vs v3
    bx, by, bw = 900, 230, 600
    d.text((bx, 185), 'S_COMBO_MUL 前12单元：旧 vs 新', font=font(25, True), fill=(30, 34, 38))
    top12 = np.argsort(-S_v3)[:12]
    for j, i in enumerate(top12):
        yy = by + j * 54
        d.text((bx, yy), 'U%d' % uids[i], font=font(21, True), fill=(30, 34, 38), anchor='rm')
        oldw = (base_S[i] / 100.0) * bw
        neww = (S_v3[i] / 100.0) * bw
        d.rectangle([bx + 15, yy - 3, bx + 15 + oldw, yy + 16], fill=(210, 170, 130))
        d.rectangle([bx + 15, yy + 18, bx + 15 + neww, yy + 35], fill=(60, 145, 185))
        d.text((bx + 22 + max(oldw, neww), yy + 4), '%.1f → %.1f' % (base_S[i], S_v3[i]), font=font(18), fill=(55, 60, 64))
    d.rectangle([bx, 920, bx + 22, 942], fill=(210, 170, 130)); d.text((bx + 30, 922), 'v2 平均坡度', font=font(20), fill=(60, 65, 68))
    d.rectangle([bx, 954, bx + 22, 976], fill=(60, 145, 185)); d.text((bx + 30, 956), 'v3 30–50°窗口', font=font(20), fill=(60, 65, 68))
    im.save(FIG / 'v3_01_slope_window_debug.png')

    top10_v3 = primary.head(10)[['uid', 'S_COMBO_MUL_v3', 'S_COMBO_MUL_v2', 'rank_S_v3', 'rank_S_v2', 'rank_change']].to_dict('records')
    top5_v3 = primary.head(5)[['uid', 'S_COMBO_MUL_v3', 'S_COMBO_MUL_v2']].to_dict('records')
    top5_Rv3 = diag.head(5)[['uid', 'R_v2_pct', 'R_v3_pct']].to_dict('records')
    summary = {
        'version': 'v3-slope-window-debug',
        'date': '2026-12-22',
        'status': 'candidate debug only; v2 four-layer products are not overwritten',
        'user_key_constraint': 'landslides most frequent at 30-50 deg; slopes >50 deg more likely to collapse than slide',
        'literature_note': 'The three local papers (Liu 2022; Zhao 2026; Yu et al. 2025/2026) are about runout distance, flowslide dynamics and flume tests; they do not report a 30-50 deg susceptibility optimum. The 30-50 constraint is treated as user-provided domain knowledge; do not attribute it to those papers without an additional source.',
        'primary_rule': 'cell g(s)=s/30 for 0-30; 1 for 30-50; (60-s)/10 for 50-60; 0 >=60; unit factor = mean g(slope) over unit cells; AHP weights unchanged; CRITIC recomputed; combined w_mul = sqrt(w_AHP*w_CRITIC) normalized; S_v3=100*U@w_mul',
        'slope_audit': slope_audit,
        'weights_primary': primary_w.to_dict('records'),
        'primary_top10_S': top10_v3,
        'primary_top5_S': top5_v3,
        'primary_top5_R_with_E_v2': top5_Rv3,
        'primary_spearman_S_vs_v2': round(spearman(base_S, S_v3), 4),
        'primary_spearman_R_vs_v2': round(spearman(base_R, R_v3 / 100.0), 4),
        'primary_positive_R_units': int((R_v3 > 0).sum()),
        'sensitivity_summary': variant_rows,
        'recommendation': 'Use the 0-30 ramp / 30-50 plateau / 50-60 roll-off as the v3 candidate (no arbitrary lower cutoff, 30-50 plateau exactly as user specified). Because the current grid max slope is 47.52, the >50 collapse roll-off cannot be validated here; do not claim it was tested on Huangyangshan. Sensitivity: lower ramp 10 deg preserves top-5 composite order; lower ramp 20 deg changes top-5 composite order (U331 enters, U353 drops); pure frac(30-50) changes top R more. Confirm taper choice before overwriting the four-layer chain.',
        'not_yet_propagated': 'Stage1 risk, Stage3 composite, Stage4 GNSS layers still use v2 monotonic slope_mean. Stage2 motion uses slope>=25 source and is not changed. Next step after user confirmation: rerun Stage1 S with v3 primary, recompute Stage3 R, then Stage4 (scope/top5 likely unchanged under primary ramp0 but S/R scores change).',
    }
    (OUT / 'v3_slope_debug_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print('v3 debug written:', OUT)
    print('slope audit:', slope_audit)
    print('weights:', primary_w.round(4).to_dict('records'))
    print('top5 S v3:', top5_v3)
    print('top5 R v3 with E v2:', top5_Rv3)
    print('spearman S', round(spearman(base_S, S_v3), 4), 'R', round(spearman(base_R, R_v3 / 100.0), 4))
    print(variant_summary[['variant', 'w_slope_CRITIC', 'w_slope_COMBO_MUL', 'spearman_S_vs_v2', 'top5_S', 'top5_R_with_E_v2']].to_string(index=False))


if __name__ == '__main__':
    main()

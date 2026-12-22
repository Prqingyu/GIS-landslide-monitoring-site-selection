# -*- coding: utf-8 -*-
"""Independent spot/contract checks for the v3 slope-window debug outputs."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data' / 'v3' / 'out'
V2 = ROOT / 'data' / 'v2' / 'out'


def g(s):
    if s <= 0:
        return 0.0
    if s < 30:
        return s / 30.0
    if s <= 50:
        return 1.0
    if s < 60:
        return (60.0 - s) / 10.0
    return 0.0


def main():
    checks = []
    def ck(name, ok, detail=''):
        checks.append({'name': name, 'ok': bool(ok), 'detail': str(detail)})
        print(('PASS' if ok else 'FAIL'), name, detail)

    slope = np.load(ROOT / 'data' / 'out' / 'npy' / 'slope.npy').astype(float)
    units = np.load(ROOT / 'data' / 'out' / 'npy' / 'units.npy').astype('int32')
    df = pd.read_csv(V2 / 'units_v2.csv')
    base = pd.read_csv(V2 / 'suscept_v2_scores.csv')
    prim = pd.read_csv(OUT / 'v3_susceptibility_primary.csv')
    fac = pd.read_csv(OUT / 'slope_window_unit_factors.csv')
    w = pd.read_csv(OUT / 'v3_weights.csv')
    diag = pd.read_csv(OUT / 'v3_composite_diagnostic.csv')
    sens = pd.read_csv(OUT / 'v3_sensitivity_summary.csv')
    summ = json.loads((OUT / 'v3_slope_debug_summary.json').read_text(encoding='utf-8'))
    ck('g(s) boundary values: 0->0, 30->1, 50->1, 55->0.5, 60->0', [round(g(x), 4) for x in (0, 30, 50, 55, 60)] == [0, 1, 1, 0.5, 0])
    ck('data max slope < 50; no cell in >50 branch; slope_audit matches', float(slope[units > 0].max()) < 50
       and summ['slope_audit']['cells_gt50'] == 0 and summ['slope_audit']['source_cells_slope_gt50'] == 0
       and abs(summ['slope_audit']['cell_slope_max_deg'] - round(float(slope[units > 0].max()), 3)) < 1e-9)
    ck('unit primary w_v3 equals mean g(slope) for all 439 units',
       all(abs(float(fac.loc[fac.uid == uid, 'v3_primary_ramp0_30_50_60_w'].iloc[0]) - float(np.mean([g(x) for x in slope[units == uid]]))) < 1e-6 for uid in df.uid))
    ck('all three v3 weights sum to 1 (AHP kept, CRITIC, combined)', np.allclose(w[['w_AHP_v2_kept', 'w_CRITIC_v3', 'w_COMBO_MUL_v3']].sum(), 1.0, atol=1e-9))
    ck('AHP weights unchanged from v2 and primary combined slope weight 0.3905', np.allclose(w['w_AHP_v2_kept'], pd.read_csv(V2 / 'ahp_weights.csv')['weight'], atol=1e-9)
       and abs(float(w.loc[w.factor == 'slope', 'w_COMBO_MUL_v3'].iloc[0]) - 0.3905) < 1e-4)
    # recompute S from standardized factor + weights and compare
    f2 = pd.read_csv(V2 / 'v2_factor_scores.csv')
    U = f2[['u_slope', 'u_fault', 'u_twi', 'u_plan']].to_numpy(float)
    U[:, 0] = (fac['v3_primary_ramp0_30_50_60_w'].to_numpy(float) - fac['v3_primary_ramp0_30_50_60_w'].min()) / (fac['v3_primary_ramp0_30_50_60_w'].max() - fac['v3_primary_ramp0_30_50_60_w'].min())
    S = 100 * (U @ w['w_COMBO_MUL_v3'].to_numpy(float))
    S_uid = pd.Series(S, index=df['uid'].astype(int))
    prim_s = prim.set_index('uid')['S_COMBO_MUL_v3']
    diff = float(np.max(np.abs(S_uid.loc[prim_s.index].to_numpy(float) - prim_s.to_numpy(float))))
    ck('S_v3 recomputed from primary factor and weights matches table (max diff < 0.002)', diff < 0.002, '%.6f' % diff)
    ck('S_v3 top5 is U109,U80,U58,U353,U45 and v2 top5 was U80,U109,U181,U45,U204',
       prim.head(5)['uid'].tolist() == [109, 80, 58, 353, 45]
       and base.sort_values('S_COMBO_MUL', ascending=False).head(5)['uid'].tolist() == [80, 109, 181, 45, 204])
    ck('primary composite diagnostic top5 R order is unchanged U297,U249,U275,U274,U353',
       diag.head(5)['uid'].tolist() == [297, 249, 275, 274, 353])
    ck('primary R top5 values match summary (rounded to 0.01)', all(abs(round(float(diag.iloc[i]['R_v3_pct']), 2) - round(float(summ['primary_top5_R_with_E_v2'][i]['R_v3_pct']), 2)) < 0.011 for i in range(5)))
    ck('sensitivity 7 variants present; ramp20 changes R top5; primary/ramp10 keep R top5 order',
       len(sens) == 7 and sens.loc[sens.variant == 'v3_ramp20_30_50_60', 'top5_R_with_E_v2'].iloc[0].split(';')[:5] == ['249', '297', '275', '331', '274']
       and sens.loc[sens.variant == 'v3_primary_ramp0_30_50_60', 'top5_R_with_E_v2'].iloc[0].split(';') == ['297', '249', '275', '274', '353']
       and sens.loc[sens.variant == 'v3_ramp10_30_50_60', 'top5_R_with_E_v2'].iloc[0].split(';') == ['297', '249', '275', '274', '353'])
    ck('source audit: 13,237 v2 source cells, 0 >50; slope30-50 would be 5,265', summ['slope_audit']['source_cells_v2_slope_ge25'] == 13237 and summ['slope_audit']['source_cells_slope_gt50'] == 0 and summ['slope_audit']['source_cells_slope_30_50'] == 5265)
    ck('literature caveat is recorded in summary (three papers do not give 30-50 optimum)', 'do not report a 30-50 deg susceptibility optimum' in summ['literature_note'])
    ck('figure exists and non-empty', (ROOT / 'figs' / 'v3_01_slope_window_debug.png').exists() and (ROOT / 'figs' / 'v3_01_slope_window_debug.png').stat().st_size > 20000)
    ok = all(c['ok'] for c in checks)
    report = {'schema': 'dsh-v3-slope-window-debug-validation/v1', 'ok': ok, 'passed': sum(c['ok'] for c in checks), 'total': len(checks), 'checks': checks}
    (OUT / 'v3_debug_validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('RESULT', 'PASS' if ok else 'FAIL', report['passed'], '/', report['total'])
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()

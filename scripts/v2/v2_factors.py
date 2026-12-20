# -*- coding: utf-8 -*-
"""v2 因子表：在 439 个坡体单元上汇总坡度、TWI 多统计、平面曲率、起伏度窗口与土地利用。
只读 data/out/npy + data/work 的 TWI/起伏度/真平面曲率；不覆盖 v1 的 data/out。

运行：python scripts/v2/v2_factors.py
输出：data/v2/out/units_v2.csv, factor_diagnostics.json
"""
import os
import json
import numpy as np
import pandas as pd
from PIL import Image
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
OUT = BASE / 'data' / 'v2' / 'out'
OUT.mkdir(parents=True, exist_ok=True)


def read_float(name):
    p = BASE / name
    return np.array(Image.open(p), dtype='float64')


def valid_float(a):
    # ArcGIS float NoData ~ -3.4e38; our integer NoData is -9999.
    return a > -1e20


def main():
    meta = json.loads((BASE / 'data/out/npy/meta.json').read_text(encoding='utf-8'))
    dem = np.load(BASE / 'data/out/npy/dem.npy').astype('float64')
    slope = np.load(BASE / 'data/out/npy/slope.npy').astype('float64')
    units = np.load(BASE / 'data/out/npy/units.npy').astype('int32')
    wc = np.load(BASE / 'data/out/npy/wc.npy').astype('int32')
    twi = read_float('data/work/rasters/twi.tif')
    relief5 = read_float('data/work/rasters/relief5.tif')
    relief3 = read_float('data/work/rasters/relief.tif')
    plan = read_float('data/work/v2/plan_curv.tif')
    prof = read_float('data/work/v2/profile_curv.tif')

    n = int(units.max())
    assert (dem.shape == units.shape == twi.shape == plan.shape == (311, 289)), (dem.shape, twi.shape)
    valid = units > 0
    # 仅在 valid 像元与有限值上统计
    twi_ok = valid & valid_float(twi)
    plan_ok = valid & valid_float(plan)
    prof_ok = valid & valid_float(prof)

    rows = []
    for uid in range(1, n + 1):
        m = units == uid
        sm = m & valid_float(relief5)
        tm = m & valid_float(twi)
        pm = m & valid_float(plan)
        gm = m & valid_float(prof)
        s = slope[m]
        z = dem[m]
        w = wc[m]
        t = twi[tm]
        pc = plan[pm]
        gf = prof[gm]
        rows.append(dict(
            uid=uid,
            n_cells=int(m.sum()),
            area_km2=round(float(m.sum()) * 900.0 / 1e6, 4),
            slope_mean=round(float(s.mean()), 3),
            slope_median=round(float(np.median(s)), 3),
            slope_max=round(float(s.max()), 3),
            steep_frac=round(float((s >= 25).mean()), 4),
            relief5_mean=round(float(relief5[sm].mean()), 2) if sm.any() else np.nan,
            relief3_mean=round(float(relief3[m & valid_float(relief3)].mean()), 2) if (m & valid_float(relief3)).any() else np.nan,
            twi_mean=round(float(t.mean()), 3) if tm.any() else np.nan,
            twi_p90=round(float(np.percentile(t, 90)), 3) if tm.any() else np.nan,
            twi_p95=round(float(np.percentile(t, 95)), 3) if tm.any() else np.nan,
            twi_frac70=round(float((t > 7.0).mean()), 4) if tm.any() else np.nan,
            twi_frac62=round(float((t > 6.2).mean()), 4) if tm.any() else np.nan,
            plan_curv_mean=round(float(pc.mean()), 4) if pm.any() else np.nan,
            plan_curv_p10=round(float(np.percentile(pc, 10)), 4) if pm.any() else np.nan,
            plan_curv_p90=round(float(np.percentile(pc, 90)), 4) if pm.any() else np.nan,
            profile_curv_mean=round(float(gf.mean()), 4) if gm.any() else np.nan,
            elev_min=round(float(z.min()), 1),
            elev_max=round(float(z.max()), 1),
            elev_mean=round(float(z.mean()), 1),
            forest_frac=round(float(np.isin(w, [10, 20]).mean()), 4),
            shrub_frac=round(float((w == 20).mean()), 4),
            grass_frac=round(float((w == 30).mean()), 4),
            crop_frac=round(float((w == 40).mean()), 4),
            built_frac=round(float((w == 50).mean()), 4),
            bare_frac=round(float((w == 60).mean()), 4),
            water_frac=round(float((w == 80).mean()), 4),
            wetland_frac=round(float(np.isin(w, [90, 95]).mean()), 4),
        ))
    df = pd.DataFrame(rows)

    # 可选汇入 geo 代理的 439 单元断层/岩性汇总（按顺序找已入库的 summary 表；
    # 原始/派生栅格不入库，报告见 v2_地质数据补查_2026-12-20.md）。
    geo = BASE / 'data' / 'v2' / 'geo'
    if not (geo / 'unit_fault.csv').exists():
        geo = BASE / '_work' / 'v2' / 'geo'
    if (geo / 'unit_fault.csv').exists():
        f = pd.read_csv(geo / 'unit_fault.csv')
        df = df.merge(f[['uid', 'fault_min_m', 'fault_mean_m', 'fault_median_m', 'fault_max_m']],
                      on='uid', how='left')
    if (geo / 'unit_lith.csv').exists():
        l = pd.read_csv(geo / 'unit_lith.csv')
        lkeep = ['uid', 'group_main_code', 'group_main_pct', 'n_group_classes',
                 'share_intrusive_pct', 'share_water_pct', 'water_only_flag']
        df = df.merge(l[[c for c in lkeep if c in l.columns]], on='uid', how='left')

    df.to_csv(OUT / 'units_v2.csv', index=False, encoding='utf-8')
    print('wrote units_v2.csv', df.shape)

    # 诊断：候选指标的分布与相关
    keys = ['slope_mean', 'slope_median', 'steep_frac', 'relief5_mean', 'relief3_mean',
            'twi_mean', 'twi_p90', 'twi_frac70', 'twi_frac62',
            'plan_curv_mean', 'profile_curv_mean', 'forest_frac', 'built_frac', 'crop_frac',
            'grass_frac', 'shrub_frac', 'bare_frac', 'water_frac']
    corr = df[keys].corr(method='pearson').round(3)
    corr.to_csv(OUT / 'factor_correlations_pearson.csv', encoding='utf-8')
    df[keys].corr(method='spearman').round(3).to_csv(OUT / 'factor_correlations_spearman.csv', encoding='utf-8')
    summ = df[keys].describe().T.round(3)
    summ.to_csv(OUT / 'factor_summary.csv', encoding='utf-8')

    # 关键的 v1 对照：平面曲率 vs v1 总曲率；relief5 vs relief3；land cover 相关
    v1 = pd.read_csv(BASE / 'data/out/units.csv')
    df2 = df.merge(v1[['uid', 'curv_mean']], on='uid', how='left')
    diag = {
        'n_units': int(n),
        'n_cells_total': int(valid.sum()),
        'n_sources_slope25': int(((units > 0) & (slope >= 25) & (dem > -9000)).sum()),
        'corr': {
            'slope_relief5': round(float(df['slope_mean'].corr(df['relief5_mean'])), 4),
            'slope_relief3': round(float(df['slope_mean'].corr(df['relief3_mean'])), 4),
            'slope_steep': round(float(df['slope_mean'].corr(df['steep_frac'])), 4),
            'slope_twi_mean': round(float(df['slope_mean'].corr(df['twi_mean'])), 4),
            'twi_mean_p90': round(float(df['twi_mean'].corr(df['twi_p90'])), 4),
            'twi_mean_frac70': round(float(df['twi_mean'].corr(df['twi_frac70'])), 4),
            'plan_vs_v1curv': round(float(df['plan_curv_mean'].corr(df2['curv_mean'])), 4),
            'plan_vs_profile': round(float(df['plan_curv_mean'].corr(df['profile_curv_mean'])), 4),
            'forest_frac_built_frac': round(float(df['forest_frac'].corr(df['built_frac'])), 4),
        },
        'share_forest_gt90': round(float((df['forest_frac'] > 0.90).mean()), 4),
        'share_built_eq0': round(float((df['built_frac'] == 0).mean()), 4),
        'plan_curv_range': [round(float(df['plan_curv_mean'].min()), 4), round(float(df['plan_curv_mean'].max()), 4)],
        'relief3_mean_mean': round(float(df['relief3_mean'].mean()), 2),
        'relief5_mean_mean': round(float(df['relief5_mean'].mean()), 2),
    }
    (OUT / 'factor_diagnostics.json').write_text(json.dumps(diag, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(diag, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

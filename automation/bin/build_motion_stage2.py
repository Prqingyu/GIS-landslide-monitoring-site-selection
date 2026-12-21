# -*- coding: utf-8 -*-
"""Stage 2 / physical-simulation motion layer builder (Python 3).

Boundary: uses the frozen v2 D_phi25 SFLM motion results (multi-direction +
proportional inertia + energy height; Vmax=20, e0=0).  It builds the arrival
and exposure layer only.  It does NOT multiply by susceptibility S and does NOT
produce a composite risk score (that is Stage 3).

Main display quantity
    nsrc(cell) = number of distinct slope units whose simulated motion reaches
                 the cell (1..12; 0 = not reached by any source unit).
Supplementary motion quantities
    mean shortest travel distance at each reached cell (m, averaged over units)
    per-unit E_ha / runout / exposure metrics from D_phi25.

Outputs under layers/motion/:
    motion_unit_attributes.csv, v2_motion_reach_count_30m.tif,
    v2_motion_meandist_30m.tif, v2_motion_display.tif,
    v2_motion_layer_preview.png, v2_motion_layer_info.json.
v2_motion_units.shp + v2_motion_layer.mxd shell are made by build_motion_arcpy.py.
"""
from __future__ import unicode_literals

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, TiffImagePlugin

ROOT = Path(__file__).resolve().parents[2]
V2OUT = ROOT / 'data' / 'v2' / 'out'
NPYD = ROOT / 'data' / 'out' / 'npy'
LAYER = ROOT / 'layers' / 'motion'
STAGE = ROOT / '_work' / 'stage2_motion'
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts' / 'v2'))
sys.path.insert(0, str(ROOT / 'automation' / 'bin'))
import mapdraw as md  # noqa: E402
from build_risk_stage1 import _draw_scale_north  # noqa: E402
import v2_motion as M  # noqa: E402

GEOTIFF_TAGS = (33550, 33922, 34735, 34736, 34737)
# Sequential light-to-dark heat ramp: low arrival count = pale gold, then
# amber/orange, high count = red -> deep wine.  Kept in sync with the colorbar
# and the embedded TIFF palette so the map, bar and ArcMap display agree.
HEAT_RAMP = [
    (0.00, (255, 237, 160)),
    (0.15, (254, 217, 118)),
    (0.30, (254, 178, 76)),
    (0.42, (253, 141, 60)),
    (0.54, (252, 100, 45)),
    (0.65, (252, 78, 42)),
    (0.76, (227, 34, 27)),
    (0.88, (189, 0, 38)),
    (1.00, (128, 0, 38)),
]
COMMON = dict(e0=0.0, vmax=20.0, x=4.0, persistence='proportional', p_min=0.02,
              topk=4, up_eps=0.02, break_loss=0.0)


def _tiff_info():
    src = Image.open(ROOT / 'data' / 'work' / 'rasters' / 'slope_t.tif')
    info = TiffImagePlugin.ImageFileDirectory_v2()
    for tag in GEOTIFF_TAGS:
        if tag in src.tag_v2:
            info[tag] = src.tag_v2[tag]
    return info


def heat(t):
    t = np.clip(np.asarray(t, dtype=float), 0, 1)
    xs = np.array([s[0] for s in HEAT_RAMP])
    out = np.empty(t.shape + (3,), dtype=float)
    for c in range(3):
        out[..., c] = np.interp(t, xs, [s[1][c] for s in HEAT_RAMP])
    return out


def _edge(units):
    e = np.zeros(units.shape, dtype=bool)
    e[1:, :] |= units[1:, :] != units[:-1, :]
    e[:-1, :] |= units[1:, :] != units[:-1, :]
    e[:, 1:] |= units[:, 1:] != units[:, :-1]
    e[:, :-1] |= units[:, 1:] != units[:, :-1]
    return e & (units > 0)


def _draw_motion_colorbar(c, vmin, vmax, stats):
    d = c.draw
    ss = c.ss
    x0, y0, x1, y1 = c.map_box()
    bar_x = x1 + 92 * ss
    hdr_y = y0 + 244 * ss
    bar_top = hdr_y + 136 * ss
    bar_w = 54 * ss
    bar_h = 1000 * ss
    d.text((bar_x, hdr_y), '运动到达重叠', font=md.font(int(31 * ss)), fill=(22, 28, 32), anchor='lt')
    d.text((bar_x, hdr_y + 50 * ss), '来源坡体数 · 1–12', font=md.font(int(18 * ss)), fill=(82, 88, 90), anchor='lt')
    d.text((bar_x + bar_w / 2.0, bar_top - 34 * ss), '多', font=md.font(int(25 * ss)), fill=(30, 34, 38), anchor='mb')
    d.text((bar_x + bar_w / 2.0, bar_top + bar_h + 34 * ss), '少', font=md.font(int(25 * ss)), fill=(30, 34, 38), anchor='mt')
    H = int(bar_h)
    grad = np.zeros((H, 1, 3), dtype=np.uint8)
    tt = 1.0 - np.arange(H) / float(H - 1)
    grad[:, 0, :] = np.clip(heat(tt), 0, 255).astype(np.uint8)
    grad_img = Image.fromarray(grad, 'RGB').resize((int(bar_w), H), Image.BILINEAR)
    c.img.paste(grad_img, (int(bar_x), int(bar_top)))
    d.rectangle([bar_x, bar_top, bar_x + bar_w, bar_top + bar_h], outline=(45, 50, 52), width=max(2, int(2 * ss)))
    for v in (2, 4, 6, 8, 10):
        f = (v - vmin) / float(vmax - vmin)
        y = bar_top + (1.0 - f) * bar_h
        d.line([(bar_x, y), (bar_x + bar_w + 7 * ss, y)], fill=(255, 255, 255), width=max(1, int(1.5 * ss)))
        d.line([(bar_x + bar_w + 7 * ss, y), (bar_x + bar_w + 20 * ss, y)], fill=(45, 50, 52), width=max(2, int(2 * ss)))
        d.text((bar_x + bar_w + 30 * ss, y), '%d' % v, font=md.font(int(23 * ss)), fill=(25, 30, 34), anchor='lm')
    note_y = bar_top + bar_h + 108 * ss
    d.text((bar_x - 18 * ss, note_y), '每格 = 到达该格的坡体数', font=md.font(int(17 * ss)), fill=(76, 82, 85), anchor='lt')
    d.text((bar_x - 18 * ss, note_y + 28 * ss), '触及建成区 %.2f ha' % stats['E_total_ha'], font=md.font(int(17 * ss)), fill=(76, 82, 85), anchor='lt')
    d.text((bar_x - 18 * ss, note_y + 56 * ss), '非概率；未乘易发 S', font=md.font(int(17 * ss)), fill=(76, 82, 85), anchor='lt')


def _compute_reach_and_distance(ns):
    """Re-run D_phi25 for cell-level 1) reached-count consistency, 2) mean travel distance."""
    t0 = time.time()
    G = M.Grid()
    uid_list = sorted(G.src_by_uid)
    cnt = np.zeros(G.N, dtype=np.int16)
    sdist = np.zeros(G.N, dtype=np.float64)
    for uid in uid_list:
        r = M.mfd(G, uid, 25.0, use_inertia=True, **COMMON)
        rc = r['reached']
        cnt[rc] += 1
        md = r['mindist']
        for c in rc:
            sdist[int(c)] += float(md.get(int(c), 0.0))
    cnt2 = cnt.reshape(G.H, G.W)
    if not np.array_equal(cnt2, ns):
        raise RuntimeError('recomputed D_phi25 arrival count differs from saved D_phi25.npz nsrc; '
                           'refusing to build motion layer on inconsistent input')
    mean = np.full(G.N, -9999.0, dtype='float32')
    ok = cnt > 0
    mean[ok] = (sdist[ok] / cnt[ok]).astype('float32')
    out = mean.reshape(G.H, G.W)
    print('recomputed D_phi25 count matches nsrc; mean-distance valid cells %d; %.1f s' % (int(ok.sum()), time.time() - t0))
    return out


def build():
    LAYER.mkdir(parents=True, exist_ok=True)
    STAGE.mkdir(parents=True, exist_ok=True)
    allm = pd.read_csv(V2OUT / 'model_units_metrics.csv')
    m = allm[(allm['model'] == 'D') & (allm['scenario'] == 'phi25')].copy().sort_values('uid')
    assert len(m) == 439 and m['uid'].nunique() == 439
    unit_area = pd.read_csv(V2OUT / 'units_v2.csv')[['uid', 'area_km2']]
    m = m.merge(unit_area, on='uid', validate='1:1', how='left')
    assert m['area_km2'].notna().all()
    attr = m.rename(columns={'E_ha': 'e_ha'})[
        ['uid', 'area_km2', 'e_ha', 'reach_cells', 'reach_km2', 'dmax_m', 'dmean_m',
         'lowext_m', 'states', 'expanded']].copy()
    attr.to_csv(LAYER / 'motion_unit_attributes.csv', index=False, encoding='utf-8')

    saved = np.load(V2OUT / 'masks' / 'D_phi25.npz')
    ns = saved['nsrc'].astype('int16')
    union = saved['union'].astype(bool)
    assert ns.shape == (311, 289) and np.array_equal(union, ns > 0)
    wc = np.load(NPYD / 'wc.npy').astype('int32')
    units = np.load(NPYD / 'units.npy').astype('int32')
    dem = np.load(NPYD / 'dem.npy').astype('float64')
    hill = np.load(NPYD / 'hillshd.npy').astype('float64')
    meta = json.loads((NPYD / 'meta.json').read_text(encoding='utf-8'))
    assert ns.shape == dem.shape == (311, 289)
    touched_built = union & (wc == 50)
    assert int(touched_built.sum()) == 64
    assert abs(float(attr['e_ha'].sum()) - 5.76) < 1e-6

    # Cell-level walk distance (recomputation also asserts arrival counts).
    meandist = _compute_reach_and_distance(ns)
    info = {
        'stage': 'stage-2-physical-motion-layer',
        'component': 'motion arrival / overlap / exposure from D',
        'motion_model': 'D (Holmgren multi-direction x=4 + Flow-R proportional persistence + SFLM energy height)',
        'scenario': 'phi25',
        'parameters': {
            'phi_deg': 25.0, 'e0_m': 0.0, 'vmax_m_per_s': 20.0, 'emax_m': round(20.0 ** 2 / (2 * 9.81), 2),
            'x': 4.0, 'persistence': 'proportional', 'p_min': 0.02, 'topk': 4,
            'up_eps': 0.02, 'break_loss': 0.0, 'elevation_source': 'original DEM (not filled DEM)',
            'accumulation': 'decision D_phi25 frozen v2 main motion scenario',
        },
        'arrival_grid': {
            'meaning': 'nsrc(cell): number of distinct slope units whose simulated motion reaches the cell; not probability',
            'union_cells': int(union.sum()), 'union_area_km2': round(float(union.sum()) * 900.0 / 1e6, 3),
            'values': [1, int(ns.max())],
            'distribution_nonzero': {str(int(k)): int(v) for k, v in zip(*np.unique(ns[ns > 0], return_counts=True))},
            'mean_units_per_union_cell': round(float(ns[union].mean()), 3),
        },
        'exposure': {
            'E_total_ha': round(float(attr['e_ha'].sum()), 2),
            'built_touched_cells': int(touched_built.sum()),
            'n_units_with_E': int((attr['e_ha'] > 0).sum()),
            'E_max_ha': float(attr['e_ha'].max()),
            'built_cells_ge2': int(((ns >= 2) & (wc == 50)).sum()),
            'built_cells_ge3': int(((ns >= 3) & (wc == 50)).sum()),
            'mean_units_per_built_touched': round(float(ns[touched_built].mean()), 3),
            'note': 'E_U = sum over reached built cells c of 900 m2 / n(c); n(c)=number of source units reaching c. Non-overlapping total exposure = 5.76 ha.',
            'top_units_by_E': attr.nlargest(10, 'e_ha')[['uid', 'e_ha', 'dmax_m', 'lowext_m']].to_dict('records'),
        },
        'distance_grid': {
            'meaning': 'mean shortest path length (m) from the sources of each reaching unit to the cell; sources are 0 m; averaged over reaching units; -9999 where un-reached',
            'valid_cells': int((meandist > -9000).sum()),
            'nonzero_cells': int((meandist > 0).sum()),
            'max_mean_m': round(float(meandist[meandist > -9000].max()), 2),
        },
        'colorbar': {
            'style': 'continuous YlOrRd-like heat ramp (pale gold low -> amber/orange -> red -> deep wine high); encodes arrival overlap count, not risk S or probability',
            'stops_t_rgb': [{'t': t, 'rgb': list(c)} for t, c in HEAT_RAMP],
            'range': [1, int(ns.max())], 'major_tick_step': 2,
        },
        'boundary': 'physical motion arrival/exposure only; S not multiplied; no composite risk score or ranking yet',
        'reference': 'v2 report 2026-12-20 D_phi25; scripts/v2/v2_motion.py mfd',
    }
    (LAYER / 'v2_motion_layer_info.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    print('arrival union', info['arrival_grid']['union_cells'], 'mean units', info['arrival_grid']['mean_units_per_union_cell'])
    print('E total', info['exposure']['E_total_ha'], 'built touched', info['exposure']['built_touched_cells'],
          'top E', [(int(x['uid']), x['e_ha']) for x in info['exposure']['top_units_by_E'][:5]])

    # Value rasters
    fi = _tiff_info()
    Image.fromarray(ns.astype('uint16')).save(LAYER / 'v2_motion_reach_count_30m.tif', tiffinfo=fi)
    fi2 = _tiff_info()
    fi2[42113] = '-9999'
    Image.fromarray(meandist.astype('float32'), 'F').save(LAYER / 'v2_motion_meandist_30m.tif', tiffinfo=fi2)

    # Soft neutral relief background (desaturated), reached cells in the heat ramp, unit outlines.
    hs = np.clip(np.where(hill < -9000, 0.55, hill / 255.0), 0, 1)
    hyp = md.ramp([(0.0, (206, 205, 198)), (0.35, (216, 216, 209)),
                   (0.7, (226, 224, 216)), (1.0, (237, 234, 225))], 0, 580)(dem).astype(float)
    shade = 0.62 + 0.38 * hs
    bg = np.clip(hyp * shade[..., None], 0, 255)
    rgb = bg.astype(np.uint8)
    arrived = ns > 0
    t = (ns[arrived].astype(float) - 1.0) / float(int(ns.max()) - 1)
    rgb[arrived] = np.clip(heat(t), 0, 255).astype(np.uint8)
    e = _edge(units)
    blend = 0.56
    rgb[e] = (rgb[e].astype(float) * (1 - blend) + np.array([40, 42, 46]) * blend).astype(np.uint8)
    # Display palette GeoTIFF for ArcMap Add Data: arrival levels 1..192, boundary 201, background 216..255.
    bg_img = Image.fromarray(bg.astype(np.uint8), 'RGB').quantize(colors=40, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    bg_idx = np.asarray(bg_img).astype(np.uint8)
    bg_pal = np.array(bg_img.getpalette()[:120], dtype=np.uint8).reshape(40, 3)
    indexed = (bg_idx.astype(np.int16) + 216).astype(np.uint8)
    lev = 1 + np.rint((ns[arrived].astype(float) - 1.0) / float(int(ns.max()) - 1) * 191.0).astype(np.int16)
    indexed[arrived] = lev.astype(np.uint8)  # 1..192
    indexed[e] = 201
    palette = np.zeros((256, 3), dtype=np.uint8)
    palette[0] = (247, 246, 240)
    palette[1:193] = np.clip(heat(np.arange(192) / 191.0), 0, 255).astype(np.uint8)
    palette[201] = (40, 42, 46)
    palette[216:256] = bg_pal
    pim = Image.fromarray(indexed, 'P')
    pim.putpalette(palette.flatten().tolist())
    pim.save(LAYER / 'v2_motion_display.tif', tiffinfo=_tiff_info(), compression='tiff_lzw')
    np.save(STAGE / 'motion_display_rgb.npy', rgb)

    # Polished stage-2 preview with a big sequential heat colorbar.
    c = md.Canvas(meta, width=1860, ss=2, margins=(72, 126, 340, 62))
    c.add_raster(dem, rgb, 255)
    d = c.draw
    ss = c.ss
    x0, y0, x1, y1 = c.map_box()
    d.rectangle([x0, y0, x1, y1], outline=(42, 46, 50), width=max(2, int(2 * ss)))
    d.text((c.ml * ss, 22 * ss), '物理模拟运动层：D_phi25 到达与暴露', font=md.font(int(35 * ss)), fill=(20, 25, 29), anchor='lt')
    d.text(((c.ml + 2) * ss, 73 * ss),
           'SFLM 能量高度 · 多方向 + proportional 惯性 · Vmax 20 m/s · e0=0 · 439 坡体多源；未乘易发 S',
           font=md.font(int(18 * ss)), fill=(80, 86, 88), anchor='lt')
    _draw_scale_north(c)
    _draw_motion_colorbar(c, 1, int(ns.max()), info['exposure'])
    # Keep an unannotated base; build_motion_arrows.py then derives the 23
    # exposed-unit direction arrows, overwrites v2_motion_layer_preview.png
    # with the annotated version and writes v2_motion_display_arrows.tif.
    c.save(str(LAYER / 'v2_motion_layer_preview_plain.png'))
    sys.path.insert(0, str(ROOT / 'automation' / 'bin'))
    import build_motion_arrows as BA  # noqa: E402
    BA.main()
    print('built motion layer:', LAYER)


if __name__ == '__main__':
    build()

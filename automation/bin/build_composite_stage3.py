# -*- coding: utf-8 -*-
"""Stage 3 / composite risk score layer builder (Python 3).

Combines the two validated, frozen layers at slope-unit level:
    Stage 1 risk_layer_attributes.csv -> S_COMBO_MUL (raw S)
    Stage 2 motion_unit_attributes.csv -> E_ha (D_phi25 exposure)

    S_n = min-max(S_COMBO_MUL)
    E_n = E_ha / max(E_ha)  (= E_ha / 1.08 ha)
    R   = S_n * E_n          relative monitoring priority index, 0..0.4219
    risk_score = 100 * R     displayed 0..100 scale; positive units 1.33..42.19

This reproduces the frozen v2 main composite (D_phi25 + S_COMBO_MUL).
Stage 3 boundary: composite risk score at unit level only.  No GNSS usable
area, GNSS candidate points or site-suitability thresholds are generated here.
"""
from __future__ import unicode_literals

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont, TiffImagePlugin

ROOT = Path(__file__).resolve().parents[2]
NPYD = ROOT / 'data' / 'out' / 'npy'
RISK = ROOT / 'layers' / 'risk'
MOTION = ROOT / 'layers' / 'motion'
LAYER = ROOT / 'layers' / 'composite'
STAGE = ROOT / '_work' / 'stage3_composite'
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'automation' / 'bin'))
import mapdraw as md  # noqa: E402
from build_risk_stage1 import _draw_scale_north, _edge  # noqa: E402

GEOTIFF_TAGS = (33550, 33922, 34735, 34736, 34737)
# Warm magma/plasma-like ramp for the composite risk score:
# low positive score deep indigo -> violet -> magenta -> coral -> orange -> gold.
RISK_RAMP = [
    (0.00, (42, 12, 88)),
    (0.12, (74, 15, 116)),
    (0.25, (113, 19, 140)),
    (0.38, (154, 31, 145)),
    (0.50, (197, 54, 128)),
    (0.62, (231, 84, 100)),
    (0.73, (248, 119, 69)),
    (0.83, (253, 157, 43)),
    (0.92, (253, 198, 53)),
    (1.00, (252, 232, 90)),
]


def _tiff_info():
    src = Image.open(ROOT / 'data' / 'work' / 'rasters' / 'slope_t.tif')
    info = TiffImagePlugin.ImageFileDirectory_v2()
    for tag in GEOTIFF_TAGS:
        if tag in src.tag_v2:
            info[tag] = src.tag_v2[tag]
    return info


def ramp_rgb(t):
    t = np.clip(np.asarray(t, dtype=float), 0, 1)
    xs = np.array([s[0] for s in RISK_RAMP])
    out = np.empty(t.shape + (3,), dtype=float)
    for c in range(3):
        out[..., c] = np.interp(t, xs, [s[1][c] for s in RISK_RAMP])
    return out


def bold_font(size):
    for p in [r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\msyh.ttc']:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return md.font(size)


def _draw_composite_colorbar(c, score_min, score_max, top5, notes):
    d = c.draw
    ss = c.ss
    x0, y0, x1, y1 = c.map_box()
    bar_x = x1 + 92 * ss
    hdr_y = y0 + 236 * ss
    bar_top = hdr_y + 136 * ss
    bar_w = 54 * ss
    bar_h = 820 * ss
    d.text((bar_x, hdr_y), '综合风险分', font=bold_font(int(31 * ss)), fill=(22, 28, 32), anchor='lt')
    d.text((bar_x, hdr_y + 50 * ss), 'R×100 · %.2f–%.2f' % (score_min, score_max),
           font=md.font(int(18 * ss)), fill=(82, 88, 90), anchor='lt')
    d.text((bar_x + bar_w / 2.0, bar_top - 34 * ss), '高', font=md.font(int(25 * ss)), fill=(30, 34, 38), anchor='mb')
    d.text((bar_x + bar_w / 2.0, bar_top + bar_h + 34 * ss), '低', font=md.font(int(25 * ss)), fill=(30, 34, 38), anchor='mt')
    H = int(bar_h)
    grad = np.zeros((H, 1, 3), dtype=np.uint8)
    tt = 1.0 - np.arange(H) / float(H - 1)
    grad[:, 0, :] = np.clip(ramp_rgb(tt), 0, 255).astype(np.uint8)
    grad_img = Image.fromarray(grad, 'RGB').resize((int(bar_w), H), Image.BILINEAR)
    c.img.paste(grad_img, (int(bar_x), int(bar_top)))
    d.rectangle([bar_x, bar_top, bar_x + bar_w, bar_top + bar_h], outline=(45, 50, 52), width=max(2, int(2 * ss)))
    for v in (5, 10, 15, 20, 25, 30, 35, 40):
        if not (score_min + 0.3 < v < score_max - 0.3):
            continue
        f = (v - score_min) / (score_max - score_min)
        y = bar_top + (1.0 - f) * bar_h
        d.line([(bar_x - 13 * ss, y), (bar_x + bar_w + 7 * ss, y)], fill=(255, 255, 255), width=max(1, int(1.5 * ss)))
        d.line([(bar_x + bar_w + 7 * ss, y), (bar_x + bar_w + 20 * ss, y)], fill=(45, 50, 52), width=max(2, int(2 * ss)))
        d.text((bar_x + bar_w + 30 * ss, y), '%d' % v, font=bold_font(int(23 * ss)), fill=(25, 30, 34), anchor='lm')
    note_y = bar_top + bar_h + 108 * ss
    for i, line in enumerate(notes):
        d.text((bar_x - 18 * ss, note_y + i * 28 * ss), line, font=md.font(int(17 * ss)), fill=(76, 82, 85), anchor='lt')
    # Top-five list: rank chip colour matches the score on the ramp.
    list_y = note_y + len(notes) * 28 * ss + 44 * ss
    d.text((bar_x - 18 * ss, list_y), '综合风险前五', font=bold_font(int(23 * ss)), fill=(24, 30, 34), anchor='lt')
    row_y = list_y + 52 * ss
    for i, r in enumerate(top5, 1):
        t = (float(r['risk_score']) - score_min) / (score_max - score_min)
        chip = tuple(np.clip(ramp_rgb(t), 0, 255).astype(int).tolist())
        cy = row_y + (i - 1) * 42 * ss
        d.rectangle([bar_x - 18 * ss, cy, bar_x + 10 * ss, cy + 28 * ss], fill=chip, outline=(45, 50, 52), width=max(1, int(1 * ss)))
        d.text((bar_x - 4 * ss, cy + 14 * ss), str(i), font=bold_font(int(19 * ss)), fill=(255, 255, 255), anchor='mm')
        d.text((bar_x + 24 * ss, cy + 14 * ss), 'U%d  %.2f' % (int(r['uid']), float(r['risk_score'])),
               font=bold_font(int(23 * ss)), fill=(28, 32, 36), anchor='lm')


def _draw_top5_badges(c, top5):
    d = c.draw
    ss = c.ss
    r = 20 * ss
    for i, row in enumerate(top5, 1):
        cx, cy = c.px(float(row['cx']), float(row['cy']))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(24, 28, 32), outline=(255, 216, 100), width=max(2, int(2.5 * ss)))
        d.text((cx, cy), str(i), font=bold_font(int(23 * ss)), fill=(255, 236, 170), anchor='mm')


def build():
    LAYER.mkdir(parents=True, exist_ok=True)
    STAGE.mkdir(parents=True, exist_ok=True)
    s = pd.read_csv(RISK / 'risk_layer_attributes.csv')
    m = pd.read_csv(MOTION / 'motion_unit_attributes.csv')
    d = s[['uid', 'area_km2', 's_combo']].merge(m[['uid', 'e_ha']], on='uid', how='inner', validate='1:1')
    if len(d) != 439 or d['uid'].nunique() != 439:
        raise RuntimeError('expected 439 joint units, got %d' % len(d))
    d = d.sort_values('uid').reset_index(drop=True)
    smin, smax = float(d['s_combo'].min()), float(d['s_combo'].max())
    emax = float(d['e_ha'].max())
    d['s_norm'] = (d['s_combo'] - smin) / (smax - smin)
    d['e_norm'] = d['e_ha'] / emax
    d['risk_R'] = d['s_norm'] * d['e_norm']
    d['risk_score'] = 100.0 * d['risk_R']
    d['rank_R'] = d['risk_R'].rank(ascending=False, method='min').astype(int)
    d['priority_rank'] = d['risk_R'].rank(ascending=False, method='first').astype(int)
    d = d.sort_values(['risk_R', 'uid'], ascending=[False, True]).reset_index(drop=True)
    d['priority_rank'] = np.arange(1, len(d) + 1)
    d['top5'] = (d['priority_rank'] <= 5).astype(int)
    d = d.sort_values('uid').reset_index(drop=True)
    # Cross-check against the frozen v2 final ranking, formula level exact.
    v2 = pd.read_csv(ROOT / 'data' / 'v2' / 'out' / 'v2_final_rank.csv')
    v2c = v2[['uid', 'S_COMBO_MUL', 'S_n', 'E_n', 'R', 'R_pct', 'rank_R', 'priority_rank']].rename(columns={
        'S_COMBO_MUL': 'v2_S', 'S_n': 'v2_S_n', 'E_n': 'v2_E_n', 'R': 'v2_R', 'R_pct': 'v2_R_pct',
        'rank_R': 'v2_rank_R', 'priority_rank': 'v2_priority_rank'})
    ck = d.merge(v2c, on='uid', validate='1:1')
    if len(ck) != 439:
        raise RuntimeError('v2 alignment failed')
    if not (np.max(np.abs(ck['s_norm'] - ck['v2_S_n'])) < 1e-10
            and np.max(np.abs(ck['e_norm'] - ck['v2_E_n'])) < 1e-8
            and np.max(np.abs(ck['risk_R'] - ck['v2_R'])) < 1e-10
            and np.max(np.abs(ck['risk_score'] - ck['v2_R'] * 100.0)) < 1e-8
            and np.max(np.abs(ck['risk_score'] - ck['v2_R_pct'])) <= 0.0051
            and np.array_equal(ck['rank_R'], ck['v2_rank_R'])
            and np.array_equal(ck['priority_rank'], ck['v2_priority_rank'])):
        raise RuntimeError('stage-3 composite does not reproduce frozen v2 D_phi25 + S_COMBO_MUL ranking')
    if ck['top5'].sum() != 5 or d.nlargest(5, 'risk_R')['uid'].tolist() != [297, 249, 275, 274, 353]:
        raise RuntimeError('unexpected top five composite units')
    cols = ['uid', 'area_km2', 's_combo', 's_norm', 'e_ha', 'e_norm', 'risk_R', 'risk_score', 'rank_R', 'priority_rank', 'top5']
    d[cols].to_csv(LAYER / 'composite_unit_attributes.csv', index=False, encoding='utf-8')

    top5 = d.nlargest(5, 'risk_R').copy()
    score_min = float(d.loc[d['risk_R'] > 0, 'risk_score'].min())
    score_max = float(d['risk_score'].max())
    # Map-ready top-five positions (grid centroid of each unit's pixels).
    units = np.load(NPYD / 'units.npy').astype('int32')
    dem = np.load(NPYD / 'dem.npy').astype('float64')
    hill = np.load(NPYD / 'hillshd.npy').astype('float64')
    meta = json.loads((NPYD / 'meta.json').read_text(encoding='utf-8'))
    if units.shape != (311, 289):
        raise RuntimeError('grid shape changed')
    # Put top-five coords into CSV? Keep attribute CSV clean; save coords in info only.
    top5_list = []
    for r in d.nlargest(5, 'risk_R').itertuples():
        rr, cc = np.where(units == int(r.uid))
        top5_list.append({
            'rank': int(r.priority_rank), 'uid': int(r.uid),
            'risk_R': round(float(r.risk_R), 6), 'risk_score': round(float(r.risk_score), 2),
            's_combo': round(float(r.s_combo), 3), 's_norm': round(float(r.s_norm), 4),
            'e_ha': float(r.e_ha), 'e_norm': round(float(r.e_norm), 4),
            'cx': round(meta['xmin'] + (float(cc.mean()) + 0.5) * 30.0, 2),
            'cy': round(meta['ymax'] - (float(rr.mean()) + 0.5) * 30.0, 2),
        })
    # Numeric single-band score grid: risk_score on unit cells (0 where E=0), -9999 outside units.
    score_lut = np.full(440, -9999.0, dtype='float32')
    for r in d.itertuples():
        score_lut[int(r.uid)] = float(r.risk_score)
    score_grid = score_lut[units]
    np.save(STAGE / 'composite_score_30m.npy', score_grid.astype('float32'))
    fi = _tiff_info()
    fi[42113] = '-9999'
    Image.fromarray(score_grid.astype('float32')).save(LAYER / 'v2_composite_score_30m.tif', tiffinfo=fi)

    info = {
        'stage': 'stage-3-composite-risk-score',
        'main_model': 'D', 'main_scenario': 'phi25', 'main_S': 'S_COMBO_MUL',
        'formula': 'S_n = min-max(S_COMBO_MUL); E_n = E_ha / max(E_ha); R = S_n * E_n; risk_score = 100 * R',
        'norms': {'S_min': smin, 'S_max': smax, 'E_max_ha': emax,
                  'note': 'min-max is over all 439 units; E_n uses max E=1.08 ha; risk_score is R on a 0-100 relative index scale, not probability'},
        'n_units': 439, 'n_units_positive': int((d['risk_R'] > 0).sum()),
        'risk_R_positive_range': [float(d.loc[d['risk_R'] > 0, 'risk_R'].min()), float(d['risk_R'].max())],
        'risk_score_positive_range': [score_min, score_max],
        'risk_score_all_range': [0.0, score_max],
        'top5': top5_list,
        'top10': [{'uid': int(r.uid), 'risk_score': round(float(r.risk_score), 2), 'rank': int(r.priority_rank)}
                  for r in d.nlargest(10, 'risk_R').itertuples()],
        'colorbar': {
            'style': 'continuous magma-like ramp: deep indigo low -> violet -> magenta -> coral -> orange -> bright gold high; only R>0 units coloured',
            'stops_t_rgb': [{'t': t, 'rgb': list(c)} for t, c in RISK_RAMP],
            'range': [score_min, score_max], 'major_ticks': [5, 10, 15, 20, 25, 30, 35, 40],
        },
        'map_note': 'Only the 23 units with R>0 are coloured; grey relief units have E=0 and therefore R=0 (not missing values).',
        'comparison_with_frozen_v2': {
            'reference': 'data/v2/out/v2_final_rank.csv',
            'max_abs_diff_R': float(np.max(np.abs(ck['risk_R'] - ck['v2_R']))),
            'priority_rank_equal': True, 'top5_equal': True,
        },
        'source_layers': {
            'risk_static': 'layers/risk/risk_layer_attributes.csv (s_combo)',
            'motion_exposure': 'layers/motion/motion_unit_attributes.csv (e_ha)',
        },
        'gnss_included': False,
        'boundary': 'integrated unit-level risk score only; no GNSS usable-area layer, no GNSS candidate points and no final site selection',
    }
    (LAYER / 'v2_composite_layer_info.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    print('composite units', info['n_units'], 'positive', info['n_units_positive'], 'score range', score_min, score_max)
    print('top5', [(x['uid'], x['risk_score']) for x in top5_list])

    # Neutral soft relief background; positive composite units in magma-like ramp; unit edges.
    hs = np.clip(np.where(hill < -9000, 0.55, hill / 255.0), 0, 1)
    hyp = md.ramp([(0.0, (211, 213, 210)), (0.35, (221, 222, 218)),
                   (0.7, (231, 231, 225)), (1.0, (239, 236, 228))], 0, 580)(dem).astype(float)
    shade = 0.66 + 0.34 * hs
    bg = np.clip(hyp * shade[..., None], 0, 255)
    rgb = bg.astype(np.uint8)
    valid = units > 0
    pos = valid & (score_grid > 0)
    tpos = (score_grid[pos] - score_min) / float(score_max - score_min)
    rgb[pos] = np.clip(ramp_rgb(tpos), 0, 255).astype(np.uint8)
    e = _edge(units)
    blend = 0.50
    rgb[e] = (rgb[e].astype(float) * (1 - blend) + np.array([58, 61, 64]) * blend).astype(np.uint8)
    # For display TIFF, use palette index 1..192 for positive units; boundary 201; background quantized 216..251.
    bg_img = Image.fromarray(bg.astype(np.uint8), 'RGB').quantize(colors=36, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    bg_idx = np.asarray(bg_img).astype(np.int16)
    bg_pal = np.array(bg_img.getpalette()[:108], dtype=np.uint8).reshape(36, 3)
    indexed = (bg_idx + 216).astype(np.uint8)
    lev = 1 + np.rint((score_grid[pos] - score_min) / float(score_max - score_min) * 191.0).astype(np.int16)
    indexed[pos] = lev.astype(np.uint8)
    indexed[e] = 201
    palette = np.zeros((256, 3), dtype=np.uint8)
    palette[0] = (244, 242, 236)
    palette[1:193] = np.clip(ramp_rgb(np.arange(192) / 191.0), 0, 255).astype(np.uint8)
    palette[201] = (58, 61, 64)
    palette[216:252] = bg_pal
    pim = Image.fromarray(indexed, 'P')
    pim.putpalette(palette.flatten().tolist())
    pim.save(LAYER / 'v2_composite_display.tif', tiffinfo=_tiff_info(), compression='tiff_lzw')
    np.save(STAGE / 'composite_display_rgb.npy', rgb)

    # Polished Stage-3 preview with big colorbar, top-five list and rank badges.
    c = md.Canvas(meta, width=1860, ss=2, margins=(72, 146, 370, 62))
    c.add_raster(dem, rgb, 255)
    d2 = c.draw
    ss = c.ss
    x0, y0, x1, y1 = c.map_box()
    d2.rectangle([x0, y0, x1, y1], outline=(42, 46, 50), width=max(2, int(2 * ss)))
    d2.text((c.ml * ss, 22 * ss), '综合风险分：易发 S × 运动暴露 E', font=bold_font(int(35 * ss)), fill=(20, 25, 29), anchor='lt')
    d2.text(((c.ml + 2) * ss, 76 * ss),
            'S_COMBO_MUL 的 S_n × D_phi25 的 E_n · 439 坡体 · 仅 23 个正暴露单元着色 · R×100',
            font=md.font(int(18 * ss)), fill=(80, 86, 88), anchor='lt')
    _draw_scale_north(c)
    _draw_top5_badges(c, [{'uid': x['uid'], 'cx': x['cx'], 'cy': x['cy']} for x in top5_list])
    _draw_composite_colorbar(c, score_min, score_max, top5_list,
                             ['R = S_n × E_n（主方案）', '仅 23 个正暴露单元着色', '灰色单元：E=0 → R=0'])
    c.save(str(LAYER / 'v2_composite_layer_preview.png'))
    print('built composite layer:', LAYER)


if __name__ == '__main__':
    build()

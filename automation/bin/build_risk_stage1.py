# -*- coding: utf-8 -*-
"""Stage 1 / risk-layer builder (Python 3, Pillow + NumPy + Pandas).

Builds the static susceptibility risk layer from the v2 main susceptibility
scheme S_COMBO_MUL.  It stops before runout/exposure and before the final
composite score: this is the first layer only.

Data products under layers/risk/:
  risk_layer_attributes.csv      one row per unit (uid, S, quintile reference, area)
  v2_risk_static_30m.tif         Float32 grid: S_COMBO_MUL on units, -9999 elsewhere
  v2_risk_display.tif            palette GeoTIFF for ArcMap visual review (continuous ramp)
  v2_risk_layer_preview.png      polished map with a large continuous colorbar
  v2_risk_layer_info.json        ramp stops, quantile references, top-10 S
  v2_risk_units.shp + v2_risk_layer.mxd are made by build_risk_arcpy.py.

Display colour is continuous over S (RdYlBu_r, blue=low, red=high).  The five
quintile classes in s_class are reference attributes only, not thresholds and
not the basis of the continuous colour ramp.
"""
from __future__ import unicode_literals

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, TiffImagePlugin

ROOT = Path(__file__).resolve().parents[2]
V2OUT = ROOT / 'data' / 'v2' / 'out'
NPYD = ROOT / 'data' / 'out' / 'npy'
LAYER = ROOT / 'layers' / 'risk'
STAGE = ROOT / '_work' / 'stage1_risk'
sys.path.insert(0, str(ROOT / 'scripts'))
import mapdraw as md  # noqa: E402

# ColorBrewer RdYlBu, reversed so low risk = cool blue and high risk = warm dark red.
# (t, R, G, B) at t in [0,1] = (S - Smin)/(Smax - Smin)
COLOR_STOPS = [
    (0.00, (49, 54, 149)),
    (0.10, (69, 117, 180)),
    (0.25, (116, 173, 209)),
    (0.40, (171, 217, 233)),
    (0.50, (224, 243, 248)),
    (0.58, (255, 255, 191)),
    (0.68, (254, 224, 144)),
    (0.78, (253, 174, 97)),
    (0.88, (244, 109, 67)),
    (0.95, (215, 48, 39)),
    (1.00, (165, 0, 38)),
]
GEOTIFF_TAGS = (33550, 33922, 34735, 34736, 34737)


def _tiff_info():
    src = Image.open(ROOT / 'data' / 'work' / 'rasters' / 'slope_t.tif')
    info = TiffImagePlugin.ImageFileDirectory_v2()
    for tag in GEOTIFF_TAGS:
        if tag in src.tag_v2:
            info[tag] = src.tag_v2[tag]
    return info


def cmap(t):
    """Map array t in [0,1] to RGB in 0..255 (float array, shape t.shape+(3,))."""
    t = np.clip(np.asarray(t, dtype=float), 0, 1)
    xs = np.array([s[0] for s in COLOR_STOPS])
    out = np.empty(t.shape + (3,), dtype=float)
    for c in range(3):
        out[..., c] = np.interp(t, xs, [s[1][c] for s in COLOR_STOPS])
    return out


def _edge(units):
    e = np.zeros(units.shape, dtype=bool)
    e[1:, :] |= units[1:, :] != units[:-1, :]
    e[:-1, :] |= units[1:, :] != units[:-1, :]
    e[:, 1:] |= units[:, 1:] != units[:, :-1]
    e[:, :-1] |= units[:, 1:] != units[:, :-1]
    return e & (units > 0)


def _draw_colorbar(c, smin, smax, breaks):
    """Draw a large continuous vertical colorbar in the right margin."""
    d = c.draw
    ss = c.ss
    x0, y0, x1, y1 = c.map_box()
    bar_x = x1 + 92 * ss
    hdr_y = y0 + 244 * ss
    bar_top = hdr_y + 136 * ss
    bar_w = 54 * ss
    bar_h = 1000 * ss
    # header
    d.text((bar_x, hdr_y), '静态易发风险', font=md.font(int(31 * ss)), fill=(22, 28, 32), anchor='lt')
    d.text((bar_x, hdr_y + 50 * ss), 'S 范围 %.2f–%.2f' % (smin, smax), font=md.font(int(18 * ss)), fill=(82, 88, 90), anchor='lt')
    # 'high' above and 'low' below
    d.text((bar_x + bar_w / 2.0, bar_top - 34 * ss), '高', font=md.font(int(25 * ss)), fill=(30, 34, 38), anchor='mb')
    d.text((bar_x + bar_w / 2.0, bar_top + bar_h + 34 * ss), '低', font=md.font(int(25 * ss)), fill=(30, 34, 38), anchor='mt')
    # gradient image
    H = int(bar_h)
    grad = np.zeros((H, 1, 3), dtype=np.uint8)
    tt = 1.0 - np.arange(H) / float(H - 1)
    grad[:, 0, :] = np.clip(cmap(tt), 0, 255).astype(np.uint8)
    grad_img = Image.fromarray(grad, 'RGB').resize((int(bar_w), H), Image.BILINEAR)
    c.img.paste(grad_img, (int(bar_x), int(bar_top)))
    d.rectangle([bar_x, bar_top, bar_x + bar_w, bar_top + bar_h], outline=(45, 50, 52), width=max(2, int(2 * ss)))
    # major ticks; range is ~25-70 so 5-unit ticks fall inside.
    tick_vals = [v for v in np.arange(math.ceil(smin / 5.0) * 5, math.floor(smax / 5.0) * 5 + 0.01, 5.0)
                 if smin + 1.0 < v < smax - 1.0]
    for v in tick_vals:
        f = (v - smin) / (smax - smin)
        y = bar_top + (1.0 - f) * bar_h
        d.line([(bar_x - 13 * ss, y), (bar_x + bar_w + 7 * ss, y)], fill=(255, 255, 255), width=max(1, int(1.5 * ss)))
        d.line([(bar_x + bar_w + 7 * ss, y), (bar_x + bar_w + 20 * ss, y)], fill=(45, 50, 52), width=max(2, int(2 * ss)))
        d.text((bar_x + bar_w + 30 * ss, y), '%.0f' % v, font=md.font(int(23 * ss)), fill=(25, 30, 34), anchor='lm')
    # tiny reference markers for the quintile cut positions on the white line side
    for b in breaks:
        f = (b - smin) / (smax - smin)
        y = bar_top + (1.0 - f) * bar_h
        d.line([(bar_x - 24 * ss, y), (bar_x - 13 * ss, y)], fill=(70, 75, 78), width=max(1, int(2 * ss)))
    note_y = bar_top + bar_h + 108 * ss
    d.text((bar_x - 18 * ss, note_y), '连续色带按 S 值插值', font=md.font(int(17 * ss)), fill=(76, 82, 85), anchor='lt')
    d.text((bar_x - 18 * ss, note_y + 28 * ss), '白线：每 5 分一格', font=md.font(int(17 * ss)), fill=(76, 82, 85), anchor='lt')
    d.text((bar_x - 18 * ss, note_y + 56 * ss), '细黑线：等频分位参考', font=md.font(int(17 * ss)), fill=(76, 82, 85), anchor='lt')


def _draw_scale_north(c):
    """Large clean scale bar + north arrow drawn directly in the map frame."""
    d = c.draw
    ss = c.ss
    x0, y0, x1, y1 = c.map_box()
    # north arrow
    nx = x1 - 76 * ss
    ny = y0 + 104 * ss
    d.polygon([(nx, ny - 54 * ss), (nx - 24 * ss, ny + 24 * ss), (nx, ny + 8 * ss),
               (nx + 24 * ss, ny + 24 * ss)], fill=(28, 32, 36))
    d.text((nx, ny + 34 * ss), 'N', font=md.font(int(26 * ss)), fill=(255, 255, 255), anchor='mt',
           stroke_width=int(3 * ss), stroke_fill=(30, 34, 36))
    # scale bar 0-1 km, two alternating blocks, white pad behind text for legibility.
    L = 1000.0 * c.scale * ss
    bx = x0 + 36 * ss
    by = y1 - 72 * ss
    d.rectangle([bx - 14 * ss, by - 44 * ss, bx + L + 18 * ss, by + 22 * ss], fill=(250, 248, 238))
    d.rectangle([bx, by, bx + L / 2.0, by + 17 * ss], fill=(38, 42, 45), outline=(38, 42, 45), width=max(1, int(1.5 * ss)))
    d.rectangle([bx + L / 2.0, by, bx + L, by + 17 * ss], fill=(250, 248, 238), outline=(38, 42, 45), width=max(1, int(1.5 * ss)))
    f = md.font(int(18 * ss))
    d.text((bx, by - 9 * ss), '0', font=f, fill=(30, 34, 38), anchor='mb')
    d.text((bx + L / 2.0, by - 9 * ss), '0.5', font=f, fill=(30, 34, 38), anchor='mb')
    d.text((bx + L, by - 9 * ss), '1 km', font=f, fill=(30, 34, 38), anchor='mb')


def build():
    LAYER.mkdir(parents=True, exist_ok=True)
    STAGE.mkdir(parents=True, exist_ok=True)
    rank = pd.read_csv(V2OUT / 'v2_final_rank.csv')
    units_attr = pd.read_csv(V2OUT / 'units_v2.csv')
    assert len(rank) == 439 and rank['uid'].nunique() == 439
    df = rank[['uid', 'S_AHP', 'S_CRITIC', 'S_COMBO_MUL']].copy()
    df = df.rename(columns={'S_AHP': 's_ahp', 'S_CRITIC': 's_critic', 'S_COMBO_MUL': 's_combo'})
    df = df.merge(units_attr[['uid', 'area_km2']], on='uid', how='left', validate='1:1')
    assert df['area_km2'].notna().all()
    s = df['s_combo'].to_numpy(dtype=float)
    smin, smax = float(s.min()), float(s.max())
    breaks = np.quantile(s, [0.2, 0.4, 0.6, 0.8])
    cls = np.searchsorted(breaks, s, side='left') + 1
    df['s_class'] = cls.astype(int)  # reference quintile only
    df['s_norm'] = (s - smin) / (smax - smin)
    df['rank_s'] = df['s_combo'].rank(ascending=False, method='min').astype(int)
    df = df[['uid', 'area_km2', 's_ahp', 's_critic', 's_combo', 's_norm', 's_class', 'rank_s']]
    df.to_csv(LAYER / 'risk_layer_attributes.csv', index=False, encoding='utf-8')
    topS = df.nlargest(10, 's_combo')[['uid', 's_combo', 'rank_s']].to_dict('records')
    info = {
        'stage': 'stage-1-static-risk-layer',
        'scheme': 'S_COMBO_MUL (v2 main static susceptibility)',
        'value_field': 's_combo',
        'value_range': [round(smin, 4), round(smax, 4)],
        'score_note': '0-100 relative susceptibility index, not a probability; exposure/runout not included',
        'colorbar': {
            'style': 'continuous RdYlBu_r (blue=low -> pale yellow -> orange -> dark red=high)',
            'stops_t_rgb': [{'t': t, 'rgb': list(rgb)} for t, rgb in COLOR_STOPS],
            'major_tick_step': 5,
        },
        'reference_quintiles': {
            'note': 'equal-frequency cut positions shown as thin marks only; not thresholds and not used for coloring',
            'breaks': [round(float(x), 6) for x in breaks],
            'counts': [int((cls == k).sum()) for k in range(1, 6)],
        },
        'top10_s': [{'uid': int(x['uid']), 's_combo': round(float(x['s_combo']), 4), 'rank_s': int(x['rank_s'])} for x in topS],
        'exposure_included': False,
        'motion_included': False,
    }
    (LAYER / 'v2_risk_layer_info.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    # Remove the earlier preliminary file if it exists.
    old = LAYER / 'risk_classes.json'
    if old.exists():
        old.unlink()

    units = np.load(NPYD / 'units.npy').astype('int32')
    dem = np.load(NPYD / 'dem.npy').astype('float64')
    hill = np.load(NPYD / 'hillshd.npy').astype('float64')
    meta = json.loads((NPYD / 'meta.json').read_text(encoding='utf-8'))
    assert units.shape == dem.shape == (311, 289)
    norm_lut = np.full(440, np.nan, dtype='float32')
    norm_lut[df['uid'].to_numpy(int)] = ((s - smin) / (smax - smin)).astype('float32')
    score_lut = np.full(440, -9999.0, dtype='float32')
    score_lut[df['uid'].to_numpy(int)] = s.astype('float32')
    norm_map = norm_lut[units]
    surface = score_lut[units]
    np.save(STAGE / 'risk_static_30m.npy', surface.astype('float32'))

    # Background: soft, desaturated elevation + hillshade (does not compete with risk hues).
    hs = np.clip(np.where(hill < -9000, 0.55, hill / 255.0), 0, 1)
    hyp = md.ramp([(0.00, (196, 211, 194)), (0.25, (218, 216, 192)), (0.50, (224, 208, 184)),
                   (0.75, (207, 193, 178)), (1.0, (222, 212, 200))], 0, 580)(dem).astype(float)
    shade = 0.62 + 0.38 * hs
    bg = np.clip(hyp * shade[..., None], 0, 255)
    bg = np.clip(bg * 0.82 + np.array([235, 233, 224]) * 0.18, 0, 255)
    rgb = bg.astype(np.uint8)
    inside = units > 0
    risk_rgb = cmap(norm_map[inside])
    rgb[inside] = np.clip(risk_rgb, 0, 255).astype(np.uint8)
    e = _edge(units)
    blend = 0.58
    rgb[e] = (rgb[e].astype(float) * (1 - blend) + np.array([42, 44, 48]) * blend).astype(np.uint8)

    # Palette GeoTIFF for ArcMap: 200 continuous risk levels (indices 1..200),
    # boundary index 201, background quantized colours at indices 216..255.
    bg_img = Image.fromarray(bg.astype(np.uint8), 'RGB').quantize(colors=40, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    bg_idx = np.asarray(bg_img).astype(np.uint8)
    bg_pal = np.array(bg_img.getpalette()[:120], dtype=np.uint8).reshape(40, 3)
    indexed = (bg_idx.astype(np.int16) + 216).astype(np.uint8)
    risk_level = 1 + np.clip(np.floor(norm_map[inside] * 200.0), 0, 199).astype(np.uint8)  # 1..200
    indexed[inside] = risk_level
    indexed[e] = 201
    palette = np.zeros((256, 3), dtype=np.uint8)
    palette[0] = (248, 247, 242)
    palette[1:201] = np.clip(cmap(np.linspace(0, 1, 200)), 0, 255).astype(np.uint8)
    palette[201] = (42, 44, 48)
    palette[216:256] = bg_pal
    pim = Image.fromarray(indexed, 'P')
    pim.putpalette(palette.flatten().tolist())
    pim.save(LAYER / 'v2_risk_display.tif', tiffinfo=_tiff_info(), compression='tiff_lzw')

    # Single band Float32 risk grid: data layer, nodata -9999.
    surf = np.where(inside, surface, -9999.0).astype('float32')
    fi = _tiff_info()
    fi[42113] = '-9999'
    Image.fromarray(surf, 'F').save(LAYER / 'v2_risk_static_30m.tif', tiffinfo=fi)
    np.save(STAGE / 'risk_display_rgb.npy', rgb)

    # --- Polished preview with a large continuous colorbar in a dedicated right margin ---
    c = md.Canvas(meta, width=1860, ss=2, margins=(72, 126, 340, 62))
    c.add_raster(dem, rgb, 255)
    d = c.draw
    ss = c.ss
    x0, y0, x1, y1 = c.map_box()
    d.rectangle([x0, y0, x1, y1], outline=(42, 46, 50), width=max(2, int(2 * ss)))
    # title block (no date, no file paths, no figure number)
    d.text((c.ml * ss, 22 * ss), '静态风险图层：易发性 S（0–100）', font=md.font(int(35 * ss)), fill=(20, 25, 29), anchor='lt')
    d.text(((c.ml + 2) * ss, 73 * ss), 'v2 主方案 S_COMBO_MUL · 439 个坡体单元 · 4 因子 AHP × CRITIC 组合 · 本层未叠加运动或暴露',
           font=md.font(int(18 * ss)), fill=(80, 86, 88), anchor='lt')
    _draw_scale_north(c)
    _draw_colorbar(c, smin, smax, breaks)
    c.save(str(LAYER / 'v2_risk_layer_preview.png'))
    print('built risk attributes/grids/preview:', LAYER)
    print('value range', round(smin, 3), round(smax, 3))
    print('quintile reference breaks', [round(float(x), 3) for x in breaks], 'counts', info['reference_quintiles']['counts'])
    print('top5 S', [(x['uid'], round(float(x['s_combo']), 2)) for x in topS[:5]])


if __name__ == '__main__':
    build()

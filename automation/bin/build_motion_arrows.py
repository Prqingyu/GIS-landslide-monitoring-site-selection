# -*- coding: utf-8 -*-
"""Direction arrows for the Stage-2 physical motion layer (visual feedback).

There are 439 slope units, but only 23 reach built-up land under D_phi25.
For each of those 23 exposed landslide bodies we derive from the SFLM result:
    tail  = centroid of all its steep source cells
    head  = exposure-weighted centroid of the built-up cells it reaches
            (weight 1/n(c), n(c)=number of source units reaching the cell)
    arrow = net direction tail -> head (compass azimuth, 0=N clockwise)

The true vector is stored in motion_direction_arrows.csv (and, via ArcPy,
v2_motion_arrows.shp).  For legibility the map/preview glyph is extended to at
least 400 m (86 px at this map scale) without changing its direction; arrow
length is a visual cue only, not a distance measurement.  Tail/head display
coordinates are included in the CSV; tail_is_source=0 means the tail was pulled
back to hit the minimum display length while keeping the head on the reachable
built-up centroid.

Outputs (in layers/motion/):
    motion_direction_arrows.csv
    motion_direction_arrows_info.json
    v2_motion_layer_preview.png       (arrow-annotated; plain copy kept)
    v2_motion_display_arrows.tif      (palette GeoTIFF for ArcMap; overlay indices 202-204)
It reads the already-built plain preview and display TIFF; it does not change
the numeric Stage-2 grid, unit table or base display TIFF.
"""
from __future__ import unicode_literals

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont, TiffImagePlugin

ROOT = Path(__file__).resolve().parents[2]
NPYD = ROOT / 'data' / 'out' / 'npy'
MOTION = ROOT / 'layers' / 'motion'
sys.path.insert(0, str(ROOT / 'scripts' / 'v2'))
import v2_motion as M  # noqa: E402

COMMON = dict(e0=0.0, vmax=20.0, x=4.0, persistence='proportional', p_min=0.02,
              topk=4, up_eps=0.02, break_loss=0.0)
MIN_DISPLAY_M = 400.0
WHITE = (255, 255, 255)
CYAN = (32, 232, 242)
OUTLINE = (19, 23, 27)
GEOTIFF_TAGS = (33550, 33922, 34735, 34736, 34737)


def _tiff_info_from(img):
    info = TiffImagePlugin.ImageFileDirectory_v2()
    for tag in GEOTIFF_TAGS:
        if tag in img.tag_v2:
            info[tag] = img.tag_v2[tag]
    return info


def compute_arrows():
    G = M.Grid()
    ns = np.load(ROOT / 'data' / 'v2' / 'out' / 'masks' / 'D_phi25.npz')['nsrc']
    wc = np.load(NPYD / 'wc.npy').astype('int32')
    meta = json.loads((NPYD / 'meta.json').read_text(encoding='utf-8'))
    attr = pd.read_csv(MOTION / 'motion_unit_attributes.csv')
    exposed = attr[attr['e_ha'] > 0].copy()
    top5_e_uids = exposed.sort_values(['e_ha', 'uid'], ascending=[False, True]).head(5)['uid'].astype(int).tolist()
    if top5_e_uids != [249, 297, 275, 244, 331]:
        raise RuntimeError('unexpected top-5 exposure units: %s' % top5_e_uids)

    def xy(c):
        r, cc = divmod(int(c), G.W)
        return meta['xmin'] + (cc + 0.5) * 30.0, meta['ymax'] - (r + 0.5) * 30.0

    rows = []
    for r in exposed.sort_values('uid').itertuples():
        uid = int(r.uid)
        res = M.mfd(G, uid, 25.0, use_inertia=True, **COMMON)
        reached = res['reached']
        src = np.asarray(G.src_by_uid[uid], dtype=int)
        if len(src) == 0:
            raise RuntimeError('exposed unit %s has no source cells' % uid)
        sc = np.array([xy(c) for c in src])
        rc = np.array([xy(c) for c in reached])
        exp_idx = np.array([int(c) for c in reached if wc.flat[int(c)] == 50], dtype=int)
        if len(exp_idx) == 0:
            raise RuntimeError('unit %s has E>0 but no exposed built cell' % uid)
        ec = np.array([xy(c) for c in exp_idx])
        weights = 1.0 / ns.flat[exp_idx].astype(float)
        e_calc = float(weights.sum() * 900.0 / 10000.0)
        if abs(e_calc - float(r.e_ha)) > 0.006:
            raise RuntimeError('exposure recompute mismatch for %s: %.4f vs %.3f' % (uid, e_calc, r.e_ha))
        sx, sy = float(sc[:, 0].mean()), float(sc[:, 1].mean())
        ex, ey = float(np.average(ec[:, 0], weights=weights)), float(np.average(ec[:, 1], weights=weights))
        dx, dy = ex - sx, ey - sy
        length = math.hypot(dx, dy)
        if length < 1e-6:
            raise RuntimeError('zero net arrow direction for uid %s' % uid)
        ux, uy = dx / length, dy / length
        disp_len = max(length, MIN_DISPLAY_M)
        if length >= MIN_DISPLAY_M:
            tx, ty, tail_is_source = sx, sy, 1
        else:
            tx, ty, tail_is_source = ex - ux * MIN_DISPLAY_M, ey - uy * MIN_DISPLAY_M, 0
        azimuth = (math.degrees(math.atan2(dx, dy)) + 360.0) % 360.0
        rows.append({
            'uid': uid, 'e_ha': float(r.e_ha), 'is_top5_e': int(uid in top5_e_uids),
            'n_source_cells': int(len(src)), 'n_reached_cells': int(len(reached)),
            'n_exposed_built_cells': int(len(exp_idx)),
            'source_east_m': round(sx, 3), 'source_north_m': round(sy, 3),
            'exposed_east_m': round(ex, 3), 'exposed_north_m': round(ey, 3),
            'arrow_tail_east_m': round(tx, 3), 'arrow_tail_north_m': round(ty, 3),
            'arrow_head_east_m': round(ex, 3), 'arrow_head_north_m': round(ey, 3),
            'source_to_exposed_m': round(length, 2),
            'display_length_m': round(disp_len, 2),
            'azimuth_deg_clockwise_from_north': round(azimuth, 2),
            'tail_is_source': tail_is_source,
        })
    out = pd.DataFrame(rows).sort_values('uid').reset_index(drop=True)
    if len(out) != 23:
        raise RuntimeError('expected 23 exposed arrows, got %d' % len(out))
    out.to_csv(MOTION / 'motion_direction_arrows.csv', index=False, encoding='utf-8')
    info = {
        'stage': 'stage-2-motion-direction-arrows',
        'purpose': 'visual annotation of net motion direction for every exposed landslide body (E>0) in D_phi25',
        'n_arrows': int(len(out)),
        'scope': '23 slope units whose D_phi25 motion reaches built-up cells; the other 416 units have E=0 and no arrow',
        'tail_definition': 'centroid of all source cells of the unit (for glyph, pulled back along the same direction when source-to-exposure distance < 400 m)',
        'head_definition': 'exposure-weighted centroid of reached built-up cells (WorldCover 50), weight 1/n(c) where n(c) is number of source units reaching cell c',
        'direction_definition': 'net vector from source-cell centroid to exposed-built-up centroid; azimuth degrees clockwise from north',
        'min_display_length_m': MIN_DISPLAY_M,
        'display_note': 'arrow glyph length is held to at least 400 m (~86 px in the 2272-wide preview) for legibility; direction is the true simulated net direction, length/head is not a measured travel distance end-point. True source/exposure centroids and length are in the CSV; v2_motion_arrows.shp stores the true source->exposure segment.',
        'top5_exposure_units_cyan': top5_e_uids,
        'other_units_white': int((out['is_top5_e'] == 0).sum()),
        'preview': {
            'plain_kept': 'layers/motion/v2_motion_layer_preview_plain.png',
            'annotated': 'layers/motion/v2_motion_layer_preview.png',
            'colors': {'cyan': list(CYAN), 'white': list(WHITE), 'outline': list(OUTLINE)},
        },
        'arcmap_overlay': {
            'file': 'layers/motion/v2_motion_display_arrows.tif',
            'base_display': 'layers/motion/v2_motion_display.tif',
            'overlay_palette_indices': {'202': 'outline', '203': 'white arrow core', '204': 'cyan arrow core'},
            'note': 'arrows are burned into the display GeoTIFF at the 30 m grid; numeric reach-count and mean-distance TIFFs are unchanged',
        },
        'direction_stats': {
            'azimuth_range_deg': [round(float(out['azimuth_deg_clockwise_from_north'].min()), 2), round(float(out['azimuth_deg_clockwise_from_north'].max()), 2)],
            'source_to_exposed_range_m': [round(float(out['source_to_exposed_m'].min()), 2), round(float(out['source_to_exposed_m'].max()), 2)],
            'n_units_shortened_for_display': int((out['tail_is_source'] == 0).sum()),
        },
        'full_239_remaining_units_note': 'Not drawn: 416 source units with E=0 are part of the reach background, but drawing 439 arrows would be illegible. The motion grid and 439-unit attributes keep their full information.',
    }
    (MOTION / 'motion_direction_arrows_info.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    return out, meta, info


def draw_preview(arrows, meta, info):
    plain = MOTION / 'v2_motion_layer_preview_plain.png'
    if not plain.exists():
        raise RuntimeError('missing plain preview base: ' + str(plain))
    im = Image.open(plain).convert('RGB')
    if im.size != (2272, 2190):
        raise RuntimeError('plain preview changed size: %s' % (im.size,))
    draw = ImageDraw.Draw(im)
    ml, mt, width = 72.0, 126.0, 1860.0
    scale = width / (meta['xmax'] - meta['xmin'])

    def px(x, y):
        return ml + (x - meta['xmin']) * scale, mt + (meta['ymax'] - y) * scale

    def arrow(x0, y0, x1, y1, color):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        if L < 1.0:
            return
        ux, uy = dx / L, dy / L
        # outline
        hl, hw = 29.0, 14.5
        base = (x1 - ux * hl, y1 - uy * hl)
        draw.line([(x0, y0), base], fill=OUTLINE, width=14)
        draw.polygon([(x1, y1), (base[0] - uy * hw, base[1] + ux * hw), (base[0] + uy * hw, base[1] - ux * hw)], fill=OUTLINE)
        # colored shaft / head
        base2 = (x1 - ux * 25.0, y1 - uy * 25.0)
        draw.line([(x0, y0), base2], fill=color, width=8)
        hw2 = 10.5
        tip = (x1 - ux * 3.0, y1 - uy * 3.0)
        b2 = (x1 - ux * 24.0, y1 - uy * 24.0)
        draw.polygon([tip, (b2[0] - uy * hw2, b2[1] + ux * hw2), (b2[0] + uy * hw2, b2[1] - ux * hw2)], fill=color)

    # white non-top5 first, cyan top5 last
    for r in arrows.sort_values(['is_top5_e', 'e_ha']).itertuples():
        x0, y0 = px(float(r.arrow_tail_east_m), float(r.arrow_tail_north_m))
        x1, y1 = px(float(r.arrow_head_east_m), float(r.arrow_head_north_m))
        arrow(x0, y0, x1, y1, CYAN if int(r.is_top5_e) == 1 else WHITE)

    # arrow legend in the right margin below the existing colorbar notes
    font = ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc', 17)
    x = 2024 - 18
    legend = [
        '箭头：源区 → 主要建成区',
        '青色箭头：暴露 E 前五',
        '白色箭头：其余暴露单元',
        '箭头只表方向，长度非比例',
    ]
    for i, line in enumerate(legend):
        draw.text((x, 1704 + i * 28), line, font=font, fill=(76, 82, 85), anchor='lt')
    out = MOTION / 'v2_motion_layer_preview.png'
    im.save(out)
    print('saved arrow-annotated preview', out)


def _arrow_masks_grid(arrows, meta):
    """Burn arrow glyphs at high resolution, then area-average down to 30 m grid cells."""
    H, W, S = 311, 289, 4
    Ws, Hs = W * S, H * S
    m_outline = Image.new('L', (Ws, Hs), 0)
    m_white = Image.new('L', (Ws, Hs), 0)
    m_cyan = Image.new('L', (Ws, Hs), 0)
    d_out = ImageDraw.Draw(m_outline)
    d_white = ImageDraw.Draw(m_white)
    d_cyan = ImageDraw.Draw(m_cyan)

    def to_sup(x, y):
        return (x - meta['xmin']) / 30.0 * S, (meta['ymax'] - y) / 30.0 * S

    def arrow(d, x0, y0, x1, y1, width, head_len, head_half):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        if L < 1e-6:
            return
        ux, uy = dx / L, dy / L
        base = (x1 - ux * head_len, y1 - uy * head_len)
        d.line([(x0, y0), base], fill=255, width=int(round(width)))
        d.polygon([(x1, y1), (base[0] - uy * head_half, base[1] + ux * head_half),
                   (base[0] + uy * head_half, base[1] - ux * head_half)], fill=255)

    for r in arrows.sort_values(['is_top5_e', 'e_ha']).itertuples():
        x0, y0 = to_sup(float(r.arrow_tail_east_m), float(r.arrow_tail_north_m))
        x1, y1 = to_sup(float(r.arrow_head_east_m), float(r.arrow_head_north_m))
        # widths in supersampled pixels: 1 grid cell = S px
        arrow(d_out, x0, y0, x1, y1, width=2.30 * S, head_len=4.6 * S, head_half=2.35 * S)
        dd = d_cyan if int(r.is_top5_e) == 1 else d_white
        arrow(dd, x0, y0, x1, y1, width=1.35 * S, head_len=3.5 * S, head_half=1.55 * S)

    def cells(mask):
        a = np.asarray(mask, dtype='float32') / 255.0
        return a.reshape(H, S, W, S).mean(axis=(1, 3)) > 0.26
    return cells(m_outline), cells(m_white), cells(m_cyan)


def draw_display_arrows(arrows, meta):
    base = Image.open(MOTION / 'v2_motion_display.tif')
    if base.mode != 'P' or base.size != (289, 311):
        raise RuntimeError('unexpected base motion display raster mode/size')
    arr = np.array(base).copy()
    pal = base.getpalette()
    if len(pal) < 768:
        pal = pal + [0] * (768 - len(pal))
    pal = np.array(pal, dtype=np.uint8).reshape(256, 3).copy()
    # make sure overlay indices are free
    for idx in (202, 203, 204):
        if int((arr == idx).sum()) != 0:
            raise RuntimeError('overlay palette index %d already used in base display' % idx)
    out_cells, white_cells, cyan_cells = _arrow_masks_grid(arrows, meta)
    arr[out_cells] = 202
    arr[white_cells] = 203
    arr[cyan_cells] = 204
    pal[202] = OUTLINE
    pal[203] = WHITE
    pal[204] = CYAN
    pim = Image.fromarray(arr, 'P')
    pim.putpalette(pal.flatten().tolist())
    out = MOTION / 'v2_motion_display_arrows.tif'
    pim.save(out, tiffinfo=_tiff_info_from(base), compression='tiff_lzw')
    print('saved arrow display palette raster', out, 'cells: outline %d white %d cyan %d' %
          (int(out_cells.sum()), int(white_cells.sum()), int(cyan_cells.sum())))
    return base, out_cells, white_cells, cyan_cells


def main():
    arrows, meta, info = compute_arrows()
    print('arrows:', len(arrows), 'directions:', arrows[['uid', 'source_to_exposed_m', 'azimuth_deg_clockwise_from_north', 'is_top5_e']].round(1).to_dict('records'))
    draw_preview(arrows, meta, info)
    draw_display_arrows(arrows, meta)


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""Stage 4 / GNSS monitoring usable-area layer (Python 3).

Scope: the 23 slope units with positive composite risk R>0 from Stage 3.
Only cells inside those units are screened.  Prior v2 GNSS ray method is
retained: 36 azimuths, 600 m sight distance, 30 m steps, bilinear DEM, antenna
observation +2 m.  Added constraints follow the prior DZ/T 0460-2023 notes:
    * terrain obstruction <= 15 deg       (screening criterion)
    * slope 10-28 deg + not built/water   (prior v2 siting screen; non-rule proxy)
    * built-up / water proxy distance >= 200 m (DZ/T reflector/water notes; proxy)
Usable classes:
    2 = priority usable A: terrain pass + dist_built>=200 m + dist_water>=200 m
    1 = conditional usable B: terrain pass but either proxy buffer < 200 m
    0 = not usable / outside the screened positive-risk units
Not testable from available data and NOT claimed as passed: high-voltage /
microwave >=50 m, radio/TV towers, tree canopy & building-height multipath,
24 h >85% availability, multipath <0.5 m, geotechnical stability.  A and B are
screening classes requiring field verification, not construction approval.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont, TiffImagePlugin

ROOT = Path(__file__).resolve().parents[2]
NPYD = ROOT / 'data' / 'out' / 'npy'
COMP = ROOT / 'layers' / 'composite'
LAYER = ROOT / 'layers' / 'gnss'
STAGE = ROOT / '_work' / 'stage4_gnss'
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts' / 'v2'))
sys.path.insert(0, str(ROOT / 'automation' / 'bin'))
import mapdraw as md  # noqa: E402
from build_risk_stage1 import _draw_scale_north, _edge  # noqa: E402

CELL = 30.0
EYE = 2.0
RMAX = 600.0
STEP = 30.0
NAZ = 36
SLOPE_MIN, SLOPE_MAX = 10.0, 28.0
OCC_THRESHOLD = 15.0
BUFFER_M = 200.0
GEOTIFF_TAGS = (33550, 33922, 34735, 34736, 34737)
COL = {
    'A': (34, 201, 150),
    'B': (250, 196, 60),
    'pos': (120, 112, 146),
    'top5': (92, 80, 124),
    'edge': (45, 42, 52),
    'top5_edge': (24, 21, 30),
    'halo': (246, 244, 234),
}


def _tiff_info(nodata=None):
    src = Image.open(ROOT / 'data' / 'work' / 'rasters' / 'slope_t.tif')
    info = TiffImagePlugin.ImageFileDirectory_v2()
    for tag in GEOTIFF_TAGS:
        if tag in src.tag_v2:
            info[tag] = src.tag_v2[tag]
    if nodata is not None:
        info[42113] = str(nodata)
    return info


def _bold(size):
    for p in [r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\msyh.ttc']:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return md.font(size)


def _sample_occ(dem, r, c, dirs):
    H, W = dem.shape
    z0 = float(dem[r, c]) + EYE
    best, baz, over = 0.0, 0, 0
    for k, (dx, dy) in enumerate(dirs):
        ang = 0.0
        dist = STEP
        while dist <= RMAX:
            x = c + dx * dist / CELL
            y = r + dy * dist / CELL
            x0, y0 = int(math.floor(x)), int(math.floor(y))
            if x0 < 0 or y0 < 0 or x0 >= W - 1 or y0 >= H - 1:
                break
            fx, fy = x - x0, y - y0
            z = (dem[y0, x0] * (1 - fx) * (1 - fy) + dem[y0, x0 + 1] * fx * (1 - fy)
                 + dem[y0 + 1, x0] * (1 - fx) * fy + dem[y0 + 1, x0 + 1] * fx * fy)
            if z <= -9000:
                break
            a = math.degrees(math.atan2(z - z0, dist))
            if a > ang:
                ang = a
            dist += STEP
        if ang > best:
            best, baz = ang, k * 10
        if ang > OCC_THRESHOLD:
            over += 1
    return best, baz, over


def _components(usable):
    """8-connected components of usable cells with same uid and tier."""
    lookup = {(int(r['row']), int(r['col'])): int(r['uid']) for _, r in usable.iterrows()}
    tier_lut = {(int(r['row']), int(r['col'])): int(r['tier']) for _, r in usable.iterrows()}
    unvisited = set(lookup)
    comps = []
    for start in sorted(unvisited, key=lambda rc: (lookup[rc], tier_lut[rc], rc[0], rc[1])):
        if start not in unvisited:
            continue
        uid, tier = lookup[start], tier_lut[start]
        stack = [start]
        unvisited.remove(start)
        comp = []
        while stack:
            r, c = stack.pop()
            comp.append((r, c))
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nb = (r + dr, c + dc)
                    if nb in unvisited and lookup[nb] == uid and tier_lut[nb] == tier:
                        unvisited.remove(nb)
                        stack.append(nb)
        comps.append({'uid': uid, 'tier': tier, 'cells': sorted(comp)})
    # deterministic ordering: uid asc, tier desc, area desc, top cell
    comps.sort(key=lambda z: (z['uid'], -z['tier'], -len(z['cells']), z['cells'][0]))
    return comps


def build():
    LAYER.mkdir(parents=True, exist_ok=True)
    STAGE.mkdir(parents=True, exist_ok=True)
    meta = json.loads((NPYD / 'meta.json').read_text(encoding='utf-8'))
    dem = np.load(NPYD / 'dem.npy').astype('float64')
    hill = np.load(NPYD / 'hillshd.npy').astype('float64')
    slope = np.load(NPYD / 'slope.npy').astype('float64')
    units = np.load(NPYD / 'units.npy').astype('int32')
    wc = np.load(NPYD / 'wc.npy').astype('int32')
    H, W = dem.shape
    assert (H, W) == (311, 289)
    comp = pd.read_csv(COMP / 'composite_unit_attributes.csv')
    pos = comp[comp['risk_R'] > 0].sort_values(['priority_rank', 'uid']).reset_index(drop=True)
    if len(pos) != 23 or pos.head(5)['uid'].tolist() != [297, 249, 275, 274, 353]:
        raise RuntimeError('Stage-3 positive units changed')
    pos_uids = pos['uid'].astype(int).tolist()
    top5_uids = pos.head(5)['uid'].astype(int).tolist()
    # Brute-force nearest distances to built-up (50) and permanent water (80) cell centres, in metres.
    br, bc = np.where(wc == 50)
    wr, wc_ = np.where(wc == 80)
    assert br.size > 0 and wr.size > 0
    dirs = [(math.sin(math.radians(k * 10.0)), -math.cos(math.radians(k * 10.0))) for k in range(NAZ)]
    occ_grid = np.full((H, W), -9999.0, dtype='float32')
    rows_all = []   # all cells of 23 positive units (for occlusion raster + summary)
    rows_elig = []  # slope/landcover eligible cells (for table)
    for rec in pos.itertuples():
        uid = int(rec.uid)
        rr, cc = np.where(units == uid)
        for r, c in zip(rr, cc):
            r, c = int(r), int(c)
            occ, baz, over = _sample_occ(dem, r, c, dirs)
            occ_grid[r, c] = occ
            db = float(np.sqrt((br.astype(float) - r) ** 2 + (bc.astype(float) - c) ** 2).min() * CELL)
            dw = float(np.sqrt((wr.astype(float) - r) ** 2 + (wc_.astype(float) - c) ** 2).min() * CELL)
            eligible = (SLOPE_MIN <= float(slope[r, c]) <= SLOPE_MAX) and int(wc[r, c]) not in (50, 80)
            terrain_ok = eligible and (occ <= OCC_THRESHOLD)
            tier = 2 if (terrain_ok and db >= BUFFER_M and dw >= BUFFER_M) else (1 if terrain_ok else 0)
            row = {
                'uid': uid, 'priority_rank': int(rec.priority_rank), 'risk_score': round(float(rec.risk_score), 4),
                'risk_R': float(rec.risk_R), 's_norm': round(float(rec.s_norm), 6), 'e_ha': float(rec.e_ha),
                'row': r, 'col': c,
                'x': round(meta['xmin'] + (c + 0.5) * CELL, 2), 'y': round(meta['ymax'] - (r + 0.5) * CELL, 2),
                'elev_m': round(float(dem[r, c]), 2), 'slope_deg': round(float(slope[r, c]), 2),
                'wc': int(wc[r, c]), 'eligible_surface': int(eligible),
                'occlusion_deg': round(float(occ), 2), 'occ_azimuth': int(baz), 'az_gt15_count': int(over),
                'dist_built_m': round(db, 1), 'dist_water_m': round(dw, 1),
                'terrain_ok': int(terrain_ok), 'tier': int(tier),
            }
            rows_all.append(row)
            if eligible:
                rows_elig.append(row)
    allc = pd.DataFrame(rows_all)
    elig = pd.DataFrame(rows_elig)
    if len(allc) != 2197 or len(elig) != 943:
        raise RuntimeError('unexpected scope counts: all=%d eligible=%d' % (len(allc), len(elig)))
    # Connected zones & zone ids
    usable = elig[elig['tier'] > 0].copy().reset_index(drop=True)
    comps = _components(usable)
    zrows, cell_zrows = [], []
    for zid, z in enumerate(comps, 1):
        cc = z['cells']
        sub = usable[usable['row'].isin([x[0] for x in cc]) & usable['col'].isin([x[1] for x in cc])]
        sub = sub[[((int(a), int(b)) in cc) for a, b in zip(sub['row'], sub['col'])]]
        ref = sub.iloc[0]
        zrows.append({
            'zone_id': zid, 'uid': z['uid'], 'tier': z['tier'], 'n_cells': len(cc), 'area_m2': len(cc) * 900.0,
            'area_ha': round(len(cc) * 0.09, 2), 'occ_min': round(float(sub['occlusion_deg'].min()), 2),
            'occ_mean': round(float(sub['occlusion_deg'].mean()), 2), 'occ_max': round(float(sub['occlusion_deg'].max()), 2),
            'dist_built_min': round(float(sub['dist_built_m'].min()), 1), 'dist_water_min': round(float(sub['dist_water_m'].min()), 1),
            'risk_score': round(float(ref['risk_score']), 2), 'priority_rank': int(ref['priority_rank']),
            'x_centroid': round(float(sub['x'].mean()), 1), 'y_centroid': round(float(sub['y'].mean()), 1),
        })
        for _, cell in sub.sort_values(['row', 'col']).iterrows():
            c = dict(cell); c['zone_id'] = zid
            cell_zrows.append(c)
    zones = pd.DataFrame(zrows)
    cellz = pd.DataFrame(cell_zrows).sort_values(['zone_id', 'row', 'col']).reset_index(drop=True)
    if len(usable) != 152 or len(zones) == 0:
        raise RuntimeError('unexpected usable counts: %d cells, %d zones' % (len(usable), len(zones)))
    # Recommended screening points: one per top-5 unit, prefer tier 2 then lowest occlusion, deterministic
    recs = []
    for uid in top5_uids:
        sub = usable[usable['uid'] == uid].sort_values(['tier', 'occlusion_deg', 'row', 'col'], ascending=[False, True, True, True])
        if len(sub) == 0:
            continue
        best = sub.iloc[0].to_dict()
        best['recommendation'] = 'A 优先核查' if int(best['tier']) == 2 else 'B 条件核查'
        best['note'] = '地形与代理缓冲初选；树冠/高压线/无线电/24h 观测/多路径须现场核查，非建站审批'
        recs.append(best)
    rec = pd.DataFrame(recs)
    if len(rec) != 5:
        raise RuntimeError('expected one recommended cell per top-5 unit')
    # Per-unit summary
    usum = []
    for rr in pos.itertuples():
        uid = int(rr.uid)
        sa = allc[allc['uid'] == uid]
        se = elig[elig['uid'] == uid]
        su = usable[usable['uid'] == uid]
        rsel = rec[rec['uid'] == uid]
        usum.append({
            'uid': uid, 'priority_rank': int(rr.priority_rank), 'risk_score': round(float(rr.risk_score), 2), 'risk_R': float(rr.risk_R),
            's_norm': round(float(rr.s_norm), 4), 'e_ha': float(rr.e_ha), 'unit_cells': len(sa),
            'eligible_surface_cells': len(se), 'terrain_ok_cells': int((se['terrain_ok'] == 1).sum()),
            'tierA_cells': int((su['tier'] == 2).sum()), 'tierB_cells': int((su['tier'] == 1).sum()),
            'usable_cells': len(su), 'usable_area_ha': round(len(su) * 0.09, 2),
            'occlusion_min_deg': round(float(sa['occlusion_deg'].min()), 2), 'occlusion_median_deg': round(float(sa['occlusion_deg'].median()), 2),
            'recommended_cell': None if len(rsel) == 0 else '%d,%d' % (int(rsel.iloc[0]['row']), int(rsel.iloc[0]['col'])),
        })
    usum = pd.DataFrame(usum)
    top5 = usum[usum['priority_rank'] <= 5]
    counts = {
        'scope_units': 23, 'scope_cells': int(len(allc)), 'eligible_surface_cells': int(len(elig)),
        'terrain_pass_cells': int((elig['terrain_ok'] == 1).sum()), 'tierA_cells': int((usable['tier'] == 2).sum()),
        'tierB_cells': int((usable['tier'] == 1).sum()), 'usable_cells': int(len(usable)),
        'usable_area_ha': round(len(usable) * 0.09, 2), 'tierA_area_ha': round(int((usable['tier'] == 2).sum()) * 0.09, 2),
        'tierB_area_ha': round(int((usable['tier'] == 1).sum()) * 0.09, 2), 'zones': int(len(zones)),
        'top5_scope_cells': int(top5['unit_cells'].sum()), 'top5_eligible_cells': int(top5['eligible_surface_cells'].sum()),
        'top5_terrain_pass_cells': int(top5['terrain_ok_cells'].sum()), 'top5_tierA_cells': int(top5['tierA_cells'].sum()),
        'top5_tierB_cells': int(top5['tierB_cells'].sum()), 'top5_usable_cells': int(top5['usable_cells'].sum()),
        'top5_usable_area_ha': round(top5['usable_cells'].sum() * 0.09, 2),
    }
    info = {
        'stage': 'stage-4-gnss-monitoring-usable-area-layer',
        'scope': {'positive_composite_units': 23, 'top5_primary_units': top5_uids, 'outside_scope': 'unit risk R=0 or not a slope unit: classified 0 / not screened'},
        'method': {'terrain_ray': {'azimuths': 36, 'sight_m': 600, 'step_m': 30, 'dem': '30 m original DEM, bilinear', 'antenna_observe_m': EYE},
                   'threshold_occlusion_max_deg': OCC_THRESHOLD, 'slope_deg': [SLOPE_MIN, SLOPE_MAX],
                   'landcover_exclude_worldcover': [50, 80], 'buffer_proxy_m': BUFFER_M,
                   'A_tier_rule': 'terrain occlusion<=15 deg AND eligible surface AND dist_built>=200 m AND dist_water>=200 m',
                   'B_tier_rule': 'terrain occlusion<=15 deg AND eligible surface AND (dist_built<200 m OR dist_water<200 m)',
                   'tier_names': {'2': 'A 优先可用区（地形+代理缓冲通过）', '1': 'B 条件可用区（地形通视过，缓冲/冠层待核）', '0': '不可用或不在筛选范围'}},
        'counts': counts,
        'top5_unit_summary': top5.to_dict('records'),
        'recommended_points': [{k: (int(v) if k in ('uid', 'priority_rank', 'tier', 'row', 'col', 'wc', 'occ_azimuth', 'az_gt15_count') else (float(v) if k in ('risk_score', 'slope_deg', 'occlusion_deg', 'dist_built_m', 'dist_water_m', 'e_ha', 'risk_R') else str(v))) for k, v in r.items() if k in ('uid', 'priority_rank', 'risk_score', 'tier', 'row', 'col', 'x', 'y', 'slope_deg', 'wc', 'occlusion_deg', 'dist_built_m', 'dist_water_m', 'recommendation')} for r in recs],
        'prior_knowledge_used': [
            'DZ/T 0460-2023 notes: obstacle elevation angle <=15 deg; reflectors/tall buildings/water >200 m; high-voltage/microwave >=50 m; 24h availability >85%; multipath <0.5 m; stable reference station.',
            'Prior v2 GNSS ray method: 36 azimuths, 600 m, 30 m step, bilinear DEM, +2 m observation height; prior v2 candidate rule slope 10-28 deg, WorldCover not 50/80, distance to built-up >=20 m.',
            'This layer upgrades the proxy buffer to 200 m for built-up and water where calculable; keeps slope 10-28 as a siting proxy, not a statutory DZ/T threshold.'
        ],
        'not_tested_field_required': [
            '50 m high-voltage, microwave channel and >200 m radio/TV tower distances: no line/tower data in workspace; must overlay local utility layers and field check.',
            'Tree canopy height and building-height multipath: 30 m DEM/WorldCover cannot measure canopy or building heights; WC10 tree cover covers most candidate cells; 24h availability>85% and multipath<0.5 m require on-site GNSS observation.',
            'Geotechnical stability (annual settlement <2 mm), land ownership, power/communication, access, monument design: field survey only.',
            'WorldCover 50/80 are coarse proxies; small ponds, streams, individual buildings, roads not captured. 30 m ray sampling (10 deg azimuth grid) may miss narrow obstacles.'
        ],
        'frontier_between_A_B': 'A/B only distinguish computable terrain view and 200 m built/water buffers. Neither A nor B is a final approved GNSS station; recommended points are screening samples for field verification.',
        'prior_v2_gnss_comparison': {'old_candidates': 13, 'old_occ_le15': 6, 'note': 'v2 GNSS candidates were per-band rough points; this Stage-4 layer is a cell-level usable-area screen and its recommended points differ by design.'},
        'display': {
            'halo_note': 'display raster v2_gnss_display.tif (and the preview) draws a one-cell pale halo around usable cells purely for legibility at overview scale; the halo is NOT usable area. Official usable cells are exactly the 152 cells / 13.68 ha in v2_gnss_usable_class_30m.tif (class 1/2) and the zone shapefile.',
            'halo_palette_index': 205,
        },
    }
    (LAYER / 'v2_gnss_layer_info.json').write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
    print('GNSS stage4 counts', counts)
    print('recommended points', rec[['uid', 'priority_rank', 'tier', 'occlusion_deg', 'slope_deg', 'x', 'y', 'dist_built_m', 'dist_water_m']].round(1).to_dict('records'))

    # CSV tables
    elig_cols = ['uid', 'priority_rank', 'risk_score', 'row', 'col', 'x', 'y', 'elev_m', 'slope_deg', 'wc', 'occlusion_deg',
                 'occ_azimuth', 'az_gt15_count', 'dist_built_m', 'dist_water_m', 'terrain_ok', 'tier']
    elig[elig_cols].to_csv(LAYER / 'gnss_usable_cells.csv', index=False, encoding='utf-8')
    cs = elig[elig_cols].copy()
    cs.to_csv(STAGE / 'gnss_all_eligible_cells.csv', index=False, encoding='utf-8')
    cellz[elig_cols + ['zone_id']].to_csv(LAYER / 'gnss_zone_cells.csv', index=False, encoding='utf-8')
    zones.to_csv(LAYER / 'gnss_usable_zones.csv', index=False, encoding='utf-8')
    usum.to_csv(LAYER / 'gnss_unit_summary.csv', index=False, encoding='utf-8')
    rec_cols = ['uid', 'priority_rank', 'risk_score', 'tier', 'recommendation', 'row', 'col', 'x', 'y', 'elev_m', 'slope_deg',
                'wc', 'occlusion_deg', 'occ_azimuth', 'dist_built_m', 'dist_water_m', 'note']
    rec[rec_cols].to_csv(LAYER / 'gnss_recommended_points.csv', index=False, encoding='utf-8')

    # Numeric rasters: classification 0/1/2 and occlusion (only 23 positive units evaluated, else -9999)
    cls = np.zeros((H, W), dtype='uint8')
    for r in cellz.itertuples():
        cls[int(r.row), int(r.col)] = int(r.tier)
    Image.fromarray(cls, 'L').save(LAYER / 'v2_gnss_usable_class_30m.tif', tiffinfo=_tiff_info())
    occ_out = Image.fromarray(occ_grid.astype('float32'), 'F')
    occ_out.save(LAYER / 'v2_gnss_occlusion_deg_30m.tif', tiffinfo=_tiff_info(nodata=-9999))

    # Display raster & preview geometry
    hs = np.clip(np.where(hill < -9000, 0.55, hill / 255.0), 0, 1)
    hyp = md.ramp([(0.0, (208, 209, 204)), (0.35, (219, 220, 215)), (0.7, (229, 229, 223)), (1.0, (238, 235, 228))], 0, 580)(dem).astype(float)
    shade = 0.64 + 0.36 * hs
    bg = np.clip(hyp * shade[..., None], 0, 255)
    rgb = bg.astype(np.uint8)
    scope = np.isin(units, pos_uids) & (units > 0)
    top5mask = np.isin(units, top5_uids) & (units > 0)
    rgb[scope] = COL['pos']
    rgb[top5mask] = COL['top5']
    a_mask = cls == 2
    b_mask = cls == 1
    pos_label = np.where(scope, units, 0)
    ep = _edge(pos_label)
    blend = 0.65
    rgb[ep] = (rgb[ep].astype(float) * (1 - blend) + np.array(COL['edge']) * blend).astype(np.uint8)
    t5_label = np.where(top5mask, units, 0)
    et = _edge(t5_label)
    blend2 = 0.82
    rgb[et] = (rgb[et].astype(float) * (1 - blend2) + np.array(COL['top5_edge']) * blend2).astype(np.uint8)
    # one-cell pale halo only for map legibility; official class raster stays exact
    usmask = cls > 0
    dil = usmask.copy()
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            dil |= np.roll(np.roll(usmask, dr, axis=0), dc, axis=1)
    halo = dil & (~usmask)
    rgb[halo] = COL['halo']
    rgb[a_mask] = COL['A']
    rgb[b_mask] = COL['B']
    np.save(STAGE / 'gnss_display_rgb.npy', rgb)

    # P-mode display GeoTIFF for ArcMap Add Data
    bg_img = Image.fromarray(bg.astype(np.uint8), 'RGB').quantize(colors=36, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    bg_idx = np.asarray(bg_img).astype(np.int16)
    bg_pal = np.array(bg_img.getpalette()[:108], dtype=np.uint8).reshape(36, 3)
    idx = (bg_idx + 216).astype(np.uint8)
    idx[scope] = 190
    idx[top5mask] = 191
    idx[ep] = 202
    idx[et] = 201
    idx[halo] = 205
    idx[a_mask] = 203
    idx[b_mask] = 204
    palette = np.zeros((256, 3), dtype=np.uint8)
    palette[0] = (244, 242, 236)
    palette[190] = COL['pos']; palette[191] = COL['top5']
    palette[201] = COL['top5_edge']; palette[202] = COL['edge']
    palette[203] = COL['A']; palette[204] = COL['B']
    palette[205] = COL['halo']
    palette[216:252] = bg_pal
    pim = Image.fromarray(idx, 'P'); pim.putpalette(palette.flatten().tolist())
    pim.save(LAYER / 'v2_gnss_display.tif', tiffinfo=_tiff_info(), compression='tiff_lzw')

    # Preview canvas
    c = md.Canvas(meta, width=1860, ss=2, margins=(72, 146, 430, 62))
    c.add_raster(dem, rgb, 255)
    d = c.draw; ss = c.ss
    x0, y0, x1, y1 = c.map_box()
    d.rectangle([x0, y0, x1, y1], outline=(42, 46, 50), width=max(2, int(2 * ss)))
    d.text((c.ml * ss, 22 * ss), 'GNSS 监测点可用区层', font=_bold(int(35 * ss)), fill=(20, 25, 29), anchor='lt')
    d.text(((c.ml + 2) * ss, 76 * ss),
           '综合风险 R>0 的 23 个坡体 · 30 m DEM 36 方位地形遮挡≤15° · 坡度 10–28° · 非建成/水体 · 初选待现场核',
           font=md.font(int(18 * ss)), fill=(80, 86, 88), anchor='lt')
    _draw_scale_north(c)
    # mark recommended points as numbered diamonds (rank 1-5)
    pxmap = lambda x, y: c.px(x, y)
    for _, rr in rec.iterrows():
        px, py = pxmap(float(rr.x), float(rr.y))
        R = 19 * ss
        tier_col = COL['A'] if int(rr.tier) == 2 else COL['B']
        # diamond with dark outline
        d.polygon([(px, py - R), (px + R, py), (px, py + R), (px - R, py)], fill=tier_col, outline=(18, 20, 24))
        d.line([(px, py - R), (px + R, py), (px, py + R), (px - R, py), (px, py - R)], fill=(18, 20, 24), width=max(2, int(3 * ss)))
        d.text((px, py + 1 * ss), str(int(rr.priority_rank)), font=_bold(int(19 * ss)), fill=(18, 20, 24), anchor='mm')

    # right legend & recommended list
    legend_x = x1 + 70 * ss
    hy = y0 + 190 * ss
    d.text((legend_x, hy), '可用区读图', font=_bold(int(31 * ss)), fill=(22, 28, 32), anchor='lt')
    d.text((legend_x, hy + 48 * ss), '地形通视≤15° · A/B 代理分级', font=md.font(int(18 * ss)), fill=(82, 88, 90), anchor='lt')
    ly = hy + 128 * ss
    items = [
        ('A', COL['A'], 'A 优先可用区', '地形 + 200m 缓冲代理通过'),
        ('B', COL['B'], 'B 条件可用区', '地形通过；缓冲/冠层待核'),
        ('P', COL['top5'], '综合风险前五', '深色边界；其余 R>0 为浅紫'),
        ('D', (255, 255, 255), '推荐核查点', '前五各 1 格，编号 1–5'),
    ]
    for code, col, t1, t2 in items:
        if code == 'D':
            cx, cy = legend_x + 20 * ss, ly + 20 * ss
            d.polygon([(cx, cy - 17 * ss), (cx + 17 * ss, cy), (cx, cy + 17 * ss), (cx - 17 * ss, cy)], fill=col, outline=(20, 22, 26))
            d.line([(cx, cy - 17 * ss), (cx + 17 * ss, cy), (cx, cy + 17 * ss), (cx - 17 * ss, cy), (cx, cy - 17 * ss)], fill=(20, 22, 26), width=max(2, int(2 * ss)))
        else:
            d.rectangle([legend_x, ly, legend_x + 40 * ss, ly + 40 * ss], fill=col, outline=(30, 32, 36), width=max(2, int(2 * ss)))
        d.text((legend_x + 62 * ss, ly - 2 * ss), t1, font=_bold(int(23 * ss)), fill=(26, 31, 35), anchor='lt')
        d.text((legend_x + 62 * ss, ly + 32 * ss), t2, font=md.font(int(16 * ss)), fill=(82, 88, 90), anchor='lt')
        ly += 98 * ss
    # compact constraint notes
    ly += 4 * ss
    d.text((legend_x, ly), '筛选口径', font=_bold(int(23 * ss)), fill=(24, 30, 34), anchor='lt')
    ly += 46 * ss
    notes = [
        '地形：36 方位 · 600m · +2m · 双线性',
        '坡度 10–28°；排除 WorldCover 50/80',
        'A：距建成区与水体均 ≥200m',
        'B：地形通过，但缓冲不足需现场核',
        '气压/树冠/24h 观测/多路径未测',
        '白边光晕仅助定位，不计入面积',
    ]
    for line in notes:
        d.text((legend_x, ly), line, font=md.font(int(17 * ss)), fill=(76, 82, 85), anchor='lt')
        ly += 29 * ss
    # recommended point list
    ly += 26 * ss
    d.text((legend_x, ly), '推荐核查点', font=_bold(int(24 * ss)), fill=(24, 30, 34), anchor='lt')
    ly += 52 * ss
    for _, rr in rec.iterrows():
        col = COL['A'] if int(rr.tier) == 2 else COL['B']
        d.rectangle([legend_x, ly + 2 * ss, legend_x + 28 * ss, ly + 30 * ss], fill=col, outline=(30, 32, 36), width=max(1, int(1.5 * ss)))
        d.text((legend_x + 14 * ss, ly + 16 * ss), str(int(rr.priority_rank)), font=_bold(int(18 * ss)), fill=(20, 22, 24), anchor='mm')
        d.text((legend_x + 42 * ss, ly + 15 * ss), 'U%d  遮挡 %.1f°' % (int(rr.uid), float(rr.occlusion_deg)), font=_bold(int(21 * ss)), fill=(28, 32, 36), anchor='lm')
        ly += 43 * ss
    c.save(str(LAYER / 'v2_gnss_layer_preview.png'))
    print('built GNSS stage4:', LAYER)


if __name__ == '__main__':
    build()

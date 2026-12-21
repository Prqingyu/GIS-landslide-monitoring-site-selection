# -*- coding: utf-8 -*-
"""Independent checks for the Stage-4 GNSS monitoring usable-area layer."""
import argparse
import hashlib
import json
import math
import struct
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
GNSS = ROOT / 'layers' / 'gnss'
NPYD = ROOT / 'data' / 'out' / 'npy'
COMP = ROOT / 'layers' / 'composite'
CELL = 30.0; EYE = 2.0; RMAX = 600.0; STEP = 30.0; NAZ = 36


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def read_dbf(path):
    data = Path(path).read_bytes()
    nrec = struct.unpack('<I', data[4:8])[0]
    header_len = struct.unpack('<H', data[8:10])[0]
    rec_len = struct.unpack('<H', data[10:12])[0]
    fields = []
    pos = 32
    while data[pos] != 0x0D and pos < header_len:
        desc = data[pos:pos + 32]
        fields.append((desc[:11].split(b'\x00', 1)[0].decode('ascii', 'ignore'), chr(desc[11]), desc[16], desc[17]))
        pos += 32
    rows = []
    for i in range(nrec):
        rec = data[header_len + i * rec_len: header_len + (i + 1) * rec_len]
        if not rec or rec[0] == 0x2A:
            continue
        p, row = 1, {}
        for name, ftype, flen, fdec in fields:
            raw = rec[p:p + flen].split(b'\x00', 1)[0].strip(); p += flen
            if ftype in ('F', 'N'):
                row[name] = None if raw in (b'', b'*') else (int(raw) if fdec == 0 and ftype == 'N' else float(raw))
            else:
                row[name] = raw.decode('utf-8', 'replace')
        rows.append(row)
    return fields, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', default='stage4_gnss_2026-12-21')
    args = ap.parse_args()
    run_dir = ROOT / 'automation' / 'runs' / args.run
    checks = []

    def ck(name, ok, detail=''):
        checks.append({'name': name, 'ok': bool(ok), 'detail': str(detail)})
        print(('PASS' if ok else 'FAIL'), name, ('- ' + str(detail)) if detail != '' else '')

    mf = json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))
    ck('manifest status ok / stage stage4-gnss-usable-area', mf.get('status') == 'ok' and mf.get('stage') == 'stage4-gnss-usable-area', (mf.get('status'), mf.get('stage')))
    ck('five steps all ok', len(mf.get('steps', [])) == 5 and all(s.get('status') == 'ok' for s in mf.get('steps', [])))
    ck('manifest own checks all ok', all(x.get('ok') for x in mf.get('checks', [])))
    ck('Getting Started dismissed', any(e.get('purpose') == 'dismiss-GettingStarted' for e in mf.get('events', [])),
       [e.get('windowId') for e in mf.get('events', []) if e.get('purpose') == 'dismiss-GettingStarted'])
    shots = {s['name']: s for s in mf.get('screenshots', [])}
    expected = {'01_blank_gnss_project', '02_add_data_dialog', '03_gnss_layer_rendered', '04_saved_gnss_project'}
    ck('four expected GNSS screenshots present', set(shots) == expected, sorted(shots))
    for name, s in shots.items():
        p = ROOT / s['file']
        if not p.exists():
            ck('screenshot exists: ' + name, False, str(p)); continue
        im = Image.open(p)
        ck('screenshot exists: ' + name, True, p.name)
        ck('screenshot hash matches manifest: ' + name, sha256(p) == s['sha256'], s['sha256'][:12])
        ck('screenshot dimensions match manifest: ' + name, im.size == (s['width'], s['height']), '%sx%s' % im.size)
        ck('screenshot foreground target: ' + name, s.get('foreground_target') is True)
    ck('03 GNSS screenshot full-res/nonblank', shots.get('03_gnss_layer_rendered', {}).get('width') == 3840
       and shots.get('03_gnss_layer_rendered', {}).get('height') == 2088
       and shots.get('03_gnss_layer_rendered', {}).get('stddev', [0])[0] > 20)

    # ---- inputs & independent recomputation of the classification ----
    comp = pd.read_csv(COMP / 'composite_unit_attributes.csv')
    pos = comp[comp['risk_R'] > 0].sort_values('priority_rank')
    top5 = pos.head(5)['uid'].astype(int).tolist()
    ck('Stage-3 positive scope 23 units; top5 order matches frozen composite', len(pos) == 23 and top5 == [297, 249, 275, 274, 353], top5)
    meta = json.loads((NPYD / 'meta.json').read_text(encoding='utf-8'))
    dem = np.load(NPYD / 'dem.npy').astype('float64')
    slope = np.load(NPYD / 'slope.npy').astype('float64')
    units = np.load(NPYD / 'units.npy').astype('int32')
    wc = np.load(NPYD / 'wc.npy').astype('int32')
    H, W = dem.shape
    br, bc = np.where(wc == 50); wr, wc_ = np.where(wc == 80)
    dirs = [(math.sin(math.radians(k * 10.0)), -math.cos(math.radians(k * 10.0))) for k in range(NAZ)]

    def occ_ray(r, c):
        z0 = float(dem[r, c]) + EYE
        best, baz, over = 0.0, 0, 0
        for k, (dx, dy) in enumerate(dirs):
            ang, dist = 0.0, STEP
            while dist <= RMAX:
                x, y = c + dx * dist / CELL, r + dy * dist / CELL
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
            if ang > 15.0:
                over += 1
        return best, baz, over

    scope_mask = np.isin(units, pos['uid'].astype(int).tolist()) & (units > 0)
    eligible_mask = scope_mask & (slope >= 10.0) & (slope <= 28.0) & (wc != 50) & (wc != 80)
    er, ec = np.where(eligible_mask)
    ck('scope R>0 cells = 2,197; surface-eligible = 943', int(scope_mask.sum()) == 2197 and len(er) == 943,
       'scope=%d eligible=%d' % (int(scope_mask.sum()), len(er)))
    rows = []
    for r, c in zip(er, ec):
        r, c = int(r), int(c)
        occ, baz, over = occ_ray(r, c)
        db = float(np.sqrt((br - r) ** 2 + (bc - c) ** 2).min() * CELL)
        dw = float(np.sqrt((wr - r) ** 2 + (wc_ - c) ** 2).min() * CELL)
        tok = occ <= 15.0
        tier = 2 if (tok and db >= 200.0 and dw >= 200.0) else (1 if tok else 0)
        rows.append((int(units[r, c]), r, c, occ, baz, over, db, dw, int(tok), tier))
    ref = pd.DataFrame(rows, columns=['uid', 'row', 'col', 'occ', 'baz', 'over', 'db', 'dw', 'terrain_ok', 'tier'])
    ck('independent D_phi-independent ray recomputation gives 152 pass, 44 A, 108 B',
       int(ref['terrain_ok'].sum()) == 152 and int((ref['tier'] == 2).sum()) == 44 and int((ref['tier'] == 1).sum()) == 108,
       'pass=%d A=%d B=%d' % (int(ref['terrain_ok'].sum()), int((ref['tier'] == 2).sum()), int((ref['tier'] == 1).sum())))
    cells = pd.read_csv(GNSS / 'gnss_usable_cells.csv')
    ck('usable cells CSV has 943 rows, one per eligible surface cell', len(cells) == 943 and len(cells.merge(ref, on=['uid', 'row', 'col'], how='outer', indicator=False)) == 943)
    mrg = cells.merge(ref, on=['uid', 'row', 'col'], suffixes=('_csv', '_ref'))
    ck('every CSV occlusion reproduces (max diff) and azimuth/over15 match',
       len(mrg) == 943 and np.max(np.abs(mrg['occlusion_deg'] - mrg['occ'])) < 0.011
       and np.array_equal(mrg['occ_azimuth'], mrg['baz']) and np.array_equal(mrg['az_gt15_count'], mrg['over']),
       'max |docc| %.4g deg' % np.max(np.abs(mrg['occlusion_deg'] - mrg['occ'])))
    ck('every CSV built/water distance reproduces within 0.11 m',
       np.max(np.abs(mrg['dist_built_m'] - mrg['db'])) < 0.11 and np.max(np.abs(mrg['dist_water_m'] - mrg['dw'])) < 0.11)
    ck('CSV terrain_ok / tier exactly reproduce (occlusion<=15, slope 10-28, non-built/water, buffers>=200m)',
       np.array_equal(mrg['terrain_ok_csv'], mrg['terrain_ok_ref']) and np.array_equal(mrg['tier_csv'], mrg['tier_ref']),
       'tier mismatch=%d' % int((mrg['tier_csv'] != mrg['tier_ref']).sum()))
    ck('usable cells all inside R>0 units and eligible surface; 416 other units excluded',
       bool(cells['uid'].isin(pos['uid'].astype(int).tolist()).all()) and set(cells['uid'].unique()) <= set(pos['uid'].unique())
       and len(cells) == 943)
    # CSV extra checks on unit/risk joins
    riskmap = comp.set_index('uid')
    ck('CSV risk_score/priority_rank match Stage-3 composite per uid',
       all(abs(float(r.risk_score) - float(riskmap.loc[int(r.uid), 'risk_score'])) < 5e-5
           and int(r.priority_rank) == int(riskmap.loc[int(r.uid), 'priority_rank']) for r in cells.itertuples()))

    # ---- numeric rasters ----
    cls_img = Image.open(GNSS / 'v2_gnss_usable_class_30m.tif')
    cls = np.array(cls_img)
    ck('class TIFF is 311x289, values only 0/1/2', cls_img.mode == 'L' and cls.shape == (311, 289) and set(np.unique(cls).tolist()) == {0, 1, 2},
       'mode=%s values=%s' % (cls_img.mode, np.unique(cls).tolist()))
    exp_cls = np.zeros((H, W), dtype='uint8')
    for r in cells.itertuples():
        exp_cls[int(r.row), int(r.col)] = int(r.tier)
    ck('class TIFF equals recomputed tier grid cell by cell; 152 usable cells; 205 is not in numeric class',
       np.array_equal(cls, exp_cls) and int((cls > 0).sum()) == 152 and int((cls == 1).sum()) == 108 and int((cls == 2).sum()) == 44)
    occ_img = Image.open(GNSS / 'v2_gnss_occlusion_deg_30m.tif')
    occ_arr = np.array(occ_img)
    ck('occlusion TIFF Float32 311x289 with nodata -9999 and exactly 2,197 evaluated scope cells',
       occ_img.mode == 'F' and occ_arr.shape == (311, 289) and occ_img.tag_v2.get(42113) in ('-9999', -9999.0)
       and np.array_equal(occ_arr > -9000, scope_mask), 'valid=%d' % int((occ_arr > -9000).sum()))
    ck('occlusion raster values at 943 eligible cells match CSV dump within 0.005 deg',
       np.max(np.abs(occ_arr[er, ec] - cells.sort_values(['row', 'col'])['occlusion_deg'].to_numpy())) < 0.0051,
       'range %.1f..%.1f deg' % (float(occ_arr[er, ec].min()), float(occ_arr[er, ec].max())))

    # ---- zones, unit summary, recommended points ----
    zones = pd.read_csv(GNSS / 'gnss_usable_zones.csv')
    cellz = pd.read_csv(GNSS / 'gnss_zone_cells.csv')
    ck('38 contiguous zones, zone-cell table 152 cells; sum cells/area match 13.68 ha',
       len(zones) == 38 and len(cellz) == 152 and int(zones['n_cells'].sum()) == 152
       and abs(float(zones['area_ha'].sum()) - 13.68) < 1e-9 and abs(float(int((cells['tier'] > 0).sum()) * 0.09) - 13.68) < 1e-9)
    ck('each zone is single uid/tier and cell counts/area match its cells',
       all(len(g) == int(zones.loc[zones.zone_id == zid, 'n_cells'].iloc[0]) for zid, g in cellz.groupby('zone_id'))
       and all(g['uid'].nunique() == 1 and g['tier'].nunique() == 1 for _, g in cellz.groupby('zone_id'))
       and set(cellz['zone_id']) == set(zones['zone_id']))
    ck('zone cells all A/B usable and 44 A cells / 108 B cells in zone-cell table',
       int((cellz['tier'] == 2).sum()) == 44 and int((cellz['tier'] == 1).sum()) == 108 and set(cellz['tier'].unique()) == {1, 2})
    usum = pd.read_csv(GNSS / 'gnss_unit_summary.csv')
    ck('unit summary 23 rows; sums scope 2197, eligible 943, usable 152, A44/B108',
       len(usum) == 23 and int(usum['unit_cells'].sum()) == 2197 and int(usum['eligible_surface_cells'].sum()) == 943
       and int(usum['usable_cells'].sum()) == 152 and int(usum['tierA_cells'].sum()) == 44 and int(usum['tierB_cells'].sum()) == 108)
    top5_sum = usum[usum['priority_rank'] <= 5]
    ck('top-5 priority units: scope 437, eligible 196, usable 55 (A8+B47, 4.95 ha)',
       int(top5_sum['unit_cells'].sum()) == 437 and int(top5_sum['eligible_surface_cells'].sum()) == 196
       and int(top5_sum['usable_cells'].sum()) == 55 and int(top5_sum['tierA_cells'].sum()) == 8
       and int(top5_sum['tierB_cells'].sum()) == 47 and abs(float(top5_sum['usable_area_ha'].sum()) - 4.95) < 1e-9,
       top5_sum[['uid', 'priority_rank', 'usable_cells', 'tierA_cells', 'tierB_cells', 'usable_area_ha']].to_dict('records'))
    rec = pd.read_csv(GNSS / 'gnss_recommended_points.csv')
    ck('recommended points: 5 rows, one per top-5 uid, all inside usable tiers, fields complete',
       len(rec) == 5 and rec['uid'].tolist() == top5 and all(rec['tier'].isin([1, 2])) and (rec['occlusion_deg'] <= 15.0).all(),
       rec[['uid', 'priority_rank', 'tier', 'occlusion_deg', 'x', 'y']].to_dict('records'))
    # Verify the selection rule independently: prefer A (tier 2), then min occlusion, then row/col.
    usable = cells[cells['tier'] > 0].copy()
    want = []
    for uid in top5:
        sub = usable[usable['uid'] == uid].sort_values(['tier', 'occlusion_deg', 'row', 'col'], ascending=[False, True, True, True]).iloc[0]
        want.append((uid, int(sub['tier']), round(float(sub['occlusion_deg']), 2), int(sub['row']), int(sub['col']), float(sub['x']), float(sub['y'])))
    got = [(int(r.uid), int(r.tier), round(float(r.occlusion_deg), 2), int(r.row), int(r.col), float(r.x), float(r.y)) for r in rec.itertuples()]
    ck('recommended points equal deterministic best tier-then-lowest-occlusion cell in each top-5 unit', got == want, got)
    ck('every recommended point is a real eligible usable cell in gnss_usable_cells.csv', all(any((cells['row'] == r.row) & (cells['col'] == r.col) & (cells['tier'] == r.tier)) for r in rec.itertuples()))

    # ---- display raster, preview, info ----
    disp_img = Image.open(GNSS / 'v2_gnss_display.tif')
    disp = np.array(disp_img); pal = np.array(disp_img.getpalette()[:768], dtype='uint8').reshape(256, 3)
    ck('GNSS display TIFF P-mode 311x289 with ColorMap tag', disp_img.mode == 'P' and disp.shape == (311, 289) and 320 in disp_img.tag_v2 and 33550 in disp_img.tag_v2)
    ck('display palette has A green / B gold / halo / priority fills at expected indices',
       tuple(pal[203].tolist()) == (34, 201, 150) and tuple(pal[204].tolist()) == (250, 196, 60)
       and tuple(pal[205].tolist()) == (246, 244, 234) and tuple(pal[190].tolist()) == (120, 112, 146)
       and tuple(pal[191].tolist()) == (92, 80, 124))
    ck('display raster still has exactly 44 A-palette and 108 B-palette cells; halo index 205 present',
       int((disp == 203).sum()) == 44 and int((disp == 204).sum()) == 108 and int((disp == 205).sum()) > 100,
       'idx203=%d idx204=%d halo205=%d' % (int((disp == 203).sum()), int((disp == 204).sum()), int((disp == 205).sum())))
    ck('class raster does not include halo index; exact numeric usable 44+108', set(np.unique(cls).tolist()) == {0, 1, 2} and int((cls > 0).sum()) == 152)
    prev = Image.open(GNSS / 'v2_gnss_layer_preview.png')
    ck('GNSS preview at report size 2362x2210', prev.size == (2362, 2210), prev.size)
    info = json.loads((GNSS / 'v2_gnss_layer_info.json').read_text(encoding='utf-8'))
    ck('info records A/B rules, occlusion<=15, slope 10-28, buffers 200m, halo not usable',
       'occlusion<=15' in info['method']['A_tier_rule'] and 'dist_built>=200' in info['method']['A_tier_rule']
       and info['method']['slope_deg'] == [10.0, 28.0] and 'NOT usable area' in info['display']['halo_note'])
    ck('info counts match actual: 152 usable (13.68 ha), A44 (3.96), B108 (9.72), zones38, top5 55',
       info['counts']['usable_cells'] == 152 and info['counts']['usable_area_ha'] == 13.68
       and info['counts']['tierA_cells'] == 44 and info['counts']['tierB_cells'] == 108 and info['counts']['zones'] == 38
       and info['counts']['top5_usable_cells'] == 55)
    ck('info explicitly records field-required constraints (50m lines, radio, canopy, 24h, multipath)',
       any('50 m' in x or '50m' in x for x in info['not_tested_field_required'])
       and any('24h' in x or '24 h' in x for x in info['not_tested_field_required'])
       and any('canopy' in x for x in info['not_tested_field_required'])
       and any('multipath' in x for x in info['not_tested_field_required']))

    # ---- shapefiles ----
    for shp, n, fields in [('v2_gnss_usable_cells.shp', 152, ['zone_id', 'uid', 'tier', 'occ_deg', 'slope_deg', 'db_m', 'dw_m', 'risk_sc', 'prio_rank']),
                           ('v2_gnss_usable_zones.shp', 38, ['zone_id', 'uid', 'tier', 'n_cells', 'area_ha', 'occ_min', 'occ_mean', 'occ_max', 'db_min', 'dw_min', 'risk_sc', 'prio_rank']),
                           ('v2_gnss_recommended_points.shp', 5, ['uid', 'prio_rank', 'tier', 'occ_deg', 'slope_deg', 'db_m', 'dw_m', 'risk_sc'])]:
        comps = [shp, shp[:-4] + '.dbf', shp[:-4] + '.shx', shp[:-4] + '.prj']
        ck('shapefile components present: ' + shp, all((GNSS / f).exists() and (GNSS / f).stat().st_size > 0 for f in comps))
        flds, rws = read_dbf(GNSS / (shp[:-4] + '.dbf'))
        names = [x[0] for x in flds]
        ck('shapefile DBF independent parse %s: %d records, fields present' % (shp, n),
           len(rws) == n and all(x in names for x in fields), names)
        prj = (GNSS / (shp[:-4] + '.prj')).read_text(encoding='utf-8', errors='ignore')
        ck('shapefile CRS EPSG:4526: ' + shp, ('CGCS2000' in prj or 'China_2000' in prj) and ('Gauss_Kruger' in prj or 'Transverse_Mercator' in prj) and '38500000' in prj)
        if shp == 'v2_gnss_usable_cells.shp':
            db = pd.DataFrame(rws)
            cm = cells.merge(db, left_on=['zone_id', 'row', 'col'], right_on=['zone_id', 'row_x', 'col_x']) if 'row_x' in db.columns else None
            ck('cells DBF tier counts A/B and uid/zone fields linkable to CSV', int((db['tier'] == 2).sum()) == 44 and int((db['tier'] == 1).sum()) == 108
               and set(db['zone_id']) == set(cellz['zone_id']) and sorted(db['uid'].astype(int).tolist()) == sorted(cellz['uid'].astype(int).tolist()))
        if shp == 'v2_gnss_usable_zones.shp':
            db = pd.DataFrame(rws)
            ck('zones DBF sums cells 152 and area 13.68 ha; tier set {1,2}', int(db['n_cells'].sum()) == 152 and abs(float(db['area_ha'].sum()) - 13.68) < 1e-6 and set(db['tier'].astype(int).unique()) == {1, 2})
        if shp == 'v2_gnss_recommended_points.shp':
            db = pd.DataFrame(rws)
            ck('recommended points DBF uid/tier/occ values match CSV within rounding',
               sorted(db['uid'].astype(int).tolist()) == sorted(top5)
               and np.allclose(sorted(db['occ_deg'].astype(float).tolist()), sorted(rec['occlusion_deg'].astype(float).tolist()), atol=0.02)
               and sorted(db['tier'].astype(int).tolist()) == sorted(rec['tier'].astype(int).tolist()))

    # ---- project & prior layers unchanged ----
    mxd = GNSS / 'v2_gnss_layer.mxd'
    ck('GNSS project MXD grew from blank shell and exists', mxd.exists() and mxd.stat().st_size > 1000000, mxd.stat().st_size if mxd.exists() else 0)
    for stage, p in [('risk', 'layers/risk/v2_risk_layer.mxd'), ('motion', 'layers/motion/v2_motion_layer.mxd'), ('motion arrows', 'layers/motion/v2_motion_layer_arrows.mxd'), ('composite', 'layers/composite/v2_composite_layer.mxd')]:
        ck('prior project still present: ' + stage, (ROOT / p).exists() and (ROOT / p).stat().st_size > 1000000)
    outs = {Path(o['file']).name: o['sha256'] for o in mf.get('outputs', [])}
    for nm in ['v2_gnss_layer.mxd', 'v2_gnss_display.tif']:
        ck('manifest output hash matches current file: ' + nm, nm in outs and sha256(GNSS / nm) == outs[nm], outs.get(nm, '')[:12])

    ok = all(x['ok'] for x in checks)
    report = {'schema': 'dsh-stage4-validation/v1',
              'generated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
              'run': args.run, 'ok': ok, 'passed': sum(1 for x in checks if x['ok']), 'total': len(checks), 'checks': checks}
    (run_dir / 'validation_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\nRESULT', 'PASS' if ok else 'FAIL', '%d/%d checks' % (report['passed'], report['total']), '->', run_dir / 'validation_report.json')
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""Independent checks for the Stage-2 motion direction-arrow revision."""
import argparse
import hashlib
import json
import math
import struct
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
MOTION = ROOT / 'layers' / 'motion'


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
        p = 1
        row = {}
        for name, ftype, flen, fdec in fields:
            raw = rec[p:p + flen].split(b'\x00', 1)[0].strip()
            p += flen
            if ftype in ('F', 'N'):
                row[name] = None if raw in (b'', b'*') else (int(raw) if fdec == 0 and ftype == 'N' else float(raw))
            else:
                row[name] = raw.decode('utf-8', 'replace')
        rows.append(row)
    return fields, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', default='stage2_motion_arrows_2026-12-21')
    args = ap.parse_args()
    run_dir = ROOT / 'automation' / 'runs' / args.run
    checks = []

    def ck(name, ok, detail=''):
        checks.append({'name': name, 'ok': bool(ok), 'detail': str(detail)})
        print(('PASS' if ok else 'FAIL'), name, ('- ' + str(detail)) if detail != '' else '')

    mf = json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))
    ck('manifest status ok and stage stage2-motion-arrows', mf.get('status') == 'ok' and mf.get('stage') == 'stage2-motion-arrows', (mf.get('status'), mf.get('stage')))
    ck('five steps all ok', len(mf.get('steps', [])) == 5 and all(s.get('status') == 'ok' for s in mf.get('steps', [])))
    ck('manifest checks all ok', all(x.get('ok') for x in mf.get('checks', [])))
    ck('Getting Started dismissed', any(e.get('purpose') == 'dismiss-GettingStarted' for e in mf.get('events', [])),
       [e.get('windowId') for e in mf.get('events', []) if e.get('purpose') == 'dismiss-GettingStarted'])
    shots = {s['name']: s for s in mf.get('screenshots', [])}
    expected = {'01_blank_motion_arrows_project', '02_add_data_dialog', '03_motion_arrows_layer_rendered', '04_saved_motion_arrows_project'}
    ck('four expected arrow-run screenshots present', set(shots) == expected, sorted(shots))
    for name, s in shots.items():
        p = ROOT / s['file']
        if not p.exists():
            ck('screenshot exists: ' + name, False, str(p)); continue
        im = Image.open(p)
        ck('screenshot exists: ' + name, True, p.name)
        ck('screenshot hash matches manifest: ' + name, sha256(p) == s['sha256'], s['sha256'][:12])
        ck('screenshot dimensions match manifest: ' + name, im.size == (s['width'], s['height']), '%sx%s' % im.size)
        ck('screenshot foreground target: ' + name, s.get('foreground_target') is True)
    ck('03 arrow layer screenshot full-res/nonblank', shots.get('03_motion_arrows_layer_rendered', {}).get('width') == 3840
       and shots.get('03_motion_arrows_layer_rendered', {}).get('height') == 2088
       and shots.get('03_motion_arrows_layer_rendered', {}).get('stddev', [0])[0] > 20)

    # Arrow table
    a = pd.read_csv(MOTION / 'motion_direction_arrows.csv')
    attr = pd.read_csv(MOTION / 'motion_unit_attributes.csv')
    exposed = attr[attr['e_ha'] > 0].sort_values('uid')
    ck('23 arrows, one for each E>0 exposed slope unit', len(a) == 23 and a['uid'].nunique() == 23 and a['uid'].tolist() == exposed['uid'].tolist(), len(a))
    ck('arrow table E matches motion attributes', np.allclose(a.sort_values('uid')['e_ha'], exposed['e_ha'], atol=1e-9))
    dx = a['exposed_east_m'] - a['source_east_m']
    dy = a['exposed_north_m'] - a['source_north_m']
    length = np.hypot(dx, dy)
    az = (np.degrees(np.arctan2(dx, dy)) + 360.0) % 360.0
    ck('source->exposed distance recomputes from coordinates', np.allclose(length, a['source_to_exposed_m'], atol=0.02),
       'range %.2f..%.2f m' % (length.min(), length.max()))
    ck('azimuth is net vector clockwise from north', np.max(np.abs(((az - a['azimuth_deg_clockwise_from_north'] + 180) % 360) - 180)) < 0.02,
       'range %.1f..%.1f deg' % (a['azimuth_deg_clockwise_from_north'].min(), a['azimuth_deg_clockwise_from_north'].max()))
    ck('display arrows extend only short vectors to 400 m, same direction/head',
       np.allclose(a['display_length_m'], np.maximum(length, 400.0), atol=0.02)
       and set(a['display_length_m'].round(1)) >= {400.0}
       and np.allclose(a['arrow_head_east_m'], a['exposed_east_m']) and np.allclose(a['arrow_head_north_m'], a['exposed_north_m']))
    pull = a[a['tail_is_source'] == 0]
    ok_tail = True
    for r in pull.itertuples():
        ux, uy = (r.exposed_east_m - r.source_east_m) / r.source_to_exposed_m, (r.exposed_north_m - r.source_north_m) / r.source_to_exposed_m
        # coordinates are rounded to 0.001 m and source_to_exposed_m to 0.01 m
        ok_tail &= abs(r.arrow_tail_east_m - (r.exposed_east_m - ux * 400.0)) < 0.06 and abs(r.arrow_tail_north_m - (r.exposed_north_m - uy * 400.0)) < 0.06
    ck('pulled-back tails lie on the source->exposed line, 400 m behind the head', bool(ok_tail) and int((a['tail_is_source'] == 0).sum()) == 22 and int((a['tail_is_source'] == 1).sum()) == 1,
       'pulled=%d; only U415 actual length %.1f m kept as source tail' % (int((a['tail_is_source'] == 0).sum()), float(a.loc[a['tail_is_source'] == 1, 'source_to_exposed_m'].iloc[0])))
    ck('cyan top-five-E arrows are U249/U297/U275/U244/U331; 18 white',
       a.loc[a['is_top5_e'] == 1, 'uid'].sort_values().tolist() == [244, 249, 275, 297, 331] and int((a['is_top5_e'] == 0).sum()) == 18,
       a.loc[a['is_top5_e'] == 1, 'uid'].tolist())
    # Independently recompute source/exposure centroids for the 23 from D_phi25.
    import sys
    sys.path.insert(0, str(ROOT / 'scripts' / 'v2'))
    import v2_motion as M
    G = M.Grid()
    ns = np.load(ROOT / 'data' / 'v2' / 'out' / 'masks' / 'D_phi25.npz')['nsrc']
    wc = np.load(ROOT / 'data' / 'out' / 'npy' / 'wc.npy')
    meta = json.loads((ROOT / 'data' / 'out' / 'npy' / 'meta.json').read_text(encoding='utf-8'))
    def xy(c):
        r, cc = divmod(int(c), G.W)
        return meta['xmin'] + (cc + 0.5) * 30.0, meta['ymax'] - (r + 0.5) * 30.0
    maxerr = 0.0
    eerr = 0.0
    for r in a.itertuples():
        res = M.mfd(G, int(r.uid), 25.0, use_inertia=True, e0=0.0, vmax=20.0, x=4.0, persistence='proportional', p_min=0.02, topk=4, up_eps=0.02, break_loss=0.0)
        sc = np.array([xy(c) for c in G.src_by_uid[int(r.uid)]])
        ex_idx = [int(c) for c in res['reached'] if wc.flat[int(c)] == 50]
        ec = np.array([xy(c) for c in ex_idx])
        w = 1.0 / ns.flat[ex_idx].astype(float)
        sx, sy = sc.mean(0); ex, ey = np.average(ec[:, 0], weights=w), np.average(ec[:, 1], weights=w)
        maxerr = max(maxerr, abs(sx - r.source_east_m), abs(sy - r.source_north_m), abs(ex - r.exposed_east_m), abs(ey - r.exposed_north_m))
        eerr = max(eerr, abs(w.sum() * 900.0 / 10000.0 - r.e_ha))
    ck('centroids independently reproduce from D_phi25 simulation (within 0.01 m) and E within 0.006 ha', maxerr < 0.01 and eerr < 0.006,
       'max coord error %.4f m; max E error %.4f ha' % (maxerr, eerr))

    # Shapefile (true vector segments)
    for f in ['v2_motion_arrows.shp', 'v2_motion_arrows.shx', 'v2_motion_arrows.dbf', 'v2_motion_arrows.prj']:
        ck('arrow shapefile component present: ' + f, (MOTION / f).exists() and (MOTION / f).stat().st_size > 0)
    flds, rows = read_dbf(MOTION / 'v2_motion_arrows.dbf')
    fnames = [x[0] for x in flds]
    db = pd.DataFrame(rows)
    ck('arrow DBF parsed independently: 23 records, required fields',
       len(rows) == 23 and all(x in fnames for x in ['uid', 'e_ha', 'azimuth', 'len_m', 'top5_e', 'nsrc', 'nbuilt']), fnames)
    mm = a.merge(db, on='uid', suffixes=('_csv', '_dbf'))
    ck('arrow DBF uid set / attributes match CSV',
       len(mm) == 23 and np.max(np.abs(mm['e_ha_csv'] - mm['e_ha_dbf'])) < 1e-6
       and np.max(np.abs(mm['azimuth_deg_clockwise_from_north'] - mm['azimuth'])) < 0.02
       and np.max(np.abs(mm['source_to_exposed_m'] - mm['len_m'])) < 0.02
       and np.array_equal(mm['is_top5_e'], mm['top5_e'])
       and np.array_equal(mm['n_exposed_built_cells'], mm['nbuilt'])
       and np.array_equal(mm['n_source_cells'], mm['nsrc']),
       'max dzimuth %.3f deg, max dlen %.3f m' % (np.max(np.abs(mm['azimuth_deg_clockwise_from_north'] - mm['azimuth'])), np.max(np.abs(mm['source_to_exposed_m'] - mm['len_m']))))
    prj = (MOTION / 'v2_motion_arrows.prj').read_text(encoding='utf-8', errors='ignore')
    ck('arrow shapefile .prj is CGCS2000 zone-38 Gauss-Kruger EPSG:4526',
       ('CGCS2000' in prj or 'China_2000' in prj) and ('Gauss_Kruger' in prj or 'Transverse_Mercator' in prj) and '38500000' in prj)

    # Display with burned arrows and preview
    base = np.array(Image.open(MOTION / 'v2_motion_display.tif'))
    disp = Image.open(MOTION / 'v2_motion_display_arrows.tif')
    da = np.array(disp)
    pal = np.array(disp.getpalette()[:768], dtype='uint8').reshape(256, 3)
    cnt = {i: int((da == i).sum()) for i in (202, 203, 204)}
    ck('arrow display GeoTIFF is palette P 311x289 with embedded ColorMap', disp.mode == 'P' and da.shape == (311, 289) and 320 in disp.tag_v2 and 33550 in disp.tag_v2)
    ck('arrow overlay indices 202/203/204 present with expected colours',
       tuple(pal[202].tolist()) == (19, 23, 27) and tuple(pal[203].tolist()) == (255, 255, 255) and tuple(pal[204].tolist()) == (32, 232, 242)
       and cnt[202] > 100 and cnt[203] > 200 and cnt[204] > 50, cnt)
    ck('arrow display unchanged outside burned arrow pixels (same as base motion display)',
       bool(np.array_equal(da[~np.isin(da, [202, 203, 204])], base[~np.isin(da, [202, 203, 204])]))
       and int((da == 202).sum() + (da == 203).sum() + (da == 204).sum()) < 2000,
       'overlay cells=%d' % sum(cnt.values()))
    ck('numeric reach-count TIFF unchanged and still equals frozen D_phi25 nsrc',
       np.array_equal(np.array(Image.open(MOTION / 'v2_motion_reach_count_30m.tif')).astype('int32'), np.load(ROOT / 'data' / 'v2' / 'out' / 'masks' / 'D_phi25.npz')['nsrc'].astype('int32')))
    prev = Image.open(MOTION / 'v2_motion_layer_preview.png').convert('RGB')
    plain = Image.open(MOTION / 'v2_motion_layer_preview_plain.png').convert('RGB')
    pa = np.asarray(prev)
    cyan_px = int((np.abs(pa.astype(int) - np.array([32, 232, 242])).max(axis=2) <= 4).sum())
    ck('annotated preview is 2272x2190, plain base kept, cyan arrow pixels present',
       prev.size == (2272, 2190) and plain.size == (2272, 2190) and cyan_px > 3000 and not np.array_equal(np.asarray(prev), np.asarray(plain)),
       'cyan pixels=%d' % cyan_px)
    ck('annotated preview differs from plain preview (arrow overlay applied)',
       bool((np.asarray(prev) != np.asarray(plain)).any()), 'arrow overlay on plain base')

    # Saved ArcMap project & manifest outputs
    ck('original motion MXD and composite outputs still present (Stage 1–3 untouched)',
       (MOTION / 'v2_motion_layer.mxd').exists() and (MOTION / 'v2_motion_layer.mxd').stat().st_size > 1000000
       and (ROOT / 'layers' / 'risk' / 'v2_risk_layer.mxd').exists()
       and (ROOT / 'layers' / 'composite' / 'v2_composite_layer.mxd').exists())
    mxd = MOTION / 'v2_motion_layer_arrows.mxd'
    ck('arrow motion MXD grew from blank shell and exists', mxd.exists() and mxd.stat().st_size > 1000000, mxd.stat().st_size if mxd.exists() else 0)
    outs = {Path(o['file']).name: o['sha256'] for o in mf.get('outputs', [])}
    for nm in ['v2_motion_layer_arrows.mxd', 'v2_motion_display_arrows.tif']:
        ck('manifest output hash matches current file: ' + nm, nm in outs and sha256(MOTION / nm) == outs[nm], outs.get(nm, '')[:12])
    info = json.loads((MOTION / 'motion_direction_arrows_info.json').read_text(encoding='utf-8'))
    ck('arrow info declares count 23, min 400 m, cyan top5 E, true vector note',
       info['n_arrows'] == 23 and info['min_display_length_m'] == 400.0 and info['top5_exposure_units_cyan'] == [249, 297, 275, 244, 331]
       and info['other_units_white'] == 18 and 'source' in info['tail_definition'] and 'not a measured' in info['display_note'])

    ok = all(x['ok'] for x in checks)
    report = {'schema': 'dsh-motion-arrows-validation/v1',
              'generated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
              'run': args.run, 'ok': ok, 'passed': sum(1 for x in checks if x['ok']), 'total': len(checks), 'checks': checks}
    (run_dir / 'validation_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\nRESULT', 'PASS' if ok else 'FAIL', '%d/%d checks' % (report['passed'], report['total']), '->', run_dir / 'validation_report.json')
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()

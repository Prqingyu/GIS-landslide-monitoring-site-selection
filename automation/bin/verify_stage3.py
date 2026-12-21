# -*- coding: utf-8 -*-
"""Independent checks for the Stage-3 composite risk score layer and CUA run.

Recomputes S_n, E_n and R from the validated Stage-1 and Stage-2 attribute
tables, checks equality with the frozen v2 final ranking, checks numeric and
display rasters / shapefile / palette / screenshots / MXD, and enforces the
stage boundary (composite risk only, no GNSS layer).
"""
import argparse
import hashlib
import json
import struct
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
COMP = ROOT / 'layers' / 'composite'
RISK = ROOT / 'layers' / 'risk'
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
                if raw in (b'', b'*'):
                    row[name] = None
                elif fdec == 0 and ftype == 'N':
                    row[name] = int(raw)
                else:
                    row[name] = float(raw)
            else:
                row[name] = raw.decode('utf-8', 'replace')
        rows.append(row)
    return fields, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', default='stage3_composite_2026-12-21')
    args = ap.parse_args()
    run_dir = ROOT / 'automation' / 'runs' / args.run
    checks = []

    def ck(name, ok, detail=''):
        checks.append({'name': name, 'ok': bool(ok), 'detail': str(detail)})
        print(('PASS' if ok else 'FAIL'), name, ('- ' + str(detail)) if detail != '' else '')

    mf = json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))
    ck('manifest exists and status ok', mf.get('status') == 'ok', mf.get('status'))
    ck('manifest stage is stage3-composite-risk', mf.get('stage') == 'stage3-composite-risk', mf.get('stage'))
    ck('manifest has exactly expected steps all ok',
       len(mf.get('steps', [])) == 5 and all(s.get('status') == 'ok' for s in mf.get('steps', [])),
       [s.get('id') for s in mf.get('steps', [])])
    ck('manifest own checks all ok', all(x.get('ok') for x in mf.get('checks', [])),
       [x['name'] for x in mf.get('checks', []) if not x.get('ok')])
    ck('Getting Started dialog was actually dismissed', any(e.get('purpose') == 'dismiss-GettingStarted' for e in mf.get('events', [])),
       [e.get('windowId') for e in mf.get('events', []) if e.get('purpose') == 'dismiss-GettingStarted'])
    ck('no failure events', not any(e.get('kind') == 'error' or e.get('step_end', {}).get('status') == 'failed' for e in mf.get('events', [])))

    shots = {s['name']: s for s in mf.get('screenshots', [])}
    expected = {'01_blank_composite_project', '02_add_data_dialog', '03_composite_layer_rendered', '04_saved_composite_project'}
    ck('all four expected screenshots present', set(shots) == expected, sorted(shots))
    for name, s in shots.items():
        p = ROOT / s['file']
        if not p.exists():
            ck('screenshot exists: ' + name, False, str(p))
            continue
        im = Image.open(p)
        ck('screenshot exists: ' + name, True, p.name)
        ck('screenshot hash matches manifest: ' + name, sha256(p) == s['sha256'], s['sha256'][:12])
        ck('screenshot dimensions match manifest: ' + name, im.size == (s['width'], s['height']), '%sx%s' % im.size)
        ck('screenshot foreground target: ' + name, s.get('foreground_target') is True)
    ck('03 rendered shot is full-res and nonblank',
       shots.get('03_composite_layer_rendered', {}).get('width') == 3840
       and shots.get('03_composite_layer_rendered', {}).get('height') == 2088
       and shots.get('03_composite_layer_rendered', {}).get('stddev', [0])[0] > 20,
       shots.get('03_composite_layer_rendered', {}).get('stddev'))

    # Recompute composite from Stage-1 S and Stage-2 E tables.
    s = pd.read_csv(RISK / 'risk_layer_attributes.csv')
    m = pd.read_csv(MOTION / 'motion_unit_attributes.csv')
    src = s[['uid', 'area_km2', 's_combo']].merge(m[['uid', 'e_ha']], on='uid', validate='1:1')
    smin, smax, emax = float(src['s_combo'].min()), float(src['s_combo'].max()), float(src['e_ha'].max())
    src['s_norm'] = (src['s_combo'] - smin) / (smax - smin)
    src['e_norm'] = src['e_ha'] / emax
    src['risk_R'] = src['s_norm'] * src['e_norm']
    src['risk_score'] = 100.0 * src['risk_R']
    src['rank_R'] = src['risk_R'].rank(ascending=False, method='min').astype(int)
    src['priority_rank'] = src['risk_R'].rank(ascending=False, method='first').astype(int)
    src = src.sort_values(['risk_R', 'uid'], ascending=[False, True]).reset_index(drop=True)
    src['priority_rank'] = np.arange(1, len(src) + 1)
    src['top5'] = (src['priority_rank'] <= 5).astype(int)
    src = src.sort_values('uid').reset_index(drop=True)
    ck('Stage-1 S range and Stage-2 Emax match frozen sources', abs(smin - 25.057) < 0.05 and abs(smax - 70.392) < 0.05 and abs(emax - 1.08) < 1e-9,
       'S %.3f..%.3f, Emax %.2f' % (smin, smax, emax))
    attr = pd.read_csv(COMP / 'composite_unit_attributes.csv')
    ck('composite attribute table has 439 unique units', len(attr) == 439 and attr['uid'].nunique() == 439, len(attr))
    ck('composite required columns present', all(c in attr.columns for c in ['uid', 'area_km2', 's_combo', 's_norm', 'e_ha', 'e_norm', 'risk_R', 'risk_score', 'rank_R', 'priority_rank', 'top5']),
       attr.columns.tolist())
    ck('composite contains no additive P05 or alternative score columns', not any(c.startswith('P') for c in attr.columns), [c for c in attr.columns if c.startswith('P')])
    j = attr.merge(src, on='uid', suffixes=('_saved', '_recomputed'), validate='1:1')
    ck('composite CSV reproduces S_n, E_n, R, 100R exactly from Stage 1+2',
       len(j) == 439 and np.max(np.abs(j['risk_R_saved'] - j['risk_R_recomputed'])) < 1e-12
       and np.max(np.abs(j['risk_score_saved'] - j['risk_score_recomputed'])) < 1e-10
       and np.max(np.abs(j['s_norm_saved'] - j['s_norm_recomputed'])) < 1e-12
       and np.max(np.abs(j['e_norm_saved'] - j['e_norm_recomputed'])) < 1e-12,
       'max |dR|=%.3g' % np.max(np.abs(j['risk_R_saved'] - j['risk_R_recomputed'])))
    ck('composite ranks match recomputation (unique priority rank 1..439)',
       np.array_equal(j['rank_R_saved'], j['rank_R_recomputed']) and np.array_equal(j['priority_rank_saved'], j['priority_rank_recomputed'])
       and sorted(attr['priority_rank'].tolist()) == list(range(1, 440)))
    v2 = pd.read_csv(ROOT / 'data' / 'v2' / 'out' / 'v2_final_rank.csv')
    vv = attr.merge(v2[['uid', 'R', 'R_pct', 'rank_R', 'priority_rank']], on='uid', suffixes=('', '_v2'))
    ck('composite risk_R equals frozen v2 final R for all 439 units',
       len(vv) == 439 and np.max(np.abs(vv['risk_R'] - vv['R'])) < 1e-12,
       'max diff %.3g' % np.max(np.abs(vv['risk_R'] - vv['R'])))
    ck('composite % score equals frozen R_pct within 2-decimal rounding; ranks equal v2',
       np.max(np.abs(vv['risk_score'] - vv['R_pct'])) <= 0.0051
       and np.array_equal(vv['rank_R'], vv['rank_R_v2']) and np.array_equal(vv['priority_rank'], vv['priority_rank_v2']),
       'max |score-R_pct|=%.4f' % np.max(np.abs(vv['risk_score'] - vv['R_pct'])))
    ck('23 positive-risk units and 416 zero-risk units',
       int((attr['risk_R'] > 0).sum()) == 23 and int((attr['risk_R'] == 0).sum()) == 416
       and bool((attr.loc[attr['risk_R'] == 0, 'risk_score'] == 0).all()), 'positive=%d' % int((attr['risk_R'] > 0).sum()))
    top5 = attr.nlargest(5, 'risk_R')
    ck('composite top five are U297, U249, U275, U274, U353 with 42.19/32.80/29.93/26.52/23.15',
       top5['uid'].tolist() == [297, 249, 275, 274, 353]
       and np.allclose(top5['risk_score'], [42.1919, 32.8037, 29.9339, 26.5248, 23.1520], atol=0.001),
       top5[['uid', 'risk_score']].round(2).to_dict('records'))
    ck('top5 flag is exactly five units and R>0 range 1.3346..42.1919',
       int(attr['top5'].sum()) == 5 and abs(attr.loc[attr['risk_R'] > 0, 'risk_score'].min() - 1.3345987) < 1e-4
       and abs(attr['risk_score'].max() - 42.1918576) < 1e-4,
       'top5 flag=%d min pos=%.4f max=%.4f' % (int(attr['top5'].sum()), attr.loc[attr['risk_R'] > 0, 'risk_score'].min(), attr['risk_score'].max()))
    ck('composite top5 all have E>0 and positive S_n', bool((top5['e_ha'] > 0).all() and (top5['s_norm'] > 0).all()),
       top5[['uid', 's_norm', 'e_ha', 'e_norm']].round(3).to_dict('records'))

    # Numeric score raster
    units = np.load(ROOT / 'data' / 'out' / 'npy' / 'units.npy').astype('int32')
    sc_img = Image.open(COMP / 'v2_composite_score_30m.tif')
    sc = np.array(sc_img)
    ck('score TIFF is Float32 311x289 with nodata -9999 tag', sc_img.mode == 'F' and sc.shape == (311, 289) and sc_img.tag_v2.get(42113) in ('-9999', -9999.0),
       'mode=%s nodata=%s' % (sc_img.mode, sc_img.tag_v2.get(42113)))
    lut = np.full(440, -9999.0, dtype='float32')
    lut[attr['uid'].to_numpy(int)] = attr['risk_score'].to_numpy('float32')
    expected_grid = lut[units]
    ck('score TIFF equals unit risk_score by uid on all unit cells; outside units -9999',
       np.max(np.abs(sc[units > 0] - expected_grid[units > 0])) < 1e-4 and bool((sc[units == 0] == -9999.0).all()),
       'unit cells=%d, positive cells=%d, zero cells=%d' % (int((units > 0).sum()), int((sc > 0).sum()), int((sc == 0).sum())))
    ck('score raster positive cells 2,197 with zeros 37,278 inside 39,475 unit cells',
       int((sc > 0).sum()) == 2197 and int((sc == 0).sum()) == 37278 and int((units > 0).sum()) == 39475 and abs(float(sc.max()) - 42.1918576) < 1e-4,
       'max=%.4f' % float(sc.max()))

    # Display palette TIFF
    disp = Image.open(COMP / 'v2_composite_display.tif')
    da = np.array(disp)
    pal = np.array(disp.getpalette()[:768], dtype='uint8').reshape(256, 3)
    ck('composite display TIFF is palette GeoTIFF with embedded ColorMap', disp.mode == 'P' and 320 in disp.tag_v2 and 33550 in disp.tag_v2 and 34735 in disp.tag_v2,
       'mode=%s size=%s' % (disp.mode, disp.size))
    ck('composite display palette has >=180 distinct colours (continuous ramp)', len(set(map(tuple, pal.tolist()))) >= 180,
       len(set(map(tuple, pal.tolist()))))
    ck('composite display shape 311x289', da.shape == (311, 289), da.shape)
    pos = (sc > 0)
    zero = (units > 0) & (sc == 0)
    nonedge_pos = pos & (da != 201)
    ck('composite display positive non-edge cells use ramp indices 1..192',
       bool(np.all((da[nonedge_pos] >= 1) & (da[nonedge_pos] <= 192))) and int((da[pos] == 201).sum()) > 0,
       'positive nonedge levels %d..%d, boundary 201' % (int(da[nonedge_pos].min()), int(da[nonedge_pos].max())))
    ck('composite display zero-risk unit interiors stay neutral background (>=216), not coloured ramp',
       bool(np.all(da[zero & (da != 201)] >= 216)), 'min bg=%d' % int(da[zero & (da != 201)].min()))
    ck('composite display low/high palette endpoints match magma ramp',
       tuple(pal[1].tolist()) == (42, 12, 88) and tuple(pal[192].tolist()) == (252, 232, 90),
       'low=%s high=%s' % (pal[1].tolist(), pal[192].tolist()))

    info = json.loads((COMP / 'v2_composite_layer_info.json').read_text(encoding='utf-8'))
    ck('info formula and norms declare R = S_n * E_n with E_max 1.08 and S min/max',
       'R = S_n * E_n' in info['formula'] and abs(info['norms']['E_max_ha'] - 1.08) < 1e-9
       and abs(info['norms']['S_min'] - smin) < 1e-6 and abs(info['norms']['S_max'] - smax) < 1e-6)
    ck('info reports 439 units, 23 positive, v2 max diff ~0, top5 order',
       info['n_units'] == 439 and info['n_units_positive'] == 23 and info['comparison_with_frozen_v2']['max_abs_diff_R'] < 1e-12
       and [x['uid'] for x in info['top5']] == [297, 249, 275, 274, 353],
       info['comparison_with_frozen_v2']['max_abs_diff_R'])
    ck('info stage boundary: no GNSS and composite only', info.get('gnss_included') is False and 'no GNSS' in info['boundary'])
    ck('composite display ramp style is magma-like with 5-point ticks', 'magma-like' in info['colorbar']['style'] and info['colorbar']['major_ticks'] == [5, 10, 15, 20, 25, 30, 35, 40])
    prev = Image.open(COMP / 'v2_composite_layer_preview.png')
    ck('composite polished preview size 2302x2210', prev.size == (2302, 2210), prev.size)

    # Shapefile DBF independent parse and CRS
    for f in ['v2_composite_units.shp', 'v2_composite_units.shx', 'v2_composite_units.dbf', 'v2_composite_units.prj']:
        ck('composite shapefile component present: ' + f, (COMP / f).exists() and (COMP / f).stat().st_size > 0,
           (COMP / f).stat().st_size if (COMP / f).exists() else 0)
    flds, rows = read_dbf(COMP / 'v2_composite_units.dbf')
    fnames = [x[0] for x in flds]
    db = pd.DataFrame(rows)
    ck('composite DBF parsed independently with 439 active records', len(rows) == 439, len(rows))
    ck('composite DBF fields include risk/rank/top5 and are <=10 chars',
       all(x in fnames for x in ['uid', 'area_km2', 's_combo', 's_norm', 'e_ha', 'e_norm', 'risk_R', 'risk_score', 'rank_R', 'prio_rank', 'top5'])
       and max(len(x) for x in fnames) <= 10, fnames)
    mm = attr.merge(db, on='uid', suffixes=('_csv', '_dbf'))
    ck('composite DBF uid set matches CSV', len(mm) == 439)
    ck('composite DBF risk_R/risk_score/rank/prio/top5 agree with CSV',
       np.max(np.abs(mm['risk_R_csv'] - mm['risk_R_dbf'])) < 1e-7
       and np.max(np.abs(mm['risk_score_csv'] - mm['risk_score_dbf'])) < 1e-5
       and np.array_equal(mm['rank_R_csv'], mm['rank_R_dbf'])
       and np.array_equal(mm['priority_rank'], mm['prio_rank'])
       and np.array_equal(mm['top5_csv'], mm['top5_dbf']),
       'max diff R %.3g, score %.3g' % (np.max(np.abs(mm['risk_R_csv'] - mm['risk_R_dbf'])), np.max(np.abs(mm['risk_score_csv'] - mm['risk_score_dbf']))))
    ck('composite DBF top five ranking',
       db.sort_values('risk_R', ascending=False).head(5)['uid'].tolist() == [297, 249, 275, 274, 353],
       db.sort_values('risk_R', ascending=False).head(5)[['uid', 'risk_score']].round(2).to_dict('records'))
    prj = (COMP / 'v2_composite_units.prj').read_text(encoding='utf-8', errors='ignore')
    ck('composite shapefile .prj is CGCS2000 zone-38 Gauss-Kruger EPSG:4526',
       ('CGCS2000' in prj or 'China_2000' in prj) and ('Gauss_Kruger' in prj or 'Transverse_Mercator' in prj) and '38500000' in prj,
       prj[:70])

    # Previous layers untouched; saved MXD output
    ck('Stage-1 risk MXD and Stage-2 motion MXD remain (not overwritten)',
       (RISK / 'v2_risk_layer.mxd').exists() and (RISK / 'v2_risk_layer.mxd').stat().st_size > 1000000
       and (MOTION / 'v2_motion_layer.mxd').exists() and (MOTION / 'v2_motion_layer.mxd').stat().st_size > 1000000)
    mxd = COMP / 'v2_composite_layer.mxd'
    ck('composite project MXD exists and grew from blank shell (has layer)', mxd.exists() and mxd.stat().st_size > 1000000,
       mxd.stat().st_size if mxd.exists() else 0)
    outs = {Path(o['file']).name: o['sha256'] for o in mf.get('outputs', [])}
    for nm in ['v2_composite_layer.mxd', 'v2_composite_display.tif']:
        ck('manifest output hash matches current file: ' + nm, nm in outs and sha256(COMP / nm) == outs[nm], outs.get(nm, 'missing')[:12])

    ok = all(x['ok'] for x in checks)
    report = {
        'schema': 'dsh-stage3-validation/v1',
        'generated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        'run': args.run, 'ok': ok,
        'passed': sum(1 for x in checks if x['ok']), 'total': len(checks),
        'checks': checks,
    }
    (run_dir / 'validation_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\nRESULT', 'PASS' if ok else 'FAIL', '%d/%d checks' % (report['passed'], report['total']), '->', run_dir / 'validation_report.json')
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()

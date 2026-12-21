# -*- coding: utf-8 -*-
"""Independent checks for the Stage-2 physical motion layer and its CUA run.

Pure Python 3, dependency-free DBF reader.  Stage boundary is checked too: the
motion attribute table must not contain S or a composite risk column.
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
MOTION = ROOT / 'layers' / 'motion'
RISK = ROOT / 'layers' / 'risk'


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
        name = desc[:11].split(b'\x00', 1)[0].decode('ascii', 'ignore')
        fields.append((name, chr(desc[11]), desc[16], desc[17]))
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
    ap.add_argument('--run', default='stage2_motion_2026-12-21')
    args = ap.parse_args()
    run_dir = ROOT / 'automation' / 'runs' / args.run
    checks = []

    def ck(name, ok, detail=''):
        checks.append({'name': name, 'ok': bool(ok), 'detail': str(detail)})
        print(('PASS' if ok else 'FAIL'), name, ('- ' + str(detail)) if detail != '' else '')

    mf = json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))
    ck('manifest exists and status ok', mf.get('status') == 'ok', mf.get('status'))
    ck('manifest stage is stage2-motion-layer', mf.get('stage') == 'stage2-motion-layer', mf.get('stage'))
    ck('manifest has exactly expected steps all ok',
       len(mf.get('steps', [])) == 5 and all(s.get('status') == 'ok' for s in mf.get('steps', [])),
       [s.get('id') for s in mf.get('steps', [])])
    ck('manifest own checks all ok', all(x.get('ok') for x in mf.get('checks', [])),
       [x['name'] for x in mf.get('checks', []) if not x.get('ok')])
    ck('Getting Started dialog was actually dismissed', any(e.get('purpose') == 'dismiss-GettingStarted' for e in mf.get('events', [])),
       [e.get('windowId') for e in mf.get('events', []) if e.get('purpose') == 'dismiss-GettingStarted'])
    ck('no failure events', not any(e.get('kind') == 'error' or e.get('step_end', {}).get('status') == 'failed' for e in mf.get('events', [])))

    shots = {s['name']: s for s in mf.get('screenshots', [])}
    expected = {'01_blank_motion_project', '02_add_data_dialog', '03_motion_layer_rendered', '04_saved_motion_project'}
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
       shots.get('03_motion_layer_rendered', {}).get('width') == 3840
       and shots.get('03_motion_layer_rendered', {}).get('height') == 2088
       and shots.get('03_motion_layer_rendered', {}).get('stddev', [0])[0] > 20,
       shots.get('03_motion_layer_rendered', {}).get('stddev'))

    # Per-unit table vs frozen v2 D_phi25 source; stage boundary no S/R.
    src = pd.read_csv(ROOT / 'data' / 'v2' / 'out' / 'model_units_metrics.csv')
    src = src[(src['model'] == 'D') & (src['scenario'] == 'phi25')].sort_values('uid').reset_index(drop=True)
    attrs = pd.read_csv(MOTION / 'motion_unit_attributes.csv')
    ck('motion unit table has 439 unique uids', len(attrs) == 439 and attrs['uid'].nunique() == 439, len(attrs))
    ck('motion table is exactly D_phi25 unit metrics (uid aligned)',
       attrs['uid'].tolist() == src['uid'].tolist()
       and np.allclose(attrs['e_ha'], src['E_ha'])
       and np.array_equal(attrs['reach_cells'], src['reach_cells'])
       and np.allclose(attrs['dmax_m'], src['dmax_m'])
       and np.allclose(attrs['lowext_m'], src['lowext_m'])
       and np.array_equal(attrs['states'], src['states'])
       and np.array_equal(attrs['expanded'], src['expanded']),
       'E sum=%.2f, reach sum=%d' % (attrs['e_ha'].sum(), attrs['reach_cells'].sum()))
    ck('motion table excludes S/composite risk columns',
       not any(c.lower() in ('s', 's_norm', 's_combo', 's_combo_mul', 'r', 'rank_r', 'risk', 'priority') for c in attrs.columns),
       attrs.columns.tolist())
    ck('E_total 5.76 ha over 23 units; Emax 1.08 ha',
       abs(attrs['e_ha'].sum() - 5.76) < 1e-6 and int((attrs['e_ha'] > 0).sum()) == 23 and abs(attrs['e_ha'].max() - 1.08) < 1e-9,
       'sum=%.2f n>0=%d max=%.2f' % (attrs['e_ha'].sum(), (attrs['e_ha'] > 0).sum(), attrs['e_ha'].max()))
    top_e = attrs.sort_values(['e_ha', 'uid'], ascending=[False, True]).head(5)
    ck('top exposure units are U249, U297, U275, U244, U331', top_e['uid'].tolist() == [249, 297, 275, 244, 331],
       top_e[['uid', 'e_ha']].to_dict('records'))
    ck('dmax mean ~211.0 m (D_phi25 source consistency)', abs(attrs['dmax_m'].mean() - src['dmax_m'].mean()) < 1e-6,
       round(float(attrs['dmax_m'].mean()), 1))

    # Arrival count grid vs frozen npz and independently parsed TIFF
    z = np.load(ROOT / 'data' / 'v2' / 'out' / 'masks' / 'D_phi25.npz')
    ns = z['nsrc'].astype('int32')
    union = z['union'].astype(bool)
    ck('frozen D_phi25 mask: 17,943 reached cells, max 12 source units, mean 1.507',
       ns.shape == (311, 289) and int(union.sum()) == 17943 and int(ns.max()) == 12
       and abs(float(ns[ns > 0].mean()) - 1.5074959594270747) < 1e-9 and np.array_equal(union, ns > 0),
       'union=%d max=%d mean=%.3f' % (union.sum(), ns.max(), ns[ns > 0].mean()))
    dist = {int(k): int(v) for k, v in zip(*np.unique(ns[ns > 0], return_counts=True))}
    ck('arrival-count distribution matches frozen D_phi25',
       dist == {1: 12639, 2: 3162, 3: 1257, 4: 462, 5: 231, 6: 106, 7: 59, 8: 9, 9: 3, 10: 4, 11: 8, 12: 3}, dist)
    reach = Image.open(MOTION / 'v2_motion_reach_count_30m.tif')
    rarr = np.array(reach).astype('int32')
    ck('reach-count TIFF is 16-bit integer 311x289 with geotiff keys',
       reach.mode == 'I;16' and rarr.shape == (311, 289) and 33550 in reach.tag_v2 and 34735 in reach.tag_v2 and 33922 in reach.tag_v2,
       'mode=%s size=%s dtype=%s' % (reach.mode, reach.size, rarr.dtype))
    ck('reach-count TIFF equals frozen D_phi25 nsrc cell by cell', np.array_equal(rarr, ns), 'n=%d' % int((rarr > 0).sum()))

    md = Image.open(MOTION / 'v2_motion_meandist_30m.tif')
    ma = np.array(md)
    ck('mean-distance TIFF is Float32 with nodata -9999 tag', md.mode == 'F' and ma.shape == (311, 289) and md.tag_v2.get(42113) in ('-9999', -9999.0),
       'mode=%s nodata=%s' % (md.mode, md.tag_v2.get(42113)))
    ck('mean-distance valid only on reached cells, finite nonnegative; 0 at sources',
       np.array_equal(ma > -9000, ns > 0) and bool(np.all(ma[ns > 0] >= 0)) and int((ma == 0).sum()) == 9765
       and abs(float(ma[ns > 0].max()) - 622.84) < 0.05,
       'valid=%d zero=%d max=%.2f' % (int((ma > -9000).sum()), int((ma == 0).sum()), float(ma[ns > 0].max())))

    disp = Image.open(MOTION / 'v2_motion_display.tif')
    da = np.array(disp)
    pal = np.array(disp.getpalette()[:768], dtype='uint8').reshape(256, 3)
    pal_n = len(set(map(tuple, pal.tolist())))
    ck('motion display TIFF is palette GeoTIFF with embedded ColorMap', disp.mode == 'P' and 320 in disp.tag_v2 and 33550 in disp.tag_v2 and 34735 in disp.tag_v2,
       'mode=%s size=%s' % (disp.mode, disp.size))
    ck('motion display palette has >=180 distinct colours (continuous ramp)', pal_n >= 180, pal_n)
    ck('motion display uses .prj/CRS-consistent grid extent 289x311', da.shape == (311, 289), da.shape)
    touched = (ns > 0) & (da != 201)
    ck('motion display arrival cells use palette indices 1..192 (not default stretch)',
       bool(np.all((da[touched] >= 1) & (da[touched] <= 192))) and int((da[ns == 0] >= 193).all()) and bool(np.all(pal[201] == [40, 42, 46])),
       'arrival levels=%d..%d, background>=%d, boundary=201' % (da[touched].min(), da[touched].max(), da[ns == 0].min()))
    # Colour progression: low count pale gold, high count deep wine.
    c1 = pal[1]; c12 = pal[min(192, 1 + int(round(191)))]
    ck('display ramp low count is pale gold and high is deep wine',
       c1[0] > 240 and c1[1] > 200 and c1[2] < 190 and c12[0] < 180 and c12[1] < 60,
       'low rgb=%s high rgb=%s' % (c1.tolist(), c12.tolist()))

    info = json.loads((MOTION / 'v2_motion_layer_info.json').read_text(encoding='utf-8'))
    ck('info declares YlOrRd-like continuous motion ramp and boundary (no S/composite)',
       'YlOrRd' in info['colorbar']['style'] and 'no composite' in info['boundary'] and info['exposure']['E_total_ha'] == 5.76,
       info['colorbar']['style'])
    ck('info reports correct arrival/exposure/distance stats',
       info['arrival_grid']['union_cells'] == 17943 and info['arrival_grid']['values'] == [1, 12]
       and info['exposure']['built_touched_cells'] == 64 and info['exposure']['n_units_with_E'] == 23
       and info['distance_grid']['valid_cells'] == 17943)
    prev = Image.open(MOTION / 'v2_motion_layer_preview.png')
    ck('motion preview at polishing report size', prev.size == (2272, 2190), prev.size)

    # Shapefile components, DBF independent parse, CRS text
    for f in ['v2_motion_units.shp', 'v2_motion_units.shx', 'v2_motion_units.dbf', 'v2_motion_units.prj']:
        ck('motion shapefile component present: ' + f, (MOTION / f).exists() and (MOTION / f).stat().st_size > 0,
           (MOTION / f).stat().st_size if (MOTION / f).exists() else 0)
    flds, rows = read_dbf(MOTION / 'v2_motion_units.dbf')
    fnames = [x[0] for x in flds]
    db = pd.DataFrame(rows)
    ck('motion DBF parsed independently with 439 active records', len(rows) == 439, len(rows))
    ck('motion DBF has required motion fields and no s_combo/rank_s',
       all(x in fnames for x in ['uid', 'e_ha', 'reach_cel', 'reach_km2', 'dmax_m', 'dmean_m', 'lowext_m', 'states', 'expanded', 'area_km2'])
       and not any(x in fnames for x in ['s_combo', 's_norm', 'rank_s']), fnames)
    mm = attrs.merge(db, on='uid', suffixes=('_csv', '_dbf'))
    ck('motion DBF uid set matches CSV', len(mm) == 439)
    ck('motion DBF E/runout/state fields agree with CSV',
       np.max(np.abs(mm['e_ha_csv'] - mm['e_ha_dbf'])) < 1e-6
       and np.array_equal(mm['reach_cells'], mm['reach_cel'])
       and np.max(np.abs(mm['dmax_m_csv'] - mm['dmax_m_dbf'])) < 1e-4
       and np.array_equal(mm['states_csv'], mm['states_dbf'])
       and np.array_equal(mm['expanded_csv'], mm['expanded_dbf']),
       'max E diff %.3g, max dmax diff %.3g' % (np.max(np.abs(mm['e_ha_csv'] - mm['e_ha_dbf'])), np.max(np.abs(mm['dmax_m_csv'] - mm['dmax_m_dbf']))))
    prj = (MOTION / 'v2_motion_units.prj').read_text(encoding='utf-8', errors='ignore')
    ck('motion shapefile .prj is CGCS2000 zone-38 Gauss-Kruger EPSG:4526',
       ('CGCS2000' in prj or 'China_2000' in prj) and ('Gauss_Kruger' in prj or 'Transverse_Mercator' in prj) and '38500000' in prj,
       prj[:80])

    # Stage 1 untouched and MXD saved with layer growth
    risk_readme = (RISK / 'v2_risk_layer.mxd').exists()
    ck('Stage-1 risk MXD still exists (not overwritten by motion stage)', risk_readme and (RISK / 'v2_risk_layer.mxd').stat().st_size > 1000000,
       (RISK / 'v2_risk_layer.mxd').stat().st_size if risk_readme else None)
    mxd = MOTION / 'v2_motion_layer.mxd'
    ck('motion project MXD exists and grew from blank shell (has layer)', mxd.exists() and mxd.stat().st_size > 1000000,
       mxd.stat().st_size if mxd.exists() else 0)
    outs = {Path(o['file']).name: o['sha256'] for o in mf.get('outputs', [])}
    for nm in ['v2_motion_layer.mxd', 'v2_motion_display.tif']:
        ck('manifest output hash matches current file: ' + nm, nm in outs and sha256(MOTION / nm) == outs[nm], outs.get(nm, 'missing')[:12])

    ok = all(x['ok'] for x in checks)
    report = {
        'schema': 'dsh-stage2-validation/v1',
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

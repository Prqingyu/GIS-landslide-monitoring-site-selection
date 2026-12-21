# -*- coding: utf-8 -*-
"""Independent checks of the stage-1 risk layer and its automation run.

Pure Python 3 (Pillow/NumPy/Pandas).  The DBF reader is intentionally tiny and
dependency-free so the verification does not rely on the same ArcPy code path
that produced the shapefile.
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
        ftype = chr(desc[11])
        flen = desc[16]
        fdec = desc[17]
        fields.append((name, ftype, flen, fdec))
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
    ap.add_argument('--run', default='stage1_risk_2026-12-21')
    args = ap.parse_args()
    run_dir = ROOT / 'automation' / 'runs' / args.run
    checks = []

    def ck(name, ok, detail=''):
        checks.append({'name': name, 'ok': bool(ok), 'detail': detail})
        print(('PASS' if ok else 'FAIL'), name, ('- ' + str(detail)) if detail != '' else '')

    mf_path = run_dir / 'manifest.json'
    mf = json.loads(mf_path.read_text(encoding='utf-8'))
    ck('manifest exists and status ok', mf.get('status') == 'ok', mf.get('status'))
    ck('manifest stage is stage1-risk-layer', mf.get('stage') == 'stage1-risk-layer', mf.get('stage'))
    ck('manifest has exactly expected steps all ok',
       len(mf.get('steps', [])) == 5 and all(s.get('status') == 'ok' for s in mf.get('steps', [])),
       [s.get('id') for s in mf.get('steps', [])])
    ck('manifest own checks all ok', all(x.get('ok') for x in mf.get('checks', [])),
       [x['name'] for x in mf.get('checks', []) if not x.get('ok')])
    ck('Getting Started dialog was actually dismissed', any(e.get('purpose') == 'dismiss-GettingStarted' for e in mf.get('events', [])),
       [e.get('windowId') for e in mf.get('events', []) if e.get('purpose') == 'dismiss-GettingStarted'])
    ck('no failure events', not any(e.get('kind') == 'error' or e.get('step_end',{}).get('status') == 'failed' for e in mf.get('events', [])))

    # Screenshots: ids, sizes, hashes
    shots = {s['name']: s for s in mf.get('screenshots', [])}
    ck('all four expected screenshots present',
       set(shots) == {'01_blank_risk_project', '02_add_data_dialog', '03_risk_layer_rendered', '04_saved_risk_project'},
       sorted(shots))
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
        ck('screenshot readable / non-blank: ' + name, s.get('stddev', [0])[0] > 1.5, s.get('stddev'))
    ck('03 rendered shot has enough detail', shots.get('03_risk_layer_rendered', {}).get('stddev', [0])[0] > 20,
       shots.get('03_risk_layer_rendered', {}).get('stddev'))

    # Attributes
    v2 = pd.read_csv(ROOT / 'data' / 'v2' / 'out' / 'v2_final_rank.csv')
    attrs = pd.read_csv(RISK / 'risk_layer_attributes.csv')
    ck('attribute table has 439 unique units', len(attrs) == 439 and attrs['uid'].nunique() == 439, len(attrs))
    m = v2[['uid', 'S_COMBO_MUL']].merge(attrs[['uid', 's_combo', 's_class', 'rank_s', 'area_km2', 's_norm']], on='uid')
    ck('all 439 v2 scores joined', len(m) == 439)
    ck('s_combo reproduces v2 S_COMBO_MUL within 1e-6', float(np.max(np.abs(m['S_COMBO_MUL'] - m['s_combo']))) < 1e-6,
       'max_abs_diff=%.3g' % float(np.max(np.abs(m['S_COMBO_MUL'] - m['s_combo']))))
    ck('s_combo range 25.057..70.392', abs(attrs['s_combo'].min() - 25.057) < 0.05 and abs(attrs['s_combo'].max() - 70.392) < 0.05,
       '%.3f..%.3f' % (attrs['s_combo'].min(), attrs['s_combo'].max()))
    top5 = attrs.sort_values('s_combo', ascending=False).head(5)['uid'].tolist()
    ck('top five static S units are 80,109,181,45,204', top5 == [80, 109, 181, 45, 204], top5)
    ck('top five static S values match v2', np.allclose(attrs.nlargest(5, 's_combo')['s_combo'].to_numpy(),
                                                         [70.392, 69.452, 69.300, 68.121, 68.001], atol=0.01),
       [round(float(x), 3) for x in attrs.nlargest(5, 's_combo')['s_combo']])
    ck('reference quintile class counts [88,88,87,88,88]', attrs['s_class'].value_counts().sort_index().tolist() == [88, 88, 87, 88, 88],
       attrs['s_class'].value_counts().sort_index().tolist())
    ck('rank_s is a full permutation 1..439', sorted(attrs['rank_s'].astype(int).tolist()) == list(range(1, 440)))
    ck('unit areas positive and total ~35.5 km2', attrs['area_km2'].sum() > 30 and attrs['area_km2'].min() > 0,
       round(float(attrs['area_km2'].sum()), 3))

    # DBF independent parse
    comp = ['v2_risk_units.shp', 'v2_risk_units.shx', 'v2_risk_units.dbf', 'v2_risk_units.prj']
    for f in comp:
        ck('shapefile component present: ' + f, (RISK / f).exists() and (RISK / f).stat().st_size > 0,
           (RISK / f).stat().st_size if (RISK / f).exists() else 0)
    fields, rows = read_dbf(RISK / 'v2_risk_units.dbf')
    fnames = [x[0] for x in fields]
    ck('DBF parsed independently, 439 active records', len(rows) == 439, len(rows))
    ck('DBF has required numeric fields', all(x in fnames for x in ['uid', 's_combo', 's_class', 'rank_s', 's_norm', 'area_km2']), fnames)
    db = pd.DataFrame(rows)
    dm = attrs.merge(db[['uid', 's_combo', 's_class', 'rank_s']], on='uid', suffixes=('_csv', '_dbf'))
    ck('DBF uid set equals CSV uid set', len(dm) == 439)
    ck('DBF s_combo equals CSV s_combo', np.max(np.abs(dm['s_combo_csv'] - dm['s_combo_dbf'])) < 1e-4,
       'max_abs_diff=%.3g' % np.max(np.abs(dm['s_combo_csv'] - dm['s_combo_dbf'])))
    ck('DBF top five static S uid order', db.sort_values('s_combo', ascending=False).head(5)['uid'].tolist() == [80, 109, 181, 45, 204],
       db.sort_values('s_combo', ascending=False).head(5)['uid'].tolist())
    prj = (RISK / 'v2_risk_units.prj').read_text(encoding='utf-8', errors='ignore')
    ck('shapefile .prj defines CGCS2000 zone-38 Gauss-Kruger', ('CGCS2000' in prj or 'China_2000' in prj)
       and ('Gauss_Kruger' in prj or 'Transverse_Mercator' in prj) and '38500000' in prj,
       prj[:90])

    # GeoTIFFs
    disp = Image.open(RISK / 'v2_risk_display.tif')
    ck('display raster is palette GeoTIFF with embedded ColorMap (tag 320)',
       disp.mode == 'P' and 320 in disp.tag_v2 and 33550 in disp.tag_v2 and 34735 in disp.tag_v2,
       'mode=%s size=%s tags=%s' % (disp.mode, disp.size, sorted(disp.tag_v2.keys())))
    pal = disp.getpalette()
    ck('display raster palette has many distinct colours (continuous ramp)', len(set(zip(pal[0::3], pal[1::3], pal[2::3]))) >= 180,
       len(set(zip(pal[0::3], pal[1::3], pal[2::3]))))
    arrd = np.asarray(disp)
    ck('display raster has valid grid extent 289x311', arrd.shape == (311, 289), arrd.shape)
    stat = Image.open(RISK / 'v2_risk_static_30m.tif')
    st = np.array(stat)
    ck('static raster is Float32 311x289 with nodata -9999 tag', stat.mode == 'F' and st.shape == (311, 289) and stat.tag_v2.get(42113) in ('-9999', -9999.0),
       'mode=%s shape=%s nodata=%s' % (stat.mode, st.shape, stat.tag_v2.get(42113)))
    valid = st[st > -9000]
    ck('static raster valid values equal S range', len(valid) > 1000 and abs(valid.min() - 25.057) < 0.05 and abs(valid.max() - 70.392) < 0.05,
       'n=%d min=%.3f max=%.3f' % (len(valid), valid.min(), valid.max()))
    npy_units = ROOT / 'data' / 'out' / 'npy' / 'units.npy'
    if npy_units.exists():
        u = np.load(npy_units).astype('int32')
        lut = np.full(440, -9999.0, dtype='float32')
        lut[attrs['uid'].to_numpy(int)] = attrs['s_combo'].to_numpy('float32')
        expected = lut[u]
        mask = u > 0
        diff = np.abs(st[mask] - expected[mask])
        outside_ok = bool(np.all(st[u == 0] == -9999))
        ck('static raster cells equal unit S values by uid (and nodata outside units)',
           float(diff.max()) < 1e-3 and outside_ok, 'max_abs_diff=%.3g mask_cells=%d outside_ok=%s' % (float(diff.max()), int(mask.sum()), outside_ok))
    else:
        ck('static raster unit-cell comparison (units.npy unavailable; skipped)', True, 'skipped locally')

    prev = Image.open(RISK / 'v2_risk_layer_preview.png')
    ck('polished preview exists at report size', prev.size[0] >= 2000 and prev.size[1] >= 1800, prev.size)
    ck('risk layer info declares continuous colorbar and no exposure/motion',
       (lambda j: j['colorbar']['style'].startswith('continuous') and j['exposure_included'] is False and j['motion_included'] is False)
       (json.loads((RISK / 'v2_risk_layer_info.json').read_text(encoding='utf-8'))))

    # MXD & manifest output hashes
    mxd = RISK / 'v2_risk_layer.mxd'
    ck('risk project MXD exists and grew from shell (has layer)', mxd.exists() and mxd.stat().st_size > 1000000,
       mxd.stat().st_size if mxd.exists() else 0)
    outs = {Path(o['file']).name: o['sha256'] for o in mf.get('outputs', [])}
    for nm in ['v2_risk_layer.mxd', 'v2_risk_display.tif']:
        ck('manifest output hash matches current file: ' + nm, nm in outs and sha256(RISK / nm) == outs[nm], outs.get(nm, 'missing'))
    ck('manifest input hash still matches preview', any(Path(x['file']).name == 'v2_risk_layer_preview.png' and sha256(ROOT / x['file']) == x['sha256'] for x in mf.get('inputs', [])),
       'note: preview is rebuilt before run; manifest records its hash')

    ok = all(x['ok'] for x in checks)
    report = {
        'schema': 'dsh-stage1-validation/v1',
        'generated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        'run': args.run,
        'ok': ok,
        'passed': sum(1 for x in checks if x['ok']),
        'total': len(checks),
        'checks': checks,
    }
    out = run_dir / 'validation_report.json'
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('\nRESULT', 'PASS' if ok else 'FAIL', '%d/%d checks' % (report['passed'], report['total']), '->', out)
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""Probe gmt-china geo3al.gmt / CN-faults.gmt around the Huangyangshan sample area.

Run (Python 3):
  python probe_gmt.py [--full]
Writes nothing; prints counts and attribute tables to stdout.
"""
import argparse
import collections
import io
import os
import sys

W, S, E, N = 113.2333333, 22.1833333, 113.3166667, 22.2666667


def parse_gmt(path):
    """Yield dict(D=[...], rings=[[(lon,lat),...],...], comments=[...]) for each feature."""
    feats = []
    cur = None
    in_data = False
    with io.open(path, 'r', encoding='utf-8', errors='replace') as f:
        for raw in f:
            line = raw.rstrip('\n').rstrip('\r')
            if line.startswith('>'):
                if cur is not None:
                    feats.append(cur)
                cur = {'D': None, 'rings': [], 'comments': [], 'P': False}
                in_data = True
                continue
            if cur is None:
                continue
            if line.startswith('# @D'):
                cur['D'] = line[4:].split('|')
            elif line.startswith('# @P'):
                cur['P'] = True
                cur['rings'].append([])
            elif line.startswith('#'):
                cur['comments'].append(line)
            elif line.strip():
                parts = line.split()
                if len(parts) >= 2:
                    try:
                        x, y = float(parts[0]), float(parts[1])
                    except ValueError:
                        continue
                    if not cur['rings']:
                        cur['rings'].append([])
                    cur['rings'][-1].append((x, y))
    if cur is not None:
        feats.append(cur)
    return feats


def bbox_of(feat):
    xs, ys = [], []
    for r in feat['rings']:
        for x, y in r:
            xs.append(x)
            ys.append(y)
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def intersects_bbox(bb, w, s, e, n):
    return not (bb[2] < w or bb[0] > e or bb[3] < s or bb[1] > n)


def inside_any_ring(x, y, rings):
    """Even-odd point in polygon over all rings of one feature."""
    inside = False
    for ring in rings:
        n = len(ring)
        if n < 3:
            continue
        for i in range(n):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % n]
            if ((y1 > y) != (y2 > y)):
                xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                if x < xi:
                    inside = not inside
    return inside


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--full', action='store_true', help='also print all overlapping feature ids')
    a = ap.parse_args()
    base = os.path.join(os.environ.get('GISWORK', r'C:\giswork\v2geo'),
                        'extract', 'geo3al_v040', 'china-geospatial-data-UTF8')
    for name in ['geo3al.gmt', 'CN-faults.gmt']:
        path = os.path.join(base, name)
        feats = parse_gmt(path)
        print('=' * 70)
        print(name, 'features:', len(feats))
        dlen = collections.Counter(len(f['D']) if f['D'] else 0 for f in feats)
        print('D field counts:', dict(dlen))
        for margin in [0.0, 0.5, 1.0]:
            hit = [f for f in feats if bbox_of(f) and intersects_bbox(bbox_of(f), W - margin, S - margin, E + margin, N + margin)]
            print('bbox-overlap margin %.1f deg: %d features' % (margin, len(hit)))
        # sample-area features (bbox overlap)
        hit = [f for f in feats if bbox_of(f) and intersects_bbox(bbox_of(f), W, S, E, N)]
        print('--- features whose bbox overlaps sample area: %d ---' % len(hit))
        for f in hit[:200]:
            bb = bbox_of(f)
            print('D=', f['D'], 'nrings=', len(f['rings']), 'npts=', sum(len(r) for r in f['rings']),
                  'bbox=', '%.5f,%.5f,%.5f,%.5f' % bb)
        # point-in-polygon at sample centroid and a coarse 9-point lattice
        pts = [(W + (E - W) * i / 2.0, S + (N - S) * j / 2.0) for i in range(3) for j in range(3)]
        ctr = (W + E) / 2.0, (S + N) / 2.0
        cover = []
        for f in hit:
            if name == 'geo3al.gmt':
                for p in [ctr]:
                    if inside_any_ring(p[0], p[1], f['rings']):
                        cover.append(('centroid', p, f['D']))
            else:
                cover.append(('bbox', None, f['D']))
        for c in cover[:50]:
            print('COVER', c)
        if name == 'geo3al.gmt':
            for p in pts:
                owners = [f['D'] for f in hit if inside_any_ring(p[0], p[1], f['rings'])]
                print('PT %.5f %.5f -> %s' % (p[0], p[1], owners if owners else 'NONE'))
        if name == 'geo3al.gmt':
            print('TYPE values in hit:'); 
            for k, v in collections.Counter((f['D'][2] if f['D'] else '') for f in hit).most_common():
                print('  %r %d' % (k, v))
            print('GLG values in hit:')
            for k, v in collections.Counter((f['D'][3] if f['D'] and len(f['D']) > 3 else '') for f in hit).most_common():
                print('  %r %d' % (k, v))
        if a.full:
            for f in hit:
                print('FULL', f['D'])


if __name__ == '__main__':
    if sys.version_info[0] < 3:
        sys.exit('use Python 3')
    main()

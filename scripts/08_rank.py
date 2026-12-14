# -*- coding: utf-8 -*-
"""08 综合排序：易发性 S 与坡下暴露 E 归一化后加权，比较多情景/多权重下的排名稳定性。"""
import csv, os
import numpy as np

base = os.path.abspath('.')
outdir = os.path.join(base, 'data', 'out')

sus = {int(r['uid']): r for r in csv.DictReader(open(os.path.join(outdir, 'suscept.csv')))}
run = {int(r['uid']): r for r in csv.DictReader(open(os.path.join(outdir, 'runout.csv')))}
uids = sorted(sus.keys())

S = np.array([float(sus[u]['S']) for u in uids])
E = {s: np.array([float(run[u][k]) for u in uids]) for s, k in
     (('S1', 'exp_S1_ha'), ('S2', 'exp_S2_ha'), ('S3', 'exp_S3_ha'))}

Sn = (S - S.min()) / (S.max() - S.min())
En = {s: E[s] / E[s].max() for s in E}

print 'S range %.1f-%.1f, E2 range %.2f-%.2f ha' % (S.min(), S.max(), E['S2'].min(), E['S2'].max())

WEIGHTS = [0.3, 0.5, 0.7]
P = {}
for s in E:
    for w in WEIGHTS:
        P[(s, w)] = w * Sn + (1 - w) * En[s]

# 前 5 频率
top5freq = {}
for k, v in P.items():
    for i in np.argsort(-v)[:5]:
        top5freq[i] = top5freq.get(i, 0) + 1

base_P = P[('S2', 0.5)]
order = np.argsort(-base_P)

rows = []
for rank, i in enumerate(order, 1):
    u = uids[i]
    rows.append(dict(uid=u, S=round(S[i], 1), S_norm=round(Sn[i], 3),
                     E1=E['S1'][i], E2=E['S2'][i], E3=E['S3'][i],
                     E2_norm=round(En['S2'][i], 3), P=round(base_P[i], 3),
                     rank=rank, top5freq=top5freq.get(i, 0),
                     area=sus[u]['area_km2'], slope=sus[u]['slope_mean'],
                     relief=sus[u]['relief5_mean'], steep=sus[u]['steep_frac']))

with open(os.path.join(outdir, 'rank.csv'), 'wb') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow(r)

print 'top10 by S2/0.5:'
for r in rows[:10]:
    print '  uid%3d S=%5.1f E2=%6.1fha P=%.3f top5freq=%d' % (r['uid'], r['S'], r['E2'], r['P'], r['top5freq'])

# 排名稳定性：不同情景/权重下前 10 的交集
def top_set(key, n=10):
    return set(int(uids[i]) for i in np.argsort(-P[key])[:n])

b = top_set(('S2', 0.5))
for k in sorted(P.keys()):
    t = top_set(k)
    print '%-12s overlap with S2/0.5 top10: %d' % (str(k), len(t & b))

# -*- coding: utf-8 -*-
"""生成专题图（Pillow 绘制）。用法: python figs.py [1 2 3 4 5]"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapdraw as md

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NPY = os.path.join(BASE, 'data', 'out', 'npy')
VEC = os.path.join(BASE, 'data', 'out', 'vec')
FIG = os.path.join(BASE, 'figs')
if not os.path.isdir(FIG):
    os.makedirs(FIG)

META = json.load(open(os.path.join(NPY, 'meta.json')))

WATER = (168, 205, 232)
BUILT = (228, 120, 120)
GREY = (110, 110, 110)


def load(name):
    return np.load(os.path.join(NPY, name + '.npy'))


def vec(name):
    return json.load(open(os.path.join(VEC, name + '.json'), encoding='utf-8'))


def lines_of(name):
    out = []
    for f in vec(name)['features']:
        for r in f['geom']:
            out.append(r)
    return out


def centroid(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def nodata_fill(c):
    dem = load('dem')
    m = np.where(dem < -9000, 1.0, -9999.0).astype(np.float32)
    c.add_raster(m, md.solid(m, WATER), 255)


def water_layer(c):
    wc = load('wc')
    w = np.where(np.isin(wc, [80, 90, 95]), 1.0, -9999.0).astype(np.float32)
    c.add_raster(w, md.solid(w, WATER), 235)


def built_layer(c, alpha=200):
    wc = load('wc')
    b = np.where(wc == 50, 1.0, -9999.0).astype(np.float32)
    c.add_raster(b, md.solid(b, BUILT), alpha)


def terrain_base(c, dem_alpha=255, shade=0.35):
    """彩色晕渲：分层设色 × 晕渲明暗，直接合成 RGB 一次性绘制。"""
    nodata_fill(c)
    dem = load('dem')
    hs = load('hillshd').astype(np.float32)
    hs = np.where(hs < -9000, 1.0, hs / 255.0)
    hyp = md.ramp([(0.00, (186, 210, 166)), (0.12, (172, 202, 148)), (0.30, (226, 216, 156)),
                   (0.50, (220, 186, 130)), (0.70, (186, 144, 102)), (0.85, (164, 118, 92)),
                   (1.00, (198, 168, 148))], 0, 580)
    rgb = hyp(dem).astype(np.float32)
    k = shade + (1.0 - shade) * hs
    rgb = np.clip(rgb * k[..., None], 0, 255).astype(np.uint8)
    c.add_raster(dem, rgb, dem_alpha)


def fig1():
    c = md.Canvas(META, width=1900, ss=2)
    terrain_base(c)
    water_layer(c)
    built_layer(c, 200)
    c.frame()
    c.scalebar(1000)
    c.north()
    c.legend([('高程 0–580 m', 'fill', (214, 200, 160)),
              ('建成区', 'fill', BUILT),
              ('水体 / 无高程水面', 'fill', WATER),
              ('研究区范围', 'line', (60, 60, 60))], title='图例')
    return c.save(os.path.join(FIG, 'fig1_terrain.png'))


SLOPE_CLS = [(0, 8, (206, 232, 198)), (8, 15, (250, 240, 165)), (15, 25, (247, 190, 120)),
             (25, 35, (231, 120, 90)), (35, 90, (152, 38, 38))]


def grey_relief(c):
    """浅灰晕渲底图，给分级图做背景"""
    hs = load('hillshd').astype(np.float32)
    hs = np.where(hs < -9000, 1.0, hs / 255.0)
    dem = load('dem')
    v = (200 + 45 * hs).astype(np.uint8)
    rgb = np.repeat(v[..., None], 3, axis=2)
    c.add_raster(dem, rgb, 255)
    nodata_fill(c)


def fig2():
    c = md.Canvas(META, width=1900, ss=2)
    grey_relief(c)
    slope = load('slope')
    arr = np.full(slope.shape, -9999, np.int32)
    for i, (a, b, _) in enumerate(SLOPE_CLS):
        arr[(slope >= a) & (slope < b)] = i + 1
    cmap = md.lut({i + 1: SLOPE_CLS[i][2] for i in range(5)})
    c.add_raster(arr, cmap(arr), 215)
    water_layer(c)
    c.add_lines(lines_of('units_line'), (120, 120, 120), 0.3)
    c.frame()
    c.scalebar(1000)
    c.north()
    c.legend([('%d–%d°' % (a, b), 'fill', col) for a, b, col in SLOPE_CLS] +
             [('坡体单元边界', 'line', GREY)], title='坡度', size=14)
    return c.save(os.path.join(FIG, 'fig2_slope.png'))


S_BREAKS = [0, 45, 55, 65, 75, 100]
S_COLS = [(215, 235, 215), (250, 235, 160), (246, 190, 110), (226, 120, 80), (150, 40, 40)]


def fig3():
    c = md.Canvas(META, width=1900, ss=2)
    grey_relief(c)
    s = load('S_unit')
    arr = np.full(s.shape, -9999, np.int32)
    for i in range(5):
        arr[(s >= S_BREAKS[i]) & (s < S_BREAKS[i + 1])] = i + 1
    cmap = md.lut({i + 1: S_COLS[i] for i in range(5)})
    c.add_raster(arr, cmap(arr), 225)
    water_layer(c)
    c.add_lines(lines_of('units_line'), (100, 100, 100), 0.3)
    c.frame()
    c.scalebar(1000)
    c.north()
    c.legend([('%d–%d' % (S_BREAKS[i], S_BREAKS[i + 1]), 'fill', S_COLS[i]) for i in range(5)] +
             [('坡体单元边界', 'line', (100, 100, 100))], title='易发性 S', size=14)
    return c.save(os.path.join(FIG, 'fig3_S.png'))


def fig4():
    c = md.Canvas(META, width=1900, ss=2)
    terrain_base(c, shade=0.55)
    water_layer(c)
    built_layer(c, 150)
    ro = load('runout2')
    env = np.where(ro > 0, 1.0, -9999.0).astype(np.float32)
    c.add_raster(env, md.solid(env, (255, 170, 70)), 95)
    wc = load('wc')
    hit = np.where((ro > 0) & (wc == 50), 1.0, -9999.0).astype(np.float32)
    c.add_raster(hit, md.solid(hit, (225, 30, 30)), 240)
    rings = []
    for f in vec('units_poly')['features']:
        if str(f['props'].get('uid')) in TOP:
            rings.extend(f['geom'])
    c.add_polys(rings, fill=None, edge=(120, 0, 0), width=1.4)
    c.frame()
    c.scalebar(1000)
    c.north()
    c.legend([('下坡影响区（范围）', 'fill', (250, 190, 120)),
              ('被触及的建成区', 'fill', (225, 30, 30)),
              ('建成区', 'fill', (238, 190, 190)),
              ('优先坡体边界', 'line', (120, 0, 0))], title='图例', size=14)
    return c.save(os.path.join(FIG, 'fig4_runout.png'))


TOP = ['231', '220', '241', '244', '182']


def fig5():
    c = md.Canvas(META, width=1900, ss=2)
    terrain_base(c, dem_alpha=255, shade=0.55)
    water_layer(c)
    built_layer(c, 235)
    rings = []
    for f in vec('units_poly')['features']:
        if str(f['props'].get('uid')) in TOP:
            rings.extend(f['geom'])
    c.add_polys(rings, fill=(220, 30, 30), alpha=105, edge=(170, 15, 15), width=1.1)
    c.add_lines(lines_of('units_line'), (80, 80, 80), 0.3)
    biggest = {}
    for f in vec('units_poly')['features']:
        uid = str(f['props'].get('uid'))
        if uid in TOP:
            for r in f['geom']:
                a = abs(sum(r[i][0] * r[i - 1][1] - r[i - 1][0] * r[i][1] for i in range(len(r)))) / 2.0
                if uid not in biggest or a > biggest[uid][0]:
                    biggest[uid] = (a, r)
    for uid, (a, r) in biggest.items():
        x, y = centroid(r)
        c.text(x, y, 'U' + uid, 16, (70, 0, 0), 'mm')
    gp = [g['geom'][0][0] for g in vec('gnss_pts')['features']]
    c.add_points(gp, r=11, fill=(20, 80, 190), width=2)
    c.frame()
    c.scalebar(1000)
    c.north()
    c.legend([('优先坡体（前 5）', 'fill', (225, 130, 130)), ('GNSS 候选点', 'point', (20, 80, 190)),
              ('建成区', 'fill', BUILT), ('坡体单元边界', 'line', (80, 80, 80))],
             title='图例', size=14)
    return c.save(os.path.join(FIG, 'fig5_priority.png'))


if __name__ == '__main__':
    want = sys.argv[1:] or ['1', '2', '3', '4', '5']
    funcs = {'1': fig1, '2': fig2, '3': fig3, '4': fig4, '5': fig5}
    for k in want:
        print(funcs[k]())

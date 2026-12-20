# -*- coding: utf-8 -*-
"""v2 图件（Pillow）：权重对照、A–D 指标、U376 典型路径图、路径剖面。
输出 figs/v2_01_weights.png、v2_02_model_metrics.png、v2_03_model_paths_U376.png、
v2_04_case_profiles.png、v2_05_motion_sensitivity.png。
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / 'scripts'))
sys.path.insert(0, str(BASE / 'scripts' / 'v2'))
import mapdraw as md
import v2_motion as M

FIG = BASE / 'figs'
OUT = BASE / 'data' / 'v2' / 'out'
NPY = BASE / 'data' / 'out' / 'npy'
INK = (36, 36, 36)
GRID = (222, 222, 222)
COLORS = {'A': (108, 108, 108), 'B': (61, 111, 174), 'C': (223, 133, 54), 'D': (187, 51, 46)}
FONT = md.font


def pct(v):
    return f'{100 * v:.1f}%'


def write_text(draw, xy, text, size, fill=INK, anchor='la'):
    draw.text(xy, text, font=FONT(size), fill=fill, anchor=anchor)


# ---------------------------------------------------------------------------
def fig_weights():
    wdf = pd.read_csv(OUT / 'v2_combined_weights.csv')
    cons = json.load(open(OUT / 'ahp_consistency.json', encoding='utf-8'))
    width, height = 2200, 1120
    img = Image.new('RGB', (width, height), 'white')
    d = ImageDraw.Draw(img)
    title = 'v2 易发性因子权重：AHP、CRITIC 与组合赋权'
    write_text(d, (80, 40), title, 48)
    write_text(d, (84, 105),
               'AHP: λmax=%.3f, CI=%.4f, RI=%.2f, CR=%.4f < 0.10（自构 4×4 判断矩阵，非专家问卷）' % (
                   cons['lambda_max'], cons['CI'], cons['RI'], cons['CR']), 27, (90, 90, 90))
    x0, x1, y0, y1 = 230, width - 80, 250, height - 170
    vmax = 0.5
    labels = ['平均坡度', '距断裂距离', 'TWI 高值占比', '平面曲率']
    series = [('AHP', 'w_AHP', (61, 111, 174)), ('CRITIC', 'w_CRITIC', (223, 133, 54)),
              ('组合（乘性）', 'w_COMBO_MUL', (61, 145, 105))]
    # y grid
    for t in np.linspace(0, vmax, 6):
        py = y1 - t / vmax * (y1 - y0)
        d.line([x0, py, x1, py], fill=GRID, width=2)
        write_text(d, (x0 - 18, py), f'{t:.1f}', 25, (90, 90, 90), 'rm')
    write_text(d, (52, (y0 + y1) / 2), '权重', 28, INK, 'mm')
    bw = (x1 - x0) / 4.0
    for i, lab in enumerate(labels):
        gx = x0 + (i + 0.5) * bw
        write_text(d, (gx, y1 + 24), lab, 31, INK, 'mt')
        for si, (sname, col, color) in enumerate(series):
            v = float(wdf.iloc[i][col])
            bx = gx + (si - 1) * 155 - 55
            bh = v / vmax * (y1 - y0)
            d.rounded_rectangle([bx, y1 - bh, bx + 110, y1], radius=10, fill=color)
            write_text(d, (bx + 55, y1 - bh - 8), f'{100 * v:.1f}', 25, color, 'mb')
    # legend
    lx = width - 730; ly = 148
    for si, (sname, _, color) in enumerate(series):
        d.rectangle([lx + si * 250, ly, lx + si * 250 + 34, ly + 24], fill=color)
        write_text(d, (lx + si * 250 + 48, ly + 12), sname, 27, INK, 'lm')
    write_text(d, (x0, height - 78),
               '注：CRITIC 权重由 439 个单元的连续 min–max 标准化因子计算（σ_j × 冲突性_j）；'
               '组合权重 w ∝ √(w_AHP·w_CRITIC) 归一化。', 24, (100, 100, 100))
    p = FIG / 'v2_01_weights.png'
    img.save(p)
    print('saved', p)
    return p


# ---------------------------------------------------------------------------
def fig_metrics():
    df = pd.read_csv(OUT / 'model_scenario_summary.csv')
    order = [('A', 'A_S1'), ('A', 'A_S2'), ('A', 'A_S3'),
             ('B', 'phi30'), ('B', 'phi25'), ('B', 'phi20'),
             ('C', 'phi30'), ('C', 'phi25'), ('C', 'phi20'),
             ('D', 'phi30'), ('D', 'phi25'), ('D', 'phi20')]
    panels = [('union_area_km2', '影响范围（并集） / km²'),
              ('E_total_ha', '不重复的建成区暴露 / ha'),
              ('dmax_mean_m', '单元最大运动距离均值 / m'),
              ('lowext_mean_m', '进入 ≤15° 缓坡后的平均延伸 / m')]
    W, H = 2500, 1850
    img = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(img)
    write_text(d, (70, 35), 'v2 A–D 四模型 × 三情景的空间指标', 50)
    write_text(d, (74, 104), 'B/C/D 每组的三个 φ=30/25/20°，e0=0、Vmax=20 m/s；A 的三个为固定 300/500/800 m、落差 100/150/200 m。',
               26, (95, 95, 95))
    cellw = W / 2.0; cellh = (H - 190) / 2.0
    for pi, (col, plab) in enumerate(panels):
        ox = 40 + (pi % 2) * cellw
        oy = 175 + (pi // 2) * cellh
        x0, x1 = ox + 115, ox + cellw - 60
        y0, y1 = oy + 65, oy + cellh - 135
        vals = []
        for mod, scen in order:
            r = df[(df.model == mod) & (df.scenario == scen)].iloc[0]
            vals.append(float(r[col]))
        vmax = max(vals) * 1.18
        # grid
        for t in np.linspace(0, vmax, 5):
            py = y1 - t / vmax * (y1 - y0)
            d.line([x0, py, x1, py], fill=(230, 230, 230), width=2)
            write_text(d, (x0 - 14, py), f'{t:.0f}' if vmax >= 20 else f'{t:.1f}', 22,
                       (90, 90, 90), 'rm')
        write_text(d, (ox + 24, oy + 18), plab, 31)
        bw = (x1 - x0) / len(order)
        for i, (mod, scen) in enumerate(order):
            v = vals[i]
            colr = COLORS[mod]
            bx = x0 + i * bw + bw * 0.16
            bh = v / vmax * (y1 - y0)
            d.rectangle([bx, y1 - bh, bx + bw * 0.68, y1], fill=colr)
            if mod == 'A':
                lab = ['300', '500', '800'][int(scen[-1]) - 1]
            else:
                lab = {'phi30': '30°', 'phi25': '25°', 'phi20': '20°'}[scen]
            write_text(d, (x0 + i * bw + bw / 2, y1 + 14), lab, 22, (70, 70, 70), 'mt')
        # group labels / separators
        gl = [('A  D8+固定', 0), ('B  D8+SFLM', 3), ('C  多方向', 6), ('D  多方向+惯性', 9)]
        for lab, i0 in gl:
            gx = x0 + (i0 + 1.5) * bw
            write_text(d, (gx, y1 + 55), lab, 25, COLORS[lab[0]], 'mt')
            if i0:
                px = x0 + i0 * bw
                d.line([px, y0, px, y1 + 80], fill=(195, 195, 195), width=2)
    write_text(d, (70, H - 48), '注：D_phi25 为主方案；影响范围是至少一个来源单元可达像元的并集，不是概率。', 25, (100, 100, 100))
    p = FIG / 'v2_02_model_metrics.png'
    img.save(p)
    print('saved', p)
    return p


# ---------------------------------------------------------------------------
def _make_crop_grid(G, uids_reach, uid=376, pad=7):
    rows, cols = np.where(G.units == uid)
    rr = [rows]; cc = [cols]
    for arr in uids_reach:
        r, c = np.divmod(arr, G.W)
        rr.append(r); cc.append(c)
    r0 = max(0, min(int(x.min()) for x in rr) - pad)
    r1 = min(G.H, max(int(x.max()) for x in rr) + pad + 1)
    c0 = max(0, min(int(x.min()) for x in cc) - pad)
    c1 = min(G.W, max(int(x.max()) for x in cc) + pad + 1)
    meta = json.loads((NPY / 'meta.json').read_text(encoding='utf-8'))
    cell = float(meta['cell'])
    mc = dict(meta)
    mc.update(dict(xmin=meta['xmin'] + c0 * cell, xmax=meta['xmin'] + c1 * cell,
                   ymax=meta['ymax'] - r0 * cell, ymin=meta['ymax'] - r1 * cell,
                   rows=r1 - r0, cols=c1 - c0))
    return (slice(r0, r1), slice(c0, c1)), mc


def fig_paths():
    G = M.Grid()
    UID = 376
    res = {
        'A': M.d8_fixed(G, UID, 500.0, 150.0)['reached'],
        'B': M.d8_sflm(G, UID, 25.0, e0=0.0, vmax=20.0)['reached'],
        'C': M.mfd(G, UID, 25.0, e0=0.0, vmax=20.0, use_inertia=False)['reached'],
        'D': M.mfd(G, UID, 25.0, e0=0.0, vmax=20.0, use_inertia=True)['reached'],
    }
    sl, mc = _make_crop_grid(G, list(res.values()), UID, pad=8)
    dem = G.z[sl]; hs = np.load(NPY / 'hillshd.npy')[sl].astype(float)
    hs = np.where(hs < -9000, 1.0, hs / 255.0)
    hyp = md.ramp([(0.00, (190, 214, 180)), (0.25, (225, 219, 165)), (0.50, (228, 196, 149)),
                   (0.75, (186, 144, 112)), (1.0, (210, 185, 170))], 0, 580)(dem).astype(float)
    shade = 0.58 + 0.42 * np.clip(hs, 0, 1)
    rgb = np.clip(hyp * shade[..., None], 0, 255).astype(np.uint8)
    paths = pd.read_csv(OUT / 'case_U376_paths.csv')
    metrics = pd.read_csv(OUT / 'model_units_metrics.csv')
    labels = {'A': 'A  D8 + 固定500m/150m', 'B': 'B  D8 + SFLM（φ25°）',
              'C': 'C  多方向 + SFLM（无惯性）', 'D': 'D  多方向 + 惯性 + SFLM'}
    path_key = {'A': 'A_S2', 'B': 'B_phi25', 'C': 'C_phi25', 'D': 'D_phi25'}
    metric_scen = {'A': 'A_S2', 'B': 'phi25', 'C': 'phi25', 'D': 'phi25'}
    panels = []
    for mod in ['A', 'B', 'C', 'D']:
        c = md.Canvas(mc, width=1000, ss=2, margins=(42, 20, 20, 38))
        c.add_raster(dem, rgb, 255)
        # U376 fill and edge
        ua = np.where(G.units[sl] == UID, 1.0, -9999.0).astype('float32')
        c.add_raster(ua, md.solid(ua, (255, 241, 120)), 55)
        edge = np.zeros(ua.shape, dtype=bool)
        m = ua > -9000
        edge[1:, :] |= m[1:, :] != m[:-1, :]
        edge[:-1, :] |= m[1:, :] != m[:-1, :]
        edge[:, 1:] |= m[:, 1:] != m[:, :-1]
        edge[:, :-1] |= m[:, 1:] != m[:, :-1]
        ea = np.where(edge, 1.0, -9999.0).astype('float32')
        c.add_raster(ea, md.solid(ea, (140, 20, 20)), 255)
        ra = np.zeros(ua.shape, dtype='float32')
        flat = res[mod]
        r, cc = np.divmod(flat, G.W)
        ok = (r >= sl[0].start) & (r < sl[0].stop) & (cc >= sl[1].start) & (cc < sl[1].stop)
        ra[r[ok] - sl[0].start, cc[ok] - sl[1].start] = 1.0
        ra = np.where(ra > 0, 1.0, -9999.0).astype('float32')
        c.add_raster(ra, md.solid(ra, COLORS[mod]), 100)
        # path line from same source (read csv and paint)
        pp = paths[paths['model'] == path_key[mod]].sort_values('step')
        c.add_lines([[ (float(x), float(y)) for x, y in zip(pp['x'], pp['y']) ]],
                    (30, 25, 20), width=4.0)
        # source marker
        c.add_points([(pp.iloc[0]['x'], pp.iloc[0]['y'])], r=13, fill=(55, 170, 75))
        # title via separate later; current panel output
        p0 = c.save(OUT / f'_tmp_panel_{mod}.png')
        mrow = metrics[(metrics.model == mod) & (metrics.scenario == metric_scen[mod]) & (metrics.uid == UID)].iloc[0]
        panels.append((p0, labels[mod], len(res[mod]), float(mrow['dmax_m'])))

    # read panels to images
    ims = [(Image.open(p).convert('RGB'), lab, nr, dm) for p, lab, nr, dm in panels]
    pw, ph = ims[0][0].size
    gap_x, gap_y = 40, 80
    top = 240; bottom = 75
    W = pw * 2 + gap_x + 80
    H = top + 2 * ph + gap_y + bottom + 60
    out = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(out)
    write_text(d, (50, 30), 'v2 典型坡体 U376 的 A–D 同源主路径与全单元可达区', 44)
    write_text(d, (54, 92),
               '共同起点为 U376 中 D 的最长主路径源格（像元 76629，高程 341.6 m）；绿点=起点。模型色面=该单元全部源格的可达像元并集，深红粗边=U376边界，黑线=同一起点的主路径。',
               24, (95, 95, 95))
    for i, (im, lab, nr, dm) in enumerate(ims):
        ix = 40 + (i % 2) * (pw + gap_x)
        iy = top + (i // 2) * (ph + gap_y)
        out.paste(im, (ix, iy))
        write_text(d, (ix, iy - 56), lab, 29, COLORS[lab[0]])
        write_text(d, (ix + pw, iy - 56), f'全单元并集 {nr} 格 · dmax {dm:.0f} m', 25, (70, 70, 70), 'ra')
    write_text(d, (50, H - 62),
               '注：A 的可达按 v1 06 的最短距离折叠语义；U376 不在最终风险前五，选作机理示例（其 D 主路径越过坡折并在缓坡内延伸 72.4 m）。', 23, (100, 100, 100))
    p = FIG / 'v2_03_model_paths_U376.png'
    out.save(p)
    for im, *_ in ims:
        pass
    print('saved', p)
    return p


# ---------------------------------------------------------------------------
def _axis(ax, x0, y0, x1, y1, xmin, xmax, ymin, ymax, yticks=5, xticks=5, xlab='', ylab=''):
    d = ax
    for i in range(yticks + 1):
        v = ymin + (ymax - ymin) * i / yticks
        py = y1 - (v - ymin) / (ymax - ymin) * (y1 - y0)
        d.line([x0, py, x1, py], fill=(230, 230, 230), width=2)
        write_text(d, (x0 - 16, py), (f'{v:.0f}' if ymax - ymin > 10 else f'{v:.1f}'), 22, (90, 90, 90), 'rm')
    for i in range(xticks + 1):
        v = xmin + (xmax - xmin) * i / xticks
        px = x0 + (v - xmin) / (xmax - xmin) * (x1 - x0)
        d.line([px, y1, px, y1 + 8], fill=INK, width=2)
        write_text(d, (px, y1 + 17), f'{v:.0f}', 22, (80, 80, 80), 'mt')
    d.line([x0, y1, x1, y1], fill=INK, width=2)
    d.line([x0, y0, x0, y1], fill=INK, width=2)
    write_text(d, ((x0 + x1) / 2, y1 + 60), xlab, 27, INK, 'mt')
    write_text(d, (x0 - 80, (y0 + y1) / 2), ylab, 27, INK, 'mm')


def fig_profiles():
    p = pd.read_csv(OUT / 'case_U376_paths.csv')
    W, H = 2300, 2000
    img = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(img)
    write_text(d, (60, 30), 'v2 典型坡体 U376 的沿程剖面：高程、坡度与剩余能量高度', 47)
    write_text(d, (64, 95), '四条线同一起点（像元 76629），均为各自模型的主路径（取最大权重方向；A/B 为确定性 D8 路径）。',
               25, (95, 95, 95))
    # 顶部图例（不压在数据面板上）
    lx, ly = 190, 150
    for i, mod in enumerate(['A', 'B', 'C', 'D']):
        d.line([lx + i * 250, ly, lx + i * 250 + 60, ly], fill=COLORS[mod], width=6)
        write_text(d, (lx + i * 250 + 72, ly), mod, 28, COLORS[mod], 'lm')
    x0, x1 = 250, W - 80
    xmax = 560.0
    # elevation
    y0, y1 = 230, 650
    _axis(d, x0, y0, x1, y1, 0, xmax, 80, 380, 5, 5, '沿路径距离 / m', '高程 / m')
    for mod, mk in [('A', 'A_S2'), ('B', 'B_phi25'), ('C', 'C_phi25'), ('D', 'D_phi25')]:
        q = p[p['model'] == mk].sort_values('step')
        pts = [(x0 + float(r.dist) / xmax * (x1 - x0),
                y1 - (float(r.elev) - 80) / 300.0 * (y1 - y0)) for r in q.itertuples()]
        col = COLORS[mod]
        if mod == 'A':
            # dashed
            for i in range(0, len(pts) - 1, 2):
                d.line([pts[i], pts[min(i + 1, len(pts) - 1)]], fill=col, width=5)
        elif mod == 'B':
            for i in range(0, len(pts) - 1, 2):
                d.line([pts[i], pts[min(i + 1, len(pts) - 1)]], fill=col, width=4)
        elif mod == 'C':
            d.line(pts, fill=col, width=3)
        else:
            d.line(pts, fill=col, width=6)
    # 端点标注（B/C 同路径，只标一次）
    for mod, mk, lab in [('A', 'A_S2', 'A（S2）'), ('B', 'B_phi25', 'B/C（φ25°）'), ('D', 'D_phi25', 'D（φ25°）')]:
        q = p[p['model'] == mk].sort_values('step')
        xe = q.iloc[-1]['dist']; ye = q.iloc[-1]['elev']
        py = y1 - (float(ye) - 80) / 300.0 * (y1 - y0)
        write_text(d, (x0 + float(xe) / xmax * (x1 - x0) + 10, py - 20), lab, 25, COLORS[mod])
    # slope
    y0b, y1b = 780, 1140
    _axis(d, x0, y0b, x1, y1b, 0, xmax, 0, 40, 5, 5, '沿路径距离 / m', '坡度 / °')
    d.rectangle([x0, y1b - 15 / 40.0 * (y1b - y0b), x1, y1b], fill=(231, 243, 231))
    d.line([x0, y1b - 15 / 40.0 * (y1b - y0b), x1, y1b - 15 / 40.0 * (y1b - y0b)],
           fill=(65, 140, 85), width=3)
    write_text(d, (x1 - 10, y1b - 15 / 40.0 * (y1b - y0b) - 12), '≤15° 缓坡带', 24, (55, 120, 75), 'rb')
    for mod, mk in [('A', 'A_S2'), ('B', 'B_phi25'), ('C', 'C_phi25'), ('D', 'D_phi25')]:
        q = p[p['model'] == mk].sort_values('step')
        pts = [(x0 + float(r.dist) / xmax * (x1 - x0),
                y1b - float(r.slope) / 40.0 * (y1b - y0b)) for r in q.itertuples()]
        col = COLORS[mod]
        if mod in ('A', 'B'):
            for i in range(0, len(pts) - 1, 2):
                d.line([pts[i], pts[min(i + 1, len(pts) - 1)]], fill=col, width=4)
        else:
            d.line(pts, fill=col, width=4 if mod == 'C' else 6)
    # energy
    y0c, y1c = 1280, 1760
    _axis(d, x0, y0c, x1, y1c, 0, xmax, 0, 22, 4, 5, '沿路径距离 / m', '剩余能量 e / m')
    d.line([x0, y1c - 20.39 / 22.0 * (y1c - y0c), x1, y1c - 20.39 / 22.0 * (y1c - y0c)],
           fill=(170, 170, 170), width=2)
    write_text(d, (x1 - 10, y1c - 20.39 / 22.0 * (y1c - y0c) - 10), 'E_max=20.39 m（Vmax=20 m/s）',
               23, (110, 110, 110), 'rb')
    for mod, mk in [('B', 'B_phi25'), ('C', 'C_phi25'), ('D', 'D_phi25')]:
        q = p[p['model'] == mk].sort_values('step')
        pts = [(x0 + float(r.dist) / xmax * (x1 - x0),
                y1c - float(r.energy) / 22.0 * (y1c - y0c)) for r in q.itertuples()]
        col = COLORS[mod]
        if mod == 'B':
            for i in range(0, len(pts) - 1, 2):
                d.line([pts[i], pts[min(i + 1, len(pts) - 1)]], fill=col, width=4)
        elif mod == 'C':
            d.line(pts, fill=col, width=4)
        else:
            d.line(pts, fill=col, width=6)
    write_text(d, (x1 - 10, y1c - 55), 'A 无能量状态（固定行程模型）', 24, (100, 100, 100), 'rb')
    write_text(d, (60, H - 60),
               '注：D 从 341.6 m 沿陡坡直到 14.7° 坡脚（累计 487.3 m），进入 ≤15° 缓坡后延伸 72.4 m；能量先受 Vmax 上限约束，坡折后下降。'
               , 23, (100, 100, 100))
    pth = FIG / 'v2_04_case_profiles.png'
    img.save(pth)
    print('saved', pth)
    return pth


# ---------------------------------------------------------------------------
def fig_sensitivity():
    mot = pd.read_csv(OUT / 'v2_motion_sensitivity.csv')
    # 只展示与基准差异可读的项 + 所有类别；按 E_total 差值排序
    mot = mot.copy()
    baseE = float(pd.read_csv(OUT / 'v2_final_rank.csv')['E_ha'].sum())
    mot['dE'] = mot['E_total_ha'] - baseE
    mot = mot.sort_values('dE')
    W, H = 2200, 1350
    img = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(img)
    write_text(d, (60, 30), 'v2 D_φ25 主模型的 OAT 参数敏感性', 48)
    write_text(d, (64, 95), '基准 e0=0、Vmax=20 m/s、x=4、persistence=proportional、p_min=.02、topk=4、up_eps=.02、break_loss=0；仅改一项。',
               25, (95, 95, 95))
    x0, x1 = 560, W - 300
    y0, y1 = 190, H - 180
    vals = mot['dE'].to_numpy(); vmax = max(abs(vals.min()), abs(vals.max())) * 1.15
    bx0 = (x0 + x1) / 2
    d.line([bx0, y0, bx0, y1], fill=INK, width=2)
    n = len(mot); rh = (y1 - y0) / max(n, 1)
    for i, r in enumerate(mot.itertuples()):
        yy = y0 + (i + 0.5) * rh
        v = float(r.dE)
        if v >= 0:
            d.rectangle([bx0, yy - rh * 0.32, bx0 + v / vmax * (x1 - bx0), yy + rh * 0.32],
                        fill=(188, 72, 62))
        else:
            d.rectangle([bx0 + v / vmax * (x1 - bx0), yy - rh * 0.32, bx0, yy + rh * 0.32],
                        fill=(55, 105, 158))
        write_text(d, (x0 - 20, yy), f'{r.category}: {r.variant}', 22, INK, 'rm')
        write_text(d, (bx0 + v / vmax * (x1 - bx0) + (12 if v >= 0 else -12), yy),
                   f'{v:+.2f} ha', 21, (70, 70, 70), 'lm' if v >= 0 else 'rm')
    for t in np.linspace(-vmax, vmax, 5):
        px = bx0 + t / vmax * (x1 - bx0)
        write_text(d, (px, y1 + 22), f'{t:+.0f}', 22, (80, 80, 80), 'mt')
    write_text(d, ((x0 + x1) / 2, y1 + 60), '相对基准的建成区暴露面积变化 ΔE / ha', 27, INK, 'mt')
    write_text(d, (60, H - 50), '基准总暴露约 5.76 ha。e0、Vmax、persistence 是主要影响项；x、p_min、topk、up_eps、break_loss 在测试档位下影响很小。',
               23, (100, 100, 100))
    p = FIG / 'v2_05_motion_sensitivity.png'
    img.save(p)
    print('saved', p)
    return p


def fig_priority_map():
    """最终主方案（D_phi25、S_COMBO_MUL、R=S_n·E_n）的优先区与 GNSS 初选点。"""
    fr = pd.read_csv(OUT / 'v2_final_rank.csv').sort_values('priority_rank')
    gnss = pd.read_csv(OUT / 'gnss_v2.csv')
    units = np.load(NPY / 'units.npy').astype('int32')
    dem = np.load(NPY / 'dem.npy').astype('float64')
    hill = np.load(NPY / 'hillshd.npy').astype('float64')
    wc = np.load(NPY / 'wc.npy').astype('int32')
    meta = json.loads((NPY / 'meta.json').read_text(encoding='utf-8'))
    c = md.Canvas(meta, width=2000, ss=2, margins=(70, 110, 40, 70))
    # hillshade + hypsometric tint
    hs = np.where(hill < -9000, 1.0, hill / 255.0)
    hyp = md.ramp([(0.00, (190, 214, 180)), (0.20, (225, 219, 165)), (0.45, (228, 196, 149)),
                   (0.70, (186, 144, 112)), (1.0, (210, 185, 170))], 0, 580)(dem).astype(float)
    shade = 0.60 + 0.40 * np.clip(hs, 0, 1)
    rgb = np.clip(hyp * shade[..., None], 0, 255).astype(np.uint8)
    c.add_raster(dem, rgb, 255)
    # water
    w = np.where(wc == 80, 1.0, -9999.0).astype('float32')
    c.add_raster(w, md.solid(w, (155, 198, 226)), 150)
    # classes by R
    cls = np.zeros(440, dtype='int32')
    for _, r in fr.iterrows():
        rr = float(r['R'])
        if rr <= 0:
            k = 0
        elif rr <= 0.05:
            k = 1
        elif rr <= 0.15:
            k = 2
        elif rr <= 0.30:
            k = 3
        else:
            k = 4
        cls[int(r['uid'])] = k
    cls[0] = 0
    arr = cls[units].astype('int32')
    colmap = {1: (247, 231, 158), 2: (244, 194, 107), 3: (229, 139, 65), 4: (187, 51, 46)}
    cmap = md.lut(colmap, default=(255, 255, 255))
    c.add_raster(arr, cmap(arr), 195)
    # all unit edges
    u = units
    edge = np.zeros(u.shape, dtype=bool)
    edge[1:, :] |= (u[1:, :] != u[:-1, :]) & (u[1:, :] > 0)
    edge[:-1, :] |= (u[1:, :] != u[:-1, :]) & (u[:-1, :] > 0)
    edge[:, 1:] |= (u[:, 1:] != u[:, :-1]) & (u[:, 1:] > 0)
    edge[:, :-1] |= (u[:, 1:] != u[:, :-1]) & (u[:, :-1] > 0)
    ea = np.where(edge, 1.0, -9999.0).astype('float32')
    c.add_raster(ea, md.solid(ea, (90, 90, 90)), 130)
    # top5 polygon outlines
    top = fr.head(5)
    topu = set(top['uid'].astype(int).tolist())
    up = json.loads((BASE / 'data' / 'out' / 'vec' / 'units_poly.json').read_text(encoding='utf-8'))
    rings = []
    for f in up['features']:
        if int(f['props'].get('uid', -1)) in topu:
            rings.extend(f['geom'])
    c.add_polys(rings, fill=None, edge=(20, 20, 20), width=1.8)
    # label top5 at unit centroids
    label_offset = {274: (420.0, 0.0), 275: (-560.0, 0.0), 353: (-330.0, 140.0)}
    for i, r in enumerate(top.itertuples(), 1):
        uid = int(r.uid)
        rr, cc = np.where(units == uid)
        row, col = float(rr.mean()), float(cc.mean())
        x = meta['xmin'] + (col + 0.5) * meta['cell']
        y = meta['ymax'] - (row + 0.5) * meta['cell']
        dx, dy = label_offset.get(uid, (0.0, 0.0))
        if dx or dy:
            c.draw.line([c.px(x, y), c.px(x + dx, y + dy)], fill=(35, 35, 35), width=2)
        c.draw.text(c.px(x + dx, y + dy), f'{i}  U{uid}', font=md.font(int(22 * c.ss)),
                    fill=(255, 255, 255), anchor='mm', stroke_width=4, stroke_fill=(30, 30, 30))
    # GNSS candidate points
    gpts = list(zip(gnss['x'].astype(float), gnss['y'].astype(float)))
    c.add_points(gpts, r=10, fill=(20, 210, 235), edge=(10, 40, 55), width=1.2)
    c.frame(tick_km=1)
    c.scalebar(1000)
    c.north()
    c.title('v2 最终相对监测优先指数 R = S_n × E_n（D_phi25）',
            '相对指数，不是发生概率或期望损失；底图：高程＋晕渲；R>0 的坡体 23 个，前五高亮。')
    c.legend([
        ('R>0.30（2 个）', 'fill', colmap[4]),
        ('0.15<R≤0.30（5 个）', 'fill', colmap[3]),
        ('0.05<R≤0.15（6 个）', 'fill', colmap[2]),
        ('0<R≤0.05（10 个）', 'fill', colmap[1]),
        ('前五优先坡体', 'line', (20, 20, 20)),
        ('GNSS 初选点（13）', 'point', (20, 210, 235)),
    ], title='图例（R=0 的 416 个单元不着色）', size=14)
    p = FIG / 'v2_06_priority_map.png'
    c.save(str(p))
    print('saved', p)
    return p


def main():
    fig_weights()
    fig_metrics()
    fig_paths()
    fig_profiles()
    fig_sensitivity()
    fig_priority_map()


if __name__ == '__main__':
    main()

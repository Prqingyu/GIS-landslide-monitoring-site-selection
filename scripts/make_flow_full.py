# -*- coding: utf-8 -*-
"""生成全流程技术路线图（Pillow 绘制，供计划书使用）。
输出 figs/fig_flow_full.png，2400×1920 px；字号按 15.5 cm 排版可读设计。
"""
import os
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'figs', 'fig_flow_full.png')

W, H = 2400, 1920
FONT_DIR = r'C:\Windows\Fonts'
F_BOLD = lambda s: ImageFont.truetype(os.path.join(FONT_DIR, 'msyhbd.ttc'), s)
F_REG = lambda s: ImageFont.truetype(os.path.join(FONT_DIR, 'msyh.ttc'), s)

INK = (30, 41, 59)
MUTED = (71, 85, 105)
ARROW = (100, 116, 139)

C = {
    'data': ((220, 231, 242), (71, 107, 142), (36, 64, 90)),
    'prep': ((232, 234, 238), (107, 114, 128), (55, 65, 81)),
    'factor': ((226, 240, 232), (62, 125, 92), (34, 84, 60)),
    'unit': ((224, 240, 238), (47, 127, 121), (24, 78, 74)),
    's': ((251, 240, 220), (181, 122, 30), (110, 72, 15)),
    'e': ((251, 228, 225), (180, 74, 69), (110, 40, 37)),
    'p': ((234, 230, 245), (91, 75, 155), (55, 43, 99)),
    'g': ((225, 235, 245), (46, 109, 164), (28, 66, 100)),
    'out': ((247, 239, 216), (138, 109, 31), (82, 62, 16)),
}

img = Image.new('RGB', (W, H), (255, 255, 255))
draw = ImageDraw.Draw(img)


def shadow(box, radius=22, offset=(8, 9), alpha=26):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    x1, y1, x2, y2 = box
    od.rounded_rectangle((x1 + offset[0], y1 + offset[1], x2 + offset[0], y2 + offset[1]),
                         radius=radius, fill=(15, 23, 42, alpha))
    img.paste(Image.alpha_composite(img.convert('RGBA'), ov).convert('RGB'), (0, 0))


def box(box, stage, radius=22, width=4):
    fill, border, _ = C[stage]
    shadow(box, radius)
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=border, width=width)


def title_at(x, y, text, stage, size=46):
    _, _, dark = C[stage]
    draw.text((x, y), text, font=F_BOLD(size), fill=dark)


def multi(cx, cy, lines, fonts, fills, spacing=8):
    heights, widths = [], []
    for ln, f in zip(lines, fonts):
        bb = draw.textbbox((0, 0), ln, font=f)
        widths.append(bb[2] - bb[0])
        heights.append(bb[3] - bb[1])
    total = sum(heights) + spacing * (len(lines) - 1)
    y = cy - total / 2.0
    for ln, f, fill, hh in zip(lines, fonts, fills, heights):
        bb = draw.textbbox((0, 0), ln, font=f)
        w = bb[2] - bb[0]
        draw.text((cx - w / 2.0, y - bb[1]), ln, font=f, fill=fill)
        y += hh + spacing


def chip(b, stage, title, sub=None, t_size=52, s_size=34):
    box(b, stage, radius=18)
    _, _, dark = C[stage]
    x1, y1, x2, y2 = b
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    if sub:
        multi(cx, cy - 18, [title], [F_BOLD(t_size)], [dark])
        if isinstance(sub, str):
            sub = [sub]
        multi(cx, cy + 40, sub, [F_REG(s_size)] * len(sub), [MUTED] * len(sub), spacing=2)
    else:
        multi(cx, cy, [title], [F_BOLD(t_size)], [dark])


def arrow(points, color=ARROW, width=7, head=24):
    draw.line(points, fill=color, width=width, joint='curve')
    (x1, y1), (x2, y2) = points[-2], points[-1]
    import math
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    p1 = (x2, y2)
    p2 = (x2 - ux * head + px * head * 0.55, y2 - uy * head + py * head * 0.55)
    p3 = (x2 - ux * head - px * head * 0.55, y2 - uy * head - py * head * 0.55)
    draw.polygon([p1, p2, p3], fill=color)


def badge(cx, cy, num, stage):
    _, border, _ = C[stage]
    draw.ellipse((cx - 24, cy - 24, cx + 24, cy + 24), fill=border)
    bb = draw.textbbox((0, 0), str(num), font=F_BOLD(28))
    draw.text((cx - (bb[2] - bb[0]) / 2, cy - (bb[3] - bb[1]) / 2 - bb[1]), str(num),
              font=F_BOLD(28), fill=(255, 255, 255))


# ---------- 1 数据 ----------
d1 = (240, 80, 1080, 240)
d2 = (1200, 80, 2040, 240)
box(d1, 'data')
box(d2, 'data')
badge(278, 130, 1, 'data')
multi(660, 145, [u'DEM 地形'], [F_BOLD(56)], [C['data'][2]])
multi(660, 205, [u'GLO-30 · 30 m'], [F_REG(38)], [MUTED])
multi(1620, 145, [u'地表覆盖'], [F_BOLD(56)], [C['data'][2]])
multi(1620, 205, [u'WorldCover · 10 m'], [F_REG(38)], [MUTED])

prep = (240, 300, 2040, 450)
box(prep, 'prep')
badge(278, 344, 2, 'prep')
multi(1140, 366, [u'预处理'], [F_BOLD(48)], [C['prep'][2]])
multi(1140, 414, [u'投影 CGCS2000 3度带38带 · 裁切 · 重采样30 m · 捕捉栅格对齐'], [F_REG(34)], [MUTED])

arrow([(660, 240), (660, 300)])
arrow([(1620, 240), (1620, 300)])

# ---------- 3 因子 / 4 单元 ----------
fp = (180, 500, 1080, 980)
box(fp, 'factor', radius=26, width=4)
badge(226, 552, 3, 'factor')
title_at(262, 528, u'地形与水文因子', 'factor', 50)

xs = [215, 500, 785]
ys = [620, 800]
names = [u'坡度', u'起伏度', u'陡坡比例', u'TWI', u'剖面曲率', u'地表覆盖']
for i, nm in enumerate(names):
    x, y = xs[i % 3], ys[i // 3]
    chip((x, y, x + 250, y + 150), 'factor', nm, t_size=54)

up = (1140, 500, 2220, 980)
box(up, 'unit', radius=26, width=4)
badge(1186, 552, 4, 'unit')
title_at(1222, 528, u'坡体单元', 'unit', 50)

u1 = (1170, 620, 1590, 770)
u2 = (1170, 800, 1590, 950)
it = (1660, 620, 2150, 770)
mg = (1660, 800, 2150, 950)
chip(u1, 'unit', u'正地形流域', t_size=48)
chip(u2, 'unit', u'反地形流域', t_size=48)
chip(it, 'unit', u'两套流域相交', t_size=48)
chip(mg, 'unit', u'439 个坡体单元', t_size=44)

arrow([(1590, 695), (1660, 695)])
arrow([(1590, 875), (1625, 875), (1625, 695), (1660, 695)])
arrow([(1905, 770), (1905, 800)])

arrow([(660, 430), (660, 500)])
arrow([(1620, 430), (1620, 500)])

# ---------- 5 易发性 ----------
s_box = (560, 1040, 1840, 1180)
box(s_box, 's', radius=24)
badge(602, 1090, 5, 's')
multi(1200, 1085, [u'易发性 S'], [F_BOLD(56)], [C['s'][2]])
multi(1200, 1138, [u'六因子分级（0–1）× 权重，分区统计到单元 ×100'], [F_REG(38)], [MUTED])

arrow([(630, 980), (630, 1040)])
arrow([(1905, 950), (1905, 1000), (1680, 1000), (1680, 1040)])

# ---------- 6 暴露 ----------
e_box = (560, 1240, 1840, 1465)
box(e_box, 'e', radius=24)
badge(590, 1290, 6, 'e')
multi(712, 1288, [u'暴露 E'], [F_BOLD(52)], [C['e'][2]])
multi(700, 1340, [u'坡下建成区'], [F_REG(32)], [MUTED])

es = [
    (u'源格', [u'25° 以上']),
    (u'D8 下溯', [u'300–800 m']),
    (u'建成区', [u'面积统计']),
    (u'来源均分', [u'避免重复']),
]
ex = [930, 1155, 1380, 1605]
for (t, ss), x in zip(es, ex):
    chip((x, 1310, x + 210, 1440), 'e', t, ss, t_size=38, s_size=28)

arrow([(1200, 1180), (1200, 1240)])

# ---------- 7 排序 / 8 GNSS ----------
p_box = (240, 1510, 1120, 1665)
box(p_box, 'p', radius=24)
badge(282, 1560, 7, 'p')
multi(680, 1550, [u'综合排序 P'], [F_BOLD(50)], [C['p'][2]])
multi(680, 1600, [u'P = w·S +（1−w）·E'], [F_REG(38)], [MUTED])
multi(680, 1638, [u'w = 0.5，另试 0.3 / 0.7'], [F_REG(30)], [MUTED])

g_box = (1200, 1510, 2160, 1665)
box(g_box, 'g', radius=24)
badge(1242, 1560, 8, 'g')
multi(1680, 1550, [u'GNSS 候选点'], [F_BOLD(50)], [C['g'][2]])
multi(1680, 1600, [u'坡度 10°–28° · 遮挡角'], [F_REG(36)], [MUTED])
multi(1680, 1638, [u'前五坡体上 / 中 / 下三部位'], [F_REG(30)], [MUTED])

arrow([(820, 1450), (820, 1510)])
arrow([(1600, 1450), (1600, 1510)])
arrow([(1120, 1585), (1200, 1585)])

# ---------- 9 成果 ----------
o_box = (240, 1730, 2160, 1870)
box(o_box, 'out', radius=26)
badge(282, 1782, 9, 'out')
multi(420, 1780, [u'成果'], [F_BOLD(52)], [C['out'][2]])
multi(1420, 1772, [u'439 个坡体的优先级清单 · 前五优先区'], [F_REG(40)], [MUTED])
multi(1420, 1826, [u'15 个 GNSS 候选点（遮挡角 8.5°–32.1°）'], [F_REG(40)], [MUTED])

arrow([(680, 1665), (680, 1730)])
arrow([(1680, 1665), (1680, 1730)])

img.save(OUT)
print('saved', OUT.encode('mbcs') if os.name == 'nt' else OUT, os.path.getsize(OUT))

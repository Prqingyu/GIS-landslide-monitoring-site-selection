# -*- coding: utf-8 -*-
"""图表：排序稳定性条形图 + S–E 散点（单幅双面板，字号按 15 cm 排版设计）。"""
import csv
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapdraw as md

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, 'data', 'out')
FIG = os.path.join(BASE, 'figs')

rows = list(csv.DictReader(open(os.path.join(OUT, 'rank.csv'))))
rows.sort(key=lambda r: -float(r['P']))
F = lambda r, k: float(r[k])

INK = (35, 35, 35)
GRID = (215, 215, 215)
TOPCOL = (200, 40, 40)
MIDCOL = (225, 140, 90)


def chart_stability(width=1500, height=950):
    img = Image.new('RGB', (width, height), 'white')
    d = ImageDraw.Draw(img)
    f_t = md.font(30)
    f_l = md.font(22)
    f_s = md.font(20)
    f_b = md.font(16)

    top = rows[:8]
    x0, y0, x1, y1 = 210, 120, 800, height - 100
    d.text((30, 24), 'A  前 8 个坡体的综合分 P', font=f_t, fill=INK)
    pmax = max(F(r, 'P') for r in top) * 1.18
    n = len(top)
    bh = (y1 - y0) / float(n) * 0.6
    for i, r in enumerate(top):
        cy = y0 + (y1 - y0) * (i + 0.5) / n
        w = (F(r, 'P') / pmax) * (x1 - x0 - 70)
        col = TOPCOL if int(r['top5freq']) >= 6 else MIDCOL
        d.rectangle([x0, cy - bh / 2, x0 + w, cy + bh / 2], fill=col)
        d.text((x0 - 10, cy), 'U' + r['uid'], font=f_s, fill=INK, anchor='rm')
        d.text((x0 + w + 8, cy), '%.3f' % F(r, 'P'), font=f_s, fill=INK, anchor='lm')
        if w > 120:
            d.text((x0 + 6, cy), 'S=%.0f E=%.1f ha' % (F(r, 'S'), F(r, 'E2')), font=f_b,
                   fill=(255, 255, 255), anchor='lm')
    d.line([x0, y0 - 8, x0, y1 + 8], fill=INK, width=2)
    d.line([x0, y1 + 8, x1, y1 + 8], fill=INK, width=2)
    for k in range(0, 4):
        v = pmax * k / 3.0
        x = x0 + (v / pmax) * (x1 - x0 - 70)
        d.line([x, y0 - 8, x, y1 + 8], fill=GRID, width=1)
        d.text((x, y1 + 18), '%.2f' % v, font=f_s, fill=INK, anchor='mt')
    d.text(((x0 + x1) / 2.0, y1 + 56), 'P = 0.5·S_norm + 0.5·E_norm', font=f_l, fill=INK,
           anchor='mt')

    bx0, by0, bx1, by1 = 1010, 120, width - 40, height - 100
    d.text((890, 24), 'B  S 与 E 的关系', font=f_t, fill=INK)
    smax = max(F(r, 'S') for r in rows) * 1.1
    emax = max(F(r, 'E2') for r in rows) * 1.1
    for r in rows:
        px = bx0 + (F(r, 'S') / smax) * (bx1 - bx0)
        py = by1 - (F(r, 'E2') / emax) * (by1 - by0)
        top5 = int(r['top5freq']) >= 6
        rr = 8 if top5 else 4
        d.ellipse([px - rr, py - rr, px + rr, py + rr],
                  fill=TOPCOL if top5 else (180, 180, 180))
    for r in rows[:5]:
        px = bx0 + (F(r, 'S') / smax) * (bx1 - bx0)
        py = by1 - (F(r, 'E2') / emax) * (by1 - by0)
        d.text((px + 10, py - 12), 'U' + r['uid'], font=md.font(18), fill=(120, 0, 0))
    d.line([bx0, by1, bx1, by1], fill=INK, width=2)
    d.line([bx0, by0, bx0, by1], fill=INK, width=2)
    for k in range(0, 4):
        v = smax * k / 3.0
        x = bx0 + (v / smax) * (bx1 - bx0)
        d.text((x, by1 + 18), '%.0f' % v, font=f_s, fill=INK, anchor='mt')
    for k in range(0, 4):
        v = emax * k / 3.0
        y = by1 - (v / emax) * (by1 - by0)
        d.text((bx0 - 10, y), '%.1f' % v, font=f_s, fill=INK, anchor='rm')
    d.text(((bx0 + bx1) / 2.0, by1 + 56), '易发性 S', font=f_l, fill=INK, anchor='mt')
    d.text((bx0 - 48, (by0 + by1) / 2.0), '暴露 E/ha', font=md.font(19), fill=INK, anchor='mm')
    return img.save(os.path.join(FIG, 'fig6_rank.png'))


if __name__ == '__main__':
    print(chart_stability())

# -*- coding: utf-8 -*-
"""图表：排序稳定性条形图、S–E 散点图、方法流程图（两行蛇形）。"""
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


def chart_stability(width=2300, height=1200):
    img = Image.new('RGB', (width, height), 'white')
    d = ImageDraw.Draw(img)
    f_t = md.font(46)
    f_l = md.font(30)
    f_s = md.font(26)
    f_b = md.font(22)

    top = rows[:12]
    x0, y0, x1, y1 = 300, 170, 1140, height - 130
    d.text((60, 40), 'A  前 12 个坡体的综合分 P', font=f_t, fill=INK)
    pmax = max(F(r, 'P') for r in top) * 1.15
    n = len(top)
    bh = (y1 - y0) / float(n) * 0.62
    for i, r in enumerate(top):
        cy = y0 + (y1 - y0) * (i + 0.5) / n
        w = (F(r, 'P') / pmax) * (x1 - x0 - 90)
        col = TOPCOL if int(r['top5freq']) >= 6 else MIDCOL
        d.rectangle([x0, cy - bh / 2, x0 + w, cy + bh / 2], fill=col)
        d.text((x0 - 14, cy), 'U' + r['uid'], font=f_s, fill=INK, anchor='rm')
        d.text((x0 + w + 12, cy), '%.3f' % F(r, 'P'), font=f_s, fill=INK, anchor='lm')
        d.text((x0 + 8, cy), 'S=%.0f  E=%.1f ha' % (F(r, 'S'), F(r, 'E2')), font=f_b,
               fill=(255, 255, 255), anchor='lm')
    d.line([x0, y0 - 10, x0, y1 + 10], fill=INK, width=2)
    d.line([x0, y1 + 10, x1, y1 + 10], fill=INK, width=2)
    for k in range(0, 5):
        v = pmax * k / 4.0
        x = x0 + (v / pmax) * (x1 - x0 - 90)
        d.line([x, y0 - 10, x, y1 + 10], fill=GRID, width=1)
        d.text((x, y1 + 24), '%.2f' % v, font=f_s, fill=INK, anchor='mt')
    d.text(((x0 + x1) / 2.0, y1 + 74), 'P = 0.5·S_norm + 0.5·E_norm（情景 S2）',
           font=f_l, fill=INK, anchor='mt')

    bx0, by0, bx1, by1 = 1540, 170, width - 140, height - 130
    d.text((1420, 40), 'B  易发性 S 与坡下暴露 E', font=f_t, fill=INK)
    smax = max(F(r, 'S') for r in rows) * 1.1
    emax = max(F(r, 'E2') for r in rows) * 1.1
    for r in rows:
        px = bx0 + (F(r, 'S') / smax) * (bx1 - bx0)
        py = by1 - (F(r, 'E2') / emax) * (by1 - by0)
        top5 = int(r['top5freq']) >= 6
        rr = 11 if top5 else 6
        d.ellipse([px - rr, py - rr, px + rr, py + rr],
                  fill=TOPCOL if top5 else (180, 180, 180))
    for r in rows[:5]:
        px = bx0 + (F(r, 'S') / smax) * (bx1 - bx0)
        py = by1 - (F(r, 'E2') / emax) * (by1 - by0)
        d.text((px + 16, py - 18), 'U' + r['uid'], font=f_s, fill=(120, 0, 0))
    d.line([bx0, by1, bx1, by1], fill=INK, width=2)
    d.line([bx0, by0, bx0, by1], fill=INK, width=2)
    for k in range(0, 6):
        v = smax * k / 5.0
        x = bx0 + (v / smax) * (bx1 - bx0)
        d.text((x, by1 + 24), '%.0f' % v, font=f_s, fill=INK, anchor='mt')
    for k in range(0, 6):
        v = emax * k / 5.0
        y = by1 - (v / emax) * (by1 - by0)
        d.text((bx0 - 14, y), '%.1f' % v, font=f_s, fill=INK, anchor='rm')
    d.text(((bx0 + bx1) / 2.0, by1 + 74), '易发性 S', font=f_l, fill=INK, anchor='mt')
    d.text((bx0 - 90, (by0 + by1) / 2.0), '暴露 E / ha', font=f_l, fill=INK, anchor='mm')
    return img.save(os.path.join(FIG, 'fig6_rank.png'))


def chart_flow(width=1500, height=760):
    img = Image.new('RGB', (width, height), 'white')
    d = ImageDraw.Draw(img)
    f = md.font(30)
    fsmall = md.font(21)
    boxes = [
        ('数据准备', 'DEM / WorldCover\n投影·裁切·30 m'),
        ('地形因子', '坡度·曲率·起伏度\nTWI'),
        ('坡体单元', '正/反地形子流域取交\n合并·筛选'),
        ('易发性 S', '重分类 + 加权叠加\n单元均值'),
        ('下坡追溯', 'D8 流向\n500 m / 150 m'),
        ('暴露 E', '与建成区相交\n按来源分摊'),
        ('综合排序', '归一化加权\n多情景敏感性'),
        ('GNSS 选址', '上/中/下部位\n遮挡角·坡度'),
    ]
    bw, bh = 300, 150
    gapx = (width - 80 - bw * 4) / 3.0
    gapy = 150
    for i, (t, s) in enumerate(boxes):
        if i < 4:
            r, c = 0, i
        else:
            r, c = 1, 3 - (i - 4)
        x = 40 + c * (bw + gapx)
        y = 40 + r * (bh + gapy)
        d.rounded_rectangle([x, y, x + bw, y + bh], radius=16, fill=(233, 241, 250),
                            outline=(70, 110, 160), width=3)
        d.text((x + bw / 2, y + 40), t, font=f, fill=(20, 40, 70), anchor='mm')
        d.text((x + bw / 2, y + 100), s, font=fsmall, fill=(55, 55, 55), anchor='mm',
               align='center')
        if i < 3:
            ax = x + bw + 6
            ay = y + bh / 2
            d.line([ax, ay, ax + gapx - 14, ay], fill=(70, 110, 160), width=4)
            d.polygon([(ax + gapx - 4, ay), (ax + gapx - 20, ay - 10), (ax + gapx - 20, ay + 10)],
                      fill=(70, 110, 160))
        if 4 <= i <= 6:
            ax = x - 6
            ay = y + bh / 2
            d.line([ax, ay, ax - gapx + 14, ay], fill=(70, 110, 160), width=4)
            d.polygon([(ax - gapx + 4, ay), (ax - gapx + 20, ay - 10), (ax - gapx + 20, ay + 10)],
                      fill=(70, 110, 160))
    # 第 4 格 -> 第 5 格（向下）
    x4 = 40 + 3 * (bw + gapx) + bw / 2
    y4 = 40 + bh
    y5 = 40 + bh + gapy
    d.line([x4, y4, x4, y5 - 14], fill=(70, 110, 160), width=4)
    d.polygon([(x4, y5 - 4), (x4 - 10, y5 - 22), (x4 + 10, y5 - 22)], fill=(70, 110, 160))
    d.text((width / 2.0, 40 + 2 * bh + gapy + 26), '参数与权重调整后回到易发性、下坡追溯步骤重算',
           font=fsmall, fill=(110, 110, 110), anchor='mt')
    return img.save(os.path.join(FIG, 'fig7_flow.png'))


if __name__ == '__main__':
    print(chart_stability())
    print(chart_flow())

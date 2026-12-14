# -*- coding: utf-8 -*-
"""轻量制图：用 Pillow 把 ArcGIS 导出的栅格/矢量画成专题图（本机无 matplotlib）。"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = [r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\simhei.ttf',
         r'C:\Windows\Fonts\simsun.ttc']
ZONE_OFFSET = 38000000.0  # 3 度带 38 带的带号前缀，制图时省略


def font(size):
    for p in FONTS:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def ramp(stops, vmin, vmax):
    pos = np.array([s[0] for s in stops], float)
    cols = np.array([s[1] for s in stops], float)

    def f(arr):
        v = (np.clip(arr, vmin, vmax) - vmin) / (vmax - vmin)
        out = np.zeros(arr.shape + (3,), np.uint8)
        for k in range(3):
            out[..., k] = np.interp(v, pos, cols[:, k]).astype(np.uint8)
        return out
    return f


def lut(mapping, default=(255, 255, 255)):
    def f(arr):
        out = np.zeros(arr.shape + (3,), np.uint8)
        out[:] = default
        a = arr.astype(np.int32)
        for k, c in mapping.items():
            out[a == k] = c
        return out
    return f


def solid(arr, color):
    return np.broadcast_to(np.array(color, np.uint8), arr.shape + (3,)).copy()


class Canvas(object):
    def __init__(self, meta, width=2200, ss=2, margins=(66, 34, 34, 62), bg='white'):
        self.meta = meta
        self.ss = ss
        self.xmin, self.xmax = meta['xmin'], meta['xmax']
        self.ymin, self.ymax = meta['ymin'], meta['ymax']
        self.scale = float(width) / (self.xmax - self.xmin)
        self.mw = int(width)
        self.mh = int(round((self.ymax - self.ymin) * self.scale))
        self.ml, self.mt, self.mr, self.mb = margins
        self.W = self.mw + self.ml + self.mr
        self.H = self.mh + self.mt + self.mb
        self.img = Image.new('RGB', (self.W * ss, self.H * ss), bg)
        self.draw = ImageDraw.Draw(self.img)

    # ---------- 坐标 ----------
    def px(self, x, y):
        return (self.ml * self.ss + (x - self.xmin) * self.scale * self.ss,
                self.mt * self.ss + (self.ymax - y) * self.scale * self.ss)

    def m2px(self, d):
        return d * self.scale * self.ss

    def map_box(self):
        return (self.ml * self.ss, self.mt * self.ss,
                (self.ml + self.mw) * self.ss, (self.mt + self.mh) * self.ss)

    # ---------- 图层 ----------
    def add_raster(self, arr, rgb, alpha=255):
        a = np.asarray(arr, dtype=np.float32)
        mask = (a > -9000) & np.isfinite(a)
        im = Image.fromarray(np.ascontiguousarray(rgb)).convert('RGBA')
        if im.size != (arr.shape[1], arr.shape[0]):
            im = im.resize((arr.shape[1], arr.shape[0]))
        al = np.where(mask, alpha, 0).astype(np.uint8)
        im.putalpha(Image.fromarray(al))
        im = im.resize((self.mw * self.ss, self.mh * self.ss), Image.NEAREST)
        self.img.paste(im, (self.ml * self.ss, self.mt * self.ss), im)

    def add_polys(self, rings, fill=None, edge=None, width=1.0, alpha=255):
        w = max(1, int(round(width * self.ss)))
        if alpha >= 255:
            draw = self.draw
        else:
            layer = Image.new('RGBA', self.img.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(layer)
            fill = tuple(list(fill[:3]) + [alpha]) if fill else None
        for ring in rings:
            if len(ring) < 3:
                continue
            pts = [self.px(x, y) for x, y in ring]
            if fill is not None:
                draw.polygon(pts, fill=fill)
            if edge is not None:
                draw.line(pts + [pts[0]], fill=edge, width=w, joint='curve')
        if alpha < 255:
            self.img = Image.alpha_composite(self.img.convert('RGBA'), layer).convert('RGB')
            self.draw = ImageDraw.Draw(self.img)

    def add_lines(self, lines, color, width=1.0):
        w = max(1, int(round(width * self.ss)))
        for ln in lines:
            if len(ln) < 2:
                continue
            self.draw.line([self.px(x, y) for x, y in ln], fill=color, width=w, joint='curve')

    def add_points(self, pts, r=6, fill=(200, 0, 0), edge=(255, 255, 255), width=1.5):
        for x, y in pts:
            cx, cy = self.px(x, y)
            rr = r * self.ss / 2.0
            self.draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=fill, outline=edge,
                              width=max(1, int(width * self.ss)))

    def text(self, x, y, s, size=15, color=(30, 30, 30), anchor='lt'):
        self.draw.text(self.px(x, y), s, font=font(int(size * self.ss)), fill=color, anchor=anchor)

    # ---------- 图廓 ----------
    def frame(self, tick_km=1, color=(60, 60, 60), width=1.2):
        d = self.draw
        x0, y0, x1, y1 = self.map_box()
        d.rectangle([x0, y0, x1, y1], outline=color, width=max(1, int(width * self.ss)))
        f = font(int(14 * self.ss))
        step = tick_km * 1000.0
        for x in np.arange(np.ceil(self.xmin / step) * step, self.xmax, step):
            cx, _ = self.px(x, self.ymin)
            d.line([cx, y1, cx, y1 + 6 * self.ss], fill=color, width=max(1, int(self.ss)))
            d.text((cx, y1 + 8 * self.ss), '%.0f' % ((x - ZONE_OFFSET) / 1000.0),
                   font=f, fill=color, anchor='mt')
        for y in np.arange(np.ceil(self.ymin / step) * step, self.ymax, step):
            _, cy = self.px(self.xmin, y)
            d.line([x0 - 6 * self.ss, cy, x0, cy], fill=color, width=max(1, int(self.ss)))
            d.text((x0 - 9 * self.ss, cy), '%.0f' % (y / 1000.0), font=f, fill=color, anchor='rm')
        d.text(((x0 + x1) / 2.0, y1 + 30 * self.ss), 'X / km（带号 38 省略）',
               font=font(int(13 * self.ss)), fill=color, anchor='mt')
        d.text((x0, y0 - 10 * self.ss), 'Y / km', font=font(int(13 * self.ss)),
               fill=color, anchor='lb')

    # ---------- 整饰 ----------
    def scalebar(self, length_m=1000, color=(40, 40, 40)):
        d = self.draw
        L = self.m2px(length_m)
        x = self.ml * self.ss + 24 * self.ss
        y = (self.mt + self.mh) * self.ss - 40 * self.ss
        h = 6 * self.ss
        d.rectangle([x, y, x + L, y + h], fill=color)
        d.rectangle([x, y, x + L / 2, y + h], fill=(255, 255, 255), outline=color)
        f = font(int(13 * self.ss))
        for frac, lab, anc in ((0, '0', 'mb'), (0.5, '%.0f' % (length_m / 2000.0), 'mb'),
                               (1, '%.1f km' % (length_m / 1000.0), 'rb')):
            d.text((x + L * frac, y - 4 * self.ss), lab, font=f, fill=color, anchor=anc)

    def north(self, color=(40, 40, 40)):
        d = self.draw
        cx = (self.ml + self.mw) * self.ss - 55 * self.ss
        cy = self.mt * self.ss + 50 * self.ss
        s = 22 * self.ss
        d.polygon([(cx, cy - s), (cx - s * 0.45, cy + s * 0.55), (cx, cy + s * 0.2),
                   (cx + s * 0.45, cy + s * 0.55)], fill=color)
        d.text((cx, cy + s * 0.7), 'N', font=font(int(16 * self.ss)), fill=color, anchor='mt')

    def title(self, text, sub=None):
        d = self.draw
        d.text((self.ml * self.ss, 18 * self.ss), text, font=font(int(28 * self.ss)),
               fill=(20, 20, 20), anchor='lt')
        if sub:
            d.text((self.ml * self.ss + 4 * self.ss, 52 * self.ss), sub,
                   font=font(int(14 * self.ss)), fill=(90, 90, 90), anchor='lt')

    def legend(self, entries, pos='br', title=None, size=15):
        d = self.draw
        fs = int(size * self.ss)
        f = font(fs)
        pad = 11 * self.ss
        rowh = fs + 9 * self.ss
        wlab = max(d.textlength(e[0], font=f) for e in entries)
        w = int(max(wlab + 74 * self.ss, 140 * self.ss))
        h = int(rowh * len(entries) + pad * 2 + ((fs + 6 * self.ss) if title else 0))
        x1 = (self.ml + self.mw) * self.ss - 18 * self.ss
        y1 = (self.mt + self.mh) * self.ss - 18 * self.ss
        x = x1 - w
        y = y1 - h
        d.rectangle([x, y, x1, y1], fill=(255, 255, 255), outline=(90, 90, 90),
                    width=max(1, int(self.ss)))
        yy = y + pad
        if title:
            d.text((x + pad, yy), title, font=font(int((size + 1) * self.ss)), fill=(20, 20, 20))
            yy += fs + 6 * self.ss
        for lab, kind, payload in entries:
            if kind == 'fill':
                d.rectangle([x + pad, yy + 3 * self.ss, x + pad + 32 * self.ss, yy + fs - 2],
                            fill=payload, outline=(90, 90, 90), width=max(1, int(0.6 * self.ss)))
            elif kind == 'line':
                d.line([x + pad, yy + fs / 2, x + pad + 32 * self.ss, yy + fs / 2], fill=payload,
                       width=max(2, int(2 * self.ss)))
            elif kind == 'point':
                cx = x + pad + 16 * self.ss
                cy = yy + fs / 2
                rr = 6.5 * self.ss
                d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=payload,
                          outline=(255, 255, 255), width=max(1, int(self.ss)))
            d.text((x + pad + 42 * self.ss, yy), lab, font=f, fill=(25, 25, 25))
            yy += rowh

    def save(self, path):
        out = self.img.resize((self.W, self.H), Image.LANCZOS)
        out.save(path)
        return path

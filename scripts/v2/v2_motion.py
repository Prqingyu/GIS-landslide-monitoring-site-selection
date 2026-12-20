# -*- coding: utf-8 -*-
"""v2 运动路径与能量耗散模型（不依赖 ArcGIS，numpy + 标准库）。

四组对照：
  A  D8 + 固定行程/落差（复刻 v1 06_runout.py 的规则）
  B  D8 + SFLM（逐源格沿 fdir 单路径，剩余能量高度决定是否可达）
  C  多方向坡度权重（Holmgren x=4，无方向惯性）+ SFLM
  D  多方向坡度权重 × Flow-R 方向持续性（proportional）+ SFLM

v2 的 SFLM 沿用提示中的能量高度写法：
    e_{i+1} = e_i + (z_i − z_{i+1}) − mu * L
  mu=tan(phi)；phi 由情景给定；e 最大截到 vmax^2/(2g) 的能量高度。
  主方案 Vmax=20 m/s（e_max=20.39 m）。Flow-R 原文常取 15 m/s，但 15 m/s
  的 e_max=11.47 m 小于 25° 摩擦下走过一个 30 m 平地格的 14.0 m 摩擦损失，
  在 30 m 粗网格上数值上不可能跨过任何平地/反坡；20 m/s 是 Flow-R 敏感性图
  用过的上界，可让小幅反坡在能量允许时发生。15 m/s 作为保守敏感性保留。
  主方案 e0=0（V0=0，Flow-R 原文没有给初始速度/能量，这是本研究显式假设）。
  这样首步只有在某个邻格方向 Δh−μL>0 时才能离开源格；各 φ 情景的
  “可启动源格”比例已定量记录（45/25/20°=43.0%/85.3%/99.0%）。
  e0=1.0、3.4 m 的启动补偿只作敏感性，不作为主方案。
  C/D 的传播权重：
    W_slope = (Δh/L)^x（下坡）；上坡/平坡用 up_eps*(e_after/e_before)^x
    W_inertia = Table 1 of Horton et al. 2013 的 proportional:
                 [1, 0.8, 0.4, 0, 0] 按相对上一步的 0/45/90/135/180°。
    p_i = W_slope,i W_inertia,i / Σ_j(...)
  为防无限分叉：只向 p_i>=p_min 的方向走，且每状态最多 topk 个方向。
  同 (像元, 来向) 的状态只保留能量最大者——这同时保存了方向状态、
  也充当循环检测（任何环都会因摩擦损失而降低 e，不能改进状态）。
  同像元不同来向是不同状态（D）；C 无惯性，按像元合并最大能量。
  3×3 邻域、8 方向；高程一律用原始 DEM（不用填洼 DEM 的高度）。
"""
from __future__ import annotations

import heapq
import math
import time
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parents[2]
DIRS = [(0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1)]  # E,SE,S,SW,W,NW,N,NE
DIST = np.array([30.0, 30.0 * math.sqrt(2), 30.0, 30.0 * math.sqrt(2),
                 30.0, 30.0 * math.sqrt(2), 30.0, 30.0 * math.sqrt(2)], dtype=float)
PERSIST = {
    'proportional': np.array([1.0, 0.8, 0.4, 0.0, 0.0]),
    'cosines': np.array([1.0, math.sqrt(0.5), 0.0, 0.0, 0.0]),
    'gamma': np.array([1.5, 1.0, 1.0, 1.0, 0.0]),
}
# ArcGIS D8 code -> (direction index, delta row, delta col)
D8 = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4, 32: 5, 64: 6, 128: 7}


class Grid:
    """预计算一次 8 邻域（含边界与 NoData 判定），供四组模型共用。"""
    def __init__(self):
        self.z = np.load(BASE / 'data/out/npy/dem.npy').astype('float64')
        self.s = np.load(BASE / 'data/out/npy/slope.npy').astype('float64')
        self.units = np.load(BASE / 'data/out/npy/units.npy').astype('int32')
        self.wc = np.load(BASE / 'data/out/npy/wc.npy').astype('int32')
        self.fdir = np.array(Image.open(BASE / 'data/work/rasters/fdir.tif')).astype('int32')
        self.H, self.W = self.z.shape
        self.N = self.H * self.W
        self.valid = self.z > -9000
        self.zf = self.z.ravel()
        self.sf = self.s.ravel()
        self.uf = self.units.ravel()
        self.wcf = self.wc.ravel()
        self.fdirf = self.fdir.ravel()
        self.rc = np.indices((self.H, self.W)).reshape(2, -1).T
        self.rr, self.cc = self.rc[:, 0], self.rc[:, 1]
        nb = np.full((self.N, 8), -1, dtype='int32')
        for k, (dy, dx) in enumerate(DIRS):
            nr, nc = self.rr + dy, self.cc + dx
            ok = (nr >= 0) & (nr < self.H) & (nc >= 0) & (nc < self.W)
            ids = nr[ok] * self.W + nc[ok]
            col = np.full(self.N, -1, dtype='int32')
            col[np.where(ok)[0]] = ids
            col[col >= 0] = np.where(self.valid.ravel()[np.maximum(col[col >= 0], 0)],
                                      col[col >= 0], -1).astype('int32')
            nb[:, k] = col
        self.nb = nb
        self.cell_area_m2 = 900.0
        # 每单元源格（与 v1 06_runout 的源格条件相同：unit>0 & slope>=25 & dem>-9000 & fdir>0）
        self.src = (self.uf > 0) & (self.sf >= 25) & (self.valid.ravel()) & (self.fdirf > 0)
        self.src_by_uid = {}
        for c in np.where(self.src)[0]:
            self.src_by_uid.setdefault(int(self.uf[c]), []).append(int(c))
        self.uid_cells = {}
        for c in np.where(self.uf > 0)[0]:
            self.uid_cells.setdefault(int(self.uf[c]), []).append(int(c))


def _empty_result():
    return {
        'reached': np.empty(0, dtype='int32'),
        'mindist': {},
        'dmax': 0.0,
        'dmean': 0.0,
        'lowext': 0.0,
        'states': 0,
        'expanded': 0,
    }


def _finish(reached, mindist, dmax, lowext, states, expanded):
    mvals = np.fromiter(mindist.values(), dtype=float, count=len(mindist))
    return {
        'reached': np.fromiter(reached, dtype='int32', count=len(reached)),
        'mindist': mindist,
        'dmax': float(dmax),
        'dmean': float(mvals.mean()) if mvals.size else 0.0,
        'lowext': float(lowext),
        'states': int(states),
        'expanded': int(expanded),
    }


def _energy(e, dz, L, mu, vmax, break_loss=0.0, prev_s=None, s_cur=None, break_deg=10.0):
    en = e + dz - mu * L
    if en <= 0:
        return None
    em = vmax * vmax / (2.0 * 9.81)
    if en > em:
        en = em
    if break_loss > 0 and prev_s is not None and s_cur is not None:
        if (prev_s - s_cur) >= break_deg:
            en *= (1.0 - break_loss)
            if en <= 0:
                return None
    return en


def mfd(grid: Grid, uid: int, phi_deg: float, *, e0: float = 0.0, vmax: float = 20.0,
        x: float = 4.0, persistence: str = 'proportional', p_min: float = 0.02,
        topk: int = 4, up_eps: float = 0.02, use_inertia: bool = True,
        break_loss: float = 0.0, break_deg: float = 10.0,
        max_expand_per_unit: int = 2000000) -> dict:
    """多方向传播（C=use_inertia=False; D=use_inertia=True）。按来源单元多源启动。"""
    src = grid.src_by_uid.get(uid, [])
    if not src:
        return _empty_result()
    mu = math.tan(math.radians(phi_deg))
    ptab = PERSIST[persistence]
    best_e, best_d, best_low = {}, {}, {}
    heap = []
    for c in src:
        state = int(c) * 8 + 8 if use_inertia else int(c)   # dir 8 = 尚未有上一步
        best_e[state] = e0
        best_d[state] = 0.0
        best_low[state] = 0.0 if grid.sf[c] <= 15.0 else None
        heapq.heappush(heap, (-e0, state))
    reached = set(int(c) for c in src)
    mindist = {int(c): 0.0 for c in src}
    dmax = 0.0
    lowext = 0.0
    expanded = 0
    nstates = len(best_e)
    NB = grid.nb
    zf, sf = grid.zf, grid.sf
    while heap:
        ne, state = heapq.heappop(heap)
        e = -ne
        if e < best_e.get(state, -1.0) - 1e-12:
            continue
        if use_inertia:
            c, pd = state // 8, state % 8
        else:
            c, pd = state, 8
        dist = best_d[state]
        low = best_low.get(state)
        expanded += 1
        if expanded > max_expand_per_unit:
            break
        cand = []
        for k in range(8):
            nb = int(NB[c, k])
            if nb < 0:
                continue
            dz = zf[c] - zf[nb]
            L = DIST[k]
            en = _energy(e, dz, L, mu, vmax, break_loss, sf[c], sf[nb], break_deg)
            if en is None:
                continue
            if dz > 0:
                ws = (dz / L) ** x
            else:
                if e <= 0:
                    continue
                ws = up_eps * (max(en, 1e-12) / max(e, 1e-12)) ** x
            if ws <= 0:
                continue
            if use_inertia and pd != 8:
                delta = abs(k - pd) % 8
                delta = min(delta, 8 - delta)
                wi = float(ptab[delta])
            else:
                wi = 1.0
            w = ws * wi
            if w <= 0:
                continue
            cand.append((k, nb, en, w))
        if not cand:
            continue
        sw = sum(c[3] for c in cand)
        kept = [(k, nb, en, w / sw) for (k, nb, en, w) in cand]
        kept = [t for t in kept if t[3] >= p_min]
        if not kept:
            kept = [max(kept, key=lambda t: t[3])] if kept else []
        kept = sorted(kept, key=lambda t: -t[3])[:topk]
        for k, nb, en, p in kept:
            nd = dist + float(DIST[k])
            dmax = max(dmax, nd)
            if nb not in reached:
                reached.add(nb)
            old = mindist.get(nb)
            if old is None or nd < old:
                mindist[nb] = nd
            nl = low
            if nl is None and sf[nb] <= 15.0:
                nl = nd
            if nl is not None:
                lowext = max(lowext, nd - nl)
            st2 = int(nb) * 8 + k if use_inertia else int(nb)
            if en > best_e.get(st2, -1.0) + 1e-12:
                best_e[st2] = en
                best_d[st2] = nd
                best_low[st2] = nl
                heapq.heappush(heap, (-en, st2))
    nstates = len(best_e)
    return _finish(reached, mindist, dmax, lowext, nstates, expanded)


def d8_sflm(grid: Grid, uid: int, phi_deg: float, *, e0: float = 0.0, vmax: float = 20.0,
            up_eps: float = 0.0, break_loss: float = 0.0, break_deg: float = 10.0,
            **kw) -> dict:
    """B：D8 单路径（用 03 的 fdir），SFLM 能量高度；不分叉、也无惯性权重。"""
    src = grid.src_by_uid.get(uid, [])
    if not src:
        return _empty_result()
    mu = math.tan(math.radians(phi_deg))
    reached = set()
    mindist = {}
    dmax = 0.0
    lowext = 0.0
    expanded = 0
    states = 0
    NB, zf, sf = grid.nb, grid.zf, grid.sf
    for c0 in src:
        c = int(c0)
        e = e0
        dist = 0.0
        low = 0.0 if sf[c] <= 15.0 else None
        reached.add(c)
        if c not in mindist:
            mindist[c] = 0.0
        for _ in range(100000):
            code = int(grid.fdirf[c])
            k = D8.get(code, -1)
            if k < 0:
                break
            nb = int(NB[c, k])
            if nb < 0:
                break
            dz = zf[c] - zf[nb]
            L = float(DIST[k])
            en = _energy(e, dz, L, mu, vmax, break_loss, sf[c], sf[nb], break_deg)
            if en is None:
                break
            e = en
            dist += L
            c = nb
            reached.add(c)
            old = mindist.get(c)
            if old is None or dist < old:
                mindist[c] = dist
            dmax = max(dmax, dist)
            if low is None and sf[c] <= 15.0:
                low = dist
            if low is not None:
                lowext = max(lowext, dist - low)
            states += 1
            expanded += 1
    return _finish(reached, mindist, dmax, lowext, states, expanded)


def d8_fixed(grid: Grid, uid: int, Lmax: float, Dmax: float, **kw) -> dict:
    """A：逐字复刻 v1 06_runout 的 D8 固定行程语义（保留作对照）。

    与“各源路径分别判断阈值”的干净实现有两处有意不同，均来自 v1 code：
      1) 路径先按全局 LMAX=800/DMAX=200 追踪，之后才按情景 (L,D) 过滤；
      2) 对同一 (像元, uid) 只记录 d 最小的一条路径，再对这个 (d,drop) 判断情景——
         如果较短的那条路径 drop>D，即使同 uid 另一源格有满足阈值的路径，
         该像元也不会计入。这个最短距离折叠（06_runout.py L54-60/71）会造成
         情景集合的非单调，是 v1 的实现特性/缺陷，v2 不改 A 以保持对照。
    """
    src = grid.src_by_uid.get(uid, [])
    if not src:
        return _empty_result()
    rec = {}  # cell -> (min_d, drop, low_since_dist)
    expanded = 0
    NB, zf, sf = grid.nb, grid.zf, grid.sf
    for c0 in src:
        c = int(c0)
        z0 = zf[c]
        dist = 0.0
        low = 0.0 if sf[c] <= 15.0 else None
        for _ in range(40):
            code = int(grid.fdirf[c])
            k = D8.get(code, -1)
            if k < 0:
                break
            nb = int(NB[c, k])
            if nb < 0:
                break
            dist += float(DIST[k])
            drop = z0 - zf[nb]
            # v1: 先按全局 LMAX/DMAX 追踪，再按情景过滤
            if drop <= 0 or drop > 200.0 or dist > 800.0:
                break
            c = nb
            if low is None and sf[c] <= 15.0:
                low = dist
            old = rec.get(c)
            if old is None or dist < old[0]:
                rec[c] = (dist, drop, low)
            expanded += 1
    reached = set()
    mindist = {}
    for c, (d, drop, low) in rec.items():
        if d <= Lmax and drop <= Dmax:
            reached.add(c)
            mindist[c] = d
    if not mindist:
        return _empty_result()
    dmax = max(mindist.values())
    dmean = float(np.mean(list(mindist.values())))
    lowext = 0.0
    for c, (d, drop, low) in rec.items():
        if c in reached and low is not None:
            lowext = max(lowext, d - low)
    return {
        'reached': np.fromiter(sorted(reached), dtype='int32', count=len(reached)),
        'mindist': mindist, 'dmax': float(dmax), 'dmean': dmean,
        'lowext': float(lowext), 'states': len(rec), 'expanded': int(expanded),
    }


# ---------------- exposure / metrics ----------------

def exposure_from_results(grid: Grid, results: dict, scenario_names=None, units=None):
    """把各 uid 的 reached 集结算成“按来源单元均分”的暴露 E 与影响面积。

    返回 per-unit DataFrame-like dict: E in ha, reach_cells, reach_km2, plus global:
       union_cells, built_cells, E_total_ha, share counts.
    也返回 built_touch_n（built 单元被多少 source unit 触及）的直方图。
    只用 WorldCover 50 类算暴露（与 v1 一致）。
    """
    if units is None:
        units = sorted(results)
    if scenario_names is None:
        scenario_names = ['S1']
    built = grid.wcf == 50
    # per unit stats
    out = {u: {} for u in units}
    out['__global__'] = {}
    for s in scenario_names:
        nsrc_cell = np.zeros(grid.N, dtype='int32')
        for u in units:
            rr = results[u][s]
            r = rr['reached'] if isinstance(rr, dict) else rr
            if len(r):
                nsrc_cell[r] += 1
        touch = nsrc_cell[built & (nsrc_cell > 0)]
        from collections import Counter
        hist = Counter(touch.tolist())
        # E_U = sum over built cells in U: 900/nunits(cell) /1e4 ha
        for u in units:
            rr2 = results[u][s]
            r = rr2['reached'] if isinstance(rr2, dict) else rr2
            if len(r) == 0:
                e = 0.0
                rc = 0
            else:
                ru = r[built[r]]
                e = float((900.0 / nsrc_cell[ru].astype(float)).sum() / 1e4) if len(ru) else 0.0
                rc = int(len(r))
            out[u][f'E_{s}_ha'] = round(e, 4)
            out[u][f'reach_{s}_cells'] = rc
            out[u][f'reach_{s}_km2'] = round(rc * 900.0 / 1e6, 4)
        union = nsrc_cell > 0
        out['__global__'][s] = {
            'union_cells': int(union.sum()),
            'union_area_km2': round(int(union.sum()) * 900.0 / 1e6, 3),
            'built_touched_cells': int((union & built).sum()),
            'built_touched_area_ha': round(float((union & built).sum()) * 900.0 / 1e4, 2),
            # 不重复的暴露面积 = 被至少一个来源单元触到的建成区格数×0.09 ha；
            # touch.sum() 是“格×来源单元数”的重复计数（只作重叠程度参考），不能当面积。
            'E_total_ha': round(float((union & built).sum()) * 900.0 / 1e4, 2),
            'built_overlap_count_sum': int(touch.sum()),
            'built_overlap_hist': dict(sorted(hist.items())),
            'max_n_sources_per_cell': int(nsrc_cell.max()),
        }
    return out

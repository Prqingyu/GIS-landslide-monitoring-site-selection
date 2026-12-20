# -*- coding: utf-8 -*-
"""检验“剩余能量足够时可通过平/小块反坡”的开关是否在 D_phi25 中产生实际路径。

up_eps=0 时，非下坡候选的坡度权重为 0（只允许严格下坡）；up_eps=0.02 是主方案。
同时对比 Vmax=15 与 20 m/s：Vmax=15 的 e_max=11.47m 小于 25° 摩擦下一格平地
的 14.0m 摩擦损失，理论上不能有任何非下坡进展。输出 v2_inertia_check.json。
"""
import json
import numpy as np
import v2_motion as M
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / 'data' / 'v2' / 'out'


def main():
    G = M.Grid(); uids = sorted(G.src_by_uid)
    res = {}
    for vmax in (15.0, 20.0):
        for up in (0.0, 0.02):
            count = np.zeros(G.N, dtype='int16')
            total = 0
            for u in uids:
                r = M.mfd(G, u, 25.0, e0=0.0, vmax=vmax, use_inertia=True,
                           up_eps=up)['reached']
                count[r] += 1
                total += len(r)
            key = f'Vmax{vmax:g}_up{up:g}'
            res[key] = {'union_cells': int((count > 0).sum()),
                        'reach_sum': int(total)}
            print(key, res[key], flush=True)
    res['delta_up_effect_Vmax20'] = res['Vmax20_up0.02']['union_cells'] - res['Vmax20_up0']['union_cells']
    res['delta_up_effect_Vmax15'] = res['Vmax15_up0.02']['union_cells'] - res['Vmax15_up0']['union_cells']
    res['emax_m'] = {'Vmax15': round(15 ** 2 / (2 * 9.81), 2),
                     'Vmax20': round(20 ** 2 / (2 * 9.81), 2)}
    with open(OUT / 'v2_inertia_check.json', 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == '__main__':
    main()

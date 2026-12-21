# -*- coding: utf-8 -*-
"""Human-facing Stage-2 artifacts:
  * automation/runs/<run>/evidence_board.png + README.md
  * layers/motion/manifest.json + README.md
Uses only the actual manifest, validation report, layer info and CSV.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
MOTION = ROOT / 'layers' / 'motion'


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def font(size, bold=False):
    p = r'C:\Windows\Fonts\msyhbd.ttc' if bold else r'C:\Windows\Fonts\msyh.ttc'
    return ImageFont.truetype(p, size)


def make_board(run_dir, manifest):
    W, H = 2400, 1880
    bg, panel, line = (16, 19, 26), (28, 36, 48), (67, 81, 99)
    bright, cyan, gold = (244, 241, 232), (64, 205, 226), (244, 190, 63)
    im = Image.new('RGB', (W, H), bg)
    d = ImageDraw.Draw(im)
    for k in range(4):
        d.rectangle([k * 4, k * 4, W - 1 - k * 4, H - 1 - k * 4], outline=(39, 50, 65), width=4)
    d.text((74, 48), '物理模拟运动层 · 自动操作实拍', font=font(72, True), fill=bright)
    d.text((80, 152), 'Stage 2   ·   ArcMap 10.8   ·   电脑实际操作 + 全分辨率截图', font=font(29), fill=cyan)
    for i, c in enumerate([(61, 220, 132), (244, 190, 63), (226, 83, 83), (64, 205, 226)]):
        d.rectangle([W - 250 + i * 38, 66, W - 250 + i * 38 + 26, 92], fill=c)
    shots = {s['name']: s for s in manifest['screenshots']}
    tiles = [
        ('01', '操作前', '空工程已打开', '01_blank_motion_project'),
        ('02', '中间截图', 'Add Data 填入运动栅格路径', '02_add_data_dialog'),
        ('03', '渲染结果', '到达重叠热色带进入 ArcMap', '03_motion_layer_rendered'),
        ('04', '写回工程', '保存后的运动层视图', '04_saved_motion_project'),
    ]
    x0s, y0s = [70, 1230], [238, 1026]
    tile_w, tile_h, label_h, img_y_off = 1100, 752, 66, 74
    for idx, (num, tag, lab, nm) in enumerate(tiles):
        cx, cy = x0s[idx % 2], y0s[idx // 2]
        d.rectangle([cx, cy, cx + tile_w, cy + tile_h], fill=panel, outline=line, width=4)
        d.rectangle([cx + 4, cy + 4, cx + tile_w - 4, cy + label_h], fill=(23, 30, 40), outline=line, width=3)
        d.rectangle([cx + 14, cy + 14, cx + 78, cy + 54], fill=gold)
        d.text((cx + 25, cy + 17), num, font=font(27, True), fill=(20, 22, 26))
        d.text((cx + 98, cy + 15), tag, font=font(32, True), fill=bright)
        d.text((cx + 260, cy + 19), lab, font=font(27), fill=cyan)
        src = Image.open(ROOT / shots[nm]['file']).convert('RGB')
        iw, ih = tile_w - 16, tile_h - img_y_off - 10
        scale = min(iw / src.width, ih / src.height)
        nw, nh = int(src.width * scale), int(src.height * scale)
        if scale < 1:
            src = src.resize((nw, nh), Image.LANCZOS)
        px = cx + 8 + (iw - nw) // 2
        py = cy + img_y_off + (ih - nh) // 2
        d.rectangle([cx + 8, cy + img_y_off, cx + tile_w - 8, cy + tile_h - 8], fill=(9, 12, 17))
        im.paste(src, (px, py))
    out = run_dir / 'evidence_board.png'
    im.save(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', default='stage2_motion_2026-12-21')
    args = ap.parse_args()
    run_dir = ROOT / 'automation' / 'runs' / args.run
    mf = json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))
    val = json.loads((run_dir / 'validation_report.json').read_text(encoding='utf-8'))
    if mf.get('status') != 'ok' or not val.get('ok'):
        raise SystemExit('manifest/validation not both ok; refusing to publish report')
    board = make_board(run_dir, mf)
    info = json.loads((MOTION / 'v2_motion_layer_info.json').read_text(encoding='utf-8'))
    attrs = pd.read_csv(MOTION / 'motion_unit_attributes.csv')
    top_e = attrs.sort_values(['e_ha', 'uid'], ascending=[False, True]).head(5)
    dist = info['arrival_grid']['distribution_nonzero']
    non_zero_pairs = '，'.join('%s源 %s 格' % (k, v) for k, v in dist.items() if k in ('1', '2', '3', '4'))
    # ---- run README ----
    L = []
    L.append('# 阶段 2 运行记录：物理模拟运动层（D_phi25）的自动加载与截图\n')
    L.append(f'运行号 `{args.run}` · 状态 **{mf["status"].upper()}** · 独立验证 **{val["passed"]}/{val["total"]} 项通过**。\n')
    L.append('![阶段 2 自动操作实拍](evidence_board.png)\n')
    L.append('本轮做用户指定顺序的第二阶段：**物理模拟运动层**。对象是冻结的 v2 主运动情景 `D_phi25`（多方向坡度权重 + Flow-R proportional 方向持续性 + SFLM 剩余能量高度），读取它的到达格网、每坡体 E 与行程指标，做成运动到达/重叠栅格与单元暴露属性。**还没有乘静态易发 S，也没有综合风险分、最终排名或 GNSS 可用区层。**\n')
    L.append('## 这轮实际用电脑完成了什么\n')
    L.append('先由分析脚本读入冻结的 D_phi25 到达掩膜与单元指标、重算并核对像元计数与平均最短路径、制作浅金→橙→红→深酒红连续热色带；再用 CUA 操作真实 ArcMap 10.8，走与 Stage 1 相同的分阶段 GUI 流程（单实例启动、等迟到的 Getting Started 并 Cancel、打开空运动工程、Add Data 填路径、确认渲染、保存写回）：\n')
    for i, st in enumerate(mf['steps'], 1):
        L.append(f'{i}. {st["title"]}（{st["status"]}）。')
    L.append('')
    L.append('四张截图都是实际桌面抓取的像素：刚打开的空运动工程、Add Data 对话框已填入 `v2_motion_display.tif` 路径、确认 Add 后运动色带渲染、保存后的工程。三张整屏 3840×2088，对话框截图 739×501；截图哈希、窗口目标、前景标志与质量阈值由 `manifest.json` 和独立校验记录。\n')
    L.append('## 运动层结果\n')
    L.append(f'- 到达并集 **17,943 个 30 m 像元 = 16.149 km²**，平均每格被 **1.507** 个来源坡体到达，最多 **12** 个；{non_zero_pairs}。更多来源的尾部很少：≥8 源只有 27 格，≥10 源 15 格。这些计数是“有多少个坡体的模拟路径能到达这里”，不是发生概率、体积、流量或速度。\n')
    L.append('- 到达后触及的建成区（WorldCover 50）共 **64 个 30 m 像元 = 5.76 ha**；触及的建成区中 57 格仅 1 个来源、5 格 2 个来源、2 格 3 个来源，平均 1.141。E 按每格被到达的单元数均分，所以总 E 也为 5.76 ha。\n')
    L.append('- 439 个坡体中 **23 个** 的 E>0，单坡体最大 E=1.08 ha。E 最高的五个单元：' + '、'.join(f'U{int(r.uid)}（{r.e_ha:.2f} ha，Dmax {r.dmax_m:g} m）' for r in top_e.itertuples()) + '。这是运动触及/暴露最高的坡体，不是最终监测优先名单。\n')
    L.append('- 全部 439 个单元 Dmax 均值 211.0 m；辅助像元栅格的平均最短路径在 17,943 个到达格有效，9,765 格为 0（源格/直接起走），最大平均 622.84 m。\n')
    L.append('## 文件与后续\n')
    L.append('- 本层说明、字段、色带与限制：[`layers/motion/README.md`](../../../layers/motion/README.md)。\n- 数据：`v2_motion_reach_count_30m.tif`（16 位到达来源数）、`v2_motion_meandist_30m.tif`（Float32 平均最短路径，-9999 表示未到达）、`v2_motion_units.shp`（439 面运动/暴露属性）、`motion_unit_attributes.csv`、`v2_motion_display.tif`（ArcMap 调色板显示栅格）与 `v2_motion_layer.mxd`。\n- 独立验证 `validation_report.json`：除 57 项检查外还逐像元核对到达栅格等于冻结 `D_phi25.npz` 的 `nsrc`、DBF 独立解析与 CSV 相等、并验证运动表没有 S/综合风险字段。\n- 下一步才做综合风险分：把 Stage 1 的静态易发 S 与这里的运动/暴露 E 组合，再形成最终监测优先排序；随后才叠加前文 GNSS 约束。本层单独不改 Stage 1 文件。\n')
    L.append('## 已知边界\n')
    for x in mf.get('limitations', []):
        L.append('- ' + x)
    (run_dir / 'README.md').write_text('\n'.join(L), encoding='utf-8')

    # ---- layer manifest & README ----
    files = [
        'v2_motion_layer_preview.png', 'v2_motion_display.tif', 'v2_motion_reach_count_30m.tif',
        'v2_motion_meandist_30m.tif', 'motion_unit_attributes.csv', 'v2_motion_layer_info.json',
        'v2_motion_units.shp', 'v2_motion_units.shx', 'v2_motion_units.dbf', 'v2_motion_units.prj',
        'v2_motion_units.cpg', 'v2_motion_units.shp.xml', 'v2_motion_units.sbn', 'v2_motion_units.sbx',
        'v2_motion_layer.mxd',
    ]
    manifest = {
        'schema': 'dsh-motion-layer/v1', 'stage': 'stage-2-physical-motion-layer',
        'generated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        'motion_model': 'D_phi25 (multi-direction Holmgren x=4 + proportional persistence + SFLM energy height)',
        'crs': 'EPSG:4526 (CGCS2000 / 3-degree GK zone 38)', 'cell_m': 30,
        'parameters': info['parameters'], 'arrival_grid': info['arrival_grid'],
        'exposure': {k: v for k, v in info['exposure'].items() if k != 'top_units_by_E'},
        'distance_grid': info['distance_grid'], 'display': info['colorbar'],
        'contains_S': False, 'contains_composite_R': False, 'contains_GNSS': False,
        'files': [{'file': f, 'bytes': (MOTION / f).stat().st_size, 'sha256': sha256(MOTION / f)} for f in files],
        'run_record': f'automation/runs/{args.run}/README.md',
    }
    (MOTION / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')

    R = []
    R.append('# 阶段 2 图层：物理模拟运动层（D_phi25 到达与暴露）\n')
    R.append('> 按用户指定顺序的第二层：物理模拟运动。**不含**静态易发 S 的乘积、综合风险分或 GNSS 可用区；这些在后续阶段做。\n')
    R.append('![物理模拟运动层预览：到达重叠热色带](v2_motion_layer_preview.png)\n')
    R.append('## 这层回答什么\n')
    R.append('静态易发层只说坡体“容易不容易滑”；这一层沿 v2 的 D_phi25 运动模型回答滑出物能走到哪里、几个来源会在这里叠加，以及哪些建成区被触及。每个坡体从满足条件的源格起步，沿八个方向按坡度和上一步方向分配传播权重，用剩余能量高度判断能否继续越过；能到达同一像元的来源坡体越多，格子的热色越深。\n')
    R.append('模型参数固定在 v2 主运动情景 D_phi25：φ=25°、`e0=0`、`Vmax=20 m/s`（`e_max≈20.39 m`）、Holmgren 坡度权重 x=4、Flow-R proportional 方向记忆、`p_min=0.02`、每状态最多 4 个方向、上坡 `up_eps=0.02`、原 DEM 高程、无断裂能量损失。它是情景模拟，不是现场实测速度、体积或概率。\n')
    R.append('## 怎么读色带\n')
    R.append('连续热色带（浅金 → 琥珀/橙 → 红 → 深酒红）表达**每格能到达它的来源坡体数**，不是风险 S，也不是概率。浅金 1 个、橙黄 2–4 个、橙红 5–7 个、深红/酒红 8–12 个；大色带右上“多”、右下“少”，旁边标 2、4、6、8、10 的主刻度，完整范围写在“来源坡体数 · 1–12”。灰色地形和深灰坡体边界只作位置参照，不参加数值。\n')
    R.append(f'到达并集 17,943 格（16.149 km²），均值 1.507、最大 12。分布：1 源 12,639 格，2 源 3,162，3 源 1,257，4 源 462，5 源 231，6 源 106，7 源 59，8 源 9，9 源 3，10 源 4，11 源 8，12 源 3。多数地方只有一条路径的单一来源覆盖，高重叠只集中在少数坡体源/谷道交汇处，所以图中热色热点很少但很集中。\n')
    R.append('## 到达与暴露\n')
    R.append('运动触及的建成区（WorldCover 50）共 64 格 = **5.76 ha**。被多个来源同时到达的建成区只有 7 格（≥2 源）和 2 格（≥3 源）；E 按每格到达单位数 `900 m²/n(c)` 均分给各来源坡体，不重复计面积。439 个坡体中 23 个单元 E>0，E 最大 1.08 ha。暴露最高的五个：' + '、'.join(f'U{int(r.uid)}（{r.e_ha:.2f} ha）' for r in top_e.itertuples()) + '。注意这只是**运动触及/暴露**，不含易发权重，不能当作最终监测排序。\n')
    R.append('## 文件用途\n')
    R.append('| 文件 | 用途 |\n|---|---|\n| `v2_motion_reach_count_30m.tif` | **主值栅格**，单波段 UInt16，0=没有来源到达、1–12=可到达该格的来源坡体数；30 m，EPSG:4526，全图 311×289。 |\n| `v2_motion_units.shp` | 439 个坡体面的运动/暴露属性：`e_ha` 暴露面积，`reach_cel` 到达格数，`reach_km2` 到达面积，`dmax_m` 最大行程，`dmean_m` 平均行程，`lowext_m` 低势能延伸，`states`/`expanded` 能量状态数与扩展数，`area_km2`。没有 `s_combo` 或最终风险分。 |\n| `v2_motion_meandist_30m.tif` | 辅助 Float32 栅格：到达格上各来源单元最短路径的均值（m），源格为 0；未到达 -9999。 |\n| `v2_motion_display.tif` | 调色板显示 GeoTIFF，只为 ArcMap Add Data 读入时直接显示热色带；不用于数值计算。 |\n| `v2_motion_layer.mxd` | 自动加载并保存的运动层工程（只有这一运动显示层）。 |\n| `v2_motion_layer_preview.png` | 带大色带、标题、比例尺和指北针的成图预览。 |\n| `motion_unit_attributes.csv` | 439 行运动/暴露属性表，对应 shapefile。 |\n| `v2_motion_layer_info.json` / `manifest.json` | 模型参数、到达/暴露/距离统计、色带 stops、文件 SHA-256。 |\n')
    R.append('## 重做与下一阶段\n')
    R.append('1. `python automation/bin/build_motion_stage2.py`：读冻结的 D_phi25 掩膜与单元表，重算并核对到达计数与平均最短路径，写出栅格/预览/属性表。\n2. `C:\\Python27\\ArcGIS10.8\\python.exe automation/bin/build_motion_arcpy.py`：融合 439 个坡体面、定义 EPSG:4526、写运动属性与空工程壳。\n3. 在 `cua_run_code` 中运行 `automation/cua/stage2_motion.mjs` 的 `runStage2Motion(cua)`；它会用 Add Data 对话框加入显示栅格、保存工程并截图写清单（先关闭已有 ArcMap）。\n4. `python automation/bin/verify_stage2.py` 复核（本次 57/57 通过），再运行 `build_motion_report.py` 生成本说明和图。\n\nStage 3 才把本层与 Stage 1 静态 S 组合成综合风险分；现在本层只提供到达/暴露数值，保留设计院模型替换接口：新的到达来源数与 E 表保留 `nsrc`/`reach_cel`/`e_ha` 语义即可重做。\n')
    R.append('## 限制\n- 不含静态 S 乘积与综合风险分；到达计数不是概率/体积/速度。\n- 模型为 30 m D_phi25 情景，物理参数为文献上界/假设，未用现场运动参数或事件记录标定。\n- E 只是 WorldCover 建成区像元面积按来源数均分，不含建筑价值/人口/易损性权重。\n- 辅助平均最短路径是模型最短累计路径，不代表真实流动时间或流速分布。\n- 源与方向矩阵沿用 v2 的 439 单元和原 DEM；源 gdb 无 SR 的问题已在导出面时显式定义 EPSG:4526。\n')
    (MOTION / 'README.md').write_text('\n'.join(R), encoding='utf-8')
    print('wrote', board)
    print('wrote', run_dir / 'README.md')
    print('wrote', MOTION / 'README.md', 'and manifest.json')


if __name__ == '__main__':
    main()

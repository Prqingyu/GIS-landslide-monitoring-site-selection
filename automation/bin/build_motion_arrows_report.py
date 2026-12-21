# -*- coding: utf-8 -*-
"""Evidence board + run README for the Stage-2 motion direction-arrow revision,
and refresh layers/motion/manifest.json to include the new arrow assets.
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
    d.text((74, 48), '运动方向箭头版 · 自动操作实拍', font=font(72, True), fill=bright)
    d.text((80, 152), 'Stage 2 修订   ·   ArcMap 10.8   ·   电脑实际操作 + 全分辨率截图', font=font(29), fill=cyan)
    for i, c in enumerate([(61, 220, 132), (244, 190, 63), (226, 83, 83), (64, 205, 226)]):
        d.rectangle([W - 250 + i * 38, 66, W - 250 + i * 38 + 26, 92], fill=c)
    shots = {s['name']: s for s in manifest['screenshots']}
    tiles = [
        ('01', '操作前', '空工程已打开', '01_blank_motion_arrows_project'),
        ('02', '中间截图', 'Add Data 填入箭头版栅格', '02_add_data_dialog'),
        ('03', '渲染结果', '到达热色带 + 方向箭头进入 ArcMap', '03_motion_arrows_layer_rendered'),
        ('04', '写回工程', '保存后的箭头版运动层', '04_saved_motion_arrows_project'),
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
        # one long label is shorter to keep gap
        lx = cx + (260 if idx != 2 else 260)
        d.text((lx, cy + 19), lab, font=font(27 if idx != 2 else 24), fill=cyan)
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
    ap.add_argument('--run', default='stage2_motion_arrows_2026-12-21')
    args = ap.parse_args()
    run_dir = ROOT / 'automation' / 'runs' / args.run
    mf = json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))
    val = json.loads((run_dir / 'validation_report.json').read_text(encoding='utf-8'))
    if mf.get('status') != 'ok' or not val.get('ok'):
        raise SystemExit('manifest/validation not both ok; refusing to publish report')
    board = make_board(run_dir, mf)
    info = json.loads((MOTION / 'motion_direction_arrows_info.json').read_text(encoding='utf-8'))
    arrows = pd.read_csv(MOTION / 'motion_direction_arrows.csv')
    top5 = arrows[arrows['is_top5_e'] == 1].sort_values('e_ha', ascending=False)

    L = []
    L.append('# 阶段 2 修订运行记录：为运动层加上坡体运动方向箭头\n')
    L.append(f'运行号 `{args.run}` · 状态 **{mf["status"].upper()}** · 独立验证 **{val["passed"]}/{val["total"]} 项通过**。\n')
    L.append('![运动方向箭头版自动操作实拍](evidence_board.png)\n')
    L.append('这是对 Stage 2 运动层预览图与工程显示层的**视觉修订**，数值层没有改：原 `v2_motion_reach_count_30m.tif`、`v2_motion_meandist_30m.tif`、`v2_motion_units.shp` 与原始显示栅格 `v2_motion_display.tif` 保持原样。应视觉要求，把每个真正到达建成区的滑坡体（D_phi25 中 E>0 的 23 个坡体）的净运动方向用箭头标在到达重叠热色带上。\n')
    L.append('## 箭头是怎么来的\n')
    L.append('对每个 E>0 的坡体，重新运行同一套 D_phi25（多方向 + proportional 惯性 + SFLM，φ=25°、e0=0、Vmax=20 m/s）后：起点是**该坡体所有源格（坡度≥25° 的启动格）的质心**；终点是**它能到达的建成区像片的加权质心**，权重为该格到达来源数的倒数 `1/n(c)`（与暴露 E 的均分口径一致）；箭头方向就是这两个质心的净向量。独立校验用 D_phi25 重算这 23 组质心，坐标误差最大 0.0005 m，复算 E 与运动表一致。\n')
    L.append('地图中为读图清楚，质心距离不足 400 m 的箭头沿**同一方向**拉长到 400 m（约 86 px），箭头固定指向建成区质心、尾部向后拉；23 支中有 22 支这样处理，只有 U415 的实际质心距 457.8 m 超过 400 m 保持原起终点。**箭头长度只是视觉标识，不是行程比例**；真实源→暴露质心线段与数值保存在 `motion_direction_arrows.csv` 和 `v2_motion_arrows.shp`（23 条线，EPSG:4526）。\n')
    L.append('## 颜色与读法\n')
    L.append('- **底色（连续热色带）仍是到达重叠来源数**：浅金 1 个 → 橙 → 深酒红 12 个；不是概率、未乘易发 S。\n- **青色箭头 = 暴露 E 前五**：' + '、'.join(f'U{int(r.uid)}（{r.e_ha:.2f} ha）' for r in top5.itertuples()) + '。\n- **白色箭头 = 其余 18 个暴露坡体**，每个 E>0 的坡体都有一支自己的箭头。\n- 灰色未暴露的 416 个坡体不画箭头（避免 439 支方向线把热色带完全遮住）；它们仍保留在到达热色带和 439 行属性表里。\n')
    L.append('箭头方向来自模拟质心，不是手绘：例如 U415 的净方向约 350°（偏北），U297 约 43°（东北），U249 约 337°（北北西），U106 约 197°（南南西），完整 23 个坡体的方位角在 CSV 的 `azimuth_deg_clockwise_from_north`（自北顺时针）。\n')
    L.append('## 真实 ArcMap 操作\n')
    for i, st in enumerate(mf['steps'], 1):
        L.append(f'{i}. {st["title"]}（{st["status"]}）。')
    L.append('')
    L.append('箭头以调色板覆盖形式烧进 30 m 显示栅格 `v2_motion_display_arrows.tif`（新增索引 202 深色轮廓、203 白箭头、204 青箭头；数值栅格不改），这样在 ArcMap 里用 Add Data 对话框读入时就会和热色带一起显示；独立工程 `v2_motion_layer_arrows.mxd` 由 CUA 打开空白壳、Add Data、保存并截图。四张截图 3840×2088（对话框 739×501）、哈希和窗口信息在 `manifest.json`。\n')
    L.append('## 文件\n- 更新后的成图：`layers/motion/v2_motion_layer_preview.png`（箭头版）；无箭头底图保留为 `v2_motion_layer_preview_plain.png`。\n- 箭头数据：`motion_direction_arrows.csv`（23 行，质心/显示尾首坐标/方位角/长度/top5 标记）、`v2_motion_arrows.shp`（23 条真实源→暴露质心线）。\n- ArcMap 箭头版：`v2_motion_display_arrows.tif`、`v2_motion_layer_arrows.mxd`；原 `v2_motion_layer.mxd` 与 `v2_motion_display.tif` 保留为无箭头版本。\n- 说明：`layers/motion/README.md` 的“运动方向箭头”一节；信息 `motion_direction_arrows_info.json`。\n')
    L.append('## 边界\n')
    for x in mf.get('limitations', []):
        L.append('- ' + x)
    (run_dir / 'README.md').write_text('\n'.join(L), encoding='utf-8')

    # Refresh motion manifest including arrow files and new preview hash.
    readme_link = '../automation/runs/stage2_motion_2026-12-21/README.md'
    old_manifest_path = MOTION / 'manifest.json'
    old = json.loads(old_manifest_path.read_text(encoding='utf-8')) if old_manifest_path.exists() else {}
    files = [
        'v2_motion_layer_preview.png', 'v2_motion_layer_preview_plain.png', 'v2_motion_display.tif',
        'v2_motion_display_arrows.tif', 'v2_motion_reach_count_30m.tif', 'v2_motion_meandist_30m.tif',
        'motion_unit_attributes.csv', 'v2_motion_layer_info.json', 'motion_direction_arrows.csv',
        'motion_direction_arrows_info.json', 'v2_motion_layer.mxd', 'v2_motion_layer_arrows.mxd',
        'v2_motion_units.shp', 'v2_motion_units.shx', 'v2_motion_units.dbf', 'v2_motion_units.prj',
        'v2_motion_units.cpg', 'v2_motion_units.shp.xml', 'v2_motion_units.sbn', 'v2_motion_units.sbx',
        'v2_motion_arrows.shp', 'v2_motion_arrows.shx', 'v2_motion_arrows.dbf', 'v2_motion_arrows.prj',
        'v2_motion_arrows.cpg', 'v2_motion_arrows.shp.xml',
    ]
    for f in files:
        if not (MOTION / f).exists():
            raise SystemExit('motion manifest file missing: ' + f)
    man = dict(old)
    man.update({
        'schema': 'dsh-motion-layer/v2-arrows', 'generated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        'visual_revision': 'direction arrows added to 23 exposed units; numeric grids unchanged',
        'arrow_info': info, 'display_arrows_palette_indices': {'202': 'outline', '203': 'white arrow', '204': 'cyan arrow'},
        'files': [{'file': f, 'bytes': (MOTION / f).stat().st_size, 'sha256': sha256(MOTION / f)} for f in files],
        'run_records': {'base_motion': readme_link, 'arrow_revision': f'automation/runs/{args.run}/README.md'},
    })
    old_manifest_path.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding='utf-8')
    print('wrote', board)
    print('wrote', run_dir / 'README.md')
    print('wrote', old_manifest_path)


if __name__ == '__main__':
    main()

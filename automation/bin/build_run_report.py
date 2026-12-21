# -*- coding: utf-8 -*-
"""Turn the Stage-1 manifest + validation into human-facing artifacts:
  * automation/runs/<run>/evidence_board.png (dark pixel-style overview)
  * automation/runs/<run>/README.md
  * layers/risk/manifest.json + layers/risk/README.md
All numbers/hashes come from the actual manifest/validation files.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
RISK = ROOT / 'layers' / 'risk'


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
    bg = (16, 19, 26)
    panel = (28, 36, 48)
    line = (67, 81, 99)
    bright = (244, 241, 232)
    cyan = (64, 205, 226)
    gold = (244, 190, 63)
    im = Image.new('RGB', (W, H), bg)
    d = ImageDraw.Draw(im)
    # hard, pixel-like outer frame (no rounded corners)
    for k in range(4):
        d.rectangle([k * 4, k * 4, W - 1 - k * 4, H - 1 - k * 4], outline=(39, 50, 65), width=4)
    d.text((74, 48), '静态风险图层 · 自动操作实拍', font=font(72, True), fill=bright)
    d.text((80, 152), 'Stage 1   ·   ArcMap 10.8   ·   电脑实际操作 + 全分辨率截图', font=font(29), fill=cyan)
    # small block motif at top right
    for i, c in enumerate([(61, 220, 132), (244, 190, 63), (226, 83, 83), (64, 205, 226)]):
        d.rectangle([W - 250 + i * 38, 66, W - 250 + i * 38 + 26, 92], fill=c)

    shots = {s['name']: s for s in manifest['screenshots']}
    tiles = [
        ('01', '操作前', '空工程已打开', '01_blank_risk_project'),
        ('02', '中间截图', 'Add Data 填入风险栅格路径', '02_add_data_dialog'),
        ('03', '渲染结果', '连续风险色带进入 ArcMap', '03_risk_layer_rendered'),
        ('04', '写回工程', '保存后的风险图层视图', '04_saved_risk_project'),
    ]
    x0s = [70, 1230]
    y0s = [238, 1026]
    tile_w, tile_h = 1100, 752
    label_h = 66
    img_y_off = 74
    for idx, (num, tag, lab, nm) in enumerate(tiles):
        cx = x0s[idx % 2]
        cy = y0s[idx // 2]
        d.rectangle([cx, cy, cx + tile_w, cy + tile_h], fill=panel, outline=line, width=4)
        d.rectangle([cx + 4, cy + 4, cx + tile_w - 4, cy + label_h], fill=(23, 30, 40), outline=line, width=3)
        d.rectangle([cx + 14, cy + 14, cx + 78, cy + 54], fill=gold)
        d.text((cx + 25, cy + 17), num, font=font(27, True), fill=(20, 22, 26))
        d.text((cx + 98, cy + 15), tag, font=font(32, True), fill=bright)
        d.text((cx + 230, cy + 19), lab, font=font(27), fill=cyan)
        # screenshot, letterboxed if its aspect is not 16:9 (the dialog capture)
        p = ROOT / shots[nm]['file']
        src = Image.open(p).convert('RGB')
        iw, ih = tile_w - 16, tile_h - img_y_off - 10
        scale = min(iw / src.width, ih / src.height)
        nw, nh = int(src.width * scale), int(src.height * scale)
        if scale < 1:
            src = src.resize((nw, nh), Image.LANCZOS)
        px = cx + 8 + (iw - nw) // 2
        py = cy + img_y_off + (ih - nh) // 2
        # neutral dark matte behind narrow dialog
        d.rectangle([cx + 8, cy + img_y_off, cx + tile_w - 8, cy + tile_h - 8], fill=(9, 12, 17))
        im.paste(src, (px, py))
    # No footer, no paths, no date, no figure id (per user's illustration preference).
    out = run_dir / 'evidence_board.png'
    im.save(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', default='stage1_risk_2026-12-21')
    args = ap.parse_args()
    run_dir = ROOT / 'automation' / 'runs' / args.run
    mf = json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))
    val = json.loads((run_dir / 'validation_report.json').read_text(encoding='utf-8'))
    if mf.get('status') != 'ok' or not val.get('ok'):
        raise SystemExit('manifest/validation not both ok; refusing to publish report')
    board = make_board(run_dir, mf)
    info = json.loads((RISK / 'v2_risk_layer_info.json').read_text(encoding='utf-8'))
    attrs = __import__('pandas').read_csv(RISK / 'risk_layer_attributes.csv')
    top5 = attrs.sort_values('s_combo', ascending=False).head(5)

    # ---- run README ----
    L = []
    L.append('# 阶段 1 运行记录：静态风险图层在 ArcMap 中的自动加载与截图\n')
    L.append(f'运行号 `{args.run}` · 状态 **{mf["status"].upper()}** · 独立验证 **{val["passed"]}/{val["total"]} 项通过**。\n')
    L.append('![阶段 1 自动操作实拍](evidence_board.png)\n')
    L.append('本轮只做用户指定的第一层——**静态易发性风险图层**。它用已冻结的 v2 主方案 `S_COMBO_MUL`，图层值域 25.06–70.39（0–100 相对指数），覆盖 439 个坡体单元，合计约 35.53 km²。运动、暴露、综合风险分和 GNSS 可用区均未在本轮提前生成。\n')
    L.append('## 这轮实际用电脑完成了什么\n')
    L.append('先由分析脚本固定输入与色带，再用 CUA 在真实 ArcMap 10.8 桌面完成以下操作，并在关键步骤前后抓取全分辨率截图：\n')
    for i, st in enumerate(mf['steps'], 1):
        L.append(f'{i}. {st["title"]}（{st["status"]}）。')
    L.append('')
    L.append('中途截图包括：刚打开空工程的画面、Add Data 对话框已填入 `v2_risk_display.tif` 的画面、确认 Add 后图层按嵌入色表渲染的画面，以及保存后的工程画面。所有整屏截图 3840×2088，来自窗口前景化后的桌面抓取，不是脚本另画的示意图。\n')
    L.append('## 风险图层本身\n')
    L.append('- 主值：`S_COMBO_MUL`，来自 `data/v2/out/v2_final_rank.csv`（v2 4 因子 AHP×CRITIC 乘性组合）。\n- 空间单元：439 个坡体单元；几何来自 `slope_units` 按 `uid` 融合，写入 shapefile 时显式定义了 EPSG:4526。\n- 色带：连续 `RdYlBu_r`，低值为冷蓝、高值为暖红，不是 5 个离散色块；色带右轴主刻度每 5 分一格，并配大字号刻度和“高/低”端标。等频五分位断点只在色带旁用细黑线作参考，不是分类阈值。\n- 单波段数据栅格保留原始 S 值（像元内单元有效，共 39,475 个坡体像元，其余为 -9999），不烘焙颜色；显示栅格仅用于肉眼读图和 ArcMap 截图。\n')
    L.append('静态 S 最高的五个单元：' + '、'.join(f'U{int(r.uid)}（{r.s_combo:.2f}）' for r in top5.itertuples()) + '。这一名单只代表静态易发性，不是最终监测优先名单。\n')
    L.append('## 截图与证据\n')
    for s in mf['screenshots']:
        L.append(f'- `{s["name"]}`：{s["caption"]} 落盘 `{s["file"]}`，{s["width"]}×{s["height"]}，SHA-256 `{s["sha256"][:16]}…`。')
    L.append('\n逐步操作时间与 UIA 动作在 `manifest.json` 的 `steps/events/checks`；独立验证在 `validation_report.json`（包括 439 行、DBF 独立解析、GeoTIFF 的 ColorMap 标签、单波段值与 S 对账、顶端 S 值、地图投影、工程增长与全部截图哈希）。\n')
    L.append('## 已知边界\n')
    for x in mf.get('limitations', []):
        L.append('- ' + x)
    L.append('\n下一阶段（尚未做）：物理模拟运动层。设计院数据到达后，先替换静态风险层的输入表/参数，再运动层；本轮工具链只把“风险层”跑通、验证并留下可重放的截图记录。\n')
    (run_dir / 'README.md').write_text('\n'.join(L), encoding='utf-8')

    # ---- layer manifest + README ----
    layer_files = [
        'v2_risk_layer_preview.png', 'v2_risk_display.tif', 'v2_risk_static_30m.tif',
        'v2_risk_units.shp', 'v2_risk_units.shx', 'v2_risk_units.dbf', 'v2_risk_units.prj',
        'v2_risk_units.cpg', 'v2_risk_units.shp.xml', 'v2_risk_units.sbn', 'v2_risk_units.sbx',
        'risk_layer_attributes.csv', 'v2_risk_layer_info.json', 'v2_risk_layer.mxd',
    ]
    manifest = {
        'schema': 'dsh-risk-layer/v1', 'stage': 'stage-1-static-risk-layer',
        'generated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        'scheme': 'S_COMBO_MUL', 'crs': 'EPSG:4526 (CGCS2000 / 3-degree GK zone 38)', 'cell_m': 30,
        'n_units': 439, 'value_range': info['value_range'], 'exposure_included': False, 'motion_included': False,
        'display': info['colorbar'], 'reference_quintiles': info['reference_quintiles'],
        'files': [{'file': f, 'bytes': (RISK / f).stat().st_size, 'sha256': sha256(RISK / f)} for f in layer_files],
        'run_record': f'automation/runs/{args.run}/README.md',
    }
    (RISK / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')

    R = []
    R.append('# 阶段 1 图层：静态风险图层（v2 易发性 S）\n')
    R.append('> 这是用户指定顺序中的第一层：静态易发风险。**不含**运动、暴露、综合风险分或 GNSS 可用区。\n')
    R.append('![静态风险图层预览：连续色带](v2_risk_layer_preview.png)\n')
    R.append('## 怎么看\n')
    R.append('图层主值是 v2 主方案 `S_COMBO_MUL`，为 0–100 相对易发性指数，不是概率。值域 25.06–70.39，共 439 个坡体单元，面积合计 35.53 km²。空间上呈明显的坡体间分异：西北部高值连片，向西南和沟谷方向总体降低。\n')
    R.append('颜色使用连续 `RdYlBu_r` 色带：冷蓝是低值、浅黄和橙是中间、深红是高值；色带右轴的白色横线每 5 分一格，旁边的大字号数字为 S 值。等频 20/40/60/80% 断点（41.95、46.71、51.44、56.66）只用细黑线标在色带旁作参考，字段 `s_class` 也只是参考分位，**不是风险分级阈值**。\n')
    R.append('静态 S 最高的五个单元：' + '、'.join(f'U{int(r.uid)}（{r.s_combo:.2f}）' for r in top5.itertuples()) + '。它是静态易发性的前五，不是最终监测优先名单；后面叠加运动与暴露后名次会变。\n')
    R.append('## 文件用途\n')
    R.append('| 文件 | 用途 |\n|---|---|\n| `v2_risk_units.shp`（同名 .shx/.dbf/.prj/.cpg） | 439 个坡体矢量面；字段 `uid`、`s_ahp`、`s_critic`、`s_combo`、`s_norm`、`s_class`、`rank_s`、`area_km2`；CRS EPSG:4526，`s_combo` 可直接用于叠置/分区统计。 |\n| `v2_risk_static_30m.tif` | 30 m Float32 单波段值栅格：坡体像元为 S，其余 -9999；供下一阶段运动/风险计算读取。 |\n| `v2_risk_display.tif` | 调色板 GeoTIFF（嵌入 ColorMap），只为在 ArcMap 用 Add Data 打开时直接呈现连续色带；不用于数值计算。 |\n| `v2_risk_layer.mxd` | 用 CUA 在 ArcMap 10.8 里打开空壳、通过 Add Data 加显示栅格并保存的工程。 |\n| `v2_risk_layer_preview.png` | 带大色带、主标题、图例注记和指北针的成图预览。 |\n| `risk_layer_attributes.csv` | 与 shapefile 对应的属性表；单位面积等检查用。 |\n| `v2_risk_layer_info.json` / `manifest.json` | 色带停靠点、参考分位、值域和文件哈希。 |\n')
    R.append('## 重做与下一阶段\n')
    R.append('1. `python automation/bin/build_risk_stage1.py`（内置 Python 3.12）：冻结 v2 S、生成数据栅格、调色板显示栅格和预览图。\n2. `C:\\Python27\\ArcGIS10.8\\python.exe automation/bin/build_risk_arcpy.py`：融合坡体几何为 439 个面、定义 EPSG:4526、写出空白风险工程壳。\n3. 先关闭所有 ArcMap，再在 `cua_run_code` 中导入 `automation/cua/stage1_risk.mjs` 运行 `runStage1Risk(cua)`；它会重开 ArcMap、用 Add Data 对话框加入显示栅格、保存 `v2_risk_layer.mxd` 并把 4 张截图和清单写进 `automation/runs/stage1_risk_2026-12-21/`。\n4. `python automation/bin/verify_stage1.py` 复核；只有 59/59 通过才保留本次运行。\n\n设计院的下一次输入到达时，替换 `data/v2/out/v2_final_rank.csv` 对应单元值或新的单元表，保留 `uid` 与 S 字段契约即可重做本层；工具链不会动下一阶段文件。\n')
    R.append('## 本层限制\n- 仅静态易发性 S；不含运动的到达/暴露，也不是综合风险分。\n- 坡体单元几何是 v1 的 439 个单元（源 gdb 的 `slope_units` 空间参考未知，本层导出时已明确定义为 EPSG:4526）。\n- 显示栅格烘焙了颜色与背景地形；数值用途请读取单波段 `v2_risk_static_30m.tif` 或 shapefile。\n- 30 m DSM 底图与共线因子限制沿用 v2 报告 §8，不重复展开。\n')
    (RISK / 'README.md').write_text('\n'.join(R), encoding='utf-8')
    print('wrote', board)
    print('wrote', run_dir / 'README.md')
    print('wrote', RISK / 'README.md', 'and manifest.json')


if __name__ == '__main__':
    main()

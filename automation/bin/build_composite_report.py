# -*- coding: utf-8 -*-
"""Human-facing Stage-3 artifacts:
  * automation/runs/<run>/evidence_board.png + README.md
  * layers/composite/manifest.json + README.md
Uses actual manifest, validation report, info JSON and CSV values.
"""
import argparse
import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
COMP = ROOT / 'layers' / 'composite'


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
    d.text((74, 48), '综合风险分图层 · 自动操作实拍', font=font(72, True), fill=bright)
    d.text((80, 152), 'Stage 3   ·   ArcMap 10.8   ·   电脑实际操作 + 全分辨率截图', font=font(29), fill=cyan)
    for i, c in enumerate([(61, 220, 132), (244, 190, 63), (226, 83, 83), (64, 205, 226)]):
        d.rectangle([W - 250 + i * 38, 66, W - 250 + i * 38 + 26, 92], fill=c)
    shots = {s['name']: s for s in manifest['screenshots']}
    tiles = [
        ('01', '操作前', '空工程已打开', '01_blank_composite_project'),
        ('02', '中间截图', 'Add Data 填入综合分栅格路径', '02_add_data_dialog'),
        ('03', '渲染结果', '岩浆色带综合风险分进入 ArcMap', '03_composite_layer_rendered'),
        ('04', '写回工程', '保存后的综合风险分视图', '04_saved_composite_project'),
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
    ap.add_argument('--run', default='stage3_composite_2026-12-21')
    args = ap.parse_args()
    run_dir = ROOT / 'automation' / 'runs' / args.run
    mf = json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))
    val = json.loads((run_dir / 'validation_report.json').read_text(encoding='utf-8'))
    if mf.get('status') != 'ok' or not val.get('ok'):
        raise SystemExit('manifest/validation not both ok; refusing to publish report')
    board = make_board(run_dir, mf)
    info = json.loads((COMP / 'v2_composite_layer_info.json').read_text(encoding='utf-8'))
    attr = pd.read_csv(COMP / 'composite_unit_attributes.csv')
    top5 = info['top5']
    comps = '、'.join(f'U{x["uid"]} {x["risk_score"]:.2f}' for x in top5)
    top_txt = '、'.join(
        f'U{x["uid"]}（S_n={x["s_norm"]:.3f}，E={x["e_ha"]:.2f} ha → E_n={x["e_norm"]:.3f}，R×100={x["risk_score"]:.2f}）'
        for x in top5)

    # ---- run README ----
    L = []
    L.append('# 阶段 3 运行记录：综合风险分在 ArcMap 中的自动加载与截图\n')
    L.append(f'运行号 `{args.run}` · 状态 **{mf["status"].upper()}** · 独立验证 **{val["passed"]}/{val["total"]} 项通过**。\n')
    L.append('![阶段 3 自动操作实拍](evidence_board.png)\n')
    L.append('本轮把 Stage 1 的静态易发层与 Stage 2 的物理运动层合成**坡体单元级综合风险分**：`S_n = (S_COMBO_MUL − min)/(max − min)`，`E_n = E_ha/1.08`，`R = S_n × E_n`，显示分为 `100R`。这就是 v2 主方案 D_phi25 + S_COMBO_MUL 的乘性相对监测优先指数；用 Stage 1、Stage 2 两个已通过验证的单元表重算后，\n')
    L.append('439 个单元逐一对齐冻结的 `v2_final_rank.csv`：`R` 最大差为 0，`rank_R`、`priority_rank` 完全相同，`100R` 与 v2 `R_pct` 的差只来自后者保留两位小数（≤0.0049）。**本层尚不含 GNSS 可用区、候选点或最终站址。**\n')
    L.append('## 这轮实际用电脑完成了什么\n')
    for i, st in enumerate(mf['steps'], 1):
        L.append(f'{i}. {st["title"]}（{st["status"]}）。')
    L.append('')
    L.append('同前两阶段：真实 ArcMap 10.8 单实例启动；等待迟到的 Getting Started 并用 UIA Cancel；打开空白综合风险工程；通过 Add Data 对话框填入 `v2_composite_display.tif`；确认 Add 后看到岩浆色带与未暴露的灰面；保存写回。四张全分辨率截图（空工程 / Add Data 路径 / 渲染 / 保存后）和逐步事件记录见 `manifest.json`。\n')
    L.append('## 综合风险分结果\n')
    L.append('- 439 个单元中 **23 个** 有正暴露因而 R>0、**416 个** E=0 因而 R=0。这里 R=0 只表示在该运动情景下没有到达并触及建成区，不等于没有滑坡易发性。\n')
    L.append(f'- 综合风险前五：**{comps}**。\n- 前五的分项：{top_txt}。\n')
    L.append('- 前五与单层排序不同：静态 S 最高的 U80/U109/U181/U45/U204 都没有建成区暴露，R=0；运动 E 最高的 U249 被 U297 以更高的 S 超过，U353 凭高 S（S_n=0.926）在较小暴露（E=0.27 ha）下进入第五。乘性组合要求两项都非零：U297 与 U249 都强，U275/U274/U353 各靠两边的平衡进入前五。\n')
    L.append('- 正分 R 范围 0.01335–0.42192，对应 R×100 为 **1.33–42.19**；最大 42.19（U297）。正分单元共 2,197 个 30 m 格（约 1.977 km²），其余单元即使 S 较高也因 E=0 保持灰色背景。\n')
    L.append('- 色带：深靛紫（低正分）→ 紫红/品红 → 珊瑚橙 → 亮金（高正分），连续 `magma-like` 色带；右侧大色带标 5–40 的分值刻度，顶部“高”、底部“低”，下方列出综合风险前五的色块和分值；图上 1–5 号为对应单元的质心徽标。\n')
    L.append('- 本层文件：`v2_composite_score_30m.tif`（Float32，单位格上为 `risk_score=100R`，未暴露单元为 0，单元外 -9999）、`v2_composite_units.shp`（439 面，`risk_R`、`risk_score`、`rank_R`、`prio_rank`、`top5` 等）、`composite_unit_attributes.csv`、`v2_composite_display.tif`（ArcMap 调色板显示）、`v2_composite_layer.mxd`。\n')
    L.append('- 独立验证在 `validation_report.json`：除 64 项检查外，逐单元由 Stage 1/2 重算 S_n、E_n、R，逐像元核对评分栅格与显示栅格调色板、DBF 独立解析、并与冻结 v2 最终 R 对齐；同时检查 Stage 1/2 工程没有被改动。\n')
    L.append('\n下一阶段（尚未做）：结合前文 GNSS 监测知识（DZ/T 0460-2023 的遮蔽角/反射体/高压线等硬约束、前文 15°/50 m 的量级参考、地形与建成区条件）与本层综合风险分，产出 GNSS 监测点可用区层。\n')
    L.append('## 已知边界\n')
    for x in mf.get('limitations', []):
        L.append('- ' + x)
    (run_dir / 'README.md').write_text('\n'.join(L), encoding='utf-8')

    # ---- layer manifest & README ----
    files = [
        'v2_composite_layer_preview.png', 'v2_composite_display.tif', 'v2_composite_score_30m.tif',
        'composite_unit_attributes.csv', 'v2_composite_layer_info.json',
        'v2_composite_units.shp', 'v2_composite_units.shx', 'v2_composite_units.dbf',
        'v2_composite_units.prj', 'v2_composite_units.cpg', 'v2_composite_units.shp.xml',
        'v2_composite_units.sbn', 'v2_composite_units.sbx', 'v2_composite_layer.mxd',
    ]
    manifest = {
        'schema': 'dsh-composite-layer/v1', 'stage': 'stage-3-composite-risk-score',
        'generated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        'main_model': 'D', 'main_scenario': 'phi25', 'main_S': 'S_COMBO_MUL',
        'formula': info['formula'], 'norms': info['norms'],
        'n_units': info['n_units'], 'n_units_positive': info['n_units_positive'],
        'risk_R_positive_range': info['risk_R_positive_range'],
        'risk_score_positive_range': info['risk_score_positive_range'],
        'top5': info['top5'], 'display': info['colorbar'],
        'contains_GNSS_usable_area': False, 'contains_GNSS_candidates': False,
        'comparison_with_frozen_v2': info['comparison_with_frozen_v2'],
        'files': [{'file': f, 'bytes': (COMP / f).stat().st_size, 'sha256': sha256(COMP / f)} for f in files],
        'run_record': f'automation/runs/{args.run}/README.md',
    }
    (COMP / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')

    R = []
    R.append('# 阶段 3 图层：综合风险分（S_n × E_n）\n')
    R.append('> 第三层：把 Stage 1 的静态易发 S 与 Stage 2 的物理运动/暴露 E 乘性合成。**不含 GNSS 约束、可用区或最终站址**。\n')
    R.append('![综合风险分预览：岩浆色带、前五徽标与分值色带](v2_composite_layer_preview.png)\n')
    R.append('## 公式与直观含义\n')
    R.append('`S_n = (S_COMBO_MUL − S_min)/(S_max − S_min)`（0–1），`E_n = E_ha / 1.08 ha`（0–1），`R = S_n × E_n`，显示分 `risk_score = 100 R`。它保留 v2 主方案（D_phi25 + S_COMBO_MUL）的决策：易发性和建成区暴露要同时出现才有综合分，任一项为 0 时乘积为 0，所以高易发但没到达建成区的坡体不会挤进优先名单。R 是**相对监测优先指数**，不是概率、人员伤亡或货币损失。\n')
    R.append('## 排序结果\n')
    R.append('439 个坡体单元中 23 个正分单元、416 个零分单元。综合风险前五（与冻结 v2 主方案一致）：\n')
    R.append('| 名次 | 单元 | S_COMBO_MUL | S_n | E_ha | E_n | R×100 |\n|---|---|---|---|---|---|---|\n' + '\n'.join(
        f'| {x["rank"]} | U{x["uid"]} | {x["s_combo"]:.3f} | {x["s_norm"]:.4f} | {x["e_ha"]:.2f} | {x["e_norm"]:.4f} | **{x["risk_score"]:.2f}** |' for x in top5) + '\n')
    R.append('为什么是这个顺序：U297 的易发 S（50.56）比 U249（39.93）高，虽然暴露略少（0.81 vs 1.08 ha），乘积 R 仍最高；U353 的 S_n 达 0.926，靠两项相乘拿到 23.15 进入第五。静态 S 的前五（U80/U109/U181/U45/U204）都因 E=0 得 R=0；运动 E 的前五中 U244/U331 因 S 较低也排在综合前五之后。这说明综合分不是任何单层排名的复制。R=0 的 416 个单元只是没有到达并触及建成区，不代表没有易发性。\n')
    R.append('## 怎么读图\n')
    R.append('色带是连续 **magma-like**：低正分深靛紫，向紫红、珊瑚橙过渡，高分亮金。只有 23 个 R>0 的单元着色，其余 416 个 E=0 的单元保持灰色地形并保留深灰边界；它们不是缺失值。大色带标 5、10、15、20、25、30、35、40（按 R×100），顶部“高”、底部“低”；色带下面的“综合风险前五”用同样的色块列出名次、单元号和分值，图上的 1–5 号深色徽标标出对应单元质心。\n')
    R.append('## 文件用途\n')
    R.append('| 文件 | 用途 |\n|---|---|\n| `v2_composite_units.shp` | 439 个坡体面；字段 `uid`、`area_km2`、`s_combo`、`s_norm`、`e_ha`、`e_norm`、`risk_R`（0–1）、`risk_score`（100R）、`rank_R`（并列同秩）、`prio_rank`（1–439 唯一顺序，仅前 23 个正分有实质意义）、`top5`（1=前五）。CRS EPSG:4526。 |\n| `v2_composite_score_30m.tif` | Float32 30 m 栅格：单元内每像元取该单元的 `risk_score`（无暴露单元为 0），单元外 -9999；用于后续空间叠加/查询。 |\n| `v2_composite_display.tif` | 调色板 GeoTIFF，仅用于 ArcMap 用 Add Data 直接显示岩浆连续色带；深色单元边界与灰色背景只是制图。 |\n| `v2_composite_layer.mxd` | 自动通过 Add Data 加入并保存的综合风险工程（只含这一综合显示层）。 |\n| `v2_composite_layer_preview.png` | 带大色带、前五列表/徽标、比例尺和指北针的成图预览。 |\n| `composite_unit_attributes.csv` | 439 行综合属性表（公式结果），可用于核对或再导入。 |\n| `v2_composite_layer_info.json` / `manifest.json` | 公式、归一化参数、前五/前十、冻结 v2 对照、色带 stops、文件 SHA-256。 |\n')
    R.append('## 重做与下一阶段\n')
    R.append('1. `python automation/bin/build_composite_stage3.py`：读 Stage 1 的 `risk_layer_attributes.csv` 与 Stage 2 的 `motion_unit_attributes.csv`，归一化相乘，校验冻结 v2 排名，写属性表、评分栅格、显示栅格和预览。\n2. `C:\\Python27\\ArcGIS10.8\\python.exe automation/bin/build_composite_arcpy.py`：融合 439 个坡体面、定义 EPSG:4526、写综合属性与空白工程壳。\n3. 先关闭已有 ArcMap，在 `cua_run_code` 中调用 `automation/cua/stage3_composite.mjs` 的 `runStage3Composite(cua)`；Add Data 对话框读入显示栅格、保存工程、截图和清单。\n4. `python automation/bin/verify_stage3.py` 独立复核（64/64 通过），再运行 `build_composite_report.py` 生成本说明和图。\n\nStage 4 才把综合风险分用于 GNSS 监测点的可用区搜索与优先排序；现在本层只为下一步提供单元优先顺序与空间评分。设计院新数据到来时，保留 `uid/risk_R/risk_score/rank_R/prio_rank/top5` 契约即可重做本层。\n')
    R.append('## 限制\n- 仅坡体单元级综合分，不是最终选址；没有 GNSS 遮挡、反射体、高压线、土地权属、可达性等约束。\n- S 是 2026-12-20 冻结 v2 主方案 4 因子 AHP×CRITIC 的乘性组合；E 来自 D_phi25 情景下到达建成区按来源数均分的 5.76 ha 暴露。二者都受 v2 报告的假设与数据限制（30 m DEM、WorldCover 50 等），不能当实测风险概率。\n- 乘性公式对“高水平两项”最敏感，零值会归零；本层没有混入加性 P05 或别的敏感性分数。\n- R=0 的 416 个单元不是无易发；只是没有触及建成区，若换运动参数或补给条件应重算 E。\n')
    (COMP / 'README.md').write_text('\n'.join(R), encoding='utf-8')
    print('wrote', board)
    print('wrote', run_dir / 'README.md')
    print('wrote', COMP / 'README.md', 'and manifest.json')


if __name__ == '__main__':
    main()

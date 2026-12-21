# -*- coding: utf-8 -*-
"""Stage-4 evidence board, run README, GNSS layer README + manifest."""
import argparse
import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
GNSS = ROOT / 'layers' / 'gnss'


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
    d.text((74, 48), 'GNSS 可用区层 · 自动操作实拍', font=font(72, True), fill=bright)
    d.text((80, 152), 'Stage 4   ·   ArcMap 10.8   ·   电脑实际操作 + 全分辨率截图', font=font(29), fill=cyan)
    for i, c in enumerate([(61, 220, 132), (244, 190, 63), (226, 83, 83), (64, 205, 226)]):
        d.rectangle([W - 250 + i * 38, 66, W - 250 + i * 38 + 26, 92], fill=c)
    shots = {s['name']: s for s in manifest['screenshots']}
    tiles = [
        ('01', '操作前', '空工程已打开', '01_blank_gnss_project'),
        ('02', '中间截图', 'Add Data 填入 GNSS 显示栅格', '02_add_data_dialog'),
        ('03', '渲染结果', 'GNSS 可用区层进入 ArcMap', '03_gnss_layer_rendered'),
        ('04', '写回工程', '保存后的 GNSS 可用区工程', '04_saved_gnss_project'),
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
    ap.add_argument('--run', default='stage4_gnss_2026-12-21')
    args = ap.parse_args()
    run_dir = ROOT / 'automation' / 'runs' / args.run
    mf = json.loads((run_dir / 'manifest.json').read_text(encoding='utf-8'))
    val = json.loads((run_dir / 'validation_report.json').read_text(encoding='utf-8'))
    if mf.get('status') != 'ok' or not val.get('ok'):
        raise SystemExit('manifest/validation not both ok; refusing to publish report')
    board = make_board(run_dir, mf)
    info = json.loads((GNSS / 'v2_gnss_layer_info.json').read_text(encoding='utf-8'))
    counts = info['counts']
    rec = pd.read_csv(GNSS / 'gnss_recommended_points.csv')
    usum = pd.read_csv(GNSS / 'gnss_unit_summary.csv')
    top5 = usum[usum['priority_rank'] <= 5].sort_values('priority_rank')
    rec_txt = '；'.join('U%d（%s，遮挡 %.2f°）' % (int(r.uid), 'A' if int(r.tier) == 2 else 'B', float(r.occlusion_deg))
                         for r in rec.itertuples())

    L = []
    L.append('# 阶段 4 运行记录：GNSS 监测点可用区层在 ArcMap 中的自动加载与截图\n')
    L.append(f'运行号 `{args.run}` · 状态 **{mf["status"].upper()}** · 独立验证 **{val["passed"]}/{val["total"]} 项通过**。\n')
    L.append('![阶段 4 自动操作实拍](evidence_board.png)\n')
    L.append('第四层把前三个阶段的风险排序接到 GNSS 监测点选址的初始筛选上：只在 Stage 3 综合风险 `R>0` 的 23 个暴露坡体里找地面开阔、坡度可站、远离建成区/水体代理反射源的像元，输出用地区块而不是最终建站批准。\n')
    L.append('## 可用区筛选规则\n')
    L.append('- 范围：仅 Stage 3 的 23 个 R>0 坡体（2,197 个 30 m 格）；R=0 或非坡体单元不在本轮筛选里，否则会给出没有风险意义的“可用区”。\n- 地形通视：沿用前文 v2 射线法（36 方位、每 10°、600 m、30 m 步长、原 30 m DEM 双线性、观测高度 +2 m），最大遮挡角 **≤15°**。遮挡>15°的格不纳入可用区。\n- 地表/坡度：坡度 10–28°、WorldCover 不为建成区(50)/永久水体(80)。前文 v2 用坡度 10–28° 做过 GNSS 候选初筛，这里保留为工程适宜代理；它不是 DZ/T 规范条文。\n- 可计算的代理缓冲：到最近建成区格中心和最近永久水体格中心的距离。**A 优先可用区**需两者都 ≥200 m；**B 条件可用区**是地形通视通过但任一缓冲不足 200 m，需要现场核查或退到更开阔处。\n')
    L.append(f'- 结果：候选地表格 943 个；地形通视通过 **{counts["terrain_pass_cells"]} 格**，其中 A **{counts["tierA_cells"]} 格 = {counts["tierA_area_ha"]} ha**、B **{counts["tierB_cells"]} 格 = {counts["tierB_area_ha"]} ha**，合计 **{counts["usable_cells"]} 格 = {counts["usable_area_ha"]} ha**，连成 {counts["zones"]} 个 8 邻域连续可用区块。\n')
    L.append('- 前五综合优先坡体内的可用区：' + '；'.join(f'U{int(r.uid)} {int(r.usable_cells)} 格 {r.usable_area_ha:.2f} ha（A {int(r.tierA_cells)} / B {int(r.tierB_cells)}）' for r in top5.itertuples()) + f'。前五合计 {counts["top5_usable_cells"]} 格 {counts["top5_usable_area_ha"]} ha，其中 A 仅 {counts["top5_tierA_cells"]} 格、B {counts["top5_tierB_cells"]} 格。\n')
    L.append('## 推荐核查点（筛选建议，不是建站点）\n')
    L.append('每个前五坡体选 1 个：优先 A 级，其次遮挡角更小，若同则按格位排序。' + rec_txt + '。U297 与 U353 落在地形与 200 m 建成区/水体缓冲代理均为 A 的格；U249、U275、U274 目前都是 B，因为离建成区 <200 m（108–162 m）或水体缓冲不足。\n')
    L.append('| 编号 | 单元 | 等级 | 遮挡角° | 坡度° | 高程 m | 距建成区 m | 距水体 m | X (EPSG:4526) | Y |\n|---|---|---|---|---|---|---|---|---|---|\n' + '\n'.join(
        f'| {int(r.priority_rank)} | U{int(r.uid)} | {"A" if int(r.tier)==2 else "B"} | {r.occlusion_deg:.2f} | {r.slope_deg:.1f} | {r.elev_m:.1f} | {r.dist_built_m:.1f} | {r.dist_water_m:.1f} | {r.x:.1f} | {r.y:.1f} |' for r in rec.itertuples()) + '\n')
    L.append('## 前文知识与未能计算的项\n')
    L.append('按 DZ/T 0460-2023 的前文阅读笔记，我们只把能在现有数据上计算的条目做成了筛选：障碍物高度角≤15°、距反射体/水体>200 m（用 WorldCover 建成区/永久水体作代理）。**以下不能由这份 30 m 数据验证，全部留给现场核查**：距高压线/微波通道≥50 m、距大功率无线电/电视台>200 m（没有线路或发射塔图层）；树冠/建筑高度造成的遮挡与多路径（WorldCover 10 覆盖候选区多数像元，30 m DEM 测不到单株树/楼）；24 h 观测数据可用率>85%、多路径<0.5 m、年沉降<2 mm；土地权属、供电通信和防雷。所以 A 不是“合规通过”，B 也不是“淘汰”，两者都只是踏勘顺序。\n')
    L.append('## 真实 ArcMap 操作\n')
    for i, st in enumerate(mf['steps'], 1):
        L.append(f'{i}. {st["title"]}（{st["status"]}）。')
    L.append('')
    L.append('显示用 `v2_gnss_display.tif` 是以调色板烧入分类与背景的栅格：绿色 A、金色 B、白色晕圈只是总览尺度下的定位提示（不计面积）；深紫是综合风险正分单元，深色边界为前五优先坡体。四张截图 3840×2088（对话框 739×501）为真实 ArcMap 窗口，保存工程含显示栅格 `v2_gnss_display.tif`。\n')
    L.append('## 文件与复核\n')
    L.append('- `v2_gnss_usable_class_30m.tif`：UInt8 分类 0/1/2（A=2 44 格、B=1 108 格）；没有晕圈；范围外 0。\n- `v2_gnss_occlusion_deg_30m.tif`：Float32，23 个正风险单元 2,197 格的地形遮挡角，-9999 为未评估；可用 `occlusion≤15°` 自行复查。\n- `v2_gnss_usable_zones.shp`：38 个连续可用区块（38 个要素，区号、uid、等级、格数、面积 ha、遮挡 min/mean/max、距建成区/水体最小值、综合风险、优先名次）；`gnss_usable_zones.csv` 同表。\n- `v2_gnss_usable_cells.shp`：152 个 30 m 方形可用格多边形；`gnss_zone_cells.csv` 同表含 zone_id。\n- `v2_gnss_recommended_points.shp`：5 个推荐核查点；`gnss_recommended_points.csv` 同表；验证器会独立重算每一格的遮挡和距离、重新判定 A/B、重算质心和推荐规则。\n- `gnss_usable_cells.csv`：943 行所有地表合格格及遮挡角、>15°方位数、距离、等级；`gnss_unit_summary.csv`：23 个 R>0 单元的统计。\n- 独立校验 `validation_report.json`（70/70 通过）、`v2_gnss_layer_info.json`、`layers/gnss/manifest.json`。\n')
    L.append('边界：本层是初选可用区，不是建站批准、不是最终监测网；四阶段链路的数值层、显示工程和 CUA 实拍清单都已落盘。设计院提供更高精度 DEM/DSM、线路/发射塔、权属或现场观测后，可替换条件重算本层。\n')
    (run_dir / 'README.md').write_text('\n'.join(L), encoding='utf-8')

    files = [
        'v2_gnss_layer_preview.png', 'v2_gnss_display.tif', 'v2_gnss_usable_class_30m.tif', 'v2_gnss_occlusion_deg_30m.tif',
        'gnss_usable_cells.csv', 'gnss_zone_cells.csv', 'gnss_usable_zones.csv', 'gnss_unit_summary.csv', 'gnss_recommended_points.csv',
        'v2_gnss_layer_info.json', 'v2_gnss_layer.mxd',
        'v2_gnss_usable_cells.shp', 'v2_gnss_usable_cells.shx', 'v2_gnss_usable_cells.dbf', 'v2_gnss_usable_cells.prj', 'v2_gnss_usable_cells.cpg', 'v2_gnss_usable_cells.shp.xml',
        'v2_gnss_usable_zones.shp', 'v2_gnss_usable_zones.shx', 'v2_gnss_usable_zones.dbf', 'v2_gnss_usable_zones.prj', 'v2_gnss_usable_zones.cpg', 'v2_gnss_usable_zones.shp.xml', 'v2_gnss_usable_zones.sbn', 'v2_gnss_usable_zones.sbx',
        'v2_gnss_recommended_points.shp', 'v2_gnss_recommended_points.shx', 'v2_gnss_recommended_points.dbf', 'v2_gnss_recommended_points.prj', 'v2_gnss_recommended_points.cpg', 'v2_gnss_recommended_points.shp.xml',
    ]
    for f in files:
        if not (GNSS / f).exists():
            raise SystemExit('GNSS layer manifest file missing: ' + f)
    manifest = {
        'schema': 'dsh-gnss-usable-area/v1', 'stage': 'stage-4-gnss-monitoring-usable-area-layer',
        'generated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'),
        'scope_positive_risk_units': 23, 'scope_cells': 2197, 'eligible_surface_cells': 943,
        'counts': counts, 'method': info['method'], 'recommended_points': info['recommended_points'],
        'contains_GNSS_usable_area': True, 'final_station_approval': False,
        'field_verification_required': info['not_tested_field_required'],
        'files': [{'file': f, 'bytes': (GNSS / f).stat().st_size, 'sha256': sha256(GNSS / f)} for f in files],
        'run_record': f'automation/runs/{args.run}/README.md',
    }
    (GNSS / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')

    R = []
    R.append('# 阶段 4 图层：GNSS 监测点可用区（初选）\n')
    R.append('> 第四层：在综合风险前五/正风险坡体内，按前文 GNSS 知识与可计算约束筛出可用格/连续区块，并给前五各 1 个推荐核查点。**是初选可用区，不是建站批准或最终监测网**。\n')
    R.append('![GNSS 监测点可用区层预览](v2_gnss_layer_preview.png)\n')
    R.append('## 这层回答什么\n')
    R.append('综合风险分告诉我们哪些坡体值得优先监测；这层回答这些坡体里哪些 30 m 格在现有数据下值得先去现场核查。范围只取 Stage 3 的 23 个 `R>0` 坡体（2,197 个格），避免在无综合风险的区域给出没有意义的可用区。先用地形遮挡按前文 v2 相同的 36 方位/600 m/30 m 双线性 DEM/+2 m 射线法计算，要求最大遮挡角≤15°；再要求坡度 10–28°、地表不为 WorldCover 建成区或永久水体；最后用距最近建成区与永久水体的格心距离做 >200 m 代理缓冲，区分为 A/B。\n')
    R.append('## A / B 怎么读，数字是什么\n')
    R.append('- **A 优先可用区（绿色）**：地形遮挡≤15°，且距建成区、距永久水体都 ≥200 m（代理缓冲通过）。44 格，3.96 ha。\n- **B 条件可用区（金色）**：地形遮挡与坡度/地表通过，但距建成区或水体不足 200 m，需现场核查反射/多径环境或换更开阔处。108 格，9.72 ha。\n- 合计 152 格 = **13.68 ha**，共 38 个 8 邻域连续区块。23 个正风险单元里室外坡面合格格 943 个，其中只有 152 个地形遮挡≤15°。\n')
    R.append('前五综合优先坡体的可用格：U297 29 格（2.61 ha，A 6/B 23）、U249 6 格（0.54 ha，A 0/B 6）、U275 8 格（0.72 ha，A 0/B 8）、U274 10 格（0.90 ha，A 0/B 10）、U353 2 格（0.18 ha，A 2/B 0）；前五合计 55 格 4.95 ha（A 8/B 47）。A 级前五集中在 U297、U353；U249/U275/U274 的可用格都离建成区 108–162 m，只能列 B 待核。\n')
    R.append('## 推荐核查点（各前五坡体 1 个）\n')
    R.append('优先取 A 级，同一等级取遮挡最小的一格。图上用菱形编号标出，右侧列表与表一致。\n')
    R.append('| 编号 | 单元 | 等级 | 遮挡角° | 坡度° | 距建成区 m | 距水体 m | X | Y |\n|---|---|---|---|---|---|---|---|---|\n' + '\n'.join(
        f'| {int(r.priority_rank)} | U{int(r.uid)} | {"A" if int(r.tier)==2 else "B"} | {r.occlusion_deg:.2f} | {r.slope_deg:.1f} | {r.dist_built_m:.1f} | {r.dist_water_m:.1f} | {r.x:.1f} | {r.y:.1f} |' for r in rec.itertuples()) + '\n')
    R.append('这些点只是踏勘样本：U297 与 U353 是 A 级；U249/U275/U274 均为 B 级（离建成区<200 m）。v2 早先的 13 个高程带候选仍单独保留在 `data/v2/out/gnss_v2.csv`，与此处的全格可用区不是同一层；本层不改 Stage 1–3 或 v2 数据。\n')
    R.append('## 图例与整饰\n')
    R.append('底图用地理地形阴影；深紫填充是 Stage 3 的 R>0 正风险坡体，较深的紫色加深色粗边为综合风险前五。绿色格为 A，金色格为 B；白色一个像元宽的晕圈只是总览尺度下的定位提示，**不计入可用面积**（数值分类栅格无晕圈）。右侧大图例给出 A/B、优先坡体、推荐核查点及筛选口径；图上菱形数字对应前五推荐核查点。\n')
    R.append('## 文件用途\n')
    R.append('| 文件 | 用途 |\n|---|---|\n| `v2_gnss_usable_class_30m.tif` | 数值分类 UInt8：0 不满足或不在 23 个正风险单元内，1=B 条件可用，2=A 优先可用；44 个 A、108 个 B。 |\n| `v2_gnss_occlusion_deg_30m.tif` | Float32 地形遮挡角（°），23 个正风险单元全部 2,197 格已评估，之外 -9999；用于复核≤15°。 |\n| `v2_gnss_usable_zones.shp` | 38 个连续可用区块面（EPSG:4526）：`zone_id, uid, tier, n_cells, area_ha, occ_min, occ_mean, occ_max, db_min, dw_min, risk_sc, prio_rank`。tier 2=A，1=B。 |\n| `v2_gnss_usable_cells.shp` | 152 个可用格的 30 m 方形面；字段 `zone_id, uid, tier, occ_deg, slope_deg, db_m, dw_m, risk_sc, prio_rank`。 |\n| `v2_gnss_recommended_points.shp` | 5 个推荐核查点，字段 `uid, prio_rank, tier, occ_deg, slope_deg, db_m, dw_m, risk_sc`；位置是筛选点，不是已批准建站点。 |\n| `gnss_usable_cells.csv` | 943 行所有地表合格格的遮挡/坡度/距离/等级（含 0 级），可作条件筛选底表。 |\n| `gnss_zone_cells.csv` / `gnss_usable_zones.csv` / `gnss_unit_summary.csv` / `gnss_recommended_points.csv` | 可用格、连续区块、23 单元统计、5 推荐点的表。 |\n| `v2_gnss_display.tif` | 调色板显示栅格，嵌入黑色边界/分类颜色与白色定位晕圈，仅供 ArcMap Add Data 读图；不用于数值计算。 |\n| `v2_gnss_layer.mxd` | 自动用 Add Data 读入显示栅格并保存的 GNSS 工程。 |\n| `v2_gnss_layer_preview.png` | 带大图例、口径、前五核查点列表与编号的成图。 |\n| `v2_gnss_layer_info.json` / `manifest.json` | 方法、阈值、计数、推荐点、未测项和文件哈希。 |\n')
    R.append('## 前文约束与本层取舍（必须一起读）\n')
    R.append('DZ/T 0460-2023（前文阅读笔记）里的硬约束包括障碍物高度角≤15°、距强反射体/水体/高大建筑>200 m、距高压线/微波通道≥50 m、距大功率无线电/电视台>200 m、24 h 数据可用率>85%、多路径<0.5 m、基准站稳定（年沉降<2 mm）。本层只用现有数据计算了地形遮挡≤15°和 WorldCover 建成区/永久水体的>200 m 代理缓冲，外加前文 v2 的坡度 10–28°筛选；**其余全部未验证**：没有高压线/微波/电视台图层；30 m DEM 与 WorldCover 看不到树冠或建筑高度，不能测多路径；没有 24 h 观测；没有工程地质/权属/供电通信资料。所以 A/B 的恰当含义是“先去哪里踏勘”：A 的代理条件更完整，B 已明确接近代理反射体或水体；都必须在现场做 24 h 观测与多路径评估、叠加线路图层并核实桅杆/观测墩稳定性，不能当作建站审批。\n')
    R.append('## 重做与交接\n')
    R.append('1. `python automation/bin/build_gnss_stage4.py`：读取 Stage 3 综合表与 30 m DEM/slope/WorldCover，重算地形遮挡与距离代理，生成分类栅格、遮挡栅格、表、显示栅格、预览与信息。\n2. `C:\\Python27\\ArcGIS10.8\\python.exe automation/bin/build_gnss_arcpy.py`：生成 152 个可用格面、38 个连续区块面、5 个推荐点 shapefile（EPSG:4526）与空白 `v2_gnss_layer.mxd`。\n3. 关闭已有 ArcMap，在 `cua_run_code` 调用 `automation/cua/stage4_gnss.mjs` 的 `runStage4Gnss(cua)`：Add Data 对话框读入 `v2_gnss_display.tif`、截图并保存。\n4. `python automation/bin/verify_stage4.py --run stage4_gnss_2026-12-21`（70/70 通过），再运行 `build_gnss_report.py` 生成本说明和图。\n\n设计院若给更高精度 DEM/DSM、树冠/建筑高度、高压线/微波/发射塔、土地权属或现场观测，可直接替换/补充条件重算：分类栅格用 0/1/2 与列 `uid, zone_id, tier, occ_deg, slope_deg, db_m, dw_m, risk_sc, prio_rank`；连续区块与推荐点可重新生成。\n')
    (GNSS / 'README.md').write_text('\n'.join(R), encoding='utf-8')
    print('wrote', board)
    print('wrote', run_dir / 'README.md')
    print('wrote', GNSS / 'README.md', 'and manifest.json')


if __name__ == '__main__':
    main()

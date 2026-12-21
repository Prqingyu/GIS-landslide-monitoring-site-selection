// Stage 4 desktop scenario: open the clean GNSS usable-area shell in ArcMap
// 10.8, Add Data the classified GNSS display raster through the real dialog,
// capture before/intermediate/after screenshots, save and write the manifest.
// Boundary: screening-layer documentation; not an approved GNSS station design.
//
// Entry (inside DSH cua_run_code):
//   const {pathToFileURL} = await import('node:url');
//   const mod = await import(pathToFileURL('.../automation/cua/stage4_gnss.mjs').href);
//   await mod.runStage4Gnss(cua, {runId:'stage4_gnss_2026-12-21'});
//
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import {
  ROOT, ARCMAP_EXE, sleep, sha256File, waitFor, RunLog,
  getTree, lineId, dismissGettingStarted, closeFloatingToolbars,
  openProject, addDataViaDialog, waitLayerInToc,
} from './kit.mjs';

const GNSS_DIR = path.join(ROOT, 'layers', 'gnss');
const PROJECT_MXD = path.join(GNSS_DIR, 'v2_gnss_layer.mxd');
const DISPLAY_TIF = path.join(GNSS_DIR, 'v2_gnss_display.tif');
const PREVIEW_PNG = path.join(GNSS_DIR, 'v2_gnss_layer_preview.png');
const ZONES_SHP = path.join(GNSS_DIR, 'v2_gnss_usable_zones.shp');
const REC_CSV = path.join(GNSS_DIR, 'gnss_recommended_points.csv');

function gitHead() {
  try {
    return execFileSync('git', ['-C', ROOT, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
  } catch {
    return null;
  }
}

export async function runStage4Gnss(cua, opts = {}) {
  const runId = opts.runId || 'stage4_gnss_2026-12-21';
  const log = new RunLog('stage4-gnss-usable-area', runId, { fresh: true });
  log.data.title = 'Stage 4：GNSS 监测点可用区层在 ArcMap 10.8 中的自动加载与截图';
  log.data.summary = '在 Stage 3 的 23 个正综合风险坡体内，按 30 m DEM 36 方位/600 m 地形遮挡≤15°、坡度10–28°、非建成/水体筛选出 152 个 30 m 可用格（13.68 ha）；其中 A级（距建成区与水体均≥200 m 的代理缓冲通过）44 格 3.96 ha，B级条件可用 108 格 9.72 ha；为前五优先坡体各推荐 1 个核查点。仅为初选可用区，须现场核查，非建站审批。';
  log.data.git_head = gitHead();
  log.data.app = { name: 'ArcMap 10.8', executable: ARCMAP_EXE };
  log.data.artifacts = [
    'layers/gnss/v2_gnss_layer.mxd',
    'layers/gnss/v2_gnss_display.tif',
    'layers/gnss/v2_gnss_usable_class_30m.tif',
    'layers/gnss/v2_gnss_occlusion_deg_30m.tif',
    'layers/gnss/v2_gnss_usable_cells.shp',
    'layers/gnss/v2_gnss_usable_zones.shp',
    'layers/gnss/v2_gnss_recommended_points.shp',
    'layers/gnss/v2_gnss_layer_preview.png',
    'layers/gnss/gnss_usable_cells.csv',
    'layers/gnss/gnss_usable_zones.csv',
    'layers/gnss/gnss_recommended_points.csv',
    'layers/gnss/v2_gnss_layer_info.json',
  ].map((p) => ({ file: p, exists_at_start: fs.existsSync(path.join(ROOT, p)) }));
  log.data.limitations = [
    '这只是初选可用区：A/B 分级只基于可计算的 30m DEM 地形遮挡（36方位、600m、+2m）和 WorldCover 的建成区/水体代理距离；不是合规认证或最终建站结论。',
    'DZ/T 0460-2023 的高压线/微波通道≥50m、距大功率无线电/电视发射源>200m：项目没有线路/发射塔数据，未做判定，须叠加本地线路资料并现场核查。',
    '树冠/建筑冠层高度、24h 数据可用率>85%、多路径<0.5m、年沉降<2mm、供电/通信/防雷/土地权属：现有数据无法验证，全部需现场“三现”确认和观测测试。',
    '地形遮挡只按 36 方位×600m×30m DEM 双线性采样；WorldCover 10 覆盖 R>0 坡体的大部分，30m 网格无法分辨单株树/单栋楼；WorldCover 50/80 是粗代理，不是地物调查。',
    '筛选只覆盖 23 个正综合风险坡体；R=0 的坡体/非坡体单元不在本轮筛选范围内。A=44格3.96ha，B=108格9.72ha，合计152格13.68ha；前五优先坡体含55格4.95ha（A8+B47）。',
    '推荐核查点每个前五坡体只取 1 格（偏好 A 级，其次最低遮挡角），不是必须建站的位置，也不替代 v2 的 13 个高程带候选表；本层未重写 Stage1–3 文件。',
  ];
  log.data.design_institute_handoff = {
    intended_use: '设计院若提供高精度 DEM/DSM、建筑与树冠高度、高压线/微波/发射塔、土地权属或实测遮挡资料，可替换对应条件后重算 A/B 类和推荐点；可用区网格与分区/属性字段契约保留。',
    contract: '23 个正风险单元的 30m 网格；class 0/1/2；字段 uid, zone_id, tier, occ_deg, slope_deg, db_m, dw_m, risk_sc, prio_rank；每阶段数值可回溯到 Stage3 R 与 v2 地形。',
  };
  if (!fs.existsSync(PROJECT_MXD) || !fs.existsSync(DISPLAY_TIF) || !fs.existsSync(PREVIEW_PNG) || !fs.existsSync(ZONES_SHP) || !fs.existsSync(REC_CSV)) {
    log.write({ status: 'failed', error: 'Stage-4 inputs missing; run build_gnss_stage4.py then build_gnss_arcpy.py.' });
    throw new Error('Stage-4 inputs missing');
  }
  log.data.inputs = [PROJECT_MXD, DISPLAY_TIF, PREVIEW_PNG, ZONES_SHP, REC_CSV].map((p) => ({
    file: path.relative(ROOT, p).replace(/\\/g, '/'),
    bytes: fs.statSync(p).size,
    sha256: sha256File(p),
  }));

  let app = null;
  let main = null;
  try {
    const launched = await log.step('launch', '启动 ArcMap 10.8、关闭迟到的 Getting Started、清理浮动工具条', async () => {
      const running = await cua.listApps();
      if (running.some((w) => String(w.displayName || '').includes('ArcMap') && w.isRunning !== false)) {
        throw new Error('An ArcMap session is already open; close it before a clean staged run.');
      }
      app = await cua.getApp(ARCMAP_EXE);
      await waitFor(async () => {
        const ws = await app.getWindows();
        return ws.length > 0;
      }, { timeout: 40000, interval: 800, label: 'ArcMap start' });
      await sleep(1200);
      let sawGettingStarted = false;
      try {
        await waitFor(async () => {
          const ws = await app.getWindows();
          return ws.find((w) => w.title.includes('Getting Started')) || null;
        }, { timeout: 22000, interval: 500, label: 'Getting Started to appear' });
        sawGettingStarted = true;
      } catch {
        log.event('note', { purpose: 'GettingStarted-not-observed', timeout_ms: 22000 });
      }
      if (sawGettingStarted) await dismissGettingStarted(app, log);
      await sleep(900);
      await dismissGettingStarted(app, log);
      const info = await waitFor(async () => {
        const ws = await app.getWindows();
        return ws.find((w) => w.title.includes('ArcMap') && !w.title.includes('Getting Started') && w.bounds.width > 1500) || null;
      }, { timeout: 30000, label: 'ArcMap main window' });
      main = await app.getWindow(info.windowId);
      await sleep(800);
      await closeFloatingToolbars(main, log);
      log.event('note', { purpose: 'app-ready', main_window: info.windowId, title: info.title });
      return { mainWindowId: info.windowId, title: info.title };
    });
    log.data.app.main_window = launched.mainWindowId;

    await log.step('open-shell', '通过 Open 对话框打开空白 GNSS 可用区工程', async () => {
      await openProject(app, main, PROJECT_MXD, log);
      const ws = await app.getWindows();
      const now = ws.find((w) => w.windowId === main.windowId);
      log.check('project title shows v2_gnss_layer.mxd', Boolean(now && now.title.includes('v2_gnss_layer.mxd')), now ? now.title : 'window missing');
      await log.screenshot('01_blank_gnss_project', {
        window: main, full: true,
        title: '空白 GNSS 可用区工程在 ArcMap 中打开',
        caption: '01｜空白工程：GNSS 可用区与推荐核查点尚未读入。',
        note: 'After opening the blank GNSS usable-area shell via the Open dialog; before any Add Data.',
      });
    });

    let addDialog = null;
    await log.step('add-data', '用 Add Data 对话框读入 GNSS 可用区显示栅格', async () => {
      const r = await addDataViaDialog(app, main, DISPLAY_TIF, log);
      addDialog = r.dlg;
      log.data.app.add_dialog_window = r.dialogInfo.windowId;
      const rec = log.screenshot('02_add_data_dialog', {
        window: addDialog, full: false, minWidth: 500, minHeight: 300,
        title: 'ArcMap Add Data 对话框中填入 GNSS 可用区显示栅格路径',
        caption: '02｜Add Data 对话框：Name 框内填入 v2_gnss_display.tif 的路径。',
        note: 'Add Data dialog filled with the GNSS usable-area display GeoTIFF path; Add not yet invoked in this frame.',
      });
      log.data.app.add_dialog_screenshot = { name: rec.name, file: rec.file };
    });

    await log.step('confirm-add', '确认 Add，验证 GNSS 可用区层进入内容列表并按嵌入色表渲染', async () => {
      if (!addDialog) throw new Error('Add Data dialog handle missing');
      const dt = await getTree(addDialog, { maxElements: 800, maxDepth: 14 });
      const line = dt.split('\n').find((x) => x.includes('Button "Add"') && x.includes('"Invoke"'));
      if (!line) throw new Error('Add Data Add button not found');
      await addDialog.invoke(lineId(line));
      log.event('invoke', { purpose: 'add-data-confirm', file: DISPLAY_TIF });
      await waitFor(async () => {
        const ws = await app.getWindows();
        return !ws.some((w) => w.title === 'Add Data');
      }, { timeout: 15000, label: 'Add Data dialog close' });
      const layerLine = await waitLayerInToc(main, path.basename(DISPLAY_TIF), log);
      await sleep(5000);
      log.check('GNSS usable-area display layer present in TOC', Boolean(layerLine), layerLine ? layerLine.trim().slice(0, 200) : 'not found');
      const tr = await getTree(main, { maxElements: 1800, maxDepth: 16 });
      log.check('project still titled v2_gnss_layer.mxd', tr.split('\n')[0].includes('v2_gnss_layer.mxd'), tr.split('\n')[0]);
      const shot = log.screenshot('03_gnss_layer_rendered', {
        window: main, full: true,
        title: 'GNSS 监测点可用区层在 ArcMap 10.8 中渲染',
        caption: '03｜GNSS 可用区层已加入数据框：绿色=A 优先可用格，黄色=B 条件可用格；深紫为综合风险正分单元，深边为前五坡体。',
        note: 'After Add Data of v2_gnss_display.tif through ArcMap GUI; screenshot before project save.',
      });
      log.check('rendered screenshot is full-res foreground', shot.width >= 3000 && shot.height >= 1500 && shot.foreground_target === true,
        `${shot.width}x${shot.height}; fg=${shot.foreground_target}`);
    });

    await log.step('save-project', '保存 GNSS 可用区工程并确认 MXD 写回文件', async () => {
      const mtimeBefore = fs.statSync(PROJECT_MXD).mtimeMs;
      const sizeBefore = fs.statSync(PROJECT_MXD).size;
      const tr = await getTree(main, { maxElements: 2200, maxDepth: 16 });
      const sl = tr.split('\n').find((x) => x.includes('Button "Save"') && x.includes('"Invoke"'));
      if (!sl) throw new Error('Save toolbar button not enabled/found');
      await main.invoke(lineId(sl));
      log.event('invoke', { purpose: 'save-project', file: PROJECT_MXD });
      await sleep(1800);
      const st = fs.statSync(PROJECT_MXD);
      const changed = st.mtimeMs > mtimeBefore;
      log.check('MXD mtime changed after Save', changed, `before=${mtimeBefore}, after=${st.mtimeMs}, size ${sizeBefore}->${st.size}`);
      if (!changed) throw new Error('ArcMap Save did not update the GNSS usable-area MXD file');
      log.screenshot('04_saved_gnss_project', {
        window: main, full: false,
        title: '保存后的 GNSS 可用区工程状态',
        caption: '04｜保存后的 GNSS 可用区工程：可用格分级与优先坡体底图保留。',
        note: 'After invoking the ArcMap Save toolbar button.',
      });
      log.data.outputs = [PROJECT_MXD, DISPLAY_TIF].map((p) => ({
        file: path.relative(ROOT, p).replace(/\\/g, '/'),
        bytes: fs.statSync(p).size,
        sha256: sha256File(p),
      }));
    });

    log.write({
      status: 'ok',
      app: log.data.app,
      stage_boundary: 'GNSS screening usable-area layer only; field verification required; not an approved station design or monitor network plan',
    });
    return log.data;
  } catch (e) {
    log.data.error = String(e && e.stack ? e.stack : e);
    log.write({ status: 'failed', error: log.data.error });
    throw e;
  }
}

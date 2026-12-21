// Stage 2 visual revision: open the clean arrow-display motion shell in
// ArcMap 10.8, add v2_motion_display_arrows.tif (arrival heat ramp + direction
// arrows for the 23 exposed landslide bodies) through the real Add Data
// dialog, capture screenshots, save and write the evidence manifest.
//
// Entry (inside DSH cua_run_code):
//   const {pathToFileURL} = await import('node:url');
//   const mod = await import(pathToFileURL('.../automation/cua/stage2_motion_arrows.mjs').href);
//   await mod.runStage2MotionArrows(cua, {runId:'stage2_motion_arrows_2026-12-21'});
//
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import {
  ROOT, ARCMAP_EXE, sleep, sha256File, waitFor, RunLog,
  getTree, lineId, dismissGettingStarted, closeFloatingToolbars,
  openProject, addDataViaDialog, waitLayerInToc,
} from './kit.mjs';

const MOTION_DIR = path.join(ROOT, 'layers', 'motion');
const PROJECT_MXD = path.join(MOTION_DIR, 'v2_motion_layer_arrows.mxd');
const DISPLAY_TIF = path.join(MOTION_DIR, 'v2_motion_display_arrows.tif');
const PREVIEW_PNG = path.join(MOTION_DIR, 'v2_motion_layer_preview.png');
const ARROW_CSV = path.join(MOTION_DIR, 'motion_direction_arrows.csv');

function gitHead() {
  try {
    return execFileSync('git', ['-C', ROOT, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
  } catch {
    return null;
  }
}

export async function runStage2MotionArrows(cua, opts = {}) {
  const runId = opts.runId || 'stage2_motion_arrows_2026-12-21';
  const log = new RunLog('stage2-motion-arrows', runId, { fresh: true });
  log.data.title = 'Stage 2 修订：物理模拟运动层增加坡体运动方向箭头，并在 ArcMap 10.8 中实拍';
  log.data.summary = '在原 D_phi25 运动到达重叠热色带上增加净运动方向箭头：23 个触及建成区的坡体各一支（源区质心 → 加权到达建成区质心），青色为暴露 E 前五、白色为其余暴露单元；箭头长度仅为视觉最小长度，方向来自模拟质心向量。';
  log.data.git_head = gitHead();
  log.data.app = { name: 'ArcMap 10.8', executable: ARCMAP_EXE };
  log.data.artifacts = [
    'layers/motion/v2_motion_layer.mxd',
    'layers/motion/v2_motion_display.tif',
    'layers/motion/v2_motion_layer_arrows.mxd',
    'layers/motion/v2_motion_display_arrows.tif',
    'layers/motion/v2_motion_layer_preview.png',
    'layers/motion/motion_direction_arrows.csv',
    'layers/motion/v2_motion_arrows.shp',
    'layers/motion/motion_direction_arrows_info.json',
  ].map((p) => ({ file: p, exists_at_start: fs.existsSync(path.join(ROOT, p)) }));
  log.data.limitations = [
    '箭头只标 23 个 E>0 的暴露坡体；其余 416 个坡体 E=0，不画箭头，避免 439 支箭头遮挡。它们仍显示在到达热色带背景中。',
    '箭头方向 = 源格质心 → 按 1/n(c) 加权的到达建成区质心；不是单条流线，也不表示每个分支的方向。',
    '为读图清楚，实际质心距不足 400 m 的箭头沿同一方向延长到 400 m 视觉长度，箭头端固定在建成区质心、尾向后拉；箭头长度不是行程/距离比例。真值见 motion_direction_arrows.csv 与 v2_motion_arrows.shp（真实源→暴露质心线段）。',
    '青色 = 暴露 E_ha 前五（U249、U297、U275、U244、U331）；白色 = 其余 18 个暴露坡体。',
    'ArcMap 显示用的是把箭头烧进 30 m 调色板栅格 v2_motion_display_arrows.tif 的版本；原 v2_motion_display.tif 与数值栅格未被改动。显示栅格新增调色板索引 202 轮廓、203 白箭头、204 青箭头。',
    '本修订仍只是运动/暴露层，未乘静态 S，不含综合风险分与 GNSS 可用区；综合分和 GNSS 的既有产物不改。',
  ];
  log.data.design_institute_handoff = {
    intended_use: '后续设计院运动模型给出更可靠的到达/流向时，可沿用 motion_direction_arrows.csv 字段契约（uid, source/exposed 质心, azimuth, tail/head 显示坐标）重算箭头并重新出图。',
    contract: 'uid 与 23 个暴露单元；source_east/north, exposed_east/north, azimuth clockwise from north；阴影显示坐标 tail/head 与 source_to_exposed_m 分开保留。',
  };
  if (!fs.existsSync(PROJECT_MXD) || !fs.existsSync(DISPLAY_TIF) || !fs.existsSync(PREVIEW_PNG) || !fs.existsSync(ARROW_CSV)) {
    log.write({ status: 'failed', error: 'Stage-2 arrow inputs missing; run build_motion_arrows.py and build_motion_arrows_arcpy.py.' });
    throw new Error('Stage-2 arrow inputs missing');
  }
  log.data.inputs = [PROJECT_MXD, DISPLAY_TIF, PREVIEW_PNG, ARROW_CSV].map((p) => ({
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

    await log.step('open-shell', '通过 Open 对话框打开空白箭头版运动工程', async () => {
      await openProject(app, main, PROJECT_MXD, log);
      const ws = await app.getWindows();
      const now = ws.find((w) => w.windowId === main.windowId);
      log.check('project title shows v2_motion_layer_arrows.mxd', Boolean(now && now.title.includes('v2_motion_layer_arrows.mxd')), now ? now.title : 'window missing');
      await log.screenshot('01_blank_motion_arrows_project', {
        window: main, full: true,
        title: '空白箭头版运动层工程在 ArcMap 中打开',
        caption: '01｜空白箭头版运动工程：所有箭头与到达热色带都尚未读入。',
        note: 'After opening the blank motion-arrows shell via the Open dialog; before any Add Data.',
      });
    });

    let addDialog = null;
    await log.step('add-data', '用 Add Data 对话框读入带箭头的运动显示栅格', async () => {
      const r = await addDataViaDialog(app, main, DISPLAY_TIF, log);
      addDialog = r.dlg;
      log.data.app.add_dialog_window = r.dialogInfo.windowId;
      const rec = log.screenshot('02_add_data_dialog', {
        window: addDialog, full: false, minWidth: 500, minHeight: 300,
        title: 'ArcMap Add Data 对话框中填入带箭头的运动显示栅格路径',
        caption: '02｜Add Data 对话框：Name 框内填入 v2_motion_display_arrows.tif 的路径。',
        note: 'Add Data dialog filled with the arrow-overlay display GeoTIFF path; Add not yet invoked in this frame.',
      });
      log.data.app.add_dialog_screenshot = { name: rec.name, file: rec.file };
    });

    await log.step('confirm-add', '确认 Add，验证带箭头的运动层进入内容列表并按嵌入色表渲染', async () => {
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
      log.check('arrow motion display layer present in TOC', Boolean(layerLine), layerLine ? layerLine.trim().slice(0, 200) : 'not found');
      const tr = await getTree(main, { maxElements: 1800, maxDepth: 16 });
      log.check('project still titled v2_motion_layer_arrows.mxd', tr.split('\n')[0].includes('v2_motion_layer_arrows.mxd'), tr.split('\n')[0]);
      const shot = log.screenshot('03_motion_arrows_layer_rendered', {
        window: main, full: true,
        title: '带运动方向箭头的物理模拟运动层在 ArcMap 10.8 中渲染',
        caption: '03｜箭头版运动层已加入数据框：浅金→深酒红为到达重叠，青色/白色箭头为暴露坡体的净运动方向。',
        note: 'After Add Data of v2_motion_display_arrows.tif through ArcMap GUI; screenshot before project save.',
      });
      log.check('rendered screenshot is full-res foreground', shot.width >= 3000 && shot.height >= 1500 && shot.foreground_target === true,
        `${shot.width}x${shot.height}; fg=${shot.foreground_target}`);
    });

    await log.step('save-project', '保存箭头版运动工程并确认 MXD 写回文件', async () => {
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
      if (!changed) throw new Error('ArcMap Save did not update the motion-arrows MXD file');
      log.screenshot('04_saved_motion_arrows_project', {
        window: main, full: false,
        title: '保存后的箭头版运动层工程状态',
        caption: '04｜保存后的箭头版运动工程：到达重叠热色带与净运动方向箭头同时保留。',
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
      stage_boundary: 'motion layer visual annotation revision only; no S product, composite risk change or GNSS usable area',
    });
    return log.data;
  } catch (e) {
    log.data.error = String(e && e.stack ? e.stack : e);
    log.write({ status: 'failed', error: log.data.error });
    throw e;
  }
}

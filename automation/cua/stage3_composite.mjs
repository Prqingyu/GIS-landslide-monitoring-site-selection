// Stage 3 desktop scenario: open the clean composite shell in ArcMap 10.8,
// Add Data the integrated-risk display raster through the real dialog, capture
// before/intermediate/after full-res screenshots, save and write the manifest.
// Boundary: composite unit-level risk score only; no GNSS usable area yet.
//
// Entry (inside DSH cua_run_code):
//   const {pathToFileURL} = await import('node:url');
//   const mod = await import(pathToFileURL('.../automation/cua/stage3_composite.mjs').href);
//   await mod.runStage3Composite(cua, {runId:'stage3_composite_2026-12-21'});
//
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import {
  ROOT, ARCMAP_EXE, sleep, sha256File, waitFor, RunLog,
  getTree, lineId, dismissGettingStarted, closeFloatingToolbars,
  openProject, addDataViaDialog, waitLayerInToc,
} from './kit.mjs';

const COMP_DIR = path.join(ROOT, 'layers', 'composite');
const PROJECT_MXD = path.join(COMP_DIR, 'v2_composite_layer.mxd');
const DISPLAY_TIF = path.join(COMP_DIR, 'v2_composite_display.tif');
const PREVIEW_PNG = path.join(COMP_DIR, 'v2_composite_layer_preview.png');
const ATTR_CSV = path.join(COMP_DIR, 'composite_unit_attributes.csv');

function gitHead() {
  try {
    return execFileSync('git', ['-C', ROOT, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
  } catch {
    return null;
  }
}

export async function runStage3Composite(cua, opts = {}) {
  const runId = opts.runId || 'stage3_composite_2026-12-21';
  const log = new RunLog('stage3-composite-risk', runId, { fresh: true });
  log.data.title = 'Stage 3：综合风险分（静态易发 S_n × 运动暴露 E_n）在 ArcMap 10.8 中的自动叠加与截图';
  log.data.summary = '把 Stage 1 的 S_COMBO_MUL 与 Stage 2 的 D_phi25 暴露 E 归一化后相乘：R = S_n × E_n，risk_score = 100R；439 个坡体单元中 23 个正分、前五为 U297/U249/U275/U274/U353。本层尚不含 GNSS 可用区或最终站址。';
  log.data.git_head = gitHead();
  log.data.app = { name: 'ArcMap 10.8', executable: ARCMAP_EXE };
  log.data.artifacts = [
    'layers/composite/v2_composite_layer.mxd',
    'layers/composite/v2_composite_display.tif',
    'layers/composite/v2_composite_score_30m.tif',
    'layers/composite/v2_composite_units.shp',
    'layers/composite/v2_composite_layer_preview.png',
    'layers/composite/composite_unit_attributes.csv',
    'layers/composite/v2_composite_layer_info.json',
  ].map((p) => ({ file: p, exists_at_start: fs.existsSync(path.join(ROOT, p)) }));
  log.data.limitations = [
    '本层是坡体单元级综合风险分 R = S_n × E_n（主方案），显示分 = 100R；尚未叠加 GNSS 约束，也不是最终监测站址。',
    'S 是 0–100 相对易发性指数；E 是 D_phi25 到达建成区的暴露面积；R 是相对监测优先指数，不是概率或货币损失。',
    '只有 23 个有建成区暴露的坡体单元 R>0；其余 416 个 E=0、R=0，不代表没有滑坡可能（S 仍可能高），只是本层在该运动情景下没有触及建成区。',
    '乘性方案要求“易发”与“暴露”同时不低；若需取舍不同的易发/暴露权衡，须另跑加性敏感性，本层不混入。',
    '显示色带为深靛紫（低正分）→紫红→珊瑚橙→亮金（高正分）；仅正暴露单元着色，灰色为 R=0 单元；只作读图，数值请读单波段评分栅格或 shapefile。',
    '依赖 Stage 1 的 S 与 Stage 2 的 D_phi25/E；它们由 v1 几何和 v2 冻结结果产生，不含设计院新数据。',
  ];
  log.data.design_institute_handoff = {
    intended_use: '后续设计院提供更实际的易发 S、运动参数/模型或暴露 E 时，按 uid 替换对应单元表后重跑本层；GNSS 层最后用综合风险分作为候选区的优先依据并与其它约束叠加。',
    stage_3_inputs: ['layers/risk/risk_layer_attributes.csv (s_combo)', 'layers/motion/motion_unit_attributes.csv (e_ha)'],
    contract: '439 个 uid；S_COMBO_MUL（或新 S）与 E_ha 非负；R = minmax(S) × (E/max E) 为主方案；保留 uid/risk_R/risk_score/rank_R/prio_rank 字段契约。',
  };

  if (!fs.existsSync(PROJECT_MXD) || !fs.existsSync(DISPLAY_TIF) || !fs.existsSync(PREVIEW_PNG) || !fs.existsSync(ATTR_CSV)) {
    log.write({ status: 'failed', error: 'Stage-3 inputs missing; run build_composite_stage3.py then build_composite_arcpy.py.' });
    throw new Error('Stage-3 inputs missing');
  }
  log.data.inputs = [PROJECT_MXD, DISPLAY_TIF, PREVIEW_PNG, ATTR_CSV].map((p) => ({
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
      // cua.getApp already launches on this platform; do NOT call launch() again.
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

    await log.step('open-shell', '通过 Open 对话框打开空白综合风险工程', async () => {
      await openProject(app, main, PROJECT_MXD, log);
      const ws = await app.getWindows();
      const now = ws.find((w) => w.windowId === main.windowId);
      log.check('project title shows v2_composite_layer.mxd', Boolean(now && now.title.includes('v2_composite_layer.mxd')), now ? now.title : 'window missing');
      await log.screenshot('01_blank_composite_project', {
        window: main, full: true,
        title: '空白综合风险工程在 ArcMap 中打开',
        caption: '01｜空白工程：仅有空数据框，综合风险分图层尚未读入。',
        note: 'After opening the blank composite-layer shell via the Open dialog; before any Add Data.',
      });
    });

    let addDialog = null;
    await log.step('add-data', '用 Add Data 对话框读入综合风险分显示栅格', async () => {
      const r = await addDataViaDialog(app, main, DISPLAY_TIF, log);
      addDialog = r.dlg;
      log.data.app.add_dialog_window = r.dialogInfo.windowId;
      const rec = log.screenshot('02_add_data_dialog', {
        window: addDialog, full: false, minWidth: 500, minHeight: 300,
        title: 'ArcMap Add Data 对话框中填入综合风险显示栅格路径',
        caption: '02｜Add Data 对话框：Name 框内填入 v2_composite_display.tif 的路径。',
        note: 'Add Data dialog filled with the composite display GeoTIFF path; Add not yet invoked in this frame.',
      });
      log.data.app.add_dialog_screenshot = { name: rec.name, file: rec.file };
    });

    await log.step('confirm-add', '确认 Add，验证综合风险栅格进入内容列表并按嵌入色表渲染', async () => {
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
      log.check('composite display layer present in TOC', Boolean(layerLine), layerLine ? layerLine.trim().slice(0, 200) : 'not found');
      const tr = await getTree(main, { maxElements: 1800, maxDepth: 16 });
      log.check('project still titled v2_composite_layer.mxd', tr.split('\n')[0].includes('v2_composite_layer.mxd'), tr.split('\n')[0]);
      const shot = log.screenshot('03_composite_layer_rendered', {
        window: main, full: true,
        title: '综合风险分图层在 ArcMap 10.8 中按连续岩浆色带渲染',
        caption: '03｜综合风险分已加入数据框：深靛紫=低正分，紫红/珊瑚橙=中高，亮金=最高；仅正暴露单元着色。',
        note: 'After Add Data of v2_composite_display.tif through ArcMap GUI; screenshot before project save.',
      });
      log.check('rendered screenshot is full-res foreground', shot.width >= 3000 && shot.height >= 1500 && shot.foreground_target === true,
        `${shot.width}x${shot.height}; fg=${shot.foreground_target}`);
    });

    await log.step('save-project', '保存综合风险工程并确认 MXD 写回文件', async () => {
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
      if (!changed) throw new Error('ArcMap Save did not update the composite MXD file');
      log.screenshot('04_saved_composite_project', {
        window: main, full: false,
        title: '保存后的综合风险工程状态',
        caption: '04｜保存后的综合风险工程，正暴露单元的综合分热色带仍可见，等待下一阶段 GNSS 可用区。',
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
      stage_boundary: 'integrated unit-level risk score (S_n x E_n) only; no GNSS usable area, GNSS candidate points or final site selection yet',
    });
    return log.data;
  } catch (e) {
    log.data.error = String(e && e.stack ? e.stack : e);
    log.write({ status: 'failed', error: log.data.error });
    throw e;
  }
}

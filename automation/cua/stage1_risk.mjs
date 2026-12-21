// Stage 1 desktop scenario: open the clean ArcMap shell, add the v2 static risk
// layer through the real Add Data dialog (so ArcMap honours its embedded
// ColorMap), capture intermediate/final screenshots at full resolution, save the
// project, and write an evidence manifest.
//
// Entry (inside DSH cua_run_code, after passing the cua API):
//   const {runStage1Risk} = await import(pathToFileURL(
//       'C:/.../automation/cua/stage1_risk.mjs').href));
//   await runStage1Risk(cua);
//
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import {
  ROOT, ARCMAP_EXE, PYTHON, sleep, isoLocal, sha256File, waitFor, runProcess, RunLog,
  getTree, lineId, waitWindow, dismissGettingStarted, closeFloatingToolbars,
  openProject, addDataViaDialog, waitLayerInToc,
} from './kit.mjs';

const RISK_DIR = path.join(ROOT, 'layers', 'risk');
const PROJECT_MXD = path.join(RISK_DIR, 'v2_risk_layer.mxd');
const DISPLAY_TIF = path.join(RISK_DIR, 'v2_risk_display.tif');
const PREVIEW_PNG = path.join(RISK_DIR, 'v2_risk_layer_preview.png');
const ATTR_CSV = path.join(RISK_DIR, 'risk_layer_attributes.csv');

function gitHead() {
  try {
    return execFileSync('git', ['-C', ROOT, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
  } catch {
    return null;
  }
}

export async function runStage1Risk(cua, opts = {}) {
  const runId = opts.runId || 'stage1_risk_2026-12-21';
  const log = new RunLog('stage1-risk-layer', runId, { fresh: true });
  log.data.title = 'Stage 1：静态风险图层（v2 S_COMBO_MUL）在 ArcMap 10.8 中的自动叠加与截图';
  log.data.summary = '以冻结的 v2 静态易发性 S_COMBO_MUL（439 个坡体单元，0–100）为首层；本阶段不含运动、暴露或 GNSS 可用区。ArcMap 通过 Add Data 对话框读入含 ColorMap 的显示栅格并保存工程。';
  log.data.git_head = gitHead();
  log.data.app = { name: 'ArcMap 10.8', executable: ARCMAP_EXE };
  log.data.artifacts = [
    'layers/risk/v2_risk_layer.mxd',
    'layers/risk/v2_risk_display.tif',
    'layers/risk/v2_risk_static_30m.tif',
    'layers/risk/v2_risk_units.shp',
    'layers/risk/v2_risk_layer_preview.png',
    'layers/risk/risk_layer_attributes.csv',
    'layers/risk/v2_risk_layer_info.json',
  ].map((p) => ({ file: p, exists_at_start: fs.existsSync(path.join(ROOT, p)) }));
  log.data.limitations = [
    '本阶段只做静态易发性风险层 S；无运动、无暴露、无综合风险分。',
    'S 是 0–100 相对指数，不是概率；5 个等频分位断点仅作参考，不是阈值。',
    '显示色带为连续 RdYlBu_r（蓝低→黄中→红高）；单位边界线只是显示提示。',
    '主显示栅格为 30 m 网格的制图显示；后续运动/风险计算读取单波段 v2_risk_static_30m.tif 与 v2_risk_units.shp。',
    'v2 静态 S 来自 2026-12-20 的冻结输出；底图/坡体几何沿用 v1 的 439 单元，不是设计院新数据。',
  ];
  log.data.design_institute_handoff = {
    intended_use: '后续替换为设计院提供的更实际模型/数据时，本自动化链保持同样的分阶段接口：先替换/重算静态风险层，再进入运动层。',
    stage_1_inputs: ['data/v2/out/v2_final_rank.csv', 'data/v2/out/units_v2.csv'],
    update_recipe: '以新的 439 单元或新单元表为键，保持 uid 与 S 值字段；重新运行 build_risk_stage1 -> build_risk_arcpy -> stage1_risk.mjs。',
  };

  if (!fs.existsSync(PROJECT_MXD) || !fs.existsSync(DISPLAY_TIF) || !fs.existsSync(PREVIEW_PNG) || !fs.existsSync(ATTR_CSV)) {
    log.write({ status: 'failed', error: 'Stage-1 inputs missing; run the two build scripts first.' });
    throw new Error('Stage-1 inputs missing');
  }
  log.data.inputs = [PROJECT_MXD, DISPLAY_TIF, PREVIEW_PNG, ATTR_CSV].map((p) => ({
    file: path.relative(ROOT, p).replace(/\\/g, '/'),
    bytes: fs.statSync(p).size,
    sha256: sha256File(p),
  }));

  let app = null;
  let main = null;
  try {
    const launched = await log.step('launch', '启动 ArcMap 10.8、关闭 Getting Started、清理浮动工具条', async () => {
      // Refuse to blindly commandeer an existing unsaved ArcMap session.
      const running = await cua.listApps();
      if (running.some((w) => String(w.displayName || '').includes('ArcMap') && w.isRunning !== false)) {
        throw new Error('An ArcMap session is already open; close it before a clean staged run.');
      }
      app = await cua.getApp(ARCMAP_EXE);
      // cua.getApp() already launches a not-yet-running application in the
      // background on this platform.  Calling app.launch() as well would start
      // a SECOND ArcMap instance whose Getting Started dialog can cover the
      // first instance's map in desktop screenshots.
      await waitFor(async () => {
        const ws = await app.getWindows();
        return ws.length > 0;
      }, { timeout: 40000, interval: 800, label: 'ArcMap start' });
      // ArcMap shows its Getting Started modal well after the process window
      // first appears (observed around ~8-10 s after launch on this host).
      // Wait explicitly for that modal, dismiss it, and require a quiet period;
      // opening an MXD too early lets the late modal cover the first screenshot.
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

    await log.step('open-shell', '通过 Open 对话框打开空白风险图层工程', async () => {
      await openProject(app, main, PROJECT_MXD, log);
      const ws = await app.getWindows();
      const now = ws.find((w) => w.windowId === main.windowId);
      log.check('project title shows v2_risk_layer.mxd', Boolean(now && now.title.includes('v2_risk_layer.mxd')), now ? now.title : 'window missing');
      await log.screenshot('01_blank_risk_project', {
        window: main, full: true,
        title: '空白风险图层工程在 ArcMap 中打开',
        caption: '01｜干净工程：study_area 空数据框，尚无风险图层。',
        note: 'After opening the blank risk-layer shell via the Open dialog; before any Add Data.',
      });
    });

    let addDialog = null;
    let addDialogWindowId = null;
    await log.step('add-data', '用 Add Data 对话框读入 v2 连续色带显示栅格', async () => {
      const r = await addDataViaDialog(app, main, DISPLAY_TIF, log);
      addDialog = r.dlg;
      addDialogWindowId = r.dialogInfo.windowId;
      log.data.app.add_dialog_window = addDialogWindowId;
      const rec = log.screenshot('02_add_data_dialog', {
        window: addDialog, full: false, minWidth: 500, minHeight: 300,
        title: 'ArcMap Add Data 对话框中填入风险显示栅格路径',
        caption: '02｜Add Data 对话框：Name 框内是 v2_risk_display.tif 的完整路径。',
        note: 'Add Data dialog is filled with the palette GeoTIFF path; Add button not yet invoked in this evidence frame.',
      });
      log.data.app.add_dialog_screenshot = { name: rec.name, file: rec.file };
    });

    await log.step('confirm-add', '确认 Add，验证风险栅格进入内容列表并按 ColorMap 渲染', async () => {
      if (!addDialog) throw new Error('Add Data dialog handle missing');
      let dt = await getTree(addDialog, { maxElements: 800, maxDepth: 14 });
      let line = dt.split('\n').find((x) => x.includes('Button "Add"') && x.includes('"Invoke"'));
      if (!line) throw new Error('Add Data Add button not found');
      await addDialog.invoke(lineId(line));
      log.event('invoke', { purpose: 'add-data-confirm', file: DISPLAY_TIF });
      await waitFor(async () => {
        const ws = await app.getWindows();
        return !ws.some((w) => w.title === 'Add Data');
      }, { timeout: 15000, label: 'Add Data dialog close' });
      const layerLine = await waitLayerInToc(main, path.basename(DISPLAY_TIF), log);
      await sleep(5000);
      log.check('risk display layer present in TOC', Boolean(layerLine), layerLine ? layerLine.trim().slice(0, 200) : 'not found');
      const tr = await getTree(main, { maxElements: 1800, maxDepth: 16 });
      log.check('project still titled v2_risk_layer.mxd', tr.split('\n')[0].includes('v2_risk_layer.mxd'), tr.split('\n')[0]);
      const shot = log.screenshot('03_risk_layer_rendered', {
        window: main, full: true,
        title: 'v2 静态风险图层在 ArcMap 10.8 中按连续色带渲染',
        caption: '03｜风险图层已加入数据框：冷色蓝=低 S，暖色红=高 S；彩色边界为 439 个坡体单元。',
        note: 'After Add Data of v2_risk_display.tif through ArcMap GUI; screenshot before project save.',
      });
      log.check('rendered screenshot is full-res foreground', shot.width >= 3000 && shot.height >= 1500 && shot.foreground_target === true,
        `${shot.width}x${shot.height}; fg=${shot.foreground_target}`);
    });

    await log.step('save-project', '保存工程并确认 MXD 已写回文件', async () => {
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
      if (!changed) throw new Error('ArcMap Save did not update the MXD file');
      const shot = log.screenshot('04_saved_risk_project', {
        window: main, full: false,
        title: '保存后的风险图层工程状态',
        caption: '04｜保存后：工程保持静态风险图层可见，等待下一阶段再叠加运动层。',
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
      stage_boundary: 'static susceptibility risk layer only; no motion/exposure/composite/GNSS usable-area layer yet',
    });
    return log.data;
  } catch (e) {
    log.data.error = String(e && e.stack ? e.stack : e);
    log.write({ status: 'failed', error: log.data.error });
    throw e;
  }
}

// Stage 2 desktop scenario: open the clean motion shell in ArcMap 10.8, add
// the SFLM arrival/motion display raster through the real Add Data dialog,
// capture before/intermediate/after screenshots at full resolution, save and
// write the evidence manifest.  No susceptibility S multiplication and no
// composite score are performed in this stage.
//
// Entry (inside DSH cua_run_code):
//   const {pathToFileURL} = await import('node:url');
//   const mod = await import(pathToFileURL('.../automation/cua/stage2_motion.mjs').href);
//   await mod.runStage2Motion(cua, {runId:'stage2_motion_2026-12-21'});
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
const PROJECT_MXD = path.join(MOTION_DIR, 'v2_motion_layer.mxd');
const DISPLAY_TIF = path.join(MOTION_DIR, 'v2_motion_display.tif');
const PREVIEW_PNG = path.join(MOTION_DIR, 'v2_motion_layer_preview.png');
const ATTR_CSV = path.join(MOTION_DIR, 'motion_unit_attributes.csv');

function gitHead() {
  try {
    return execFileSync('git', ['-C', ROOT, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
  } catch {
    return null;
  }
}

export async function runStage2Motion(cua, opts = {}) {
  const runId = opts.runId || 'stage2_motion_2026-12-21';
  const log = new RunLog('stage2-motion-layer', runId, { fresh: true });
  log.data.title = 'Stage 2：物理模拟运动层（D_phi25 SFLM 到达重叠与暴露）在 ArcMap 10.8 中的自动叠加与截图';
  log.data.summary = '以冻结的 v2 主运动方案 D_phi25（多方向 + proportional 惯性 + SFLM 能量高度）的到达/暴露结果为对象：每格为可到达该格的来源坡体单元数（1–12），并附单元 E_ha、行程与能量绕行指标。本层只做运动，未乘静态 S，也未产生综合风险分或排名。';
  log.data.git_head = gitHead();
  log.data.app = { name: 'ArcMap 10.8', executable: ARCMAP_EXE };
  log.data.artifacts = [
    'layers/motion/v2_motion_layer.mxd',
    'layers/motion/v2_motion_display.tif',
    'layers/motion/v2_motion_reach_count_30m.tif',
    'layers/motion/v2_motion_meandist_30m.tif',
    'layers/motion/v2_motion_units.shp',
    'layers/motion/v2_motion_layer_preview.png',
    'layers/motion/motion_unit_attributes.csv',
    'layers/motion/v2_motion_layer_info.json',
  ].map((p) => ({ file: p, exists_at_start: fs.existsSync(path.join(ROOT, p)) }));
  log.data.limitations = [
    '本层为物理模拟运动/到达/暴露层，只使用 D_phi25 的 SFLM 结果；不含静态易发 S 的乘积，不含综合风险分 R，也不含 GNSS 可用区。',
    '每格数值 = 可达该格的来源坡体单元数（可以来自源格或途经过坡体），不是发生概率、体积、流量或速度。',
    'E_ha 只在坡体运动触及的建成区像元上按 1/n(c) 均分；总暴露 5.76 ha（64 个 30 m 建成区像元），运动触及 17,943 格 16.149 km²。',
    '平均最短路径是各来源单元到像元的最短累计路径长度均值，只作运动强度的辅助数据；主显示量是到达来源数。',
    '显示色带为浅金（少）→橙→红→深酒红（多）的连续热色带；灰阶地形与坡体边界只作显示衬托。',
    'D_phi25 结论的条件依赖 v2 报告 §5 的情景假设（e0=0、Vmax=20 m/s、phi=25°、x=4、topk=4 等）；不是现场实测物理参数。',
  ];
  log.data.design_institute_handoff = {
    intended_use: '后续用设计院提供的运动模拟/参数替代本层的冻结 D_phi25 结果时，保持同样的到达栅格与单元表接口，Stage 3 再与 Stage 1 的 S 组合。',
    stage_2_inputs: ['data/v2/out/masks/D_phi25.npz', 'data/v2/out/model_units_metrics.csv', 'data/v2/out/model_scenario_summary.csv'],
    stage_1_contract: 'Stage 1 静态风险层已在 layers/risk/ 可读、可核查；本场景不修改它。',
    update_recipe: '替换运动模型的到达来源数与 E/行程单元表，保留 nsrc/reach 栅格及 uid/e_ha 字段契约，重新运行 build_motion_stage2 -> build_motion_arcpy -> stage2_motion.mjs。',
  };

  if (!fs.existsSync(PROJECT_MXD) || !fs.existsSync(DISPLAY_TIF) || !fs.existsSync(PREVIEW_PNG) || !fs.existsSync(ATTR_CSV)) {
    log.write({ status: 'failed', error: 'Stage-2 inputs missing; run build_motion_stage2.py then build_motion_arcpy.py.' });
    throw new Error('Stage-2 inputs missing');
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

    await log.step('open-shell', '通过 Open 对话框打开空白运动层工程', async () => {
      await openProject(app, main, PROJECT_MXD, log);
      const ws = await app.getWindows();
      const now = ws.find((w) => w.windowId === main.windowId);
      log.check('project title shows v2_motion_layer.mxd', Boolean(now && now.title.includes('v2_motion_layer.mxd')), now ? now.title : 'window missing');
      await log.screenshot('01_blank_motion_project', {
        window: main, full: true,
        title: '空白运动层工程在 ArcMap 中打开',
        caption: '01｜空白工程：仅有空数据框，Stage 2 运动层尚未读入。',
        note: 'After opening the blank motion-layer shell via the Open dialog; before any Add Data.',
      });
    });

    let addDialog = null;
    await log.step('add-data', '用 Add Data 对话框读入运动到达显示栅格', async () => {
      const r = await addDataViaDialog(app, main, DISPLAY_TIF, log);
      addDialog = r.dlg;
      log.data.app.add_dialog_window = r.dialogInfo.windowId;
      const rec = log.screenshot('02_add_data_dialog', {
        window: addDialog, full: false, minWidth: 500, minHeight: 300,
        title: 'ArcMap Add Data 对话框中填入运动显示栅格路径',
        caption: '02｜Add Data 对话框：Name 框内填入 v2_motion_display.tif 的路径。',
        note: 'Add Data dialog filled with the motion display GeoTIFF path; Add not yet invoked in this frame.',
      });
      log.data.app.add_dialog_screenshot = { name: rec.name, file: rec.file };
    });

    await log.step('confirm-add', '确认 Add，验证运动栅格进入内容列表并按嵌入色表渲染', async () => {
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
      log.check('motion display layer present in TOC', Boolean(layerLine), layerLine ? layerLine.trim().slice(0, 200) : 'not found');
      const tr = await getTree(main, { maxElements: 1800, maxDepth: 16 });
      log.check('project still titled v2_motion_layer.mxd', tr.split('\n')[0].includes('v2_motion_layer.mxd'), tr.split('\n')[0]);
      const shot = log.screenshot('03_motion_layer_rendered', {
        window: main, full: true,
        title: '物理模拟运动层在 ArcMap 10.8 中按连续热色带渲染',
        caption: '03｜运动层已加入数据框：浅金=少来源坡体到达，橙红→深酒红=多源叠加；灰色边界为坡体单元。',
        note: 'After Add Data of v2_motion_display.tif through ArcMap GUI; screenshot before project save.',
      });
      log.check('rendered screenshot is full-res foreground', shot.width >= 3000 && shot.height >= 1500 && shot.foreground_target === true,
        `${shot.width}x${shot.height}; fg=${shot.foreground_target}`);
    });

    await log.step('save-project', '保存运动层工程并确认 MXD 写回文件', async () => {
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
      if (!changed) throw new Error('ArcMap Save did not update the motion MXD file');
      log.screenshot('04_saved_motion_project', {
        window: main, full: false,
        title: '保存后的运动层工程状态',
        caption: '04｜保存后的运动层工程，运动到达热色带仍可见，等待下一阶段合成综合风险分。',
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
      stage_boundary: 'physical motion arrival/exposure layer only; no S multiplication; no composite risk score/ranking/GNSS usable area yet',
    });
    return log.data;
  } catch (e) {
    log.data.error = String(e && e.stack ? e.stack : e);
    log.write({ status: 'failed', error: log.data.error });
    throw e;
  }
}

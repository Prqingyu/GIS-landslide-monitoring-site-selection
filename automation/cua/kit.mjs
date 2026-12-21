// Shared, dependency-free helpers for the staged desktop automation runs.
// This file is a plain ES module: it is imported from inside DSH's cua_run_code
// runtime, where the `cua` object is passed in explicitly by the scenario.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import crypto from 'node:crypto';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
export const ARCMAP_EXE = 'D:\\ARCGIS\\Desktop10.8\\bin\\ArcMap.exe';
export const PYTHON = process.env.AUTO_PYTHON || 'C:\\Users\\sango\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe';
export const CAPTURE = path.join(ROOT, 'automation', 'bin', 'capture.py');

export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export function isoLocal(date = new Date()) {
  // Host is Asia/Shanghai (UTC+8, no DST); keep an explicit offset in the manifest.
  const d = new Date(date.getTime() + 8 * 3600 * 1000);
  return d.toISOString().replace(/\.\d{3}Z$/, '+08:00');
}

export function sha256File(file) {
  const h = crypto.createHash('sha256');
  const fd = fs.openSync(file, 'r');
  try {
    const buf = Buffer.allocUnsafe(1 << 20);
    let n;
    while ((n = fs.readSync(fd, buf, 0, buf.length, null)) > 0) h.update(buf.subarray(0, n));
  } finally {
    fs.closeSync(fd);
  }
  return h.digest('hex');
}

export async function waitFor(fn, { timeout = 30000, interval = 500, label = 'condition' } = {}) {
  const t0 = Date.now();
  let lastErr = null;
  while (Date.now() - t0 < timeout) {
    try {
      const v = await fn();
      if (v) return v;
      lastErr = null;
    } catch (e) {
      lastErr = e;
    }
    await sleep(interval);
  }
  throw new Error(`waitFor timeout (${label}) after ${timeout} ms${lastErr ? ': ' + lastErr.message : ''}`);
}

export function runProcess(exe, args, opts = {}) {
  return execFileSync(exe, args, {
    cwd: ROOT,
    windowsHide: true,
    timeout: 180000,
    encoding: 'utf8',
    ...opts,
  });
}

export class RunLog {
  constructor(stage, runId, { fresh = true } = {}) {
    this.stage = stage;
    this.runId = runId;
    this.runDir = path.join(ROOT, 'automation', 'runs', runId);
    if (fresh && fs.existsSync(this.runDir)) fs.rmSync(this.runDir, { recursive: true, force: true });
    fs.mkdirSync(path.join(this.runDir, 'screenshots'), { recursive: true });
    fs.mkdirSync(path.join(this.runDir, 'fullscreen'), { recursive: true });
    this.data = {
      schema: 'dsh-auto-run/v1',
      run_id: runId,
      stage,
      started_at: isoLocal(),
      finished_at: null,
      status: 'running',
      title: '',
      summary: '',
      git_head: null,
      app: null,
      steps: [],
      screenshots: [],
      checks: [],
      events: [],
      artifacts: [],
      limitations: [],
    };
  }

  event(kind, data = {}) {
    this.data.events.push({ at: isoLocal(), kind, ...data });
  }

  async step(id, title, fn) {
    const rec = { id, title, status: 'running', started_at: isoLocal(), finished_at: null };
    this.data.steps.push(rec);
    this.event('step_start', { step: id, title });
    try {
      const result = await fn();
      rec.status = 'ok';
      rec.finished_at = isoLocal();
      this.event('step_end', { step: id, status: 'ok' });
      return result;
    } catch (e) {
      rec.status = 'failed';
      rec.finished_at = isoLocal();
      rec.error = String(e && e.stack ? e.stack : e);
      this.event('step_end', { step: id, status: 'failed', error: rec.error });
      throw e;
    }
  }

  check(name, ok, detail) {
    this.data.checks.push({ name, ok: Boolean(ok), detail });
    this.event('check', { name, ok: Boolean(ok), detail });
    return Boolean(ok);
  }

  screenshot(name, { window, title = '', caption = '', note = '', full = false, minWidth = 3000, minHeight = 1500 }) {
    const out = path.join(this.runDir, 'screenshots', `${name}.png`);
    const args = [CAPTURE, '--hwnd', String(window.windowId), '--out', out, '--note', note || caption];
    let fullOut = null;
    if (full) {
      fullOut = path.join(this.runDir, 'fullscreen', `${name}.png`);
      args.push('--full-out', fullOut);
    }
    const raw = runProcess(PYTHON, args, { timeout: 180000 });
    const rec = JSON.parse(raw.trim().split(/\r?\n/).pop());
    rec.name = name;
    rec.caption = caption;
    rec.file = path.relative(ROOT, out).replace(/\\/g, '/');
    rec.out = undefined;
    if (rec.full_out) {
      rec.fullscreen_file = path.relative(ROOT, rec.full_out).replace(/\\/g, '/');
    }
    rec.full_out = undefined;
    const checkOk = rec.width >= minWidth && rec.height >= minHeight && rec.foreground_target === true;
    rec.quality_ok = checkOk;
    this.data.screenshots.push(rec);
    this.check(`screenshot:${name}:full-res-foreground`, checkOk,
      `${rec.width}x${rec.height}, fg=${rec.foreground_target}, overlays_hidden=${rec.overlays_hidden}, sha256=${rec.sha256.slice(0, 12)}`);
    this.event('screenshot', { name, file: rec.file, width: rec.width, height: rec.height, title: rec.title, caption });
    return rec;
  }

  write(extra = {}) {
    this.data.finished_at = isoLocal();
    Object.assign(this.data, extra);
    fs.writeFileSync(path.join(this.runDir, 'manifest.json'), JSON.stringify(this.data, null, 2));
    return this.data;
  }
}

export function lineId(line) {
  const m = line && line.match(/\[([^\]]+)\]/);
  if (!m) throw new Error('no UIA id in line: ' + String(line).slice(0, 160));
  return m[1];
}

export async function getTree(win, { maxElements = 2500, maxDepth = 18, details = false } = {}) {
  return await win.getAccessibilityTree({ maxElements, maxDepth, details });
}

export function findWindowByTitle(appWindows, predicate) {
  return appWindows.find(predicate);
}

export async function waitWindow(app, predicate, { timeout = 15000, interval = 400, label = 'window' } = {}) {
  return await waitFor(async () => {
    const ws = await app.getWindows();
    return ws.find(predicate) || null;
  }, { timeout, interval, label });
}

export async function dismissGettingStarted(app, log) {
  let quiet = 0;
  for (let round = 0; round < 12; round++) {
    const ws = await app.getWindows();
    const gs = ws.filter((w) => w.title.includes('Getting Started'));
    if (!gs.length) {
      quiet += 1;
      if (quiet >= 2) return;
      await sleep(600);
      continue;
    }
    quiet = 0;
    for (const w of gs) {
      const g = await app.getWindow(w.windowId);
      try {
        const tr = await getTree(g, { maxElements: 800, maxDepth: 12 });
        const l = tr.split('\n').find((x) => x.includes('Button "Cancel"'));
        if (l) {
          await g.invoke(lineId(l));
          log.event('invoke', { purpose: 'dismiss-GettingStarted', windowId: w.windowId });
        }
      } catch (e) {
        log.event('note', { purpose: 'dismiss-GettingStarted', windowId: w.windowId, error: String(e) });
      }
    }
    await sleep(700);
  }
  throw new Error('Getting Started dialog would not dismiss');
}

export async function closeFloatingToolbars(main, log) {
  // Floating Layout / Geostatistical Analyst toolbars are owned popup windows:
  // CUA's window screenshot does not show them, but a real desktop grab does.
  for (let round = 0; round < 4; round++) {
    const tr = await getTree(main, { maxElements: 2600, maxDepth: 18 });
    const lines = tr.split('\n');
    const toClose = [];
    for (let i = 0; i < lines.length; i++) {
      const m = lines[i].match(/^\s{2}- \[([^\]]+)\] Other "(Layout|Geostatistical Analyst)"/);
      if (!m) continue;
      for (let j = i + 1; j < lines.length; j++) {
        if (/^\s{2}- \[/.test(lines[j])) break;
        if (lines[j].includes('Button "Close"') && lines[j].includes('"Invoke"')) {
          toClose.push({ id: lineId(lines[j]), name: m[2] });
          break;
        }
      }
    }
    if (!toClose.length) return;
    for (const c of toClose) {
      try {
        await main.invoke(c.id);
        log.event('invoke', { purpose: 'close-floating-toolbar', name: c.name });
      } catch (e) {
        log.event('note', { purpose: 'close-floating-toolbar', name: c.name, error: String(e) });
      }
    }
    await sleep(650);
  }
}

export async function openProject(app, main, mxdPath, log) {
  const before = await app.getWindows();
  const tr = await getTree(main, { maxElements: 2200, maxDepth: 16 });
  const openLine = tr.split('\n').find((x) => x.includes('Button "Open..."') && x.includes('"Invoke"'));
  if (!openLine) throw new Error('Open... toolbar button not found');
  await main.invoke(lineId(openLine));
  log.event('invoke', { purpose: 'open-project', file: mxdPath });
  const dlgInfo = await waitFor(async () => {
    const ws = await app.getWindows();
    const fresh = ws.filter((w) => !before.some((b) => b.windowId === w.windowId));
    return fresh.find((w) => ['打开', 'Open'].includes(w.title)) || null;
  }, { timeout: 12000, label: 'Open dialog' });
  const dlg = await app.getWindow(dlgInfo.windowId);
  let dt = await getTree(dlg, { maxElements: 900, maxDepth: 14 });
  let dlines = dt.split('\n');
  let editLine = dlines.find((x) => /\] Edit/.test(x) && x.includes('valueWritable=true') && /文件名|File name|文件名\(N\)|File _name/i.test(x));
  if (!editLine) editLine = dlines.find((x) => /\] Edit/.test(x) && x.includes('valueWritable=true') && x.includes('focused'));
  if (!editLine) editLine = dlines.find((x) => /\] Edit/.test(x) && x.includes('valueWritable=true'));
  if (!editLine) throw new Error('Open dialog filename edit not found');
  await dlg.setValue(lineId(editLine), mxdPath);
  await sleep(300);
  dt = await getTree(dlg, { maxElements: 900, maxDepth: 14 });
  dlines = dt.split('\n');
  let okLine = dlines.find((x) => x.includes('Button "打开(O)"') || (x.includes('Button "Open"') && x.includes('"1"')));
  if (!okLine) okLine = dlines.find((x) => /\] Button .*automationId="1"/.test(x) && x.includes('"Invoke"'));
  if (!okLine) throw new Error('Open dialog Open button not found');
  await dlg.invoke(lineId(okLine));
  log.event('invoke', { purpose: 'open-dialog-confirm', file: mxdPath });
  const base = path.basename(mxdPath);
  await waitFor(async () => {
    const ws = await app.getWindows();
    return ws.some((w) => w.windowId === main.windowId && w.title.includes(base));
  }, { timeout: 45000, interval: 750, label: 'project title change' });
  await sleep(1500);
  log.event('note', { purpose: 'project-opened', expected_title: base });
  return dlgInfo.windowId;
}

export async function addDataViaDialog(app, main, dataPath, log) {
  const tr = await getTree(main, { maxElements: 2400, maxDepth: 16 });
  const line = tr.split('\n').find((x) => x.includes('MenuItem') && x.includes('Add Data</TextBlock>') && x.includes('"Invoke"'));
  if (!line) throw new Error('Add Data toolbar control not found');
  await main.invoke(lineId(line));
  log.event('invoke', { purpose: 'add-data-open-dialog', file: dataPath });
  const dlgInfo = await waitFor(async () => {
    const ws = await app.getWindows();
    return ws.find((w) => w.title === 'Add Data') || null;
  }, { timeout: 12000, label: 'Add Data dialog' });
  const dlg = await app.getWindow(dlgInfo.windowId);
  let dt = await getTree(dlg, { maxElements: 700, maxDepth: 14 });
  let dlines = dt.split('\n');
  let editLine = dlines.find((x) => /\] Edit/.test(x) && x.includes('valueWritable=true'));
  if (!editLine) throw new Error('Add Data dialog edit not found');
  await dlg.setValue(lineId(editLine), dataPath);
  await sleep(300);
  dt = await getTree(dlg, { maxElements: 700, maxDepth: 14 });
  dlines = dt.split('\n');
  const addLine = dlines.find((x) => x.includes('Button "Add"') && x.includes('"Invoke"'));
  if (!addLine) throw new Error('Add Data dialog Add button not found');
  return { dlg, dialogInfo: dlgInfo, addButtonLine: addLine };
}

export async function waitLayerInToc(main, basename, log, { timeout = 25000 } = {}) {
  const stem = basename.replace(/\.[^.]+$/, '');
  return await waitFor(async () => {
    const tr = await getTree(main, { maxElements: 2600, maxDepth: 18 });
    const lines = tr.split('\n');
    const hit = lines.find((x) => x.includes('TreeItem') && (x.includes(stem) || x.includes(basename)));
    return hit || null;
  }, { timeout, interval: 700, label: 'layer in TOC' });
}

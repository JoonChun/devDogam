#!/usr/bin/env node
// 유휴 성능 측정: node scripts/perf-idle.mjs <url> [--seconds 5] [--runs 3] [--settle 2]
// Node 내장 기능만 사용(WebSocket, fetch). 결과는 stdout 에 JSON 한 줄.
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createServer } from "node:net";

const args = process.argv.slice(2);
const url = args.find((a) => !a.startsWith("--") && !/^\d+(\.\d+)?$/.test(a));
const opt = (name, def) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? Number(args[i + 1]) : def;
};
const seconds = opt("seconds", 5);
const runs = opt("runs", 3);
const settle = opt("settle", 2);
if (!url) {
  console.error("usage: perf-idle.mjs <url> [--seconds 5] [--runs 3] [--settle 2]");
  process.exit(2);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function freePort() {
  return new Promise((resolve, reject) => {
    const s = createServer();
    s.listen(0, "127.0.0.1", () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
    s.on("error", reject);
  });
}

function connect(wsUrl) {
  const ws = new WebSocket(wsUrl);
  let id = 0;
  const pending = new Map();
  const listeners = [];
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) {
      const { resolve, reject } = pending.get(m.id);
      pending.delete(m.id);
      m.error ? reject(new Error(JSON.stringify(m.error))) : resolve(m.result);
    } else listeners.forEach((l) => l(m));
  };
  const ready = new Promise((res, rej) => {
    ws.onopen = res;
    ws.onerror = () => rej(new Error("ws error"));
  });
  return {
    ready,
    close: () => ws.close(),
    on: (fn) => listeners.push(fn),
    send: (method, params = {}, sessionId) =>
      new Promise((resolve, reject) => {
        const i = ++id;
        pending.set(i, { resolve, reject });
        ws.send(JSON.stringify({ id: i, method, params, ...(sessionId ? { sessionId } : {}) }));
      }),
  };
}

function median(a) {
  const s = [...a].sort((x, y) => x - y);
  const n = s.length;
  return n % 2 ? s[(n - 1) >> 1] : (s[n / 2 - 1] + s[n / 2]) / 2;
}

function aggregate(events) {
  const mainTids = new Set();
  for (const e of events) {
    if (e.ph === "M" && e.name === "thread_name" && e.args?.name === "CrRendererMain") {
      mainTids.add(`${e.pid}:${e.tid}`);
    }
  }
  let taskUs = 0, paints = 0, rafs = 0, layouts = 0;
  for (const e of events) {
    if (!mainTids.has(`${e.pid}:${e.tid}`)) continue;
    if (e.name === "RunTask" && e.ph === "X") taskUs += e.dur ?? 0;
    else if (e.name === "Paint" && (e.ph === "X" || e.ph === "B")) paints++;
    else if (e.name === "FireAnimationFrame" && (e.ph === "X" || e.ph === "B")) rafs++;
    else if (e.name === "Layout" && (e.ph === "X" || e.ph === "B")) layouts++;
  }
  return { taskMs: Math.round(taskUs / 100) / 10, paints, rafs, layouts };
}

async function once() {
  const port = await freePort();
  const profile = mkdtempSync(join(tmpdir(), "perf-idle-"));
  const chrome = spawn(
    "google-chrome",
    [
      "--headless=new",
      `--remote-debugging-port=${port}`,
      `--user-data-dir=${profile}`,
      "--window-size=1280,800",
      "--no-first-run",
      "--no-default-browser-check",
      "about:blank",
    ],
    { stdio: "ignore" },
  );
  let browser;
  try {
    let wsUrl;
    for (let i = 0; i < 100 && !wsUrl; i++) {
      try {
        wsUrl = (await (await fetch(`http://127.0.0.1:${port}/json/version`)).json()).webSocketDebuggerUrl;
      } catch {
        await sleep(100);
      }
    }
    if (!wsUrl) throw new Error("chrome devtools endpoint not reachable");
    browser = connect(wsUrl);
    await browser.ready;
    const { targetId } = await browser.send("Target.createTarget", { url: "about:blank" });
    const { sessionId } = await browser.send("Target.attachToTarget", { targetId, flatten: true });
    await browser.send("Page.enable", {}, sessionId);
    await browser.send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false }, sessionId);
    await browser.send("Page.navigate", { url }, sessionId);
    await sleep(settle * 1000);

    const events = [];
    let done;
    const complete = new Promise((r) => (done = r));
    browser.on((m) => {
      if (m.method === "Tracing.dataCollected") events.push(...m.params.value);
      else if (m.method === "Tracing.tracingComplete") done();
    });
    await browser.send("Tracing.start", {
      categories: "devtools.timeline,disabled-by-default-devtools.timeline",
      transferMode: "ReportEvents",
    });
    await sleep(seconds * 1000);
    await browser.send("Tracing.end");
    await complete;
    return aggregate(events);
  } finally {
    try { browser?.close(); } catch {}
    chrome.kill("SIGKILL");
    await sleep(200);
    rmSync(profile, { recursive: true, force: true });
  }
}

const results = [];
for (let i = 0; i < runs; i++) results.push(await once());
const median_ = {};
for (const k of ["taskMs", "paints", "rafs", "layouts"]) median_[k] = median(results.map((r) => r[k]));
console.log(JSON.stringify({ url, runs: results, median: median_ }));

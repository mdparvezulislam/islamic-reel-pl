#!/usr/bin/env node
/**
 * Closed-loop Visual QA for islamic-reel-pl Desktop Studio UI (`apps/desktop/dist/`).
 * Uses cached Chromium 1259 directly via CDP (zero extra deps):
 *   1. Sweet Light Desktop (1280x800) — Dashboard
 *   2. Studio Dark Desktop (1280x800) — Dashboard
 *   3. Sweet Light Desktop (1280x800) — 3D Scene Studio
 *   4. Sweet Light Mobile (375x812) — Dashboard (horizontal overflow check)
 * Checks: 0 console errors, 0 JS exceptions, scrollWidth <= innerWidth.
 */
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";

const ROOT = path.resolve(import.meta.dirname, "..");
const DIST = path.join(ROOT, "apps/desktop/dist");
const OUT = "/Users/parvez/.gemini/antigravity/brain/2ff73cfa-bff5-465c-81c3-0e68cbe4bd69";
const CHROME = path.join(
  os.homedir(),
  "Library/Caches/ms-playwright/chromium-1259/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"
);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".json": "application/json",
};

const server = http.createServer((req, res) => {
  const urlPath = (req.url || "/").split("?")[0];
  let filePath = path.join(DIST, urlPath === "/" ? "index.html" : urlPath);
  if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
    filePath = path.join(DIST, "index.html");
  }
  const ext = path.extname(filePath);
  res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
  fs.createReadStream(filePath).pipe(res);
});

await new Promise((r) => server.listen(0, "127.0.0.1", r));
const port = server.address().port;
const baseUrl = `http://127.0.0.1:${port}/`;
const cdpPort = 9444;

const chrome = spawn(CHROME, [
  "--headless=new",
  "--use-angle=metal",
  "--enable-webgl",
  "--ignore-gpu-blocklist",
  `--remote-debugging-port=${cdpPort}`,
  "--no-sandbox",
  "about:blank",
], { stdio: "ignore" });

async function waitJson(url) {
  for (let i = 0; i < 40; i++) {
    try { const r = await fetch(url); if (r.ok) return r.json(); } catch {}
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error("CDP timeout");
}

function connect(wsUrl) {
  const ws = new WebSocket(wsUrl);
  let id = 0;
  const pending = new Map();
  const errors = [];
  ws.onmessage = (evt) => {
    const m = JSON.parse(evt.data);
    if (m.method === "Runtime.exceptionThrown") errors.push(m.params.exceptionDetails?.text || "exception");
    if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") errors.push("console.error: " + (m.params.args?.map((a) => a.value || a.description).join(" ") || ""));
    if (m.id && pending.has(m.id)) {
      const { resolve, reject } = pending.get(m.id);
      pending.delete(m.id);
      m.error ? reject(new Error(m.error.message)) : resolve(m.result);
    }
  };
  return new Promise((resolve, reject) => {
    ws.onopen = () => resolve({
      errors,
      send: (method, params = {}) => new Promise((res, rej) => {
        const msgId = ++id;
        pending.set(msgId, { resolve: res, reject: rej });
        ws.send(JSON.stringify({ id: msgId, method, params }));
      }),
      close: () => ws.close(),
    });
    ws.onerror = reject;
  });
}

try {
  await waitJson(`http://127.0.0.1:${cdpPort}/json/version`);
  const target = await (await fetch(`http://127.0.0.1:${cdpPort}/json/new?${encodeURIComponent(baseUrl)}`, { method: "PUT" })).json();
  const cdp = await connect(target.webSocketDebuggerUrl);
  await cdp.send("Runtime.enable");

  const snap = async (name, w, h) => {
    await cdp.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 2, mobile: w < 600 });
    await new Promise((r) => setTimeout(r, 350));
    const ov = await cdp.send("Runtime.evaluate", {
      expression: "({ sw: document.documentElement.scrollWidth, iw: window.innerWidth, theme: document.documentElement.dataset.theme })",
      returnByValue: true,
    });
    const shot = await cdp.send("Page.captureScreenshot", { format: "png" });
    const file = path.join(OUT, name);
    fs.writeFileSync(file, Buffer.from(shot.data, "base64"));
    return { name, file, ...ov.result.value, overflow: ov.result.value.sw > ov.result.value.iw };
  };

  const results = [];
  await new Promise((r) => setTimeout(r, 600));
  results.push(await snap("qa_light_desktop.png", 1280, 800));

  // Click into 3D Scene Studio (light mode)
  await cdp.send("Runtime.evaluate", {
    expression: `Array.from(document.querySelectorAll('nav button')).find(b => b.textContent.includes('Scene') || b.textContent.includes('3D'))?.click()`,
  });
  results.push(await snap("qa_light_scene_studio.png", 1280, 800));

  // Back to Dashboard & toggle dark theme
  await cdp.send("Runtime.evaluate", {
    expression: `Array.from(document.querySelectorAll('nav button'))[0]?.click(); document.documentElement.dataset.theme = 'dark';`,
  });
  results.push(await snap("qa_dark_desktop.png", 1280, 800));

  // Restore sweet light theme for mobile check
  await cdp.send("Runtime.evaluate", {
    expression: `document.documentElement.dataset.theme = 'light';`,
  });
  results.push(await snap("qa_light_mobile_375.png", 375, 812));

  console.log(JSON.stringify({ results, console_errors: cdp.errors }, null, 2));
  cdp.close();
} finally {
  chrome.kill("SIGTERM");
  server.close();
}

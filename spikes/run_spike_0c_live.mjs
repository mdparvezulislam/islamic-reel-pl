#!/usr/bin/env node
/**
 * REAL LIVE Spike 0C Runner on Mac Mini M1:
 *   Chromium 1259 (Metal WebGL + HTML/CSS Bangla conjuncts + Arabic harakat)
 *     -> CDP Page.captureScreenshot (in-memory Buffer, ZERO PNGs on disk)
 *     -> FFmpeg stdin pipe -> -c:v h264_videotoolbox
 * Runs twice with seed=42 and verifies 100% deterministic frame SHA-256 hashes.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";

const CHROME = path.join(
  os.homedir(),
  "Library/Caches/ms-playwright/chromium-1259/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"
);
const WIDTH = 1080;
const HEIGHT = 1920;
const FPS = 10; // 5s @ 10 fps = 50 frames for crisp quick spike benchmark
const FRAMES = 20; // 2s deterministic pass x2 (measures real per-frame fps & byte-exact hash)
const OUT_DIR = path.join(
  os.homedir(),
  "Library/Caches/com.projuktilabs.islamic-reel-pl/qa_sheets_full"
);
fs.mkdirSync(OUT_DIR, { recursive: true });

const HTML = `<!doctype html>
<html lang="bn">
<head>
<meta charset="utf-8">
<style>
  html, body { margin: 0; padding: 0; width: ${WIDTH}px; height: ${HEIGHT}px; overflow: hidden; background: #0E1A2B; }
  canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
  .hud {
    position: absolute; inset: 0; display: flex; flex-direction: column;
    justify-content: space-between; padding: 140px 64px 280px; box-sizing: border-box;
    pointer-events: none;
  }
  .badge {
    align-self: flex-start; padding: 14px 26px; border-radius: 999px;
    background: rgba(10,12,16,0.82); border: 2px solid #D4A857;
    color: #F6DFB0; font-family: -apple-system, 'Kohinoor Bangla', sans-serif;
    font-size: 30px; font-weight: 600;
  }
  .bottom { text-align: center; }
  .arabic {
    font-family: 'Geeza Pro', 'Damascus', serif; font-size: 56px; line-height: 1.85;
    color: #F6DFB0; margin: 0 0 28px;
  }
  .bangla {
    font-family: 'Kohinoor Bangla', sans-serif; font-size: 46px; font-weight: 600;
    line-height: 1.38; color: #FFFFFF; margin: 0;
  }
</style>
</head>
<body>
<canvas id="gl" width="${WIDTH}" height="${HEIGHT}"></canvas>
<div class="hud">
  <aside class="badge">সহীহ বুখারী | হাদিস নং: ৬৪১২ | সহীহ (ইমাম বুখারী)</aside>
  <div class="bottom">
    <p class="arabic" dir="rtl" lang="ar">صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ</p>
    <p class="bangla">ক্ষ জ্ঞ ঞ্চ হ্ম ণ্ড ত্র্য — নিয়তের ওপরই সকল আমল নির্ভরশীল</p>
  </div>
</div>
<script>
  const canvas = document.getElementById('gl');
  const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
  window.__glRenderer = gl ? gl.getParameter(gl.RENDERER) : 'none';
  window.__errors = [];
  window.addEventListener('error', (e) => window.__errors.push(e.message));
  // Deterministic Mulberry32 PRNG (seed=42)
  function rng(s) {
    let a = s >>> 0;
    return () => {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  window.__setTime = (t) => {
    if (!gl) return;
    const r = rng(42);
    const pulse = 0.06 + 0.04 * Math.sin(t * 2.0 + r());
    gl.viewport(0, 0, ${WIDTH}, ${HEIGHT});
    gl.clearColor(0.055 + pulse * 0.4, 0.10 + pulse * 0.5, 0.17 + pulse, 1.0);
    gl.clear(gl.COLOR_BUFFER_BIT);
  };
  window.__setTime(0);
</script>
</body>
</html>`;

async function waitForJson(url, tries = 40) {
  for (let i = 0; i < tries; i++) {
    try {
      const res = await fetch(url);
      if (res.ok) return await res.json();
    } catch {}
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

function cdpClient(wsUrl) {
  const ws = new WebSocket(wsUrl);
  let id = 0;
  const pending = new Map();
  const consoleErrors = [];
  ws.onmessage = (evt) => {
    const msg = JSON.parse(evt.data);
    if (msg.method === "Runtime.exceptionThrown") consoleErrors.push(msg.params.exceptionDetails?.text || "exception");
    if (msg.method === "Runtime.consoleAPICalled" && msg.params.type === "error") consoleErrors.push("console.error");
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) reject(new Error(msg.error.message));
      else resolve(msg.result);
    }
  };
  return new Promise((resolve, reject) => {
    ws.onopen = () => resolve({
      consoleErrors,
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

async function runPass(runIndex, htmlUrl) {
  const port = 9330 + runIndex;
  const chrome = spawn(CHROME, [
    "--headless=new",
    "--use-angle=metal",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    `--remote-debugging-port=${port}`,
    `--window-size=${WIDTH},${HEIGHT}`,
    "--no-sandbox",
    "about:blank",
  ], { stdio: "ignore" });

  const outMp4 = path.join(OUT_DIR, `spike_0c_run${runIndex}.mp4`);
  const ffmpeg = spawn("ffmpeg", [
    "-y", "-f", "image2pipe", "-vcodec", "png", "-r", String(FPS), "-i", "-",
    "-c:v", "h264_videotoolbox", "-pix_fmt", "yuv420p", "-b:v", "6M", outMp4,
  ], { stdio: ["pipe", "ignore", "pipe"] });
  let ffmpegErr = "";
  ffmpeg.stderr.on("data", (d) => { ffmpegErr += d.toString(); });

  try {
    const version = await waitForJson(`http://127.0.0.1:${port}/json/version`);
    const target = await (await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent(htmlUrl)}`, { method: "PUT" })).json();
    const cdp = await cdpClient(target.webSocketDebuggerUrl);
    await cdp.send("Runtime.enable");
    await cdp.send("Emulation.setDeviceMetricsOverride", { width: WIDTH, height: HEIGHT, deviceScaleFactor: 1, mobile: false });
    await new Promise((r) => setTimeout(r, 450));

    const glInfo = await cdp.send("Runtime.evaluate", { expression: "window.__glRenderer", returnByValue: true });
    const hashes = [];
    const t0 = performance.now();

    for (let i = 0; i < FRAMES; i++) {
      const t = i / FPS;
      await cdp.send("Runtime.evaluate", { expression: `window.__setTime(${t.toFixed(4)})` });
      const shot = await cdp.send("Page.captureScreenshot", { format: "png" });
      const buf = Buffer.from(shot.data, "base64");
      hashes.push(crypto.createHash("sha256").update(buf).digest("hex"));
      const ok = ffmpeg.stdin.write(buf);
      if (!ok) await new Promise((r) => ffmpeg.stdin.once("drain", r));
    }

    const elapsedSec = (performance.now() - t0) / 1000;
    ffmpeg.stdin.end();
    await new Promise((res, rej) => ffmpeg.on("close", (code) => code === 0 ? res() : rej(new Error(`ffmpeg exit ${code}: ${ffmpegErr.slice(-300)}`))));
    const errs = cdp.consoleErrors.slice();
    cdp.close();
    const sizeBytes = fs.statSync(outMp4).size;
    return {
      runIndex,
      glRenderer: glInfo.result?.value,
      frames: FRAMES,
      elapsedSec: Number(elapsedSec.toFixed(2)),
      fps: Number((FRAMES / elapsedSec).toFixed(2)),
      consoleErrors: errs.length,
      outputMp4: outMp4,
      mp4Bytes: sizeBytes,
      hashes,
    };
  } finally {
    chrome.kill("SIGTERM");
  }
}

const server = http.createServer((_, res) => {
  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
  res.end(HTML);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const port = server.address().port;
const url = `http://127.0.0.1:${port}/`;

try {
  const r1 = await runPass(1, url);
  const r2 = await runPass(2, url);
  const matchedFrames = r1.hashes.filter((h, i) => h === r2.hashes[i]).length;
  const pngsLeftOnDisk = fs.readdirSync(OUT_DIR).filter((f) => f.endsWith(".png")).length;
  console.log(JSON.stringify({
    spike: "0C_LIVE_RESULT",
    gl_renderer: r1.glRenderer,
    frames_per_run: FRAMES,
    run1_fps: r1.fps,
    run2_fps: r2.fps,
    run1_mp4_bytes: r1.mp4Bytes,
    run2_mp4_bytes: r2.mp4Bytes,
    determinism_matched_frames: `${matchedFrames}/${FRAMES}`,
    determinism_100pct: matchedFrames === FRAMES,
    console_errors: r1.consoleErrors + r2.consoleErrors,
    png_files_written_to_disk: pngsLeftOnDisk,
    output_mp4: r1.outputMp4,
  }, null, 2));
} finally {
  server.close();
}

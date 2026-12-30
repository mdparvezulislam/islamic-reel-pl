#!/usr/bin/env node
/**
 * Production Zero-Disk Frame Pipe Renderer for islamic-reel-pl (`hms`).
 * Drives deterministic `window.__setTime(t)` inside Chromium (Metal WebGL + HTML/CSS
 * Bangla/Arabic HUD overlay), captures raw PNG buffers in RAM via CDP, and streams
 * them straight into FFmpeg stdin -> Apple Silicon `-c:v h264_videotoolbox`.
 *
 * ZERO raw PNG files are written to the SSD.
 * Usage:
 *   node packages/remotion-composer/scripts/render_frame_pipe.mjs \
 *     --html <file_or_http_url> --out <output.mp4> --width 1080 --height 1920 --fps 30 --duration 15
 */
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";

function parseArgs(argv) {
  const args = { width: 1080, height: 1920, fps: 30, duration: 5, bitrate: "8M", cdpPort: 9555 };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    const v = argv[i + 1];
    if (k === "--html") args.html = v;
    else if (k === "--out") args.out = v;
    else if (k === "--audio") args.audio = v;
    else if (k === "--width") args.width = Number(v);
    else if (k === "--height") args.height = Number(v);
    else if (k === "--fps") args.fps = Number(v);
    else if (k === "--duration") args.duration = Number(v);
    else if (k === "--bitrate") args.bitrate = v;
    else if (k === "--port") args.cdpPort = Number(v);
  }
  if (!args.html || !args.out) {
    throw new Error("Required: --html <url-or-path> --out <output.mp4>");
  }
  return args;
}

function findChromium() {
  const candidates = [
    path.join(
      os.homedir(),
      "Library/Caches/ms-playwright/chromium-1259/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"
    ),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
  ];
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  throw new Error("Chromium/Chrome binary not found. Run scripts/setup-mac-m1.sh.");
}

async function waitJson(url, tries = 40) {
  for (let i = 0; i < tries; i++) {
    try {
      const res = await fetch(url);
      if (res.ok) return res.json();
    } catch {}
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error(`CDP timeout waiting for ${url}`);
}

function cdpClient(wsUrl) {
  const ws = new WebSocket(wsUrl);
  let id = 0;
  const pending = new Map();
  const consoleErrors = [];
  ws.onmessage = (evt) => {
    const m = JSON.parse(evt.data);
    if (m.method === "Runtime.exceptionThrown") consoleErrors.push(m.params.exceptionDetails?.text || "exception");
    if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") consoleErrors.push("console.error");
    if (m.id && pending.has(m.id)) {
      const { resolve, reject } = pending.get(m.id);
      pending.delete(m.id);
      m.error ? reject(new Error(m.error.message)) : resolve(m.result);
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

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const chromeBin = findChromium();
  const targetUrl = opts.html.startsWith("http") ? opts.html : `file://${path.resolve(opts.html)}`;
  const totalFrames = Math.max(1, Math.round(opts.fps * opts.duration));
  fs.mkdirSync(path.dirname(path.resolve(opts.out)), { recursive: true });

  const ffArgs = [
    "-y",
    "-f", "image2pipe",
    "-vcodec", "png",
    "-r", String(opts.fps),
    "-i", "-",
  ];
  if (opts.audio) {
    ffArgs.push("-i", path.resolve(opts.audio), "-shortest", "-c:a", "aac", "-b:a", "192k");
  }
  ffArgs.push(
    "-c:v", "h264_videotoolbox",
    "-pix_fmt", "yuv420p",
    "-b:v", opts.bitrate,
    "-movflags", "+faststart",
    path.resolve(opts.out)
  );

  const chrome = spawn(chromeBin, [
    "--headless=new",
    "--use-angle=metal",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    `--remote-debugging-port=${opts.cdpPort}`,
    `--window-size=${opts.width},${opts.height}`,
    "--no-sandbox",
    "about:blank",
  ], { stdio: "ignore" });

  const ffmpeg = spawn("ffmpeg", ffArgs, { stdio: ["pipe", "ignore", "pipe"] });
  let ffErr = "";
  ffmpeg.stderr.on("data", (d) => { ffErr += d.toString(); });

  try {
    await waitJson(`http://127.0.0.1:${opts.cdpPort}/json/version`);
    const target = await (
      await fetch(`http://127.0.0.1:${opts.cdpPort}/json/new?${encodeURIComponent(targetUrl)}`, { method: "PUT" })
    ).json();
    const cdp = await cdpClient(target.webSocketDebuggerUrl);
    await cdp.send("Runtime.enable");
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: opts.width,
      height: opts.height,
      deviceScaleFactor: 1,
      mobile: false,
    });
    await new Promise((r) => setTimeout(r, 400));

    const hashChain = crypto.createHash("sha256");
    const t0 = performance.now();
    for (let i = 0; i < totalFrames; i++) {
      const t = i / opts.fps;
      await cdp.send("Runtime.evaluate", {
        expression: `typeof window.__setTime === 'function' ? window.__setTime(${t.toFixed(6)}) : undefined`,
      });
      const shot = await cdp.send("Page.captureScreenshot", { format: "png" });
      const buf = Buffer.from(shot.data, "base64");
      hashChain.update(buf);
      if (!ffmpeg.stdin.write(buf)) {
        await new Promise((r) => ffmpeg.stdin.once("drain", r));
      }
    }
    const elapsedSec = (performance.now() - t0) / 1000;
    ffmpeg.stdin.end();
    await new Promise((res, rej) =>
      ffmpeg.on("close", (code) => (code === 0 ? res() : rej(new Error(`ffmpeg exit ${code}: ${ffErr.slice(-300)}`))))
    );
    const errors = cdp.consoleErrors.length;
    cdp.close();

    console.log(JSON.stringify({
      status: "ok",
      output: path.resolve(opts.out),
      frames: totalFrames,
      fps_achieved: Number((totalFrames / elapsedSec).toFixed(2)),
      elapsed_sec: Number(elapsedSec.toFixed(2)),
      stream_sha256: hashChain.digest("hex"),
      console_errors: errors,
      disk_png_files: 0,
      mp4_bytes: fs.statSync(path.resolve(opts.out)).size,
    }, null, 2));
  } finally {
    chrome.kill("SIGTERM");
  }
}

main().catch((err) => {
  console.error(err.message);
  process.exit(1);
});

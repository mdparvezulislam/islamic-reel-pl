#!/usr/bin/env node
/**
 * Zero-Disk Live-VFX Frame Pipe Renderer (`window.__setTime(t)` -> FFmpeg stdin -> h264_videotoolbox).
 * Writes ZERO temp PNG/JPG frames to SSD. Streams JPEG-92 RAM buffers directly into Apple Silicon
 * VideoToolbox while reporting live % progress to `job_progress.json` so the Studio UI stays alive.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import net from "node:net";
import { spawn } from "node:child_process";

// Ensure Homebrew binaries (ffmpeg/ffprobe) resolve even when launched from Finder-bundled .app
const EXTRA_BINS = ["/opt/homebrew/bin", "/opt/homebrew/sbin", "/usr/local/bin"];
const curPath = (process.env.PATH || "/usr/bin:/bin:/usr/sbin:/sbin").split(":");
process.env.PATH = [...new Set([...EXTRA_BINS, ...curPath].filter(Boolean))].join(":");

const CACHE_DIR = path.join(os.homedir(), "Library/Caches/com.projuktilabs.islamic-reel-pl");
const PROGRESS_FILE = path.join(CACHE_DIR, "job_progress.json");

function findFreePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.unref();
    srv.on("error", reject);
    srv.listen(0, "127.0.0.1", () => {
      const addr = srv.address();
      const port = typeof addr === "object" && addr ? addr.port : 0;
      srv.close(() => resolve(port));
    });
  });
}

function parseArgs(argv) {
  const args = { width: 1080, height: 1920, fps: 24, bitrate: "11M", port: 0, jobId: "hadith11_cinema" };
  for (let i = 0; i < argv.length; i += 2) {
    const k = argv[i];
    const v = argv[i + 1];
    if (k === "--html") args.html = v;
    else if (k === "--audio") args.audio = v;
    else if (k === "--out") args.out = v;
    else if (k === "--qa") args.qa = v;
    else if (k === "--duration") args.duration = Number(v);
    else if (k === "--fps") args.fps = Number(v);
    else if (k === "--width") args.width = Number(v);
    else if (k === "--height") args.height = Number(v);
    else if (k === "--bitrate") args.bitrate = v;
    else if (k === "--job-id") args.jobId = v;
    else if (k === "--port") args.port = Number(v);
    else if (k === "--start-ts") args.startTs = Number(v);
  }
  if (!args.html || !args.out || !args.duration) {
    throw new Error("Required: --html --out --duration");
  }
  return args;
}

function reportProgress(active, pct, stage, detail, t0Sec, jobId) {
  let prev = {};
  try {
    if (fs.existsSync(PROGRESS_FILE)) {
      const cur = JSON.parse(fs.readFileSync(PROGRESS_FILE, "utf-8"));
      if (cur && cur.job_id === jobId) prev = cur;
    }
  } catch {}
  const elapsed = Number((Date.now() / 1000 - t0Sec).toFixed(1));
  const steps = Array.isArray(prev.steps) ? prev.steps.slice() : [];
  for (const s of steps) {
    if (s.status === "active" && s.stage !== stage) s.status = "ok";
  }
  const entry = { pct: Math.max(0, Math.min(100, Math.round(pct))), stage, detail, status: active ? "active" : "ok", elapsed_sec: elapsed };
  if (steps.length > 0 && steps[steps.length - 1].stage === stage && active) {
    steps[steps.length - 1] = entry;
  } else {
    steps.push(entry);
  }
  const payload = {
    ...prev,
    active,
    job_id: jobId,
    pct: entry.pct,
    stage,
    detail,
    steps: steps.slice(-16),
    elapsed_sec: elapsed,
    updated_at: Date.now() / 1000,
  };
  try {
    fs.mkdirSync(CACHE_DIR, { recursive: true });
    fs.writeFileSync(PROGRESS_FILE, JSON.stringify(payload), "utf-8");
  } catch {}
  process.stderr.write(`[${String(payload.pct).padStart(3, " ")}%] ${stage}: ${detail} (${payload.elapsed_sec}s)\n`);
}

function findChromium() {
  const envBin = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH || process.env.CHROME_BIN;
  if (envBin && fs.existsSync(envBin)) return envBin;

  // Dynamically scan ms-playwright cache for any installed chromium-* revision
  const pwRoot = path.join(os.homedir(), "Library/Caches/ms-playwright");
  if (fs.existsSync(pwRoot)) {
    try {
      const dirs = fs.readdirSync(pwRoot).filter((d) => d.startsWith("chromium")).sort().reverse();
      for (const d of dirs) {
        const c1 = path.join(pwRoot, d, "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing");
        const c2 = path.join(pwRoot, d, "chrome-headless-shell-mac-arm64/chrome-headless-shell");
        if (fs.existsSync(c1)) return c1;
        if (fs.existsSync(c2)) return c2;
      }
    } catch {}
  }

  const candidates = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
  ];
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  throw new Error("Chromium not found. Run `pnpm exec playwright install chromium` or install Google Chrome.");
}

async function waitJson(url, tries = 50) {
  for (let i = 0; i < tries; i++) {
    try {
      const r = await fetch(url);
      if (r.ok) return r.json();
    } catch {}
    await new Promise((r) => setTimeout(r, 120));
  }
  throw new Error(`CDP timeout: ${url}`);
}

function createCdp(wsUrl) {
  const ws = new WebSocket(wsUrl);
  let seq = 0;
  const pending = new Map();
  const consoleErrors = [];
  ws.onmessage = (evt) => {
    const m = JSON.parse(evt.data);
    if (m.method === "Runtime.exceptionThrown") {
      consoleErrors.push(m.params?.exceptionDetails?.text || "exception");
    }
    if (m.method === "Runtime.consoleAPICalled" && m.params?.type === "error") {
      consoleErrors.push("console.error");
    }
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
        const id = ++seq;
        pending.set(id, { resolve: res, reject: rej });
        ws.send(JSON.stringify({ id, method, params }));
      }),
      close: () => ws.close(),
    });
    ws.onerror = reject;
  });
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (!opts.port) {
    opts.port = await findFreePort();
  }
  const t0Sec = opts.startTs || Date.now() / 1000;
  const chromeBin = findChromium();
  const targetUrl = `file://${path.resolve(opts.html)}`;
  const totalFrames = Math.max(1, Math.round(opts.fps * opts.duration));
  fs.mkdirSync(path.dirname(path.resolve(opts.out)), { recursive: true });

  const ffArgs = [
    "-y",
    "-f", "image2pipe",
    "-vcodec", "mjpeg",
    "-framerate", String(opts.fps),
    "-i", "-",
  ];
  if (opts.audio) {
    ffArgs.push(
      "-i", path.resolve(opts.audio),
      "-shortest",
      "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k"
    );
  }
  const finalOut = path.resolve(opts.out);
  const tmpOut = finalOut.replace(/\.mp4$/i, "") + ".tmp.mp4";
  ffArgs.push(
    "-c:v", "h264_videotoolbox",
    "-pix_fmt", "yuv420p",
    "-b:v", opts.bitrate,
    "-maxrate", "3200k",
    "-bufsize", "6400k",
    "-movflags", "+faststart",
    tmpOut
  );

  const chrome = spawn(chromeBin, [
    "--headless=new",
    "--use-angle=metal",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    "--allow-file-access-from-files",
    `--remote-debugging-port=${opts.port}`,
    `--window-size=${opts.width},${opts.height}`,
    "--no-sandbox",
    "about:blank",
  ], { stdio: "ignore" });

  const ffmpeg = spawn("ffmpeg", ffArgs, { stdio: ["pipe", "ignore", "pipe"] });
  let ffErr = "";
  ffmpeg.stderr.on("data", (d) => { ffErr += d.toString(); });

  try {
    await waitJson(`http://127.0.0.1:${opts.port}/json/version`);
    const target = await (
      await fetch(`http://127.0.0.1:${opts.port}/json/new?${encodeURIComponent(targetUrl)}`, { method: "PUT" })
    ).json();
    const cdp = await createCdp(target.webSocketDebuggerUrl);
    await cdp.send("Runtime.enable");
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width: opts.width,
      height: opts.height,
      deviceScaleFactor: 1,
      mobile: false,
    });

    // Wait until fonts + images inside the stage HTML are fully decoded
    await cdp.send("Runtime.evaluate", {
      awaitPromise: true,
      expression: `(async () => {
        if (document.readyState !== 'complete') {
          await new Promise(r => window.addEventListener('load', r, { once: true }));
        }
        if (document.fonts && document.fonts.ready) await document.fonts.ready;
        if (typeof window.__ready === 'function') await window.__ready();
        return true;
      })()`,
    });
    await new Promise((r) => setTimeout(r, 120));

    reportProgress(true, 36, "Live VFX Pipe", `Streaming ${totalFrames} animated frames to h264_videotoolbox`, t0Sec, opts.jobId);
    const renderStart = performance.now();

    for (let i = 0; i < totalFrames; i++) {
      const t = i / opts.fps;
      await cdp.send("Runtime.evaluate", {
        expression: `window.__setTime(${t.toFixed(5)})`,
      });
      const shot = await cdp.send("Page.captureScreenshot", {
        format: "jpeg",
        quality: 82,
        optimizeForSpeed: true,
      });
      const buf = Buffer.from(shot.data, "base64");
      if (!ffmpeg.stdin.write(buf)) {
        await new Promise((r) => ffmpeg.stdin.once("drain", r));
      }
      if (i % 24 === 0 || i === totalFrames - 1) {
        const pct = 36 + Math.round(((i + 1) / totalFrames) * 54);
        const fpsNow = ((i + 1) / Math.max(0.1, (performance.now() - renderStart) / 1000)).toFixed(1);
        reportProgress(true, pct, "Live VFX Pipe", `Frame ${i + 1}/${totalFrames} · ${fpsNow} fps (zero disk PNGs)`, t0Sec, opts.jobId);
      }
    }

    ffmpeg.stdin.end();
    await new Promise((res, rej) =>
      ffmpeg.on("close", (code) => (code === 0 ? res() : rej(new Error(`ffmpeg exit ${code}: ${ffErr.slice(-300)}`))))
    );
    fs.renameSync(tmpOut, finalOut);
    const consoleErrors = cdp.consoleErrors.slice();
    cdp.close();

    if (opts.qa) {
      reportProgress(true, 93, "QA Contact Sheet", "Building 16-frame approval proof", t0Sec, opts.jobId);
      fs.mkdirSync(path.dirname(path.resolve(opts.qa)), { recursive: true });
      const tileFps = 16 / Math.max(1, opts.duration);
      await new Promise((res, rej) => {
        const qp = spawn("ffmpeg", [
          "-y", "-i", path.resolve(opts.out),
          "-vf", `fps=${tileFps.toFixed(4)},scale=270:480,tile=4x4`,
          "-frames:v", "1", "-q:v", "2",
          path.resolve(opts.qa),
        ], { stdio: "ignore" });
        qp.on("close", (c) => (c === 0 ? res() : rej(new Error(`qa ffmpeg exit ${c}`))));
      });
    }

    const mp4Bytes = fs.statSync(path.resolve(opts.out)).size;
    console.log(JSON.stringify({
      status: "ok",
      output: path.resolve(opts.out),
      frames: totalFrames,
      fps: opts.fps,
      achieved_fps: Number((totalFrames / Math.max(0.1, (performance.now() - renderStart) / 1000)).toFixed(2)),
      console_errors: consoleErrors.length,
      console_error_list: consoleErrors.slice(0, 5),
      mp4_bytes: mp4Bytes,
      mp4_mb: Number((mp4Bytes / (1024 * 1024)).toFixed(2)),
      disk_png_files: 0,
    }));
  } finally {
    try { chrome.kill("SIGTERM"); } catch {}
    setTimeout(() => { try { chrome.kill("SIGKILL"); } catch {} }, 800).unref?.();
    try { if (!ffmpeg.killed && ffmpeg.exitCode === null) ffmpeg.kill("SIGTERM"); } catch {}
  }
}

main().catch((err) => {
  process.stderr.write(`ERROR: ${err.message}\n`);
  process.exit(1);
});

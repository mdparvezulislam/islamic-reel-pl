import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { execFile } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import type { IncomingMessage, ServerResponse } from "node:http";
import os from "node:os";
import path from "node:path";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);
const REPO_ROOT = path.resolve(import.meta.dirname, "../..");
const PY_BIN = path.join(REPO_ROOT, "workers/py-ai/.venv/bin/python");
const STUDIO_OPS = path.join(REPO_ROOT, "workers/py-ai/studio_ops.py");
const SCENES_DIR = path.join(REPO_ROOT, "assets-core/scenes");
const APP_ID = "com.projuktilabs.islamic-reel-pl";
const DATA_DIR =
  process.env.ISLAMIC_REEL_DATA_DIR ||
  path.join(os.homedir(), "Library/Application Support", APP_ID);
const CACHE_DIR = path.join(os.homedir(), "Library/Caches", APP_ID);
const DEV_API_TOKEN = crypto.randomBytes(24).toString("hex");

const PUBLIC_API_PREFIXES = [
  "/api/health",
  "/api/auth/dev-token",
  "/api/vault/summary",
  "/api/system/metrics",
  "/api/models/status",
  "/api/automation/progress",
  "/api/automation/status",
  "/api/indexer/status",
  "/api/daily-plan",
  "/api/llm-backup/status",
  "/api/publish/check",
  "/api/telegram/status",
  "/api/scene-plates/",
  "/api/media/",
  "/api/pdf-page",
];

let activeHeavyJob: string | null = null;

function readJsonBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    req.on("data", (chunk: Buffer) => chunks.push(chunk));
    req.on("end", () => {
      try {
        const raw = Buffer.concat(chunks).toString("utf-8");
        resolve(raw ? JSON.parse(raw) : {});
      } catch (e) {
        reject(e);
      }
    });
    req.on("error", reject);
  });
}

function readRawBody(req: IncomingMessage, maxBytes = 120 * 1024 * 1024): Promise<Buffer> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    let total = 0;
    req.on("data", (chunk: Buffer) => {
      total += chunk.length;
      if (total > maxBytes) {
        req.destroy();
        reject(new Error("Uploaded file exceeds 120 MB safety limit"));
        return;
      }
      chunks.push(chunk);
    });
    req.on("end", () => resolve(Buffer.concat(chunks)));
    req.on("error", reject);
  });
}

function sendJson(res: ServerResponse, status: number, body: unknown) {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.end(JSON.stringify(body));
}

async function runOps(args: string[], timeout = 60_000): Promise<string> {
  const { stdout } = await execFileAsync(PY_BIN, [STUDIO_OPS, ...args], {
    timeout,
    maxBuffer: 16 * 1024 * 1024,
  });
  return stdout;
}

function streamFileWithRange(
  req: IncomingMessage,
  res: ServerResponse,
  target: string,
  contentType: string
) {
  const stat = fs.statSync(target);
  res.setHeader("Content-Type", contentType);
  res.setHeader("Accept-Ranges", "bytes");
  const range = req.headers.range;
  if (range && (contentType.startsWith("video/") || contentType.startsWith("audio/"))) {
    const match = /bytes=(\d+)-(\d*)/.exec(range);
    const start = match ? Number(match[1]) : 0;
    const end = match && match[2] ? Math.min(stat.size - 1, Number(match[2])) : stat.size - 1;
    res.statusCode = 206;
    res.setHeader("Content-Range", `bytes ${start}-${end}/${stat.size}`);
    res.setHeader("Content-Length", String(end - start + 1));
    if (req.method === "HEAD") return res.end();
    fs.createReadStream(target, { start, end }).pipe(res);
    return;
  }
  res.statusCode = 200;
  res.setHeader("Content-Length", String(stat.size));
  if (req.method === "HEAD") return res.end();
  fs.createReadStream(target).pipe(res);
}

function attachStudioMiddleware(
  use: (fn: (req: IncomingMessage, res: ServerResponse, next: () => void) => void) => void
) {
  use(async (req, res, next) => {
    const url = new URL(req.url || "/", "http://127.0.0.1");
    if (!url.pathname.startsWith("/api/")) return next();

    const origin = req.headers.origin;
    if (
      origin &&
      origin !== "http://127.0.0.1:1420" &&
      origin !== "http://localhost:1420"
    ) {
      return sendJson(res, 403, { error: "Origin not allowed" });
    }

    if (req.method === "GET" && url.pathname === "/api/auth/dev-token") {
      return sendJson(res, 200, { token: DEV_API_TOKEN });
    }

    const isPublic = PUBLIC_API_PREFIXES.some(
      (p) => url.pathname === p || url.pathname.startsWith(p)
    );
    if (!isPublic) {
      const supplied = String(req.headers["x-hms-token"] || "").trim();
      if (supplied !== DEV_API_TOKEN) {
        return sendJson(res, 401, { error: "Missing or invalid X-HMS-Token" });
      }
    }

    try {
      if (req.method === "GET" && url.pathname === "/api/vault/summary") {
        const stdout = await runOps(["summary"]);
        res.statusCode = 200;
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.setHeader("Cache-Control", "no-store");
        res.end(stdout);
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/pdf-page") {
        const file = path.basename(url.searchParams.get("file") || "");
        const page = Math.max(1, Number(url.searchParams.get("page") || "1"));
        const stdout = await runOps(["render-page", "--file", file, "--page", String(page)]);
        const imgPath = stdout.trim();
        res.statusCode = 200;
        res.setHeader("Content-Type", "image/png");
        res.setHeader("Cache-Control", "public, max-age=3600");
        fs.createReadStream(imgPath).pipe(res);
        return;
      }

      if (req.method === "GET" && url.pathname.startsWith("/api/scene-plates/")) {
        const file = path.basename(decodeURIComponent(url.pathname.replace("/api/scene-plates/", "")));
        const target = path.join(SCENES_DIR, file);
        if (!fs.existsSync(target)) return sendJson(res, 404, { error: "Scene plate not found" });
        const ext = path.extname(target).toLowerCase();
        const ct = ext === ".png" ? "image/png" : ext === ".webp" ? "image/webp" : "image/jpeg";
        res.setHeader("Cache-Control", "public, max-age=3600");
        return streamFileWithRange(req, res, target, ct);
      }

      if ((req.method === "GET" || req.method === "HEAD") && url.pathname.startsWith("/api/media/")) {
        const parts = url.pathname
          .replace("/api/media/", "")
          .split("/")
          .filter(Boolean)
          .map((seg) => path.basename(decodeURIComponent(seg)));
        const bucket = parts[0];
        let target = "";
        if (bucket === "cache" && parts[1] === "voice_previews" && parts.length >= 3) {
          target = path.join(CACHE_DIR, "voice_previews", parts[2]);
        } else if ((bucket === "exports" || bucket === "approvals") && parts.length >= 3) {
          target = path.join(DATA_DIR, "vault", bucket, parts[1], parts[2]);
        } else {
          return sendJson(res, 404, { error: "Invalid media path" });
        }
        if (!fs.existsSync(target)) return sendJson(res, 404, { error: "Media not found" });
        const ext = path.extname(target).toLowerCase();
        const contentType =
          ext === ".mp4"
            ? "video/mp4"
            : ext === ".wav"
              ? "audio/wav"
              : ext === ".mp3"
                ? "audio/mpeg"
                : ext === ".srt"
                  ? "text/plain; charset=utf-8"
                  : ext === ".jpg" || ext === ".jpeg"
                    ? "image/jpeg"
                    : "image/png";
        if (url.searchParams.get("download") === "1") {
          res.setHeader("Content-Disposition", `attachment; filename="${parts[2]}"`);
        }
        return streamFileWithRange(req, res, target, contentType);
      }

      // Real binary PDF import directly into vault/books_pdf/ + SQLite books/editions
      if (req.method === "POST" && url.pathname === "/api/books/import-pdf") {
        const rawName = path.basename(decodeURIComponent(url.searchParams.get("file") || "book.pdf"));
        const safeName = rawName.toLowerCase().endsWith(".pdf") ? rawName : `${rawName}.pdf`;
        const titleEn = url.searchParams.get("titleEn") || "";
        const titleBn = url.searchParams.get("titleBn") || "";
        const edition = url.searchParams.get("edition") || "Local Verified Copy";
        const mode = url.searchParams.get("mode") || "scanned";
        const buf = await readRawBody(req);
        if (buf.length < 100 || !buf.subarray(0, 5).toString("ascii").startsWith("%PDF-")) {
          return sendJson(res, 400, { error: "Invalid PDF file header" });
        }
        const pdfDir = path.join(DATA_DIR, "vault/books_pdf");
        fs.mkdirSync(pdfDir, { recursive: true });
        fs.writeFileSync(path.join(pdfDir, safeName), buf);
        const stdout = await runOps([
          "import-pdf",
          "--file", safeName,
          "--title-en", titleEn,
          "--title-bn", titleBn,
          "--edition", edition,
          "--mode", mode,
        ]);
        res.statusCode = 200;
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(stdout);
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/pipeline/extract-pages") {
        if (activeHeavyJob) {
          return sendJson(res, 409, { error: `Busy running: ${activeHeavyJob}. Please wait until it finishes.` });
        }
        const body = await readJsonBody(req);
        const file = path.basename(String(body.file || "168_riyadus_saleheen_1-4.pdf"));
        const start = Math.max(1, Number(body.startPage || 46));
        const count = Math.max(1, Math.min(5, Number(body.count || 2)));
        activeHeavyJob = `ocr:${file}:p${start}-${start + count - 1}`;
        try {
          const stdout = await runOps(
            ["extract-pages", "--file", file, "--start", String(start), "--count", String(count)],
            150_000
          );
          res.statusCode = 200;
          res.setHeader("Content-Type", "application/json; charset=utf-8");
          res.end(stdout);
        } finally {
          activeHeavyJob = null;
        }
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/hadiths/approve") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["approve-hadith", "--id", String(body.id || "")]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/hadiths/update") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["hadith-update", "--id", String(body.id || ""), "--payload", JSON.stringify(body)]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/hadiths/delete") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["hadith-delete", "--id", String(body.id || "")]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/script/generate") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["script-generate", "--id", String(body.id || ""), "--engine", String(body.engine || "auto")], 90_000));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/script/approve") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps([
          "approval-save",
          "--id", String(body.id || ""),
          "--script", String(body.script || ""),
          "--note", String(body.note || ""),
        ]));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/timeline") {
        const jobId = path.basename(url.searchParams.get("jobId") || "hadith11_cinema");
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["timeline-get", "--job-id", jobId]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/timeline/save") {
        const body = await readJsonBody(req);
        const jobId = path.basename(String(body.jobId || "hadith11_cinema"));
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["timeline-save", "--job-id", jobId, "--beats", JSON.stringify(body.beats || [])]));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/dedupe/scan") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["dedupe-scan"]));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/models/status") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["models-status"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/voice/save") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["voice-profile-save", "--json", JSON.stringify(body)]));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/voices/local") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.setHeader("Cache-Control", "no-store");
        res.end(await runOps(["voices-local"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/voices/select") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps([
          "voices-select",
          "--engine", String(body.engine || "auto"),
          "--voice-id", String(body.voiceId || ""),
        ]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/voices/preview") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["voices-preview", "--voice-id", String(body.voiceId || "builtin:ref_male.wav")], 180_000));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/voices/upload") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps([
          "voices-upload",
          "--filename", String(body.filename || "custom_voice.wav"),
          "--data-b64", String(body.dataB64 || ""),
        ]));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/gemini/keys") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.setHeader("Cache-Control", "no-store");
        res.end(await runOps(["gemini-keys-list"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/gemini/keys/add") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["gemini-keys-add", "--key", String(body.key || "")]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/gemini/keys/remove") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["gemini-keys-remove", "--index", String(Number(body.index ?? -1))]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/gemini/keys/test") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["gemini-keys-test"], 60_000));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/publish/check") {
        const verifyFb = url.searchParams.get("verifyFb") === "1";
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(verifyFb ? ["publish-check", "--verify-fb"] : ["publish-check"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/publish/draft") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps([
          "publish-draft",
          "--job-id", path.basename(String(body.jobId || "")),
          "--platform", String(body.platform || "both"),
        ]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/publish/direct") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps([
          "publish-direct",
          "--job-id", path.basename(String(body.jobId || "")),
          "--platform", String(body.platform || "both"),
          "--mode", String(body.mode || "draft"),
          "--title", String(body.title || ""),
          "--description", String(body.description || ""),
          "--comment", String(body.comment || ""),
        ], 240_000));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/publish/connect-save") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps([
          "connect-save",
          "--key", String(body.key || ""),
          "--value", String(body.value || ""),
        ]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/env/save") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps([
          "env-save",
          "--key", String(body.key || ""),
          "--value", String(body.value || ""),
        ]));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/telegram/status") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.setHeader("Cache-Control", "no-store");
        res.end(await runOps(["tg-verify"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/telegram/discover") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["tg-discover"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/telegram/test") {
        const body = await readJsonBody(req);
        const args = ["tg-test-msg"];
        if (body.text) args.push("--text", String(body.text));
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(args));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/telegram/backup") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["tg-backup"], 120_000));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/telegram/send-export") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["tg-send-export", "--job-id", path.basename(String(body.jobId || ""))], 240_000));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/automation/status") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.setHeader("Cache-Control", "no-store");
        res.end(await runOps(["auto-status"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/automation/start") {
        const body = await readJsonBody(req);
        const args = ["auto-start", "--count", String(Math.max(1, Math.min(20, Number(body.count || 10))))];
        if (body.sendTelegram === false) args.push("--no-telegram");
        if (body.backupDb === false) args.push("--no-backup");
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(args));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/automation/pause") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["auto-pause"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/automation/schedule") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps([
          "auto-install-schedule",
          "--hour", String(Math.max(0, Math.min(23, Number(body.hour ?? 2)))),
          "--minute", String(Math.max(0, Math.min(59, Number(body.minute ?? 0)))),
          "--count", String(Math.max(1, Math.min(20, Number(body.count ?? 10)))),
        ]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/automation/unschedule") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["auto-remove-schedule"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/exports/delete") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["delete-export", "--job-id", path.basename(String(body.jobId || ""))]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/exports/cleanup") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["cleanup-exports"]));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/indexer/status") {
        const file = url.searchParams.get("file");
        const args = file ? ["indexer-status", "--file", path.basename(file)] : ["indexer-status"];
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.setHeader("Cache-Control", "no-store");
        res.end(await runOps(args));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/indexer/start") {
        const body = await readJsonBody(req);
        const rawMax = Number(body.maxPages);
        const args = [
          "indexer-start",
          "--file", path.basename(String(body.file || "168_riyadus_saleheen_1-4.pdf")),
          "--max-pages", String(Number.isFinite(rawMax) && rawMax <= 0 ? 0 : Math.max(1, Math.min(1000, rawMax || 25))),
        ];
        if (body.startPage && Number(body.startPage) >= 1) {
          args.push("--start", String(Number(body.startPage)));
        }
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(args));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/indexer/pause") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["indexer-pause", "--file", path.basename(String(body.file || "168_riyadus_saleheen_1-4.pdf"))]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/system/open") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["open-path", "--path", String(body.path || "")]));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/system/plist") {
        const hour = String(Number(url.searchParams.get("hour") || "2"));
        const minute = String(Number(url.searchParams.get("minute") || "0"));
        const count = String(Number(url.searchParams.get("count") || "2"));
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["generate-plist", "--hour", hour, "--minute", minute, "--count", count]));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/automation/progress") {
        const pFile = path.join(CACHE_DIR, "job_progress.json");
        if (!fs.existsSync(pFile)) {
          return sendJson(res, 200, { active: Boolean(activeHeavyJob), pct: 0, stage: activeHeavyJob ? "Working" : "Idle", detail: activeHeavyJob || "", elapsed_sec: 0 });
        }
        res.statusCode = 200;
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.setHeader("Cache-Control", "no-store");
        res.end(fs.readFileSync(pFile, "utf-8"));
        return;
      }

      if (req.method === "GET" && url.pathname === "/api/system/metrics") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.setHeader("Cache-Control", "no-store");
        res.end(await runOps(["metrics"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/system/clean-cache") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["clean-cache"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/system/free-ram") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["free-ram"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/system/backup-db") {
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["backup-db"]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/lexicon/save") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps([
          "lexicon-save",
          "--source", String(body.source || ""),
          "--spoken", String(body.spoken_bn || ""),
          "--category", String(body.category || "custom"),
          "--pause", String(body.pause_after_ms ?? 120),
        ]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/lexicon/delete") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["lexicon-delete", "--source", String(body.source || "")]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/settings/save") {
        const body = await readJsonBody(req);
        res.setHeader("Content-Type", "application/json; charset=utf-8");
        res.end(await runOps(["settings-save", "--key", String(body.key || ""), "--value", String(body.value ?? "")]));
        return;
      }

      if (req.method === "POST" && url.pathname === "/api/automation/one-click-reel") {
        if (activeHeavyJob) {
          return sendJson(res, 409, { error: `Heavy job already running: ${activeHeavyJob}` });
        }
        const body = await readJsonBody(req);
        const id = String(body.id || "");
        const forceVoice = Boolean(body.forceVoice);
        activeHeavyJob = `render:${id}`;
        try {
          const args = ["one-click-reel", "--id", id];
          if (forceVoice) args.push("--force-voice");
          const stdout = await runOps(args, 240_000);
          res.statusCode = 200;
          res.setHeader("Content-Type", "application/json; charset=utf-8");
          res.end(stdout);
        } finally {
          activeHeavyJob = null;
        }
        return;
      }

      return sendJson(res, 404, { error: `Unknown local API route: ${url.pathname}` });
    } catch (err) {
      return sendJson(res, 500, { error: err instanceof Error ? err.message : String(err) });
    }
  });
}

function localStudioApiPlugin(): Plugin {
  return {
    name: "islamic-reel-local-studio-api",
    configureServer(server) {
      attachStudioMiddleware((fn) => server.middlewares.use(fn));
    },
    configurePreviewServer(server) {
      attachStudioMiddleware((fn) => server.middlewares.use(fn));
    },
  };
}

export default defineConfig({
  plugins: [react(), localStudioApiPlugin()],
  clearScreen: false,
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          "vendor-react": ["react", "react-dom", "zustand"],
          "vendor-icons": ["lucide-react"],
        },
      },
    },
  },
  server: {
    port: 1420,
    strictPort: true,
    watch: {
      ignored: ["**/src-tauri/**"],
    },
  },
  preview: {
    port: 1420,
    strictPort: true,
  },
});

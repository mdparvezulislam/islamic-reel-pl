import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { execFile } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);
const REPO_ROOT = path.resolve(import.meta.dirname, "../..");
const PY_BIN = path.join(REPO_ROOT, "workers/py-ai/.venv/bin/python");
const STUDIO_OPS = path.join(REPO_ROOT, "workers/py-ai/studio_ops.py");
const APP_ID = "com.projuktilabs.islamic-reel-pl";
const DATA_DIR =
  process.env.ISLAMIC_REEL_DATA_DIR ||
  path.join(os.homedir(), "Library/Application Support", APP_ID);

function readJsonBody(req: NodeJS.ReadableStream): Promise<Record<string, unknown>> {
  return new Promise((resolve, reject) => {
    let raw = "";
    req.on("data", (chunk) => { raw += chunk; });
    req.on("end", () => {
      try { resolve(raw ? JSON.parse(raw) : {}); } catch (e) { reject(e); }
    });
    req.on("error", reject);
  });
}

/**
 * Local zero-overhead Studio API middleware embedded in Vite dev server so
 * opening `pnpm dev` in any browser loads your REAL SQLite Vault, REAL scanned
 * PDF pages, REAL rendered MP4s, and 1-Click Automation without needing demo mocks.
 */
function localStudioApiPlugin(): Plugin {
  return {
    name: "islamic-reel-local-studio-api",
    configureServer(server) {
      server.middlewares.use(async (req, res, next) => {
        const url = new URL(req.url || "/", "http://127.0.0.1");
        if (!url.pathname.startsWith("/api/")) return next();

        const sendJson = (status: number, body: unknown) => {
          res.statusCode = status;
          res.setHeader("Content-Type", "application/json; charset=utf-8");
          res.end(JSON.stringify(body));
        };

        try {
          if (req.method === "GET" && url.pathname === "/api/vault/summary") {
            const { stdout } = await execFileAsync(PY_BIN, [STUDIO_OPS, "summary"], {
              maxBuffer: 16 * 1024 * 1024,
            });
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.end(stdout);
            return;
          }

          if (req.method === "GET" && url.pathname === "/api/pdf-page") {
            const file = path.basename(url.searchParams.get("file") || "");
            const page = Math.max(1, Number(url.searchParams.get("page") || "1"));
            const { stdout } = await execFileAsync(PY_BIN, [
              STUDIO_OPS, "render-page", "--file", file, "--page", String(page),
            ]);
            const imgPath = stdout.trim();
            res.statusCode = 200;
            res.setHeader("Content-Type", "image/png");
            res.setHeader("Cache-Control", "public, max-age=3600");
            fs.createReadStream(imgPath).pipe(res);
            return;
          }

          if ((req.method === "GET" || req.method === "HEAD") && url.pathname.startsWith("/api/media/")) {
            const parts = url.pathname
              .replace("/api/media/", "")
              .split("/")
              .filter(Boolean)
              .map((seg) => path.basename(decodeURIComponent(seg)));
            const bucket = parts[0];
            if ((bucket !== "exports" && bucket !== "approvals") || parts.length < 3) {
              return sendJson(404, { error: "Invalid media path" });
            }
            const target = path.join(DATA_DIR, "vault", bucket, parts[1], parts[2]);
            if (!fs.existsSync(target)) return sendJson(404, { error: "Media not found" });
            const stat = fs.statSync(target);
            const ext = path.extname(target).toLowerCase();
            const contentType =
              ext === ".mp4"
                ? "video/mp4"
                : ext === ".wav"
                  ? "audio/wav"
                  : ext === ".mp3"
                    ? "audio/mpeg"
                    : ext === ".jpg" || ext === ".jpeg"
                      ? "image/jpeg"
                      : "image/png";
            res.setHeader("Content-Type", contentType);
            res.setHeader("Accept-Ranges", "bytes");

            const range = req.headers.range;
            if (range && (ext === ".mp4" || ext === ".wav" || ext === ".mp3")) {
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
            return;
          }

          if (req.method === "POST" && url.pathname === "/api/pipeline/extract-pages") {
            const body = await readJsonBody(req);
            const file = path.basename(String(body.file || "168_riyadus_saleheen_1-4.pdf"));
            const start = Math.max(1, Number(body.startPage || 46));
            const count = Math.max(1, Math.min(5, Number(body.count || 2)));
            const { stdout } = await execFileAsync(PY_BIN, [
              STUDIO_OPS, "extract-pages", "--file", file, "--start", String(start), "--count", String(count),
            ], { timeout: 120_000, maxBuffer: 8 * 1024 * 1024 });
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.end(stdout);
            return;
          }

          if (req.method === "POST" && url.pathname === "/api/hadiths/approve") {
            const body = await readJsonBody(req);
            const { stdout } = await execFileAsync(PY_BIN, [
              STUDIO_OPS, "approve-hadith", "--id", String(body.id || ""),
            ]);
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.end(stdout);
            return;
          }

          if (req.method === "GET" && url.pathname === "/api/automation/progress") {
            const pFile = path.join(
              os.homedir(),
              "Library/Caches",
              APP_ID,
              "job_progress.json"
            );
            if (!fs.existsSync(pFile)) {
              return sendJson(200, { active: false, pct: 0, stage: "Idle", detail: "", elapsed_sec: 0 });
            }
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.setHeader("Cache-Control", "no-store");
            res.end(fs.readFileSync(pFile, "utf-8"));
            return;
          }

          if (req.method === "GET" && url.pathname === "/api/system/metrics") {
            const { stdout } = await execFileAsync(PY_BIN, [STUDIO_OPS, "metrics"]);
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.setHeader("Cache-Control", "no-store");
            res.end(stdout);
            return;
          }

          if (req.method === "POST" && url.pathname === "/api/system/clean-cache") {
            const { stdout } = await execFileAsync(PY_BIN, [STUDIO_OPS, "clean-cache"]);
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.end(stdout);
            return;
          }

          if (req.method === "POST" && url.pathname === "/api/system/free-ram") {
            const { stdout } = await execFileAsync(PY_BIN, [STUDIO_OPS, "free-ram"]);
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.end(stdout);
            return;
          }

          if (req.method === "POST" && url.pathname === "/api/system/backup-db") {
            const { stdout } = await execFileAsync(PY_BIN, [STUDIO_OPS, "backup-db"]);
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.end(stdout);
            return;
          }

          if (req.method === "POST" && url.pathname === "/api/lexicon/save") {
            const body = await readJsonBody(req);
            const { stdout } = await execFileAsync(PY_BIN, [
              STUDIO_OPS, "lexicon-save",
              "--source", String(body.source || ""),
              "--spoken", String(body.spoken_bn || ""),
              "--category", String(body.category || "custom"),
              "--pause", String(body.pause_after_ms ?? 120),
            ]);
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.end(stdout);
            return;
          }

          if (req.method === "POST" && url.pathname === "/api/lexicon/delete") {
            const body = await readJsonBody(req);
            const { stdout } = await execFileAsync(PY_BIN, [
              STUDIO_OPS, "lexicon-delete", "--source", String(body.source || ""),
            ]);
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.end(stdout);
            return;
          }

          if (req.method === "POST" && url.pathname === "/api/settings/save") {
            const body = await readJsonBody(req);
            const { stdout } = await execFileAsync(PY_BIN, [
              STUDIO_OPS, "settings-save",
              "--key", String(body.key || ""),
              "--value", String(body.value ?? ""),
            ]);
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.end(stdout);
            return;
          }

          if (req.method === "POST" && url.pathname === "/api/automation/one-click-reel") {
            const body = await readJsonBody(req);
            const { stdout } = await execFileAsync(PY_BIN, [
              STUDIO_OPS, "one-click-reel", "--id", String(body.id || ""),
            ], { timeout: 180_000, maxBuffer: 8 * 1024 * 1024 });
            res.statusCode = 200;
            res.setHeader("Content-Type", "application/json; charset=utf-8");
            res.end(stdout);
            return;
          }

          return sendJson(404, { error: "Unknown local API route" });
        } catch (err) {
          return sendJson(500, { error: err instanceof Error ? err.message : String(err) });
        }
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), localStudioApiPlugin()],
  clearScreen: false,
  server: {
    port: 1420,
    strictPort: true,
    watch: {
      ignored: ["**/src-tauri/**"],
    },
  },
});

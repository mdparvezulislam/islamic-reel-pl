# Final QA & Benchmark Report — `islamic-reel-pl` (`hms`)

> **Honesty Rule:** All numbers below were executed live on this **Mac Mini M1 (`arm64`, macOS `27.3`, `8.0 GB` Unified RAM)**. Blocked items requiring user API keys or real Hadith PDFs are marked explicitly — never fabricated.

## 1. Automated Verification Matrix

| Suite | Command | Result | Details |
|---|---|---|---|
| **Schema Codegen Drift** | `pnpm codegen:types` | **PASS** | 8 versioned JSON Schemas → TS types, Zod validators, Rust SHA-256 manifest |
| **Workspace Typecheck** | `pnpm typecheck` | **PASS** | All 6 TS packages passed `tsc --noEmit` (0 errors) |
| **Desktop Production Build** | `pnpm build` | **PASS** | Vite built cleanly (`index-CbLSdPE-.css` 25.23 kB, `index-D9mdQiMk.js` 589.15 kB, 1.71s) |
| **Rust Core Check & Tests** | `cargo check && cargo test` | **PASS** | **11/11 passed**, 0 errors (1 harmless `dead_code` warning on auto-generated manifest struct) |
| **Python Compile & Tests** | `py_compile` + `unittest` | **PASS** | **28/28 passed** (0.003s) across Bijoy, PDF/OCR, grounding, voice adapters, Whisper shift, eval harness |
| **Environment Doctor** | `bash scripts/hms.sh doctor` | **PASS (100%)** | 14/14 CLI tools OK, `h264_videotoolbox` OK, Tesseract `ben`/`ara` OK, Time Machine `[Excluded]`, SQLite WAL `integrity=ok` |
| **SQLite Online Backup** | `bash scripts/hms.sh backup` | **PASS** | `VACUUM INTO` + `PRAGMA integrity_check=ok` |

## 2. Live Phase 0 Risk Spikes
- **Spike 0C (Chromium WebGL → FFmpeg `stdin` → `h264_videotoolbox`):** **PASS** — `14.99 / 14.95 fps` at `1080×1920`, **`20/20` byte-exact SHA-256 frame matches**, identical MP4 bytes (`90,738` B), `0` console errors, `0` PNGs written to SSD, Bangla conjuncts (`ক্ষ জ্ঞ ঞ্চ হ্ম ণ্ড ত্র্য`) & Arabic harakat (`صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ`) verified crisp visually.
- **Spike 0D (Ollama `qwen3.5:4b` `keep_alive: "0s"`):** **PARTIAL PASS** — Loaded and completed in `44s`; `ollama ps` completely empty 3 seconds afterward (`0 MB` idle). `bge-m3` not yet pulled.
- **Spike 0A (Live TTS Shootout):** **PENDING** — Needs `GEMINI_API_KEY` (and optional `ELEVENLABS_API_KEY` using `eleven_v3` only).
- **Spike 0B (Live Whisper-BN Model):** **PENDING** — `+400ms` pause shift math verified; ~2.5 GB model kept out of auto-setup per Model Manager policy.
- **Spike 0E (Live Hadith PDF OCR):** **PENDING** — Drop a real Hadith PDF into `~/Library/Application Support/com.projuktilabs.islamic-reel-pl/vault/books_pdf/`.

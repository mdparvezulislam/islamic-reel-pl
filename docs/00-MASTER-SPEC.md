# `islamic-reel-pl` — Master Specification (A-to-Z Blueprint)

> **Version:** 1.0 (Phase 0 & 1 Locked Specification)  
> **Mode:** 100% Local-First macOS Desktop Studio (Mac Mini M1, 8 GB Unified RAM)  
> **Core Principle:** Authentic Hadith → Heartfelt Bangladeshi Bangla Alim Narration → Symbolic 3D VFX → 4 Platform Assets → Safe-Autopilot Local Publisher Bridge

---

## 1. System Architecture Overview

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                     TAURI 2 DESKTOP SHELL (RUST CORE)                   │
│  • SQLite (WAL) + sqlite-vec   • HeavyJobMutex (Single-Job Scheduler)   │
│  • Anti-Duplicate Guard        • 3-Tier Storage Janitor & RAM Guard     │
│  • FFmpeg stdin Pipe (VT)      • Hybrid AI Router (Gemini + Ollama 0s)  │
│  • Outbox Bundler              • Publisher Bridge (Webhook / CLI)       │
└───────────────┬─────────────────────────────────────────┬───────────────┘
                │ Tauri IPC                               │ Spawn & Exit (0 MB idle)
┌───────────────▼──────────────────┐     ┌────────────────▼────────────────┐
│   VITE + REACT STUDIO UI         │     │  ON-DEMAND PYTHON WORKER (uv)   │
│   TypeScript • Tailwind • shadcn │     │  • pdf_extract.py (PyMuPDF/OCR) │
│   Zustand • Split-View Approval  │     │  • voice_adapters/* (TTS Tiers) │
│   Bangla HUD • Live 720p Preview │     │  • word_align_bn.py (mlx-wspr)  │
└───────────────┬──────────────────┘     └─────────────────────────────────┘
                │ Shared Contract Schemas (TS + Rust serde)
┌───────────────▼──────────────────────────────────────────────────────────┐
│                  3D VFX & COMPOSITOR PACKAGES                            │
│  • packages/three-vfx-engine   (Three.js + R3F + Drei + PostProc + GSAP) │
│  • packages/scene-library      (RehalBook, Hourglass, Dawn, Scale, Oasis)│
│  • packages/remotion-composer  (Remotion + Bangla HTML HUD + DB Badge)   │
│  • packages/audio-dictionary   (Arabic-Bangla Phonetic Pronunciation)    │
└──────────────────────────────────────────────────────────────────────────┘
```

### Data Separation (`~/HadithMotionData/` or External SSD)
- **`vault/`** (Tier 3 — Protected, NEVER auto-deleted):
  - `hadith_studio.db` — SQLite WAL + `sqlite-vec` database
  - `books_pdf/` — Original uploaded Hadith PDF books
  - `projects/` — Lightweight verified `project.json` files & approval logs
  - `exports/` — Final MP4s, thumbnails, quote cards
  - `outbox/` — Ready-to-publish `<job_id>/` bundles handed to the local auto-publisher
- **`library/`** — Reusable CC0 HDRIs, PBR textures, GLB props, halal ambient audio beds, and user-approved local models (managed strictly by Isolated Model Manager)
- **`cache/`** (Tier 2 — Rolling Cache, **2 GB max / 7-day LRU**): 720p previews, discarded voice takes, 16-frame QA contact sheets

---

## 2. The 8 Modular Pipeline Stages

Each stage is independently re-runnable and persists its contract artifact so editing voice or swapping one 3D scene never restarts the whole pipeline.

### Stage 01 — PDF Book Import & Smart Parser
- **Engine:** `workers/py-ai/pdf_extract.py` (spawned on-demand).
- **Detection:** Classifies every PDF as `text_unicode`, `scanned`, or `mixed_bijoy` (SutonnyMJ legacy encoding).
- **Extraction:** `PyMuPDF` for text pages; `OCRmyPDF` + `Tesseract (ben+ara)` for scanned pages; **Gemini Vision** batch verification for complex Arabic Harakat and multi-column Bangla layouts.
- **Cleanup:** Temporary rendered OCR page PNGs go to Tier 1 ephemeral storage and are deleted immediately upon completion.

### Stage 02 — Authenticity Vault & Reference Lock
- **Engine:** Rust `db/` module (`hadith_studio.db`).
- **Contract:** `hadith_record.schema.json` (`RAW | VERIFIED | LOCKED`).
- **Hard Rule:** Zero alteration of `arabic_text` or `bangla_translation`. Every row retains `source_pdf_file`, `source_pdf_page`, `book_slug`, `book_name_bn`, `edition`, `chapter_bn`, `hadith_number`, `narrator_bn`, and `grade`.

### Stage 03 — Daily Topic Planner & Anti-Duplicate Engine
- **Hijri & Day Matching:** Automatically surfaces Jummah/Durood narrations on Fridays, fasting/charity during Ramadan, Ashura/Muharram themes, etc.
- **Multi-Layer Anti-Duplicate Guard:**
  1. `UNIQUE(book_slug, hadith_number)` SQLite constraint.
  2. SHA-256 fingerprint on normalized Arabic + Bangla core text.
  3. SimHash near-duplicate bit distance check.
  4. Semantic similarity vector check via `sqlite-vec` across books (flags parallel Bukhari/Muslim/Tirmidhi narrations).
- **Visual DNA Selection:** Picks next non-repeating lighting mood (`fajr_blue_gold`, `maghrib_amber`, `night_emerald`), camera spline, and opening preset.

### Stage 04 — Hybrid Bangla Script & Human Approval Gate
- **Gemini API (Cloud):** Drafts warm, accessible Bangladeshi Bangla explanation using the 4-part structure:
  1. *3-second Emotional Hook*
  2. *Authentic Hadith & Reference* (verbatim DB lock)
  3. *Relatable Everyday Example*
  4. *Core Life Lesson*
- **Ollama `qwen3:4b` (Local, `keep_alive: "0s"`):** Routine flow polish, SEO titles/descriptions/hashtags, and JSON structuring of `film_timeline.json`.
- **Split-View Approval Gate (Mandatory):** UI shows *Original PDF Hadith & source page* on the left and *Simple Alim-Style Bangla Explanation + Scene Plan* on the right. User clicks **Approve & Lock** before rendering proceeds.

### Stage 05 — Alim-Tone Voice Studio & Word Alignment
- **Pronunciation Lexicon (`packages/audio-dictionary/`):** User-editable Arabic-Bangla phonetic map applied before TTS synthesis.
- **Pause & Rhythm Controls:** Paragraph pause slider, chunk gap slider, and mandatory **0.4s dramatic silence** before the core lesson.
- **Modular Voice Adapters (`workers/py-ai/voice_adapters/`):**
  - Tier 1: `gemini_tts.py` (Primary — Alim style prompt)
  - Tier 2: `elevenlabs.py` (Optional Pro Cloud)
  - Tier 3: `bangla_vits.py` (EMTIAZZ Bangla VITS, ~1 GB RAM, 100% offline fast draft)
  - Tier 4: `chatterbox_bn.py` (Optional consent-only cloning plugin)
  - Fallback: Edge-TTS (`bn-BD-PradeepNeural`)
- **FFmpeg Audio Mastering:** Warm low-mid EQ (`120–200 Hz`), gentle compression, `-14 LUFS` target loudness, and `-24 dB` halal ambient bed (wind/dawn/rain — zero musical instruments).
- **Word Alignment:** `workers/py-ai/word_align_bn.py` using `Whisper Large-v3-Turbo-BN` (`mlx-whisper` / `faster-whisper`) outputs millisecond word timings and `subtitles_bn.srt`.

### Stage 06 — Three.js 3D VFX Engine & Bangla HTML HUD
- **Deterministic Rendering:** Exposes `window.__setTime(t)` for frame-exact Playwright/Remotion scrubbing.
- **Symbolic Scene Library (`packages/scene-library/`):**
  - `RehalBook` — Illuminated wooden Rehal with opening Hadith book and golden dust motes
  - `Hourglass` — Golden hourglass visualizing value of time
  - `DawnSky` — Symbolic dawn horizon breaking over calm terrain
  - `ScaleOfDeeds` — Balanced metallic scale symbolizing *Mizan* / deeds
  - `Oasis` — Calm desert oasis with subtle light reflection
- **Visual Beat Pacing:** Visual beat change every **4–5 seconds** (camera angle, lighting shift, VFX pulse, or scene transition).
- **Bangla HTML/CSS Overlay:** Renders `Hind Siliguri` / `Li Ador Noirrit` captions and `Amiri` Arabic calligraphy + **DB-locked Gold-Glass Hadith Reference Badge** above the WebGL canvas so Bengali conjuncts never break.

### Stage 07 — Live 720p Preview & 16-Frame QA Contact Sheet
- Fast 720p interactive preview inside the desktop Studio UI.
- Before final export, Playwright (`--use-angle=metal`) captures 16 key frames into `qa_sheet.jpg` (Tier 2 cache) and verifies: zero WebGL errors, zero blank frames, intact Bangla conjuncts, readable contrast, and visible locked Hadith badge.

### Stage 08 — Zero-Disk Hardware Export & Safe-Autopilot Publisher Bridge
- **Frame Piping:** Streams raw frames directly via `stdin` to `ffmpeg -c:v h264_videotoolbox` (zero temp PNG flood on SSD).
- **4 Auto-Generated Assets in `outbox/<job_id>/`:**
  1. `video_9x16.mp4` (1080×1920 — Shorts/Reels/TikTok)
  2. `video_16x9.mp4` (1920×1080 — YouTube/Facebook)
  3. `thumbnail.jpg` & `quote_card.png` (Bangla-Arabic static card)
  4. `subtitles_bn.srt` + `publish_meta.json` (titles, descriptions, hashtags, Auto Pinned Comment with full Arabic + Hadith reference, Hijri tag, Telegram approval status).
- **Publisher Bridge:** Fires Local HTTP Webhook (`PUBLISHER_WEBHOOK_URL`) or executes configured CLI (`PUBLISHER_CLI_CMD`), gated by optional 1-Tap Telegram Mobile Approval.
- **Overnight Batch Mode:** macOS `launchd` invokes `islamic-reel-pl run-daily --count 2` strictly under the Single Heavy-Job Mutex.

---

## 3. Desktop Studio UI Pages (12 Modules)

1. **Dashboard** — Daily Hadith suggestion, Hijri calendar badge, quick pipeline status, RAM/SSD health snapshot.
2. **Book Library** — Drag/drop PDF import, format detection, OCR/Vision extraction progress.
3. **Hadith Vault** — Searchable SQLite vault, status pills (`RAW | VERIFIED | LOCKED`), anti-duplicate similarity flags.
4. **Script Review (Split-View)** — Original PDF Hadith on left vs. Alim-style Bangla script & scene plan on right; Approve/Lock action.
5. **Voice Studio** — Voice adapter profiles, Arabic-Bangla Pronunciation Lexicon table, pause/gap sliders, waveform & mastering controls.
6. **3D Scene Studio** — Live 720p Three.js preview, Visual DNA mood selector, per-scene regenerate button.
7. **VFX Library** — Shader presets (God-rays, golden dust, bloom, bokeh DOF), lighting rigs, particle density controls.
8. **Timeline & QA** — Beat/scene timeline synced to word timings, 16-frame QA Contact Sheet viewer.
9. **Render Queue & Outbox** — Sequential `HeavyJobMutex` queue, VideoToolbox encoding speed/progress, outbox bundle viewer & Telegram approval.
10. **Isolated Model Manager** — Shows the 4 local models (`qwen3:4b`, `Whisper-Large-v3-Turbo-BN`, `EMTIAZZ Bangla VITS`, optional `Chatterbox-BN`) with exact disk sizes, ready status, and 1-click Download/Delete.
11. **Storage & RAM Monitor** — Live Unified RAM usage, 3-Tier SSD breakdown, `Clean Cache Now`, `Free AI RAM`, and `Archive Exports to External SSD`.
12. **Settings** — `GEMINI_API_KEY`, `DATA_DIR` path, `PUBLISHER_WEBHOOK_URL` / CLI command, `TELEGRAM_BOT_TOKEN`, Ollama URL, default voice tier.

---

## 4. 6-Phase Roadmap

| Phase | Scope | Exit Milestone |
|---|---|---|
| **Phase 1: Foundation & M1 Setup** | 5 agent skills, `GEMINI.md`, Master Spec, Style Bible, 3 JSON Schemas (+TS/Rust), `setup-mac-m1.sh`, Tauri 2 + Vite UI Shell, SQLite Vault, Mutex, Janitor, Model Manager UI, Settings | Native app shell compiles & runs, SQLite initializes cleanly, all contracts locked |
| **Phase 2: PDF Vault & Hybrid AI Brain** | `pdf_extract.py` (PyMuPDF/OCRmyPDF/Gemini Vision), Authenticity Lock, Anti-Duplicate engine, Split-Screen Script Approval UI, Ollama `keep_alive: "0s"` integration | Real Hadith extracted from first PDF & approved Alim-style Bangla script |
| **Phase 3: Voice Studio & First 3D MVP** | Gemini TTS + EMTIAZZ VITS + Lexicon + `word_align_bn.py` + 3 Three.js scenes + Locked Badge HUD + Zero-Disk FFmpeg VideoToolbox pipe | First complete Bangla 3D Hadith video (9:16 & 16:9) exported on M1 |
| **Phase 4: Pro VFX Library & Studio Editor** | 10+ modular 3D scenes, custom GLSL shaders, Visual DNA auto-rotation, 16-frame QA Contact Sheet, per-scene regeneration | Cinematic studio-grade output with visual beat shifts every 4–5s |
| **Phase 5: Publisher Bridge & Overnight Batch** | Quote Card + Thumbnail + Auto Pinned Comment, Publisher Webhook/CLI bridge, Telegram 1-Tap approval, macOS `launchd` batch CLI | Safe-autopilot daily local production & publishing |
| **Phase 6: M1 8GB Stress Test & Release** | 8 GB RAM benchmark, Hadith accuracy audit, External SSD archive test, final macOS `.dmg` build | Production-ready local desktop studio |

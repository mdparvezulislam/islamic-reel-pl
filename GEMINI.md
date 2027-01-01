# GEMINI.md — `islamic-reel-pl` (`hms`) Strict Engineering Constitution

> **Authority:** Non-negotiable engineering, authenticity, visual ethics, security, and Mac Mini M1 (8 GB Unified RAM) rules for **every** agent, chat session, and `/swarm` worker inside `islamic-reel-pl`.

---

## 1. Architecture & Zero-Overhead M1 8GB Budget
- **Project Name:** `islamic-reel-pl` (internal CLI: **`hms`** — Hadith Motion Studio).
- **Local-Only Mandate:** NEVER deploy to the cloud; zero cloud manifests (`Dockerfile`, `vercel.json`, `fly.toml`), zero telemetry, zero SaaS billing.
- **Desktop Shell & Core (`apps/desktop/src-tauri/`):** **Tauri 2 (Rust)** owns SQLite (`sqlx` + embedded `sqlx::migrate!()` + `sqlite-vec` via `sqlite3_auto_extension`), content-addressed resumable pipeline, Single Heavy-Job Mutex, Storage Janitor, RAM Guard, Zero-Disk FFmpeg `stdin` Pipe (`h264_videotoolbox`), Hybrid AI Router, and idempotent Publisher Bridge (~30–50 MB RAM idle).
- **Studio UI (`apps/desktop/src/`):** **Vite + React + TypeScript + Tailwind CSS + Zustand** (NO Next.js SSR server). **UI Language:** English default with `en`/`bn` i18n toggle; all Hadith/Script/Preview content is 100% native Bangla/Arabic.
- **On-Demand Python Worker (`workers/py-ai/`, pinned via `uv.lock`):** Spawned ONLY per task and terminated immediately (`0 MB` idle RAM).
- **Exact Version Pinning:** Maintain `rust-toolchain.toml`, `"packageManager"` in root `package.json`, `uv.lock`, and **exact pinned versions (no `^`)** for `three` ↔ `postprocessing` ↔ `@react-three/postprocessing` ↔ `@react-three/fiber`.
- **Three.js `0.170.0` Version Guard:** Installed `.agents/skills/threejs-*` skills document **Three.js `r188`**, whereas `packages/three-vfx-engine` is pinned strictly to **`three@0.170.0`** (due to `postprocessing@6.36.6` `< 0.173.0` and React `18.3.1`). NEVER copy `r171+`/`r188`-only APIs (`HDRLoader`, `RenderPipeline`, WebGPU TSL imports not present in `0.170.0`) into `packages/three-vfx-engine` without upgrading and verifying the full pin matrix.

---

## 2. Single Source of Truth — 8 Versioned JSON Schemas
All 8 schemas live in `packages/shared-types/schemas/` and MUST declare `"schema_version"` (SemVer, e.g., `"1.0.0"`):
1. `hadith_record.schema.json` — includes REQUIRED `grade` AND `grade_source` (e.g., `"ইমাম বুখারী"`, `"শাইখ আল-আলবানী"`), source PDF traceability, and verification status (`RAW | VERIFIED | LOCKED`).
2. `film_timeline.schema.json` — includes per-scene deterministic `seed` and DB-locked badge with `grade` + `grade_source`.
3. `publish_bundle.schema.json` (`1.1.0`) — includes `idempotency_key` (`SHA-256(hadith_id + angle_hash + platform + format_profile)`) and optional `localized_audio_tracks[]` (`lang`, `audio_path`, `localized_title`, `localized_description`) so extra-language YouTube audio tracks can reuse identical video renders.
4. `job.schema.json` — content-addressed stage input/output hashes, stage enum, status, ETA seconds, peak RAM MB, resumable checkpoint pointer.
5. `approval.schema.json` — human/Telegram approval record, approver timestamp, snapshot hash of script + `hadith_record`, permanent `qa_thumb_vault_path`.
6. `voice_profile.schema.json` — provider, voice ID, style prompt, chunk pause ms, lexicon version, `-14.0 LUFS`, `-1.0 dBTP`, ambience loop crossfade config.
7. `qa_report.schema.json` (`1.1.0`) — 16-frame checks (blank frame ratio, Bangla/Arabic text-clip count, console error count, measured LUFS/dBTP, determinism pixel hash, pass/fail) plus optional `independent_critique` (10-category side-by-side contact-sheet review).
8. `word_timings.schema.json` — Whisper model ID, word-level start/end ms, post-alignment pause offsets (`+400ms` mathematical shift).

**Automated Codegen (`pnpm codegen:types`):** Generates TypeScript types + Zod validators and Rust manifest structs directly from these 8 schemas. NEVER hand-edit generated files under `packages/shared-types/src/generated/`.

---

## 3. Content-Addressed, Resumable Pipeline & Idempotent Publish
- Every stage computes `stage_hash = SHA-256(upstream_hashes + stage_config + schema_version + code_version)`.
- Matching verified artifacts on disk are **skipped**. Changing ONLY Voice/Lexicon invalidates ONLY `voice → align → render` (never re-runs OCR or Script).
- Crash/reboot recovery resumes from the last verified stage hash.
- Publishing tracks `idempotency_key` in SQLite `publish_attempts` so webhook/network retries NEVER double-post.

---

## 4. macOS Storage Convention, Time Machine Exclusion, Backup & QA Proof Policy
- **Default Data Dir:** `~/Library/Application Support/com.projuktilabs.islamic-reel-pl/` (override: `ISLAMIC_REEL_DATA_DIR`).
- **Default Cache Dir:** `~/Library/Caches/com.projuktilabs.islamic-reel-pl/` — MUST be excluded from Time Machine (`tmutil addexclusion`).
- **Zero-Disk Frame Piping:** Pipe raw frames directly from memory → FFmpeg `stdin` → `-c:v h264_videotoolbox` (zero temp PNG dumps on SSD).
- **3-Tier Retention Policy:**
  - *Tier 1 (Ephemeral):* Temp OCR images, raw chunk WAVs → deleted immediately on stage completion.
  - *Tier 2 (Rolling Cache, max 2 GB / 7-day LRU):* 720p previews, rejected voice takes, **full-res** QA sheets.
  - *Tier 3 (Protected Vault — NEVER auto-deleted):* PDFs, `hadith_studio.db`, `project.json`, final MP4s, AND **compact `qa_thumb.webp` contact-sheet proofs (`vault/approvals/`)**.
- **SQLite Reliability:** `WAL` mode + periodic `PRAGMA wal_checkpoint(TRUNCATE)` + online backup via `VACUUM INTO` / Backup API + restore verification (`PRAGMA integrity_check`).

---

## 5. 100% Real Hadith Authenticity, Code-Only Engine & Islamic Visual Ethics Lock
- NEVER fabricate or modify `arabic_text`, `bangla_translation`, `hadith_number`, `grade`, or `grade_source`.
- On-screen Reference Badge MUST inject directly from SQLite and **ALWAYS display `grade_source`** (e.g., `সহীহ (ইমাম বুখারী)` or `সহীহ (শাইখ আল-আলবানী)` — NEVER bare `"সহীহ"`).
- NEVER depict faces/figures of Prophets (AS) or Companions (RA). Symbolic 3D environments, architecture, light, particles, objects, and calligraphy only.
- **Code-Only Deterministic Engine:** All video motion, VFX, captions, diagrams, and camera choreography MUST be driven by deterministic, editable code (HTML/CSS/GSAP/SVG, Three.js `0.170.0`, or HyperFrames Core patterns) + vetted local plates / CC0 **Poly Haven** assets. NEVER use paid/cloud AI-video morphing clips or un-animated static screenshots disguised as animation.
- Bangla & Arabic text MUST render in Chromium HTML/CSS HUD overlay (`Hind Siliguri`, `Li Ador Noirrit`, `Amiri`), NEVER inside WebGL textures.
- **Independent 10-Category Critique Gate:** Before publishing a final master, a separate critique pass (`.agents/skills/hadith-video-critic/SKILL.md` + `workers/py-ai/qa_critic_check.py`) MUST compare the rendered 16-frame contact sheet side-by-side against `styles/ISLAMIC_3D_STYLE_BIBLE.md` across all 10 categories (`visual_fidelity`, `lighting_atmosphere`, `bangla_arabic_typography`, `camera_composition`, `motion_timing`, `vfx_particles`, `pacing_retention`, `hadith_clarity_grounding`, `islamic_ethics_compliance`, `reference_badge_grade_source`). Any category score **`< 8/10`** blocks publish and triggers a fix pass. **NEVER self-award `10/10` without concrete frame-level visual evidence.**

---

## 6. Verified Voice, Alignment & Audio Mastering Rules (see `docs/VERIFIED_MODELS_AND_LICENSES.md`)
- **Tier 1 (Primary Male Alim):** `gemini-3.8-flash-tts` (`bn-BD`, `v1beta`, `speech_metadata` style prompt; verified in Spike 0A).
- **Tier 2 (Cloud Pro Male Alim):** ElevenLabs **`eleven_v3`** *(NEVER `eleven_multilingual_v2` or `eleven_flash_v2_5` — verified neither supports Bengali)*.
- **Tier 3 (Free Fast Male Draft):** `edge-tts` (`bn-BD-PradeepNeural`). *(EXCLUDE `EMTIAZZ/bangladeshi-bangla-tts-vits` — single-speaker FEMALE voice.)*
- **Tier 4 (Optional Consent-Only Cloning):** `EMTIAZZ/banglabox-bangladeshi-bangla-tts` (MIT model; consent-only warning). *(HARD-EXCLUDE `EMTIAZZ/bangladeshi-bangla-tts-xtts-v2` — non-commercial Coqui license + 5.65 GB.)*
- **Chunk Consistency & Post-Alignment Pause:** Reuse identical style prompt/voice seed + per-chunk loudness match before concat. Insert the `0.4s` dramatic silence **AFTER** alignment and shift subsequent word timestamps by `+400ms` so subtitles NEVER drift.
- **Mastering:** Two-pass FFmpeg loudnorm to **`-14.0 LUFS`**, **`-1.0 dBTP` true peak**, warm low-mid EQ, gentle compression, crossfaded `-24 dB` halal ambience (ZERO musical instruments).
- **Bangla Alignment:** **`mozilla-ai/whisper-large-v3-turbo-bn`** (**Apache-2.0** verified).

---

## 7. Semantic Deduplication (`sqlite-vec`)
- Primary embedding: **`bge-m3`** via Ollama (`1024-dim`, Bangla+Arabic, mandatory `"keep_alive": "0s"`). Optional lighter fallback: `intfloat/multilingual-e5-small` (`384-dim`).
- Persist `embedding_model`, `embedding_model_version`, and `embedding_dim` in SQLite `db_meta`; block cross-model similarity queries unless re-indexed.

---

## 8. Isolated Model Manager, Security & macOS Release
- Model manifests MUST record `url`, `license`, `commercial_ok`, `size_bytes`, and `sha256`. Support resumable HTTP downloads, display license pre-download, block non-commercial models unless explicitly acknowledged, and verify SHA-256 post-download.
- Tauri capabilities minimal (scoped strictly to Data/Cache dirs & localhost webhook), strict CSP, **zero telemetry**, automatic secret/token redaction in all logs (`GEMINI_API_KEY`, Telegram tokens, webhook secrets).
- Developer ID signing + `xcrun notarytool` notarization runbook lives in `docs/RELEASE_SIGNING.md`.

---

## 9. Pro Studio UI & Eval Harness Standards
- UI requires: debounced autosave, keyboard shortcuts, **Command-Pattern Undo/Redo** (capped at 50 entries), **virtualized lists** (`@tanstack/react-virtual`) for Hadith Vault/Logs, and job progress displaying stage name + ETA + peak RAM.
- **Numbers Over Vibes:** Every quality claim must cite metrics from the 20-Hadith Golden Set (`evals/golden_set/`): OCR CER/WER, Script Grounding %, TTS→Whisper round-trip WER, median/p95 timestamp error (ms), peak RAM (MB), and deterministic render frame SHA-256.

---

## 10. Phase Gate Discipline
1. **Phase 0 (Risk Spikes 0A–0E + Go/No-Go Thresholds)** → `docs/PHASE0_SPIKE_SCORECARD.md`
2. **Vertical Slice Milestone:** 1 real Hadith → 15–30s `9:16` MP4 end-to-end (with `grade_source` badge, QA pass, VideoToolbox pipe)
3. **Scale ONLY after Vertical Slice passes:** 10+ scenes, Blender, 4K, Telegram, overnight `launchd` batch.

---

## 11. `/swarm` Ownership Boundaries
- **Agent 1 (Rust Core & `hms` CLI):** `apps/desktop/src-tauri/`
- **Agent 2 (Python AI & Spikes):** `workers/py-ai/`, `spikes/`, `evals/`
- **Agent 3 (3D VFX & Remotion):** `packages/three-vfx-engine/`, `packages/scene-library/`, `packages/remotion-composer/`
- **Agent 4 (React UI & QA):** `apps/desktop/src/`, `tests/`

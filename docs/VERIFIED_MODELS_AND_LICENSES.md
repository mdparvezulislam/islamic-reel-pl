# Verified Models, Licenses, Source Links & Legal Notes

> Audited before building Phase 0 & Phase 1. Never substitute a model without updating its license, gender profile, Bangla support verification, source URL, and SHA-256 entry in the Model Manager manifest.

## 1. AI Model & Voice Tier Ledger

| Tier / Role | Exact Model / Provider | Verified Support & Gender | License / Commercial | Primary Source URL | Decision |
|---|---|---|---|---|---|
| **Tier 1 (Primary Male Alim)** | `gemini-3.8-flash-tts` (`v1beta`, `bn-BD`) | Native Bangla (`bn-BD` GA), unified voices (`Charon`, `Fenrir`, `Puck`) + `speech_metadata` | Google Gemini API Terms | https://ai.google.dev/gemini-api/docs/speech-generation | **PRIMARY** (validate live in Spike 0A once `GEMINI_API_KEY` set) |
| **Tier 2 (Cloud Pro Male Alim)** | ElevenLabs **`eleven_v3`** | **Verified Bengali (`bn`)** across 70+ langs | ElevenLabs Commercial API | https://elevenlabs.io/docs/overview/models | **TIER 2** *(NEVER use `eleven_multilingual_v2` or `eleven_flash_v2_5` — neither supports Bengali)* |
| **Tier 3 (Free Fast Male Draft)** | `edge-tts` (`bn-BD-PradeepNeural`) | **Verified Male `bn-BD`** | Microsoft Edge online TTS endpoint (draft/test use) | https://github.com/rany2/edge-tts | **TIER 3 DRAFT** (tested live in Spike 0A!) |
| **Tier 4 (Optional Consent-Only Plugin)** | `EMTIAZZ/banglabox-bangladeshi-bangla-tts` | Multi-speaker zero-shot (Chatterbox + LoRA); requires explicit voice owner consent | **MIT** (model repo); *underlying speaker corpus is gated/non-commercial research only* | https://huggingface.co/EMTIAZZ/banglabox-bangladeshi-bangla-tts | **OPTIONAL PLUGIN** (`consent_verified=True` hard gate) |
| **Excluded TTS** | `EMTIAZZ/bangladeshi-bangla-tts-vits` | Single-speaker **FEMALE** voice | Research / non-commercial | https://huggingface.co/EMTIAZZ/bangladeshi-bangla-tts-vits | **EXCLUDED** for male Alim narration |
| **Excluded TTS** | `EMTIAZZ/bangladeshi-bangla-tts-xtts-v2` | Female default ref, 5.65 GB | Coqui Public License (**non-commercial**) | https://huggingface.co/EMTIAZZ/bangladeshi-bangla-tts-xtts-v2 | **HARD-EXCLUDED** |
| **Word Alignment (ASR)** | `mozilla-ai/whisper-large-v3-turbo-bn` | Fine-tuned Bangladeshi Bangla | **Apache-2.0** (commercial OK) | https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn | **PRIMARY ALIGNER** (Spike 0B) |
| **Local Routine Brain** | Ollama `qwen3.5:4b` *(installed locally)* / `qwen3:4b` | Bangla/English rewrite, SEO, timeline JSON | Apache-2.0 | https://ollama.com/library/qwen3.5 | **LOCAL BRAIN** (`keep_alive: "0s"` verified live in Spike 0D!) |
| **Semantic Dedupe Embedding** | Ollama `bge-m3` (`1024-dim`) | Multilingual Bangla + Arabic dense vectors | MIT | https://ollama.com/library/bge-m3 | **PRIMARY EMBEDDING** (`keep_alive: "0s"`; similarity runs in-process in Rust over `f32` BLOBs until `sqlite-vec` C crate is linked) |

## 2. Vector Backend Transparency
- Current build uses **in-process Rust cosine similarity** over `f32` little-endian `hadith_embeddings.vector_blob` rows stored inside SQLite (fast and zero native-extension risk on macOS M1). We explicitly do **not** claim the external `sqlite-vec` C extension is dynamically loaded in this build (`db_meta.vector_backend = 'rust_in_process_cosine_f32'`).

## 3. Remotion License Note & Zero-Fee Render Path
- **Remotion License:** Remotion is **free for individuals and companies with ≤ 3 employees**; organizations with 4+ employees require a paid Remotion Company License (see https://www.remotion.dev/license).
- **Custom Zero-License-Fee Pipe Included:** `packages/remotion-composer/scripts/render_frame_pipe.mjs` drives Chromium CDP (`window.__setTime(t)`) straight into FFmpeg `stdin` → `-c:v h264_videotoolbox` with zero Remotion runtime dependency and zero PNG disk dumps.

## 4. Hadith PDF Copyright & Attribution Notice
- Users MUST own or hold permission to import any copyrighted Bangla translation / published Hadith PDF (e.g., `168_riyadus_saleheen_1-4.pdf`).
- Always preserve the exact `edition_id`, publisher/edition credit, `source_pdf_page`, `printed_page`, and `grade_source` on every rendered video badge and pinned comment.

## 5. Exact WebGL Compatibility Pins
Verified directly against npm `peerDependencies`:
- `react`: `18.3.1` (`@react-three/postprocessing@3.x` requires React 19)
- `three`: `0.170.0` (`postprocessing@6.36.6` requires `three >= 0.157.0 < 0.173.0`)
- `postprocessing`: `6.36.6`
- `@react-three/postprocessing`: `2.16.3`
- `@react-three/fiber`: `8.17.10`
- `@react-three/drei`: `9.120.4`

# Verified Models, Licenses & Provider Research Ledger

> Audited before building Phase 0 & Phase 1. Never substitute a model without updating its license, gender profile, Bangla support verification, and SHA-256 entry in the Model Manager manifest.

| Component | Exact Model / Provider | Verified Support & Gender | License / Commercial | Decision |
|---|---|---|---|---|
| **Primary TTS (Tier 1)** | `gemini-3.8-flash-tts` (`v1beta`, `bn-BD`) | Native Bangla (`bn-BD` GA), unified voices (`Charon`, `Fenrir`, `Puck`) + `speech_metadata` Alim style prompt | Google Gemini API Terms | **PRIMARY** (validate in Spike 0A) |
| **Cloud Pro TTS (Tier 2)** | ElevenLabs **`eleven_v3`** | **Verified Bengali (`bn`)** across 70+ langs | ElevenLabs Commercial API | **TIER 2** (NEVER use `eleven_multilingual_v2` or `eleven_flash_v2_5` — neither supports Bengali!) |
| **Fast Free Draft (Tier 3)** | `edge-tts` (`bn-BD-PradeepNeural`) | **Verified Male `bn-BD`** | Microsoft Edge online TTS endpoint (draft/test) | **TIER 3 DRAFT** |
| **Consent Cloning Plugin (Tier 4)** | `EMTIAZZ/banglabox-bangladeshi-bangla-tts` | Multi-speaker zero-shot (Chatterbox + LoRA); requires explicit voice owner consent | **MIT** (repo code/model); *associated speaker corpus dataset is gated/non-commercial research only* | **OPTIONAL PLUGIN** (consent-only warning gate) |
| **Excluded TTS** | `EMTIAZZ/bangladeshi-bangla-tts-vits` | Single-speaker **FEMALE** voice | Research / non-commercial | **EXCLUDED** for male Alim narration |
| **Excluded TTS** | `EMTIAZZ/bangladeshi-bangla-tts-xtts-v2` | Female default ref, 5.65 GB | Coqui Public License (**non-commercial**) | **HARD-EXCLUDED** |
| **Word Alignment (ASR)** | `mozilla-ai/whisper-large-v3-turbo-bn` | Fine-tuned Bangladeshi Bangla | **Apache-2.0** (commercial OK) | **PRIMARY ALIGNER** (validate in Spike 0B) |
| **Local Routine Brain** | Ollama `qwen3:4b` (Q4) | Rewrite, SEO, timeline JSON | Apache-2.0 | **LOCAL BRAIN** (`keep_alive: "0s"` mandatory) |
| **Local Semantic Dedupe** | Ollama `bge-m3` (1024-dim, ~1.2 GB F16 / 635 MB Q8_0) | Multilingual Bangla + Arabic dense vectors | MIT | **PRIMARY EMBEDDING** (`keep_alive: "0s"` mandatory) |
| **Light Embedding Fallback** | `intfloat/multilingual-e5-small` (384-dim) | Multilingual Bangla + Arabic | MIT | **OPTIONAL** |

## Compatibility Pins (Three.js ↔ Postprocessing)
Verified directly against npm `peerDependencies`:
- `react`: `18.3.1` (`@react-three/postprocessing@3.x` requires React 19 — do NOT upgrade casually)
- `three`: `0.170.0` (`postprocessing@6.36.6` requires `three >= 0.157.0 < 0.173.0`)
- `postprocessing`: `6.36.6`
- `@react-three/postprocessing`: `2.16.3`
- `@react-three/fiber`: `8.17.10`
- `@react-three/drei`: `9.120.4`

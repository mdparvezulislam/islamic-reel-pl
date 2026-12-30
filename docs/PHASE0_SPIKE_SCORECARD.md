# Phase 0 — Risk Spikes Scorecard & Go/No-Go Thresholds

> **Rule:** Do NOT scale to 10+ scenes, Blender, 4K, or Telegram until **all 5 spikes PASS** and the **1-Hadith 15–30s 9:16 Vertical Slice** exports cleanly.

| Spike | Target | Go/No-Go Threshold | Script | Status | Measured Result |
|---|---|---|---|---|---|
| **0A — Bangla Alim TTS Shootout** | 5 identical Bangla Hadith sentences w/ Arabic honorifics across `gemini-3.8-flash-tts`, ElevenLabs **`eleven_v3`** *(not `eleven_flash_v2_5` or `eleven_multilingual_v2`)*, `edge-tts` (`bn-BD-PradeepNeural`), + optional MIT `banglabox` | Natural Bangladeshi male tone, 0 garbled Arabic honorifics, round-trip WER **≤ 12%**, consistent chunk loudness | `spikes/spike_0a_tts_shootout.py` | PENDING (API keys / live run) | — |
| **0B — Whisper BN Word Alignment** | `mozilla-ai/whisper-large-v3-turbo-bn` (**Apache-2.0**) + post-alignment `+400ms` dramatic pause shift | Median word-timestamp error **≤ 80ms**, p95 **≤ 150ms**, runtime **≤ 0.5×** audio duration on M1 | `spikes/spike_0b_whisper_bn.py` | PENDING | — |
| **0C — Metal WebGL → Stdin → VideoToolbox + Shaping** | 5s `1080×1920` Three.js (`seed=42`) + Chromium HTML HUD (`ক্ষ জ্ঞ ঞ্চ হ্ম ণ্ড ত্র্য` + `صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ`) piped to `h264_videotoolbox` twice | 0 broken conjuncts/harakat, 0 blank frames, 0 console errors, **100% matching frame SHA-256**, 0 PNGs on disk, **≥ 8 fps** | `spikes/spike_0c_render_pipe.mjs` | PENDING | — |
| **0D — M1 8GB Peak RAM & Ollama Unload** | Sequential `qwen3:4b` (`keep_alive:"0s"`) → `bge-m3` (`keep_alive:"0s"`) → Whisper BN → WebGL render | Peak RSS **≤ 5.2 GB**, zero swap thrashing, Ollama RAM **< 100 MB within 3s** | `scripts/hms.sh bench` | PENDING | — |
| **0E — Bangla/Arabic + Bijoy OCR** | Text Unicode PDF + Scanned PDF + Bijoy (SutonnyMJ) PDF via `PyMuPDF` + Bijoy converter + `Tesseract (ben+ara)` + Gemini Vision | OCR CER **≤ 3%** on clean scans, **100%** accuracy on Hadith number & page traceability | `spikes/spike_0e_ocr_eval.py` | PENDING | — |

## Next Milestone After Phase 0 PASS
**Vertical Slice:** 1 real Hadith → Split-View Approval (with `grade_source`) → Alim audio + aligned timestamps → 1 Three.js Rehal/Particle Scene (`seed=42`) + Locked Badge (`grade` + `grade_source`) → 16-Frame QA Pass → VideoToolbox `9:16` MP4 (15–30s).

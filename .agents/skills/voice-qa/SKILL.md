---
name: voice-qa
description: Audit, benchmark, and A/B test Bangladeshi Bangla Hadith voice synthesis (Gemini 3.8 TTS, ElevenLabs eleven_v3, Edge-TTS), pronunciation lexicon expansion, +400ms pre-lesson silence shift, and -14.0 LUFS / -1.0 dBTP mastering.
---

# Voice QA & Pronunciation Benchmark (`voice-qa`)

Use this skill whenever tuning voice profiles, lexicon rules, or audio mastering in `islamic-reel-pl` (`hms`).

## Hard Rules
1. **Verified Models Only:**
   - Primary: `gemini-3.8-flash-tts` (`Charon`, `Fenrir`, `Puck`)
   - Fallback: `gemini-3.8-flash-lite-tts`
   - Cloud Pro: `eleven_v3` ONLY (never `eleven_multilingual_v2` or `eleven_flash_v2_5`)
   - Draft Only: `edge-tts` (`bn-BD-PradeepNeural`) — blocked from unattended `live` auto-publish.
2. **Never Speak English Prompts:** Never inject English style instructions inside spoken transcript text sent to `generate_content`.
3. **Post-Alignment 400ms Silence:** Insert `400ms` pre-lesson silence AFTER alignment and shift all subsequent beat & word timestamps by `+400ms`.
4. **Loudness Spec:** `-14.0 LUFS` (±1.0 LU) and `≤ -1.0 dBTP` true peak, verified via `qa_critic_check.py`.

## Verification Commands
```bash
workers/py-ai/.venv/bin/python workers/py-ai/qa_critic_check.py --video "<path/to/video_9x16.mp4>"
workers/py-ai/.venv/bin/python -m unittest discover -s workers/py-ai/tests -v
```

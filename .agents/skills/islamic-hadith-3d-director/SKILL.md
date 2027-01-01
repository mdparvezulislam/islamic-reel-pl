---
name: islamic-hadith-3d-director
description: Direct, validate, and render authentic Bangladeshi Bangla Islamic educational 3D Hadith videos in islamic-reel-pl (hms) on Mac Mini M1 (8GB RAM) with zero hallucination, symbolic 3D VFX, crisp HTML/CSS Bangla & Arabic overlays, and idempotent publishing.
---

# Islamic Hadith 3D Director (`islamic-hadith-3d-director`)

Use this workflow whenever generating, reviewing, or scaling a Hadith video inside `islamic-reel-pl`.

## Non-Negotiable Locks
1. **Authenticity Lock:** Never modify `arabic_text`, `bangla_translation`, `hadith_number`, `grade`, or `grade_source`. Always render **`grade (grade_source)`** on the DB-locked Reference Badge (never bare `"সহীহ"`).
2. **Islamic Visual Ethics Lock:** Zero faces/figures/silhouettes of Prophets (AS) or Companions (RA). Use only the 10 approved symbolic 3D scenes (`RehalBook`, `MashrabiyaLight`, `HourglassTime`, `ScaleOfDeeds`, `DawnHorizon`, `SeedToTree`, `DesertOasis`, `StormLighthouse`, `CalligraphyPortal`, `EducationalDiagram`).
3. **Bangla/Arabic Shaping:** Never render Bangla or Arabic inside WebGL textures. Always use Chromium HTML/CSS overlay (`Hind Siliguri`, `Li Ador Noirrit`, `Amiri`).
4. **M1 8GB Budget & Version Pin:** Sequential `HeavyJobScheduler` mutex, Ollama `"keep_alive": "0s"`, Zero-Disk FFmpeg `stdin` → `h264_videotoolbox`, exact pinned `three@0.170.0` / `postprocessing@6.36.6` (**DO NOT** copy `r188`-only APIs from `threejs-*` skills without checking `0.170.0` compatibility).
5. **Code-Only Deterministic Engine:** Use editable HTML/CSS/SVG/Three.js/HyperFrames Core code + vetted local plates / CC0 Poly Haven assets only. Never use AI-video morphing clips or static un-animated screenshots.
6. **Verified Audio:** Tier 1 `gemini-3.8-flash-tts` (`bn-BD`), Tier 2 ElevenLabs **`eleven_v3` ONLY** (never `eleven_multilingual_v2` or `eleven_flash_v2_5`), Tier 3 `edge-tts` (`bn-BD-PradeepNeural`), Tier 4 MIT `EMTIAZZ/banglabox-bangladeshi-bangla-tts` (consent-only). Word alignment via `acoustic_align_bn.py` (sub-50ms FFmpeg DP) or `mozilla-ai/whisper-large-v3-turbo-bn` (Apache-2.0) + `+400ms` post-alignment pause shift. Master to **`-14.0 LUFS`**, **`-1.0 dBTP`**, crossfaded **`-24 dB`** halal ambience (zero instruments).
7. **Independent Critique Gate:** After rendering, run `.agents/skills/hadith-video-critic/SKILL.md` + `workers/py-ai/qa_critic_check.py` on the final MP4 and 16-frame contact sheet. Any category `< 8/10` blocks publish and triggers a fix pass.

## Pacing & Visual DNA Rotation
- Rotate moods daily: `fajr_blue_gold` → `maghrib_amber` → `night_emerald`.
- Visual beat shift every **4.0–5.0 seconds** using `shot-director` camera presets.
- Structure: `Hook (3s)` → `Locked Hadith + Badge` → `Relatable Example` → `0.4s Dramatic Silence` → `Core Life Lesson`.

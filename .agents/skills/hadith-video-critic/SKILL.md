---
name: hadith-video-critic
description: Independent 10-category visual, audio, typography, ethics, and Hadith-authenticity critique workflow for islamic-reel-pl (hms). Compares rendered 16-frame contact sheets side-by-side against styles/ISLAMIC_3D_STYLE_BIBLE.md, verifies -14.0 LUFS / -1.0 dBTP loudness via ffmpeg, blocks publish if any category scores < 8/10, and forbids self-awarding 10/10 without frame-level evidence.
---

# Independent Hadith Video Critic (`hadith-video-critic`)

Run this critique **in a separate review pass** (never blindly trusting the renderer's own claim of quality) before finalizing or publishing any Hadith video in `islamic-reel-pl`.

## Mandatory Inputs
1. Final rendered MP4 (`vault/exports/...`)
2. 16-frame contact sheet (`qa_sheet.png` or `qa_thumb.webp`, generated via `render_cinema_stage.mjs --qa` or `workers/py-ai/qa_critic_check.py`)
3. Art direction standard: `styles/ISLAMIC_3D_STYLE_BIBLE.md`
4. Source Hadith JSON / SQLite record (for exact `arabic_text`, `bangla_translation`, `hadith_number`, `grade`, `grade_source`)

## Step 1 — Automated FFmpeg Probe & Contact Sheet Check
Run:
```bash
workers/py-ai/.venv/bin/python workers/py-ai/qa_critic_check.py \
  --video <path/to/final.mp4> \
  --out-sheet <path/to/contact_sheet.png> \
  --json-out <path/to/probe_report.json>
```
Pass targets:
- Integrated loudness: **`-14.0 LUFS` (±1.0 LU tolerance)**
- True peak: **`≤ -1.0 dBTP`**
- Zero blank frames, valid H.264/AAC stream, exact resolution (`1080×1920` or `1920×1080`).

*(For deeper manual FFmpeg operations, pair with `.agents/skills/ffmpeg-skill/SKILL.md` — `ffmpeg-skill` / `npx -y ffmpeg-skill`.)*

## Step 2 — Side-by-Side 10-Category Visual Critique (0–10 each)
Inspect the contact sheet frames **visually** side-by-side against `styles/ISLAMIC_3D_STYLE_BIBLE.md`. Record **concrete `frame_refs`** (e.g., `["f02", "f07"]`) and **specific visual evidence** for every category:

| # | Schema Key | What to Verify |
|---|---|---|
| 1 | `visual_fidelity` | Crisp resolution, zero AI-morph artifacts, cohesive sacred material palette (walnut, brass, limestone, parchment), matches Code-Only Deterministic rule |
| 2 | `lighting_atmosphere` | Mood DNA (`fajr_blue_gold` / `maghrib_amber` / `night_emerald`) consistency, soft warm key light, subtle god-rays/bloom, deep clean shadows |
| 3 | `bangla_arabic_typography` | Zero broken Bangla conjuncts (`ক্ষ জ্ঞ ঞ্চ হ্ম ণ্ড ত্র্য`), zero clipped Arabic Harakat, legible contrast, strictly HTML/CSS overlay (not WebGL textures) |
| 4 | `camera_composition` | Safe margins (`Top 160px / Bottom 340px / Side 64px` on 9:16), clean focal hierarchy, zero UI overlap with Shorts/Reels chrome |
| 5 | `motion_timing` | Smooth deterministic parallax/dolly, gentle transitions (`easeOutQuint`), zero jarring jumps or un-animated static slides |
| 6 | `vfx_particles` | Subtle golden dust motes, natural ripples/rays/flame flicker, restrained bloom (never flashy, neon, or gamified) |
| 7 | `pacing_retention` | Strong 0–3.5s hook, visual beat shift every 4–5s, deliberate `0.4s` pre-climax pause, clean closing hold |
| 8 | `hadith_clarity_grounding` | Spoken narration accurately reflects the real Hadith without fabricated rulings/details; everyday example is clear and relatable |
| 9 | `islamic_ethics_compliance` | Zero faces/figures/silhouettes of Prophets (AS) or Companions (RA); zero musical instruments in ambience |
| 10 | `reference_badge_grade_source` | DB-locked badge visibly shows **`grade (grade_source)`** (e.g., `সহীহ (ইমাম বুখারী)` — NEVER bare `"সহীহ"`) |

## Non-Negotiable Scoring Rules
1. **No Unproven 10/10:** Never award `10/10` unless you cite specific `frame_refs` AND concrete visual evidence justifying perfection.
2. **Hard `< 8/10` Block:** If **any** of the 10 categories scores **`< 8.0`**, set:
   - `verdict`: `"NEEDS_FIX"` (or `"BLOCKED"` for ethics/authenticity/`grade_source` failures)
   - `blocking_categories`: list every failing category key
   - Fix the underlying defect in code/config, re-render, and re-run Step 1 + Step 2!
3. **Validate JSON Against `qa_report.schema.json` (`1.1.0`):**
   ```bash
   workers/py-ai/.venv/bin/python workers/py-ai/qa_critic_check.py \
     --validate-critique <path/to/critique.json>
   ```
   A non-zero exit code means publish MUST remain blocked.

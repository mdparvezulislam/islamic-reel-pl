# ISLAMIC 3D STYLE BIBLE — `islamic-reel-pl`

> **Purpose:** Fixed art direction, color mood DNA, lighting rigs, camera grammar, pacing rhythm, and typography scale so every generated video looks cohesive, reverent, cinematic, and monetization-safe (no repetitious content flags).

---

## 1. Visual Ethics & Core Aesthetic
- **Mood:** Contemplative, serene, dignified, warm sacred stillness — never flashy, neon, or gamified.
- **Strictly Symbolic:** Zero faces, zero silhouettes, zero literal depictions of Prophets (AS) or Companions (RA).
- **Material Palette:** Aged dark walnut wood, hammered brushed brass/gold, warm limestone/sandstone arches, carved mashrabiya latticework, textured parchment paper, subtle glass HUD elements.
- **M1 8GB Performance Budget:**
  - Target polygon budget: `≤ 120k` triangles per scene
  - Max shadow map: `1024×1024` (PCFSoftShadowMap)
  - Pixel ratio clamp: `dpr={[1, 1.5]}` for live preview, `1` at exact export resolution
  - Post-processing budget: Bloom (mipmapBlur) + mild Vignette + selective DOF only on hero close-ups

---

## 2. Visual DNA Color Moods (Automatic Rotation)

The Daily Planner rotates moods across consecutive videos so consecutive uploads never look visually identical.

### A. `fajr_blue_gold` (Dawn Reflection — Peace, Mercy, Morning Dhikr)
| Role | Hex | Usage |
|---|---|---|
| Sky Zenith | `#0E1A2B` | Upper atmospheric gradient |
| Horizon Wash | `#2D4C6E` | Distant haze / volumetric fog |
| Dawn Rim Glow | `#E8B86D` | God-rays, rim key light, dust motes |
| Warm Accent | `#F6DFB0` | Book glow, active subtitle highlight |
| Shadow Ground | `#0A0F18` | Vignette / deep foreground contrast |

### B. `maghrib_amber` (Sunset Urgency — Time, Accountability, Deeds)
| Role | Hex | Usage |
|---|---|---|
| Sky Zenith | `#1B111C` | Deep dusk sky dome |
| Horizon Wash | `#7D3B28` | Sunset atmospheric scatter |
| Amber Key Light | `#E98B3B` | Low directional raking sun |
| Gold Highlight | `#F8C97A` | Hourglass sand, brass edge specular |
| Shadow Ground | `#0D090E` | Archway frame silhouettes |

### C. `night_emerald` (Night Serenity — Patience, Quran/Hadith, Du'a, Ramadan)
| Role | Hex | Usage |
|---|---|---|
| Sky Zenith | `#051310` | Deep midnight sanctuary |
| Atmospheric Mist | `#0D342B` | Soft interior bounce & fog |
| Lantern Key Light | `#D4A857` | Warm hanging lantern / candle pool |
| Emerald Accent | `#2E8B6E` | Subtle sacred geometric sheen |
| Shadow Ground | `#030A08` | Deep quiet framing |

---

## 3. Lighting Rigs (Three.js + `postprocessing`)
- **Key Light:** Low-angle directional light (`intensity: 1.8–2.6`, warm tint matching mood) casting crisp mashrabiya lattice shadows onto stone or wooden Rehal.
- **Volumetric God-Rays:** Lightweight additive cone/plane shader (`depthWrite: false`, Fresnel edge falloff, animated noise drift) — avoids expensive raymarched volumetric passes on M1 8GB.
- **Rim / Fill Light:** Cool hemisphere bounce (`sky` matching mood zenith, `ground` dark warm umber) at `0.35–0.55` intensity to separate brass edges cleanly from deep shadows.
- **Unreal Bloom:** `luminanceThreshold: 0.85`, `intensity: 0.35–0.55`, `mipmapBlur: true` — blooms only gold dust, parchment glow, and lantern flame cores.
- **Bokeh Depth-of-Field (Hero Shots):** Gentle focus on Rehal book or hourglass neck; background arches soften softly (`bokehScale: 1.5–2.5`).
- **Particles:** Instanced/Points golden dust motes drifting upward with sinusoidal curl motion (`count: 250–600`).

---

## 4. Camera Grammar (Shot-Director Presets)

All camera paths are driven deterministically by `window.__setTime(t)` via GSAP timelines or damped spline interpolation. **Zero handheld jitter.**

| Preset ID | Movement | Best Beat | Duration |
|---|---|---|---|
| `slow_push_in` | Gentle Z-axis dolly toward focal object (12–18% FOV travel) | Opening Hook / Core Hadith reveal | 4–6 s |
| `arch_reveal_glide` | Lateral slide clearing a dark foreground mashrabiya arch | Transition into Hadith body | 4–5 s |
| `orbital_hero_arc` | Slow 20°–35° arc around Rehal, Hourglass, or Scale | Relatable metaphor explanation | 5–6 s |
| `zenith_crane_down` | Descending crane from light shaft to subject | Calm closing / Du'a | 4–6 s |
| `macro_drift_right` | Tight macro shallow-DOF pan across brass/sand/pages | Emphasis on key phrase or number | 3.5–4.5 s |
| `static_breathing` | Near-static frame with ±1% gentle sine drift | 0.4s silence & final core lesson | 3–5 s |

---

## 5. Pacing & Audio-Visual Rhythm
- **Visual Beat Shift:** Change camera angle, lighting pulse, VFX state, or scene every **4.0–5.0 seconds**.
- **Video Structure (Target 45–75s Shorts / 2–4m Long):**
  1. `0.0–3.5s` — **Emotional Hook:** Immediate visual focal point (`RehalBook` opening glow + dust burst).
  2. `3.5–18s` — **Authentic Hadith & Reference:** Locked Gold-Glass Badge slides in cleanly (`DB-locked`). Slow deliberate camera push.
  3. `18–38s` — **Relatable Everyday Example:** Metaphor scene (`Hourglass`, `ScaleOfDeeds`, or `Oasis`) with beat cuts every 4–5s.
  4. **Pre-Climax Pause (`0.4s`):** Total voice silence + subtle particle slow-down before core lesson.
  5. **Core Lesson & Closing:** Warm bloom swell, `DawnSky` or calm sanctuary pull-back, subtle closing reference hold (`2s`).

---

## 6. HTML/CSS Bangla & Arabic HUD Typography Scale

> **Hard Rule:** Zero Bengali glyphs rendered inside WebGL textures. All text renders as crisp DOM overlay above the canvas.

| Layer | Font Family | 9:16 (1080×1920) | 16:9 (1920×1080) | Weight / Treatment |
|---|---|---|---|---|
| **Hook Headline** | `Li Ador Noirrit` / `Hind Siliguri` | `64px` (line-height `1.22`) | `58px` | 700, subtle gold-cream gradient or warm ivory `#FBF6EA` |
| **Arabic Hadith Quote** | `Amiri` | `46px` (line-height `1.85`, RTL) | `44px` | 400/700, `#F6DFB0`, generous Harakat clearance |
| **Bangla Subtitles** | `Hind Siliguri` | `44px` (max 2 lines) | `40px` | 600, `#FFFFFF` with active word highlight `#F2C166` |
| **Locked Reference Badge** | `Hind Siliguri` | `26px` (pill overlay) | `24px` | 600, frosted dark obsidian (`rgba(10,12,16,0.72)`) + `1px` antique gold border |
| **Safe Margin (9:16)** | — | Top `160px`, Bottom `340px`, Side `64px` | Top `72px`, Bottom `96px`, Side `120px` | Keeps Shorts/Reels UI clear of Bangla captions |

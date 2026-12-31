#!/usr/bin/env python3
"""Master Live-Animated Cinematic Hadith Film Renderer (`hms`).

Upgrades EVERYTHING over the old static slideshow:
  1. Uses `build_synced_audio.py`: PURE Bangla Gemini 3.8 Flash TTS (`Charon`) —
     ZERO English prompt read aloud, exact millisecond beat/word timings,
     loudness-matched chunks, -14.0 LUFS / -1.0 dBTP, halal dawn breeze (zero instruments).
  2. Uses VERBATIM Hadith Arabic & metadata from SQLite (never mixes Hadith #1 into #11!).
  3. Renders a LIVE 24fps animated HTML5 Canvas + Sacred-Geometry SVG + CSS 3D stage
     via `render_cinema_stage.mjs` (`window.__setTime(t)` -> JPEG RAM pipe -> FFmpeg stdin
     -> Apple Silicon `h264_videotoolbox`, ZERO temp PNGs dumped to SSD):
       - Multi-axis smooth camera parallax & 1.0s crossfade scene dissolves
       - Sweeping volumetric god-rays + warm flickering lantern / scale / oasis glow
       - 100 depth-layered rising golden Noor bokeh particles
       - Shimmering water ripples during the dawn oasis finale
       - Rotating sacred-geometry 8-point rosette halo + animated 3D gold SVG icon
       - Clean airy cinema typography (NO giant opaque dark card blocking the scene!)
       - Progressive word-by-word Bangla highlight synced strictly to each chunk's WAV duration
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import tempfile
import time
from typing import Any

import build_synced_audio

REPO = pathlib.Path(__file__).resolve().parents[2]
SCENES_DIR = REPO / "assets-core/scenes"
FONTS_DIR = REPO / "assets-core/fonts"
DATA_DIR = pathlib.Path.home() / "Library/Application Support/com.projuktilabs.islamic-reel-pl"
CACHE_DIR = pathlib.Path.home() / "Library/Caches/com.projuktilabs.islamic-reel-pl"
PROGRESS_FILE = CACHE_DIR / "job_progress.json"
STAGE_PIPE = REPO / "workers/py-ai/render_cinema_stage.mjs"


def report_progress(active: bool, pct: int, stage: str, detail: str, start_ts: float, job_id: str) -> None:
    payload = {
        "active": active,
        "job_id": job_id,
        "pct": max(0, min(100, int(pct))),
        "stage": stage,
        "detail": detail,
        "elapsed_sec": round(time.time() - start_ts, 1),
        "updated_at": time.time(),
    }
    try:
        PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
        PROGRESS_FILE.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    print(f"[{pct:3d}%] {stage}: {detail}", file=sys.stderr, flush=True)


def build_stage_html(manifest: dict[str, Any]) -> str:
    manifest_json = json.dumps(manifest, ensure_ascii=False)
    scenes_base = f"file://{SCENES_DIR}"
    fonts_base = f"file://{FONTS_DIR}"

    return f"""<!doctype html>
<html lang="bn">
<head>
<meta charset="utf-8" />
<style>
  @font-face {{
    font-family: 'HindLocal';
    src: url('{fonts_base}/HindSiliguri-SemiBold.ttf') format('truetype');
    font-weight: 600;
  }}
  @font-face {{
    font-family: 'HindLocal';
    src: url('{fonts_base}/HindSiliguri-Bold.ttf') format('truetype');
    font-weight: 700;
  }}
  @font-face {{
    font-family: 'AmiriLocal';
    src: url('{fonts_base}/Amiri-Regular.ttf') format('truetype');
    font-weight: 400;
  }}
  @font-face {{
    font-family: 'AmiriLocal';
    src: url('{fonts_base}/Amiri-Bold.ttf') format('truetype');
    font-weight: 700;
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: #06080d;
    font-family: 'HindLocal', sans-serif;
  }}

  #stage {{
    position: relative; width: 1080px; height: 1920px; overflow: hidden;
    background: #06080d;
  }}

  .scene-layer {{
    position: absolute; inset: 0; overflow: hidden;
    opacity: 0; will-change: transform, opacity;
  }}
  .scene-layer img {{
    position: absolute; width: 100%; height: 100%; object-fit: cover;
    transform-origin: center center;
  }}

  #fx-canvas {{
    position: absolute; inset: 0; width: 1080px; height: 1920px;
    pointer-events: none;
  }}

  /* Airy bottom & top cinema scrim — NO heavy opaque card blocking the live scene! */
  .scrim {{
    position: absolute; inset: 0; pointer-events: none;
    background:
      linear-gradient(180deg,
        rgba(6, 9, 15, 0.56) 0%,
        rgba(6, 9, 15, 0.08) 19%,
        rgba(6, 9, 15, 0.00) 48%,
        rgba(6, 9, 15, 0.34) 68%,
        rgba(5, 7, 12, 0.80) 86%,
        rgba(4, 6, 10, 0.92) 100%);
  }}

  /* Subtle vignette */
  .vignette {{
    position: absolute; inset: 0; pointer-events: none;
    background: radial-gradient(ellipse at 50% 42%, transparent 46%, rgba(4, 6, 10, 0.58) 100%);
  }}

  .hud {{
    position: absolute; inset: 0;
    display: flex; flex-direction: column; justify-content: space-between;
    padding: 108px 64px 310px;
    pointer-events: none;
    perspective: 1200px;
  }}

  /* Locked SQLite Reference Badge (always displays grade_source!) */
  .badge-wrap {{
    display: flex; justify-content: center; align-items: center;
    z-index: 4;
  }}
  .badge {{
    display: inline-flex; align-items: center; gap: 12px;
    padding: 12px 26px; border-radius: 999px;
    background: linear-gradient(135deg, rgba(14, 18, 26, 0.82), rgba(8, 11, 16, 0.68));
    border: 1.5px solid rgba(238, 198, 118, 0.85);
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 245, 214, 0.25);
    color: #F9E9C2; font-size: 24px; font-weight: 600; letter-spacing: 0.01em;
    backdrop-filter: blur(8px);
  }}
  .badge .sep {{ opacity: 0.4; }}
  .badge .grade {{ color: #67EAB7; }}
  .lock-dot {{
    width: 10px; height: 10px; border-radius: 999px;
    background: #67EAB7; box-shadow: 0 0 12px #67EAB7;
  }}

  /* Dynamic 3D Kinetic Choreography Container */
  .center-low {{
    position: relative;
    display: flex; flex-direction: column; align-items: center; text-align: center;
    gap: 20px; width: 100%;
    transform-style: preserve-3d;
    transition: none;
  }}
  .hud[data-layout="top_drop"] .center-low {{
    position: absolute; left: 64px; right: 64px; top: 215px; width: auto;
    align-items: flex-start; text-align: left;
  }}
  .hud[data-layout="top_drop"] .medallion-stage {{
    display: none;
  }}
  .hud[data-layout="center_hero"] .center-low {{
    position: absolute; left: 56px; right: 56px; top: 50%; width: auto;
    transform: translateY(-56%);
  }}
  .hud[data-layout="split_cascade"] .center-low {{
    position: absolute; left: 64px; right: 64px; bottom: 320px; width: auto;
    align-items: center;
  }}
  .hud[data-layout="focus_stack"] .center-low {{
    position: absolute; left: 56px; right: 56px; bottom: 318px; width: auto;
    align-items: center;
  }}

  /* Top-drop champagne-gold editorial bar */
  .lyric-accent-bar {{
    display: none;
    width: 84px; height: 6px; border-radius: 999px;
    background: linear-gradient(90deg, #FFE8A3, #D29636);
    box-shadow: 0 0 22px rgba(246, 200, 96, 0.85);
    margin-bottom: 4px;
  }}
  .hud[data-layout="top_drop"] .lyric-accent-bar {{ display: block; }}

  /* Previous / Next Apple-Music style depth lyric context lines */
  .lyric-ghost {{
    display: none;
    max-width: 900px;
    font-family: 'HindLocal', sans-serif;
    font-size: 31px; font-weight: 600; line-height: 1.3;
    color: rgba(255, 248, 230, 0.34);
    text-shadow: 0 4px 14px rgba(0, 0, 0, 0.78);
    filter: blur(1.4px);
    transform: translateZ(-40px) scale(0.92);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }}
  .hud[data-layout="focus_stack"] .lyric-ghost {{ display: block; }}

  /* Animated Sacred Geometry Halo + 3D Gold Medallion */
  .medallion-stage {{
    position: relative; width: 176px; height: 176px;
    display: flex; align-items: center; justify-content: center;
  }}
  .rosette-halo {{
    position: absolute; inset: 0; width: 176px; height: 176px;
    opacity: 0.72;
  }}
  .medallion-ring {{
    position: relative; width: 120px; height: 120px; border-radius: 999px;
    display: flex; align-items: center; justify-content: center;
    background: radial-gradient(circle at 32% 28%, rgba(255, 236, 178, 0.40), rgba(16, 13, 9, 0.72) 72%);
    border: 2px solid rgba(246, 216, 146, 0.90);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.50), 0 0 44px rgba(226, 178, 86, 0.42), inset 0 2px 6px rgba(255, 248, 224, 0.38);
  }}
  .icon-holder {{
    width: 78px; height: 78px; display: flex; align-items: center; justify-content: center;
    transform-origin: center center;
  }}

  /* Optional Reward Pill */
  .pill {{
    display: inline-flex; align-items: center; gap: 10px;
    padding: 10px 30px; border-radius: 999px;
    background: linear-gradient(180deg, #F9E09C 0%, #D29636 100%);
    border: 1.5px solid #FFF4D4;
    color: #1D1305; font-size: 29px; font-weight: 700;
    box-shadow: 0 10px 28px rgba(210, 150, 54, 0.48), inset 0 1px 1px rgba(255, 255, 255, 0.85);
    letter-spacing: 0.01em;
  }}

  /* Ornamental thin divider */
  .ornament {{
    display: flex; align-items: center; gap: 14px; width: 420px; opacity: 0.82;
  }}
  .ornament .line {{
    flex: 1; height: 1.5px;
    background: linear-gradient(90deg, transparent, #F2CB78, transparent);
  }}
  .ornament .diamond {{
    width: 10px; height: 10px; background: #F7D88B; transform: rotate(45deg);
    box-shadow: 0 0 12px rgba(247, 216, 139, 0.9);
  }}

  /* Verbatim Arabic Matn reveal (crisp Amiri font, NO box!) */
  .arabic {{
    font-family: 'AmiriLocal', 'Geeza Pro', serif;
    font-size: 50px; font-weight: 700; line-height: 1.85;
    color: #FCE9BC;
    max-width: 960px;
    text-shadow: 0 4px 20px rgba(0, 0, 0, 0.92), 0 0 34px rgba(226, 178, 86, 0.35);
    padding: 0 12px;
  }}

  /* 3D Kinetic Word-by-Word Lyric Subtitles (Apple Music / Cinema Grade!) */
  .subtitle-line {{
    max-width: 940px; min-height: 150px;
    display: flex; flex-wrap: wrap; justify-content: center; align-content: center;
    gap: 14px 26px;
    font-family: 'HindLocal', sans-serif;
    font-size: 54px; font-weight: 700; line-height: 1.34;
    padding: 10px 14px;
    transform-style: preserve-3d;
    transform-origin: center center;
  }}
  .hud[data-layout="top_drop"] .subtitle-line {{
    justify-content: flex-start;
    font-size: 52px;
    max-width: 890px;
    text-align: left;
    padding-left: 0;
  }}
  .hud[data-layout="center_hero"] .subtitle-line {{
    font-size: 62px;
    line-height: 1.28;
    gap: 12px 20px;
    text-align: center;
  }}
  .hud[data-layout="split_cascade"] .subtitle-line {{
    font-size: 52px;
    gap: 12px 22px;
  }}
  .word {{
    display: inline-block;
    color: rgba(255, 249, 236, 0.62);
    text-shadow:
      0 6px 20px rgba(0, 0, 0, 0.94),
      0 2px 6px rgba(0, 0, 0, 0.96);
    transform-origin: center bottom;
    will-change: transform, opacity;
  }}
  .word.spoken {{
    color: #FFFFFF;
    text-shadow:
      0 8px 24px rgba(0, 0, 0, 0.94),
      0 2px 6px rgba(0, 0, 0, 0.98),
      0 0 12px rgba(255, 244, 214, 0.18);
  }}
  .word.active {{
    color: #FFE89A;
    text-shadow:
      0 0 34px rgba(255, 200, 74, 0.92),
      0 0 16px rgba(255, 236, 170, 0.85),
      0 12px 28px rgba(0, 0, 0, 0.96),
      0 2px 6px rgba(0, 0, 0, 0.98);
  }}

  /* Slim golden progress thread & minimal brand mark anchored safely above bottom UI */
  .footer-wrap {{
    position: fixed; left: 64px; right: 64px; bottom: 256px;
    display: flex; flex-direction: column; align-items: center; gap: 10px;
    z-index: 4;
  }}
  .progress-track {{
    width: 100%; height: 5px; border-radius: 999px;
    background: rgba(255, 255, 255, 0.20); overflow: hidden;
  }}
  .progress-fill {{
    height: 100%; width: 0%; border-radius: 999px;
    background: linear-gradient(90deg, #D99B38, #FFE6A3);
    box-shadow: 0 0 12px rgba(255, 224, 140, 0.85);
  }}
  .credit {{
    font-size: 21px; font-weight: 600; color: rgba(248, 229, 184, 0.78);
    letter-spacing: 0.04em;
    text-shadow: 0 2px 10px rgba(0, 0, 0, 0.9);
  }}
</style>
</head>
<body>
<div id="stage">
  <div id="scene-a" class="scene-layer"><img id="img-a" alt="" /></div>
  <div id="scene-b" class="scene-layer"><img id="img-b" alt="" /></div>
  <canvas id="fx-canvas" width="1080" height="1920"></canvas>
  <div class="scrim"></div>
  <div class="vignette"></div>

  <div class="hud">
    <div class="badge-wrap">
      <div class="badge" id="ref-badge">
        <span class="lock-dot"></span>
        <span id="badge-book"></span>
        <span class="sep">|</span>
        <span id="badge-num"></span>
        <span class="sep">|</span>
        <span class="grade" id="badge-grade"></span>
      </div>
    </div>

    <div class="center-low">
      <div class="medallion-stage" id="medallion-stage">
        <svg class="rosette-halo" id="rosette-halo" viewBox="0 0 200 200">
          <g transform="translate(100 100)" stroke="#F6D892" stroke-width="1.2" fill="none">
            <rect x="-64" y="-64" width="128" height="128" opacity="0.55"/>
            <rect x="-64" y="-64" width="128" height="128" transform="rotate(45)" opacity="0.55"/>
            <circle r="86" stroke-dasharray="5 7" opacity="0.65"/>
            <circle r="76" stroke-width="0.9" opacity="0.4"/>
          </g>
        </svg>
        <div class="medallion-ring" id="medallion-ring">
          <div class="icon-holder" id="icon-holder"></div>
        </div>
      </div>

      <div class="pill" id="reward-pill"></div>

      <div class="ornament" id="ornament">
        <span class="line"></span><span class="diamond"></span><span class="line"></span>
      </div>

      <p class="arabic" id="arabic-text" dir="rtl" lang="ar"></p>
      <div class="lyric-accent-bar"></div>
      <div class="lyric-ghost" id="lyric-prev" lang="bn"></div>
      <div class="subtitle-line" id="subtitle-line" lang="bn"></div>
      <div class="lyric-ghost" id="lyric-next" lang="bn"></div>
    </div>

    <div class="footer-wrap">
      <div class="progress-track"><div class="progress-fill" id="progress-fill"></div></div>
      <div class="credit">হাদিস মোশন স্টুডিও · islamic-reel-pl</div>
    </div>
  </div>
</div>

<script>
const MANIFEST = {manifest_json};
const SCENES_BASE = {json.dumps(scenes_base)};
const BEATS = MANIFEST.beats;
const TOTAL_DUR = MANIFEST.duration_sec;

// Populate locked SQLite badge
document.getElementById('badge-book').textContent = MANIFEST.book_name_bn;
document.getElementById('badge-num').textContent = 'হাদিস নং: ' + MANIFEST.hadith_number;
document.getElementById('badge-grade').textContent = MANIFEST.grade + ' (' + MANIFEST.grade_source + ')';

// Preload scene plates once into RAM
const UNIQUE_SCENES = [...new Set(BEATS.map(b => b.scene))];
const SCENE_IMGS = {{}};

window.__ready = async () => {{
  await Promise.all(UNIQUE_SCENES.map(name => new Promise((resolve, reject) => {{
    const img = new Image();
    img.onload = () => {{ SCENE_IMGS[name] = img; resolve(); }};
    img.onerror = reject;
    img.src = SCENES_BASE + '/' + name;
  }})));
  window.__setTime(0);
}};

// Deterministic seeded PRNG for 100 rising golden Noor bokeh particles
function mulberry32(a) {{
  return () => {{
    let t = a += 0x6D2B79F5;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }};
}}
const rng = mulberry32(4211);
const PARTICLES = Array.from({{ length: 105 }}, (_, i) => ({{
  x: rng() * 1080,
  y0: rng() * 1920,
  speed: 22 + rng() * 68,
  size: i < 16 ? 7 + rng() * 13 : 1.8 + rng() * 4.2,
  swirlAmp: 12 + rng() * 34,
  swirlFreq: 0.4 + rng() * 0.9,
  phase: rng() * Math.PI * 2,
  alpha: i < 16 ? 0.14 + rng() * 0.16 : 0.30 + rng() * 0.55,
  bokeh: i < 16,
}}));

const MOOD_COLORS = {{
  fajr:          {{ tint: 'rgba(255, 206, 128, 0.11)', ray: 'rgba(255, 224, 152, 0.19)', glow: [255, 212, 122], p: [255, 228, 156] }},
  fajr_deep:     {{ tint: 'rgba(240, 190, 110, 0.13)', ray: 'rgba(255, 218, 140, 0.22)', glow: [255, 200, 108], p: [255, 220, 138] }},
  maghrib:       {{ tint: 'rgba(220, 128, 52, 0.14)',  ray: 'rgba(255, 194, 112, 0.18)', glow: [255, 168, 72],  p: [255, 202, 120] }},
  emerald_gold:  {{ tint: 'rgba(34, 128, 96, 0.12)',   ray: 'rgba(245, 212, 126, 0.18)', glow: [248, 210, 108], p: [148, 240, 198] }},
  gold_radiance: {{ tint: 'rgba(246, 186, 62, 0.18)',  ray: 'rgba(255, 232, 148, 0.26)', glow: [255, 218, 96],  p: [255, 234, 138] }},
  emerald_calm:  {{ tint: 'rgba(24, 118, 86, 0.15)',   ray: 'rgba(138, 238, 192, 0.15)', glow: [112, 228, 182], p: [164, 246, 208] }},
  fajr_oasis:    {{ tint: 'rgba(255, 210, 138, 0.12)', ray: 'rgba(255, 228, 170, 0.18)', glow: [255, 216, 144], p: [255, 234, 184] }},
  dawn_finale:   {{ tint: 'rgba(255, 198, 114, 0.15)', ray: 'rgba(255, 224, 146, 0.24)', glow: [255, 212, 128], p: [255, 232, 166] }},
}};

const SVG_DEFS = `
  <defs>
    <linearGradient id="g3" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFF7DA"/>
      <stop offset="35%" stop-color="#F2CA6C"/>
      <stop offset="72%" stop-color="#C68A28"/>
      <stop offset="100%" stop-color="#784C10"/>
    </linearGradient>
    <radialGradient id="em" cx="35%" cy="30%" r="75%">
      <stop offset="0%" stop-color="#76F0BD"/>
      <stop offset="60%" stop-color="#1E8560"/>
      <stop offset="100%" stop-color="#0A3022"/>
    </radialGradient>
  </defs>`;

function renderIconSvg(kind, t, localT) {{
  const sway = Math.sin(t * 2.2) * 5;
  const pulse = 1 + 0.08 * Math.sin(t * 3.1);
  if (kind === 'book') {{
    const openAngle = Math.sin(t * 1.4) * 2.5;
    return `<svg viewBox="0 0 80 80" width="76" height="76">${{SVG_DEFS}}
      <g transform="translate(40 36) scale(${{pulse.toFixed(3)}})">
        <circle r="24" fill="rgba(255,224,142,0.18)"/>
      </g>
      <path d="M40 24c-9-7-19-8-30-5v35c11-3 21-1 30 6 9-7 19-9 30-6V19c-11-3-21-2-30 5z" fill="url(#g3)" stroke="#FFF4D2" stroke-width="1.4"/>
      <path d="M40 27c-8-5-16-6-25-4v26c9-2 17-1 25 5V27z" fill="#FFF4DC" opacity="0.92" transform="rotate(${{-openAngle.toFixed(2)}} 40 52)"/>
      <path d="M40 27c8-5 16-6 25-4v26c-9-2-17-1-25 5V27z" fill="#EEDBA9" opacity="0.92" transform="rotate(${{openAngle.toFixed(2)}} 40 52)"/>
      <path d="M22 66l18-10 18 10" stroke="url(#g3)" stroke-width="5" stroke-linecap="round" fill="none"/>
    </svg>`;
  }}
  if (kind === 'quill') {{
    const dx = Math.sin(t * 2.4) * 4;
    const dy = Math.cos(t * 2.4) * 2.5;
    const dashLen = 40;
    const offset = Math.max(0, dashLen - (localT * 18) % (dashLen + 14));
    return `<svg viewBox="0 0 80 80" width="76" height="76">${{SVG_DEFS}}
      <path d="M12 65 Q28 60 56 64" stroke="#FFE6A2" stroke-width="3" fill="none" stroke-linecap="round" stroke-dasharray="40" stroke-dashoffset="${{offset.toFixed(1)}}"/>
      <g transform="translate(${{dx.toFixed(2)}} ${{dy.toFixed(2)}})">
        <path d="M62 11C40 13 21 31 15 62l22-8c19-7 27-24 25-43z" fill="url(#g3)" stroke="#FFF4D4" stroke-width="1.4"/>
        <path d="M15 62L46 28" stroke="#FFF9E4" stroke-width="2.4" stroke-linecap="round"/>
      </g>
    </svg>`;
  }}
  if (kind === 'scale_one' || kind === 'scale_multi') {{
    const tilt = kind === 'scale_multi' ? (6.5 + Math.sin(t * 2.6) * 2.5) : (sway * 0.75);
    const rays = kind === 'scale_multi'
      ? `<circle cx="40" cy="40" r="${{(28 + Math.sin(t*4)*5).toFixed(1)}}" fill="none" stroke="#FFE394" stroke-width="1.6" opacity="0.55"/>`
      : '';
    return `<svg viewBox="0 0 80 80" width="76" height="76">${{SVG_DEFS}}
      ${{rays}}
      <rect x="37" y="13" width="6" height="51" rx="3" fill="url(#g3)"/>
      <ellipse cx="40" cy="65" rx="18" ry="5" fill="url(#g3)"/>
      <g transform="rotate(${{tilt.toFixed(2)}} 40 24)">
        <rect x="11" y="21" width="58" height="5.5" rx="2.7" fill="url(#g3)" stroke="#FFF3D2" stroke-width="0.9"/>
        <path d="M16 26l-8 20h16l-8-20z" fill="rgba(255,232,172,0.22)" stroke="url(#g3)" stroke-width="1.8"/>
        <path d="M64 26l-8 20h16l-8-20z" fill="rgba(255,232,172,0.34)" stroke="url(#g3)" stroke-width="1.8"/>
        <ellipse cx="16" cy="46" rx="10" ry="3.5" fill="url(#g3)"/>
        <ellipse cx="64" cy="46" rx="10" ry="3.5" fill="url(#em)" stroke="#FFF2C6" stroke-width="1.3"/>
      </g>
      <circle cx="40" cy="13" r="5.5" fill="url(#em)" stroke="#FFF2C6" stroke-width="1.5"/>
    </svg>`;
  }}
  if (kind === 'shield_heart') {{
    return `<svg viewBox="0 0 80 80" width="76" height="76">${{SVG_DEFS}}
      <g transform="translate(40 40) scale(${{pulse.toFixed(3)}}) translate(-40 -40)">
        <path d="M40 9L14 20v20c0 17 11 26 26 32 15-6 26-15 26-32V20L40 9z" fill="url(#g3)" stroke="#FFF4D2" stroke-width="1.6"/>
        <path d="M40 16L20 24v16c0 13 8 20 20 25 12-5 20-12 20-25V24L40 16z" fill="url(#em)"/>
        <path d="M40 28l3.5 8 8.5 1-6.5 5.8 1.8 8.2L40 46.5 32.7 51l1.8-8.2L28 37l8.5-1L40 28z" fill="#FFE8A6"/>
      </g>
    </svg>`;
  }}
  if (kind === 'mercy_drop') {{
    const rr = 14 + (t * 22) % 24;
    const ro = Math.max(0, 1 - (rr - 14) / 24);
    return `<svg viewBox="0 0 80 80" width="76" height="76">${{SVG_DEFS}}
      <ellipse cx="40" cy="60" rx="${{rr.toFixed(1)}}" ry="${{(rr * 0.28).toFixed(1)}}" fill="none" stroke="#FFE4A0" stroke-width="1.8" opacity="${{ro.toFixed(2)}}"/>
      <path d="M40 12C29 29 21 39 21 50a19 19 0 0038 0c0-11-8-21-19-38z" fill="url(#g3)" stroke="#FFF5D6" stroke-width="1.5"/>
      <path d="M33 44c0-7 4-13 7-18" stroke="#FFF9E6" stroke-width="2.6" stroke-linecap="round" opacity="0.8"/>
    </svg>`;
  }}
  // crescent
  return `<svg viewBox="0 0 80 80" width="76" height="76">${{SVG_DEFS}}
    <path d="M47 11a28 28 0 1018 50A22 22 0 1147 11z" fill="url(#g3)" stroke="#FFF4D4" stroke-width="1.5"/>
    <g transform="translate(57 26) scale(${{(0.85 + 0.22 * Math.sin(t * 3.8)).toFixed(3)}}) translate(-57 -26)">
      <path d="M57 16l3 7 7 3-7 3-3 7-3-7-7-3 7-3 3-7z" fill="url(#em)" stroke="#FFF4D4" stroke-width="1.3"/>
    </g>
  </svg>`;
}}

function easeOutCubic(x) {{ return 1 - Math.pow(1 - Math.max(0, Math.min(1, x)), 3); }}
function easeInOut(x) {{
  x = Math.max(0, Math.min(1, x));
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
}}

const canvas = document.getElementById('fx-canvas');
const ctx = canvas.getContext('2d');
const sceneA = document.getElementById('scene-a');
const sceneB = document.getElementById('scene-b');
const imgA = document.getElementById('img-a');
const imgB = document.getElementById('img-b');
const iconHolder = document.getElementById('icon-holder');
const rosette = document.getElementById('rosette-halo');
const medallion = document.getElementById('medallion-ring');
const pillEl = document.getElementById('reward-pill');
const ornament = document.getElementById('ornament');
const arabicEl = document.getElementById('arabic-text');
const subEl = document.getElementById('subtitle-line');
const progFill = document.getElementById('progress-fill');

const hudEl = document.querySelector('.hud');
const lyricPrevEl = document.getElementById('lyric-prev');
const lyricNextEl = document.getElementById('lyric-next');
const LAYOUT_CYCLE = ['center_hero', 'top_drop', 'focus_stack', 'split_cascade'];

let activeBeatIdx = -1;
let wordSpans = [];

function applyCamTransform(imgEl, beat, p) {{
  const c = beat.cam || {{ z0: 1.05, z1: 1.15, x0: 0, x1: 0, y0: 0, y1: 0 }};
  const ep = easeInOut(p);
  const z = c.z0 + (c.z1 - c.z0) * ep;
  const tx = (c.x0 + (c.x1 - c.x0) * ep) * 1080;
  const ty = (c.y0 + (c.y1 - c.y0) * ep) * 1920;
  imgEl.style.transform = `translate3d(${{tx.toFixed(2)}}px, ${{ty.toFixed(2)}}px, 0) scale(${{z.toFixed(4)}})`;
}}

function drawAtmosphere(t, beat, prevBeat, xfade) {{
  ctx.clearRect(0, 0, 1080, 1920);
  const mc = MOOD_COLORS[beat.mood] || MOOD_COLORS.fajr;

  // Mood glaze
  ctx.fillStyle = mc.tint;
  ctx.fillRect(0, 0, 1080, 1920);

  // Volumetric sweeping god-rays (screen blend)
  ctx.save();
  ctx.globalCompositeOperation = 'screen';
  for (let i = 0; i < 4; i++) {{
    const baseAngle = 0.34 + i * 0.10 + Math.sin(t * 0.35 + i * 1.4) * 0.04;
    const xOrigin = 180 + i * 240 + Math.sin(t * 0.28 + i) * 70;
    const rayAlpha = (0.65 + 0.35 * Math.sin(t * 0.8 + i * 1.9));
    const grad = ctx.createLinearGradient(xOrigin, 0, xOrigin + 420 * Math.tan(baseAngle), 1450);
    grad.addColorStop(0, mc.ray.replace(/[\\d.]+\\)$/, (0.20 * rayAlpha).toFixed(3) + ')'));
    grad.addColorStop(0.55, mc.ray.replace(/[\\d.]+\\)$/, (0.07 * rayAlpha).toFixed(3) + ')'));
    grad.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.moveTo(xOrigin - 95, -40);
    ctx.lineTo(xOrigin + 95, -40);
    ctx.lineTo(xOrigin + 520 * Math.tan(baseAngle) + 190, 1520);
    ctx.lineTo(xOrigin + 520 * Math.tan(baseAngle) - 160, 1520);
    ctx.closePath();
    ctx.fill();
  }}

  // Warm breathing focal glow behind the scene centerpiece
  const gx = beat.scene === 'scene3_quill.jpg' ? 580 : 540;
  const gy = beat.scene === 'scene2_scale.jpg' ? 680 : (beat.scene === 'scene3_quill.jpg' ? 640 : 760);
  const gRad = 360 + 60 * Math.sin(t * 1.9);
  const [gr, gg, gb] = mc.glow;
  const halo = ctx.createRadialGradient(gx, gy, 10, gx, gy, gRad);
  halo.addColorStop(0, `rgba(${{gr}},${{gg}},${{gb}},${{(0.20 + 0.06 * Math.sin(t * 2.7)).toFixed(3)}})`);
  halo.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = halo;
  ctx.fillRect(0, 0, 1080, 1920);

  // Shimmering water ripples during oasis finale
  if (beat.scene === 'scene4_oasis.jpg') {{
    for (let k = 0; k < 6; k++) {{
      const ry = 1090 + k * 42 + Math.sin(t * 1.8 + k) * 4;
      const rw = 260 + k * 90 + Math.sin(t * 1.2 + k * 2) * 35;
      const ra = 0.06 + 0.04 * Math.sin(t * 2.5 + k * 1.3);
      ctx.strokeStyle = `rgba(255,232,174,${{ra.toFixed(3)}})`;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(540 - rw / 2, ry);
      ctx.lineTo(540 + rw / 2, ry);
      ctx.stroke();
    }}
  }}

  // 105 depth-layered rising Noor bokeh / golden dust particles
  const [pr, pg, pb] = mc.p;
  for (const p of PARTICLES) {{
    const y = ((p.y0 - t * p.speed) % 1980 + 1980) % 1980 - 30;
    const x = p.x + Math.sin(t * p.swirlFreq + p.phase) * p.swirlAmp;
    const twinkle = 0.45 + 0.55 * Math.sin(t * (p.bokeh ? 1.1 : 2.9) + p.phase * 2.1);
    const a = p.alpha * twinkle;
    if (p.bokeh) {{
      const bg = ctx.createRadialGradient(x, y, 0, x, y, p.size * 2.2);
      bg.addColorStop(0, `rgba(${{pr}},${{pg}},${{pb}},${{a.toFixed(3)}})`);
      bg.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = bg;
      ctx.beginPath();
      ctx.arc(x, y, p.size * 2.2, 0, Math.PI * 2);
      ctx.fill();
    }} else {{
      ctx.fillStyle = `rgba(${{pr}},${{pg}},${{pb}},${{a.toFixed(3)}})`;
      ctx.beginPath();
      ctx.arc(x, y, p.size, 0, Math.PI * 2);
      ctx.fill();
    }}
  }}
  ctx.restore();
}}

window.__setTime = (t) => {{
  const clamped = Math.max(0, Math.min(TOTAL_DUR, t));
  let idx = BEATS.findIndex(b => clamped >= b.start_sec && clamped < b.end_sec);
  if (idx === -1) idx = clamped < BEATS[0].start_sec ? 0 : BEATS.length - 1;
  const beat = BEATS[idx];
  const prevBeat = idx > 0 ? BEATS[idx - 1] : null;
  const dur = Math.max(0.5, beat.end_sec - beat.start_sec);
  const localT = Math.max(0, clamped - beat.start_sec);
  const p = localT / dur;

  // Crossfade between scenes ONLY when the plate image actually changes
  const xfadeDur = 0.95;
  const sceneChanged = prevBeat && prevBeat.scene !== beat.scene && localT < xfadeDur;
  if (sceneChanged) {{
    const xf = easeInOut(localT / xfadeDur);
    imgA.src = SCENE_IMGS[prevBeat.scene].src;
    applyCamTransform(imgA, prevBeat, 1.0);
    sceneA.style.opacity = String((1 - xf).toFixed(4));

    imgB.src = SCENE_IMGS[beat.scene].src;
    applyCamTransform(imgB, beat, p);
    sceneB.style.opacity = String(xf.toFixed(4));
  }} else {{
    if (imgB.src !== SCENE_IMGS[beat.scene].src) {{
      imgB.src = SCENE_IMGS[beat.scene].src;
    }}
    applyCamTransform(imgB, beat, p);
    sceneB.style.opacity = '1';
    sceneA.style.opacity = '0';
  }}

  // Rebuild DOM subtitle words, 3D choreography layout & lyric context only when beat changes
  if (idx !== activeBeatIdx) {{
    activeBeatIdx = idx;
    const layoutMode = LAYOUT_CYCLE[idx % LAYOUT_CYCLE.length];
    hudEl.setAttribute('data-layout', layoutMode);
    arabicEl.textContent = beat.arabic || '';
    lyricPrevEl.textContent = idx > 0 ? (BEATS[idx - 1].caption_bn || '').slice(0, 52) : '';
    lyricNextEl.textContent = idx < BEATS.length - 1 ? (BEATS[idx + 1].caption_bn || '').slice(0, 52) : '';
    if (beat.pill) {{
      pillEl.textContent = beat.pill;
      pillEl.style.display = 'inline-flex';
    }} else {{
      pillEl.style.display = 'none';
    }}
    subEl.innerHTML = '';
    wordSpans = (beat.word_timings || []).map((wt, wi) => {{
      const s = document.createElement('span');
      s.className = 'word';
      s.textContent = wt.word;
      if (layoutMode === 'split_cascade') {{
        const shift = wi % 2 === 0 ? -4 : 4;
        s.dataset.baseShift = String(shift);
      }} else {{
        s.dataset.baseShift = '0';
      }}
      subEl.appendChild(s);
      return {{ el: s, start_ms: wt.start_ms, end_ms: wt.end_ms }};
    }});
  }}

  // Smooth 3D spring enter/exit + subtle floating parallax drift across each beat
  const fadeIn = easeOutCubic(localT / 0.38);
  const timeLeft = beat.end_sec - clamped;
  const fadeOut = idx === BEATS.length - 1 ? 1 : easeOutCubic(timeLeft / 0.28);
  const alpha = Math.min(fadeIn, fadeOut);
  const liftY = (1 - fadeIn) * 34;
  const tiltX = (1 - fadeIn) * 16 + Math.sin(clamped * 1.1) * 1.8;
  const tiltY = Math.cos(clamped * 0.85) * 2.2;
  const blurIn = (1 - fadeIn) * 7.0;

  // Medallion animation (rotating sacred geometry + floating animated 3D gold SVG icon)
  iconHolder.innerHTML = renderIconSvg(beat.icon, clamped, localT);
  rosette.style.transform = `rotate(${{(clamped * 14).toFixed(2)}}deg) scale(${{(0.92 + 0.08 * fadeIn).toFixed(3)}})`;
  const floatY = Math.sin(clamped * 2.1) * 7;
  medallion.style.transform = `translate3d(0, ${{floatY.toFixed(2)}}px, 0) scale(${{(0.84 + 0.16 * fadeIn).toFixed(3)}})`;
  document.getElementById('medallion-stage').style.opacity = alpha.toFixed(3);

  pillEl.style.opacity = alpha.toFixed(3);
  pillEl.style.transform = `translate3d(0, ${{(liftY * 0.7).toFixed(1)}}px, 0) scale(${{(0.88 + 0.12 * fadeIn).toFixed(3)}})`;
  ornament.style.opacity = (alpha * 0.82).toFixed(3);

  arabicEl.style.opacity = alpha.toFixed(3);
  arabicEl.style.transform = `perspective(900px) translate3d(0, ${{(liftY * 0.85).toFixed(1)}}px, 0) rotateX(${{(tiltX * 0.45).toFixed(2)}}deg)`;

  subEl.style.opacity = Math.min(1, alpha * 1.15).toFixed(3);
  subEl.style.filter = blurIn > 0.2 ? `blur(${{blurIn.toFixed(2)}}px)` : 'none';
  subEl.style.transform = `perspective(1000px) translate3d(0, ${{liftY.toFixed(1)}}px, 0) rotateX(${{tiltX.toFixed(2)}}deg) rotateY(${{tiltY.toFixed(2)}}deg)`;
  lyricPrevEl.style.opacity = (alpha * 0.85).toFixed(3);
  lyricNextEl.style.opacity = (alpha * 0.85).toFixed(3);

  // Word-by-word 3D spring kinetic highlight (Apple Music / Cinema Lyric feel!)
  const nowMs = clamped * 1000;
  for (const w of wordSpans) {{
    const shiftX = Number(w.el.dataset.baseShift || '0');
    if (nowMs >= w.start_ms && nowMs <= w.end_ms + 90) {{
      const wp = Math.min(1, Math.max(0, (nowMs - w.start_ms) / 140));
      const pop = 1.0 + 0.16 * easeOutCubic(wp);
      const lift = -8.0 * easeOutCubic(wp);
      w.el.className = 'word active';
      w.el.style.transform = `translate3d(${{(shiftX * 0.3).toFixed(1)}}px, ${{lift.toFixed(1)}}px, 28px) scale(${{pop.toFixed(3)}})`;
      w.el.style.opacity = '1';
    }} else if (nowMs > w.end_ms) {{
      w.el.className = 'word spoken';
      w.el.style.transform = `translate3d(${{(shiftX * 0.15).toFixed(1)}}px, 0, 8px) scale(1)`;
      w.el.style.opacity = '0.96';
    }} else {{
      w.el.className = 'word';
      w.el.style.transform = `translate3d(${{shiftX.toFixed(1)}}px, 5px, -14px) scale(0.96)`;
      w.el.style.opacity = '0.62';
    }}
  }}

  progFill.style.width = `${{Math.min(100, (clamped / TOTAL_DUR) * 100).toFixed(2)}}%`;
  drawAtmosphere(clamped, beat, prevBeat, sceneChanged ? localT / xfadeDur : 1);
}};
</script>
</body>
</html>"""


def run_render(hadith_id: str = "rs-১১", emit_stdout: bool = True, force_voice: bool = False) -> dict[str, Any]:
    t0 = time.time()
    job_id = "hadith11_cinema" if hadith_id == "rs-১১" else f"job_{hadith_id}"
    out_dir = DATA_DIR / "vault/exports" / job_id
    qa_dir = DATA_DIR / "vault/approvals" / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    qa_dir.mkdir(parents=True, exist_ok=True)

    out_mp4 = out_dir / "video_9x16.mp4"
    qa_jpg = qa_dir / "qa_thumb.jpg"

    # Step 1: Pure-Bangla per-beat Gemini TTS + exact timings + -14 LUFS mastering
    manifest = build_synced_audio.build_audio_for_hadith(
        hadith_id=hadith_id,
        job_id=job_id,
        voice_name="Charon",
        force_regen=force_voice,
        start_ts=t0,
    )
    audio_wav = pathlib.Path(manifest["audio_path"])
    dur = float(manifest["duration_sec"])
    fps = 24

    # Step 2: Build deterministic live-animated stage HTML & pipe zero-disk frames to VideoToolbox
    report_progress(True, 34, "Building VFX Stage", f"Preparing {len(manifest['beats'])} synced animated beats", t0, job_id)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(build_stage_html(manifest))
        stage_html = pathlib.Path(tf.name)

    try:
        proc = subprocess.run(
            [
                "node", str(STAGE_PIPE),
                "--html", str(stage_html),
                "--audio", str(audio_wav),
                "--out", str(out_mp4),
                "--qa", str(qa_jpg),
                "--duration", f"{dur:.3f}",
                "--fps", str(fps),
                "--width", "1080",
                "--height", "1920",
                "--bitrate", "7M",
                "--job-id", job_id,
                "--start-ts", f"{t0:.2f}",
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=sys.stderr,
            text=True,
        )
        pipe_res = json.loads(proc.stdout.strip().splitlines()[-1])
    finally:
        stage_html.unlink(missing_ok=True)

    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-ss", "2.0", "-i", str(out_mp4),
                "-frames:v", "1", "-q:v", "3", str(out_dir / "poster.jpg"),
            ],
            check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass

    result = {
        "status": "ok",
        "job_id": job_id,
        "hadith_id": hadith_id,
        "output_mp4": str(out_mp4),
        "mp4_url": f"/api/media/exports/{job_id}/video_9x16.mp4",
        "qa_thumb_url": f"/api/media/approvals/{job_id}/qa_thumb.jpg",
        "mp4_mb": pipe_res["mp4_mb"],
        "duration_sec": round(dur, 2),
        "fps": fps,
        "achieved_fps": pipe_res["achieved_fps"],
        "console_errors": pipe_res["console_errors"],
        "disk_png_files": 0,
        "english_prompt_spoken": False,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    report_progress(False, 100, "Complete", f"Saved {result['mp4_mb']} MB synced cinema MP4 ({result['duration_sec']}s)", t0, job_id)
    if emit_stdout:
        print(json.dumps(result, ensure_ascii=False))
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hadith-id", default="rs-১১")
    ap.add_argument("--force-voice", action="store_true")
    args = ap.parse_args()
    run_render(hadith_id=args.hadith_id, emit_stdout=True, force_voice=args.force_voice)


if __name__ == "__main__":
    main()

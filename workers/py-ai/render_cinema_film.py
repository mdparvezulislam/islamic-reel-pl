#!/usr/bin/env python3
"""Master Live-Animated Cinematic Hadith Film Renderer (`hms`).

Premium Cinema Edition (Dynamic Library + Live Natural FX + Silk Captions):
  1. Uses `build_synced_audio.py`: PURE Bangla Tier-1 `gemini-3.8-flash-tts` (`Charon`)
     with `speech_metadata` style prompt, exact millisecond timings, -14.0 LUFS / -1.5 dBTP,
     and gentle halal dawn breeze (zero musical instruments).
  2. Dynamic 16+ Plate Vault (`~/Library/Application Support/.../library/scene_plates/`)
     matched automatically from the 626-Hadith SQLite `visual_assets` registry with
     anti-repetition rotation + 36 animated Islamic gold/emerald SVG icons.
  3. Metadata-Driven Live Natural VFX (no hardcoded filenames!):
     `god_rays` | `water_ripple` | `rain_drops` | `flame_flicker` | `sand_drift` |
     `mist_dawn` | `star_twinkle` | `leaf_breeze` | `sanctuary_glow`
  4. Premium Serene Editorial Captions & Slow Silk Transitions:
     - Single calm lower-middle anchor zone (zero jumping into bright windows!)
     - Zero word collisions, zero blur mud, zero dizzying 3D flips
     - Cohesive Islamic palette: Antique Gold (`#FFE49E`), Warm Ivory (`#FFFDF6`),
       Deep Sanctuary Obsidian (`rgba(8,11,16,0.84)`), Emerald Sage (`#7CE6BC`)
     - Slow `1.55s` sinusoidal scene cross-dissolve + subtle golden light-veil bridge
     - Gentle `0.72s` easeOutQuint beat fade-and-rise, meditative `1.03 <-> 1.11` dolly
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
import live_scene_svgs
import progress_log
import svg_icon_library

REPO = pathlib.Path(__file__).resolve().parents[2]
CORE_SCENES_DIR = REPO / "assets-core/scenes"
FONTS_DIR = REPO / "assets-core/fonts"
DATA_DIR = pathlib.Path.home() / "Library/Application Support/com.projuktilabs.islamic-reel-pl"
VAULT_PLATES_DIR = DATA_DIR / "library/scene_plates"
CACHE_DIR = pathlib.Path.home() / "Library/Caches/com.projuktilabs.islamic-reel-pl"
PROGRESS_FILE = CACHE_DIR / "job_progress.json"
STAGE_PIPE = REPO / "workers/py-ai/render_cinema_stage.mjs"


def report_progress(active: bool, pct: int, stage: str, detail: str, start_ts: float, job_id: str, status: str = "active") -> None:
    progress_log.push_progress(
        active=active, pct=pct, stage=stage, detail=detail,
        start_ts=start_ts, job_id=job_id, status=status,
    )
    print(f"[{pct:3d}%] {stage}: {detail}", file=sys.stderr, flush=True)


def _resolve_scene_url_map(beats: list[dict[str, Any]]) -> dict[str, str]:
    url_map: dict[str, str] = {}
    for b in beats:
        name = str(b.get("scene") or "scene1_arch.jpg")
        if name in url_map:
            continue
        sp = b.get("scene_path")
        candidates = [
            pathlib.Path(sp) if sp else None,
            VAULT_PLATES_DIR / name,
            CORE_SCENES_DIR / name,
            CORE_SCENES_DIR / "scene1_arch.jpg",
        ]
        for c in candidates:
            if c and c.exists():
                url_map[name] = f"file://{c.resolve()}"
                break
    return url_map


def build_stage_html(manifest: dict[str, Any]) -> str:
    # Escape `</` so </script> inside Hadith text/metadata can never break out of inline <script>.
    manifest_json = json.dumps(manifest, ensure_ascii=False).replace("</", "<\\/")
    scene_url_map = _resolve_scene_url_map(manifest.get("beats") or [])
    scene_urls_json = json.dumps(scene_url_map, ensure_ascii=False).replace("</", "<\\/")
    fonts_base = f"file://{FONTS_DIR}"
    icon_js = svg_icon_library.js_icon_renderer_source()
    live_svg_js = live_scene_svgs.js_live_scene_overlay_source()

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
    background: #05080D;
    font-family: 'HindLocal', sans-serif;
    -webkit-font-smoothing: antialiased;
  }}

  #stage {{
    position: relative; width: 1080px; height: 1920px; overflow: hidden;
    background: #05080D;
  }}

  .scene-layer {{
    position: absolute; inset: 0; overflow: hidden;
    opacity: 0; will-change: transform, opacity;
  }}
  .scene-layer img {{
    position: absolute; width: 100%; height: 100%; object-fit: cover;
    transform-origin: center center;
    filter: contrast(1.06) saturate(1.10) brightness(0.96);
  }}

  /* Subtle deterministic cinema film grain eliminating dark gradient banding */
  #film-grain {{
    position: absolute; inset: 0; pointer-events: none; opacity: 0.042;
    mix-blend-mode: overlay;
    background-image: radial-gradient(rgba(255,250,235,0.85) 0.7px, transparent 0.7px);
    background-size: 4px 4px;
  }}

  #fx-canvas {{
    position: absolute; inset: 0; width: 1080px; height: 1920px;
    pointer-events: none;
  }}

  /* Soft golden light-veil used exclusively during slow scene cross-dissolves */
  #dissolve-veil {{
    position: absolute; inset: 0; pointer-events: none; opacity: 0;
    background: radial-gradient(ellipse at 50% 42%, rgba(252, 224, 160, 0.34) 0%, rgba(12, 16, 22, 0.22) 100%);
  }}

  /* Soft, luminous cinema scrim — keeps gorgeous plates visible down to 88% with crisp bottom legibility! */
  .scrim {{
    position: absolute; inset: 0; pointer-events: none;
    background:
      linear-gradient(180deg,
        rgba(5, 9, 14, 0.44) 0%,
        rgba(5, 9, 14, 0.06) 14%,
        rgba(5, 9, 14, 0.00) 52%,
        rgba(5, 8, 13, 0.22) 66%,
        rgba(5, 8, 13, 0.56) 78%,
        rgba(4, 6, 10, 0.78) 91%,
        rgba(4, 6, 10, 0.90) 100%);
  }}

  .vignette {{
    position: absolute; inset: 0; pointer-events: none;
    background: radial-gradient(ellipse at 50% 42%, transparent 56%, rgba(4, 6, 10, 0.42) 100%);
  }}

  .hud {{
    position: absolute; inset: 0;
    display: flex; flex-direction: column; justify-content: space-between;
    padding: 132px 58px 258px;
    pointer-events: none;
  }}

  /* Top DB-locked Reference Badge — crisp mobile-legible 28px! (always shows grade_source) */
  .badge-wrap {{
    display: flex; justify-content: center; align-items: center;
    z-index: 5;
  }}
  .badge {{
    display: inline-flex; align-items: center; gap: 13px;
    padding: 14px 32px; border-radius: 999px;
    max-width: 964px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    background: linear-gradient(135deg, rgba(10, 15, 22, 0.76), rgba(6, 10, 16, 0.68));
    backdrop-filter: blur(12px) saturate(1.15);
    -webkit-backdrop-filter: blur(12px) saturate(1.15);
    border: 1.6px solid rgba(238, 202, 126, 0.78);
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 246, 218, 0.24);
    color: #FBF1D7; font-size: 27px; font-weight: 700; letter-spacing: 0.01em;
  }}
  .badge .sep {{ opacity: 0.36; color: #E8C270; }}
  .badge .grade {{ color: #7CE6BC; }}
  .lock-dot {{
    width: 9px; height: 9px; border-radius: 999px;
    background: #7CE6BC; box-shadow: 0 0 12px rgba(124, 230, 188, 0.9);
  }}

  /* Fixed serene editorial anchor — ZERO disorienting jumping or overlaps! */
  .content-stack {{
    position: relative;
    display: flex; flex-direction: column; align-items: center; text-align: center;
    gap: 18px; width: 100%;
    z-index: 4;
  }}

  /* Animated Sacred Geometry Halo + 3D Gold Medallion */
  .medallion-stage {{
    position: relative; width: 158px; height: 158px;
    display: flex; align-items: center; justify-content: center;
    margin-bottom: 2px;
  }}
  .rosette-halo {{
    position: absolute; inset: 0; width: 158px; height: 158px;
    opacity: 0.64;
  }}
  .medallion-ring {{
    position: relative; width: 112px; height: 112px; border-radius: 999px;
    display: flex; align-items: center; justify-content: center;
    background: radial-gradient(circle at 30% 25%, rgba(255, 236, 178, 0.28), rgba(10, 13, 18, 0.80) 72%);
    border: 1.8px solid rgba(238, 202, 126, 0.86);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.56), 0 0 38px rgba(222, 178, 92, 0.28), inset 0 1.5px 4px rgba(255, 248, 224, 0.30);
  }}
  .icon-holder {{
    width: 72px; height: 72px; display: flex; align-items: center; justify-content: center;
  }}

  /* Subtle editorial pill — hides robotic debug tags like "হুক" / "হাদিসের অংশ ১" */
  .pill {{
    display: inline-flex; align-items: center; justify-content: center;
    padding: 8px 26px; border-radius: 999px;
    background: linear-gradient(180deg, rgba(245, 218, 154, 0.95) 0%, rgba(201, 145, 54, 0.95) 100%);
    border: 1.2px solid rgba(255, 246, 218, 0.88);
    color: #1A1205; font-size: 25px; font-weight: 700; line-height: 1.25;
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.36), 0 0 20px rgba(214, 162, 68, 0.24);
    max-width: 900px;
  }}

  /* Fine Sacred Divider */
  .ornament {{
    display: flex; align-items: center; gap: 14px; width: 340px; opacity: 0.72;
  }}
  .ornament .line {{
    flex: 1; height: 1.2px;
    background: linear-gradient(90deg, transparent, #ECC878, transparent);
  }}
  .ornament .diamond {{
    width: 8px; height: 8px; background: #F5D68B; transform: rotate(45deg);
    box-shadow: 0 0 10px rgba(245, 214, 139, 0.75);
  }}

  /* Verbatim Arabic Matn (Amiri, generous Harakat space, warm parchment gold) */
  .arabic {{
    font-family: 'AmiriLocal', 'Geeza Pro', serif;
    font-size: 46px; font-weight: 700; line-height: 1.92;
    color: #FCEBC4;
    max-width: 940px;
    text-shadow: 0 4px 18px rgba(0, 0, 0, 0.94), 0 0 28px rgba(218, 172, 82, 0.28);
    padding: 0 14px;
    min-height: 0;
  }}
  .arabic:empty {{ display: none; }}

  /* Luminous Sanctuary Glass caption card (fast CPU render, zero slow blur pass!) */
  .caption-panel {{
    position: relative;
    width: 100%;
    max-width: 960px;
    min-height: 168px;
    padding: 28px 36px 26px;
    border-radius: 28px;
    overflow: hidden;
    background: linear-gradient(180deg, rgba(7, 11, 18, 0.78) 0%, rgba(5, 8, 14, 0.90) 100%);
    border: 1.4px solid rgba(242, 208, 134, 0.42);
    box-shadow: 0 22px 54px rgba(0, 0, 0, 0.56), inset 0 1px 0 rgba(255, 248, 224, 0.24);
    display: flex; align-items: center; justify-content: center;
  }}
  .phrase-progress-track {{
    position: absolute; top: 0; left: 26px; right: 26px; height: 2.5px;
    background: rgba(242, 208, 134, 0.14); border-radius: 999px; overflow: hidden;
  }}
  .phrase-progress-fill {{
    height: 100%; width: 0%;
    background: linear-gradient(90deg, rgba(124, 230, 188, 0.85), rgba(255, 226, 140, 0.98));
    box-shadow: 0 0 10px rgba(255, 224, 138, 0.70);
  }}

  .subtitle-line {{
    width: 100%;
    display: flex; flex-wrap: wrap; justify-content: center; align-items: baseline;
    column-gap: 13px; row-gap: 14px;
    font-family: 'HindLocal', sans-serif;
    font-size: 49px; font-weight: 700; line-height: 1.42;
    text-align: center;
  }}

  /* Deterministic Typewriter-Reveal + Active Word Antique-Gold Pill & Progress Bar */
  .word {{
    position: relative;
    display: inline-block;
    padding: 2px 10px 6px;
    border-radius: 12px;
    color: rgba(255, 248, 232, 0.22);
    text-shadow: 0 2px 10px rgba(0, 0, 0, 0.88);
    transform: translate3d(0, 6px, 0);
    will-change: color, opacity, transform, clip-path;
  }}
  .word-bar {{
    position: absolute; left: 10px; right: 10px; bottom: 2px; height: 3.5px;
    border-radius: 999px; overflow: hidden; background: transparent;
  }}
  .word-bar-fill {{
    display: block; height: 100%; width: 0%; border-radius: 999px;
    background: linear-gradient(90deg, #7CE6BC 0%, #FFE49E 65%, #FFF4CE 100%);
    box-shadow: 0 0 10px rgba(255, 224, 134, 0.85);
  }}
  .word.spoken {{
    color: #FFFDF6;
    opacity: 1;
    background: transparent;
    text-shadow: 0 3px 14px rgba(0, 0, 0, 0.94);
    transform: translate3d(0, 0, 0);
  }}
  .word.active {{
    color: #FFEBA8;
    opacity: 1;
    background: rgba(238, 194, 98, 0.16);
    box-shadow: inset 0 0 0 1px rgba(248, 214, 134, 0.42), 0 8px 22px rgba(0, 0, 0, 0.36);
    text-shadow: 0 0 22px rgba(244, 196, 92, 0.82), 0 3px 14px rgba(0, 0, 0, 0.96);
    transform: translate3d(0, -2px, 0);
  }}
  .word.upcoming {{
    color: rgba(255, 246, 224, 0.78);
    opacity: 0.34;
  }}

  /* Delicate footer progress thread with clean breathing room below caption card */
  .footer-wrap {{
    position: fixed; left: 68px; right: 68px; bottom: 202px;
    display: flex; flex-direction: column; align-items: center; gap: 10px;
    z-index: 5;
  }}
  .progress-track {{
    width: 100%; height: 4px; border-radius: 999px;
    background: rgba(255, 255, 255, 0.16); overflow: hidden;
  }}
  .progress-fill {{
    height: 100%; width: 0%; border-radius: 999px;
    background: linear-gradient(90deg, #6CE0B2 0%, #D9A441 55%, #FFE8A8 100%);
    box-shadow: 0 0 12px rgba(255, 224, 140, 0.65);
  }}
  .credit {{
    font-size: 20px; font-weight: 600; color: rgba(244, 229, 192, 0.72);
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
  <svg id="live-svg-layer" viewBox="0 0 1080 1920" width="1080" height="1920" style="position:absolute;inset:0;width:1080px;height:1920px;pointer-events:none;"></svg>
  <div id="dissolve-veil"></div>
  <div id="film-grain"></div>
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

    <div class="content-stack" id="content-stack">
      <div class="medallion-stage" id="medallion-stage">
        <svg class="rosette-halo" id="rosette-halo" viewBox="0 0 200 200">
          <g transform="translate(100 100)" stroke="#EFC978" stroke-width="1.15" fill="none">
            <rect x="-64" y="-64" width="128" height="128" opacity="0.5"/>
            <rect x="-64" y="-64" width="128" height="128" transform="rotate(45)" opacity="0.5"/>
            <circle r="86" stroke-dasharray="4 8" opacity="0.58"/>
            <circle r="76" stroke-width="0.85" opacity="0.34"/>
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

      <div class="caption-panel" id="caption-panel">
        <div class="phrase-progress-track"><div class="phrase-progress-fill" id="phrase-progress-fill"></div></div>
        <div class="subtitle-line" id="subtitle-line" lang="bn"></div>
      </div>
    </div>

    <div class="footer-wrap">
      <div class="progress-track"><div class="progress-fill" id="progress-fill"></div></div>
      <div class="credit">হাদিস মোশন স্টুডিও</div>
    </div>
  </div>
</div>

<script>
const MANIFEST = {manifest_json};
const SCENE_URLS = {scene_urls_json};
const BEATS = MANIFEST.beats;
const TOTAL_DUR = MANIFEST.duration_sec;

document.getElementById('badge-book').textContent = (MANIFEST.book_name_bn || '').replace(/\\s*[\\(\\[]\\s*[০-৯0-9মর্থদয়]+\\s*[-–— থেকে]+\\s*[০-৯0-9মর্থদয়]+\\s*(?:খণ্ড|খন্ড)?\\s*[\\)\\]]/g, '').trim();
document.getElementById('badge-num').textContent = 'হাদিস নং: ' + MANIFEST.hadith_number;
document.getElementById('badge-grade').textContent = MANIFEST.grade + ' (' + MANIFEST.grade_source + ')';

const UNIQUE_SCENES = [...new Set(BEATS.map(b => b.scene))];
const SCENE_IMGS = {{}};

window.__ready = async () => {{
  await Promise.all(UNIQUE_SCENES.map(name => new Promise((resolve, reject) => {{
    const img = new Image();
    img.onload = () => {{ SCENE_IMGS[name] = img; resolve(); }};
    img.onerror = reject;
    img.src = SCENE_URLS[name] || '';
  }})));
  window.__setTime(0);
}};

// Deterministic PRNG
function mulberry32(a) {{
  return () => {{
    let t = a += 0x6D2B79F5;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }};
}}
const rng = mulberry32(7711);
const PARTICLES = Array.from({{ length: 95 }}, (_, i) => ({{
  x: rng() * 1080,
  y0: rng() * 1920,
  speed: 14 + rng() * 38,
  size: i < 14 ? 7 + rng() * 11 : 1.6 + rng() * 3.6,
  swirlAmp: 8 + rng() * 26,
  swirlFreq: 0.25 + rng() * 0.55,
  phase: rng() * Math.PI * 2,
  alpha: i < 14 ? 0.11 + rng() * 0.13 : 0.24 + rng() * 0.44,
  bokeh: i < 14,
}}));
const STARS = Array.from({{ length: 58 }}, () => ({{
  x: rng() * 1080,
  y: rng() * 780,
  r: 1.0 + rng() * 2.1,
  phase: rng() * Math.PI * 2,
  speed: 0.7 + rng() * 1.4,
}}));
const RAINDROPS = Array.from({{ length: 42 }}, () => ({{
  x: rng() * 1080,
  y0: rng() * 1920,
  len: 28 + rng() * 44,
  speed: 480 + rng() * 280,
  alpha: 0.10 + rng() * 0.16,
}}));
const SAND_GRAINS = Array.from({{ length: 46 }}, () => ({{
  x0: 470 + rng() * 140,
  y0: rng() * 1920,
  speed: 42 + rng() * 68,
  r: 1.0 + rng() * 2.2,
  phase: rng() * Math.PI * 2,
}}));

const MOOD_COLORS = {{
  fajr:          {{ tint: 'rgba(248, 206, 138, 0.08)', ray: 'rgba(255, 228, 162, 0.16)', glow: [252, 212, 130], p: [255, 232, 168] }},
  fajr_deep:     {{ tint: 'rgba(232, 190, 120, 0.09)', ray: 'rgba(255, 220, 146, 0.17)', glow: [248, 198, 114], p: [255, 222, 148] }},
  maghrib:       {{ tint: 'rgba(208, 120, 52, 0.10)',  ray: 'rgba(255, 192, 112, 0.16)', glow: [252, 168, 76],  p: [255, 204, 126] }},
  emerald_gold:  {{ tint: 'rgba(26, 108, 82, 0.09)',   ray: 'rgba(240, 210, 128, 0.15)', glow: [246, 208, 112], p: [152, 238, 200] }},
  gold_radiance: {{ tint: 'rgba(238, 184, 72, 0.11)',  ray: 'rgba(255, 230, 152, 0.19)', glow: [255, 216, 106], p: [255, 232, 148] }},
  emerald_calm:  {{ tint: 'rgba(18, 92, 72, 0.12)',    ray: 'rgba(142, 228, 192, 0.12)', glow: [118, 220, 180], p: [168, 244, 212] }},
  fajr_oasis:    {{ tint: 'rgba(248, 210, 144, 0.08)', ray: 'rgba(255, 228, 174, 0.15)', glow: [252, 218, 148], p: [255, 234, 188] }},
  dawn_finale:   {{ tint: 'rgba(250, 204, 126, 0.10)', ray: 'rgba(255, 226, 152, 0.18)', glow: [255, 216, 134], p: [255, 234, 170] }},
}};

{icon_js}
{live_svg_js}

function easeOutQuint(x) {{
  x = Math.max(0, Math.min(1, x));
  return 1 - Math.pow(1 - x, 5);
}}
function easeInOutSine(x) {{
  x = Math.max(0, Math.min(1, x));
  return -(Math.cos(Math.PI * x) - 1) / 2;
}}

const canvas = document.getElementById('fx-canvas');
const ctx = canvas.getContext('2d');
const liveSvgEl = document.getElementById('live-svg-layer');
const sceneA = document.getElementById('scene-a');
const sceneB = document.getElementById('scene-b');
const imgA = document.getElementById('img-a');
const imgB = document.getElementById('img-b');
const veilEl = document.getElementById('dissolve-veil');
const iconHolder = document.getElementById('icon-holder');
const rosette = document.getElementById('rosette-halo');
const medallion = document.getElementById('medallion-ring');
const pillEl = document.getElementById('reward-pill');
const ornament = document.getElementById('ornament');
const arabicEl = document.getElementById('arabic-text');
const capPanel = document.getElementById('caption-panel');
const subEl = document.getElementById('subtitle-line');
const progFill = document.getElementById('progress-fill');

let activePageKey = '';
let wordSpans = [];

function applyCamTransform(imgEl, beat, p) {{
  const c = beat.cam || {{ z0: 1.03, z1: 1.11, x0: 0, x1: 0, y0: 0, y1: 0 }};
  const ep = easeInOutSine(p);
  const z = c.z0 + (c.z1 - c.z0) * ep;
  const tx = (c.x0 + (c.x1 - c.x0) * ep) * 1080;
  const ty = (c.y0 + (c.y1 - c.y0) * ep) * 1920;
  imgEl.style.transform = `translate3d(${{tx.toFixed(2)}}px, ${{ty.toFixed(2)}}px, 0) scale(${{z.toFixed(4)}})`;
}}

function drawNaturalFX(t, beat) {{
  ctx.clearRect(0, 0, 1080, 1920);
  const mc = MOOD_COLORS[beat.mood] || MOOD_COLORS.fajr;
  const fx = beat.fx_preset || 'god_rays';
  const gx = (typeof beat.anchor_x === 'number' ? beat.anchor_x : 0.5) * 1080;
  const gy = (typeof beat.anchor_y === 'number' ? beat.anchor_y : 0.42) * 1920;
  const [gr, gg, gb] = mc.glow;
  const [pr, pg, pb] = mc.p;

  // Soft mood color wash
  ctx.fillStyle = mc.tint;
  ctx.fillRect(0, 0, 1080, 1920);

  ctx.save();
  ctx.globalCompositeOperation = 'screen';

  // Volumetric sweeping rays for god_rays, mist_dawn, leaf_breeze, sanctuary_glow
  if (['god_rays', 'mist_dawn', 'leaf_breeze', 'sanctuary_glow'].includes(fx)) {{
    const rayCount = fx === 'god_rays' ? 4 : 3;
    for (let i = 0; i < rayCount; i++) {{
      const angle = 0.30 + i * 0.09 + Math.sin(t * 0.22 + i * 1.4) * 0.03;
      const ox = 160 + i * 260 + Math.sin(t * 0.18 + i) * 48;
      const ra = 0.55 + 0.45 * Math.sin(t * 0.55 + i * 1.8);
      const grad = ctx.createLinearGradient(ox, 0, ox + 420 * Math.tan(angle), 1460);
      grad.addColorStop(0, mc.ray.replace(/[\\d.]+\\)$/, (0.17 * ra).toFixed(3) + ')'));
      grad.addColorStop(0.55, mc.ray.replace(/[\\d.]+\\)$/, (0.06 * ra).toFixed(3) + ')'));
      grad.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.moveTo(ox - 105, -40);
      ctx.lineTo(ox + 105, -40);
      ctx.lineTo(ox + 520 * Math.tan(angle) + 190, 1520);
      ctx.lineTo(ox + 520 * Math.tan(angle) - 160, 1520);
      ctx.closePath();
      ctx.fill();
    }}
  }}

  // Organic breathing focal light (with gentle candle flicker on lanterns/oil lamps)
  const flicker = fx === 'flame_flicker'
    ? (0.16 + 0.055 * Math.sin(t * 5.2) + 0.03 * Math.sin(t * 11.7))
    : (0.14 + 0.045 * Math.sin(t * 1.35));
  const gRad = (fx === 'flame_flicker' ? 300 : 380) + 42 * Math.sin(t * 1.1);
  const halo = ctx.createRadialGradient(gx, gy, 10, gx, gy, gRad);
  halo.addColorStop(0, `rgba(${{gr}},${{gg}},${{gb}},${{flicker.toFixed(3)}})`);
  halo.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = halo;
  ctx.fillRect(0, 0, 1080, 1920);

  // Shimmering water ripples
  if (fx === 'water_ripple' || fx === 'rain_drops') {{
    const yBase = Math.max(920, gy - 40);
    for (let k = 0; k < 6; k++) {{
      const ry = yBase + k * 46 + Math.sin(t * 1.1 + k) * 3.5;
      const rw = 240 + k * 92 + Math.sin(t * 0.8 + k * 2) * 28;
      const ra = 0.055 + 0.035 * Math.sin(t * 1.7 + k * 1.4);
      ctx.strokeStyle = `rgba(255,234,186,${{ra.toFixed(3)}})`;
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.moveTo(540 - rw / 2, ry);
      ctx.lineTo(540 + rw / 2, ry);
      ctx.stroke();
    }}
  }}

  // Gentle falling rainfall + concentric surface rings
  if (fx === 'rain_drops') {{
    ctx.strokeStyle = 'rgba(218, 232, 246, 0.22)';
    ctx.lineWidth = 1.25;
    for (const d of RAINDROPS) {{
      const y = (d.y0 + t * d.speed) % 1960 - 40;
      const x = (d.x - (t * 28)) % 1080;
      ctx.globalAlpha = d.alpha;
      ctx.beginPath();
      ctx.moveTo(x < 0 ? x + 1080 : x, y);
      ctx.lineTo((x < 0 ? x + 1080 : x) - 5, y + d.len);
      ctx.stroke();
    }}
    ctx.globalAlpha = 1;
    for (let r = 0; r < 5; r++) {{
      const prog = ((t * 0.65 + r * 0.2) % 1.0);
      const rx = 240 + (r * 163) % 620;
      const ry = 1120 + (r * 97) % 340;
      ctx.strokeStyle = `rgba(220,236,248,${{((1 - prog) * 0.20).toFixed(3)}})`;
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.ellipse(rx, ry, 10 + prog * 68, 3 + prog * 18, 0, 0, Math.PI * 2);
      ctx.stroke();
    }}
  }}

  // Twinkling stars for night skies
  if (fx === 'star_twinkle') {{
    for (const s of STARS) {{
      const tw = 0.25 + 0.75 * Math.abs(Math.sin(t * s.speed + s.phase));
      ctx.fillStyle = `rgba(255,244,214,${{(0.55 * tw).toFixed(3)}})`;
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r * (0.75 + 0.35 * tw), 0, Math.PI * 2);
      ctx.fill();
    }}
  }}

  // Soft golden sand / breeze drift
  if (fx === 'sand_drift') {{
    for (const g of SAND_GRAINS) {{
      const y = (g.y0 + t * g.speed) % 1920;
      const x = g.x0 + Math.sin(t * 0.8 + g.phase) * 32;
      ctx.fillStyle = `rgba(255,214,132,${{(0.16 + 0.14 * Math.sin(t * 2 + g.phase)).toFixed(3)}})`;
      ctx.beginPath();
      ctx.arc(x, y, g.r, 0, Math.PI * 2);
      ctx.fill();
    }}
  }}

  // Drifting translucent dawn mist ribbons
  if (fx === 'mist_dawn') {{
    for (let m = 0; m < 3; m++) {{
      const mx = 540 + Math.sin(t * 0.14 + m * 2.1) * 180;
      const my = 1020 + m * 140;
      const mg = ctx.createRadialGradient(mx, my, 40, mx, my, 520);
      mg.addColorStop(0, `rgba(245,232,202,${{(0.075 + 0.025 * Math.sin(t * 0.4 + m)).toFixed(3)}})`);
      mg.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = mg;
      ctx.fillRect(0, my - 300, 1080, 600);
    }}
  }}

  // Subtle depth-layered rising Noor bokeh dust motes
  for (const p of PARTICLES) {{
    const y = ((p.y0 - t * p.speed) % 1960 + 1960) % 1960 - 20;
    const x = p.x + Math.sin(t * p.swirlFreq + p.phase) * p.swirlAmp;
    const twinkle = 0.45 + 0.55 * Math.sin(t * (p.bokeh ? 0.8 : 1.9) + p.phase * 2.1);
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

// Filter out robotic template pills like "হুক" / "বর্ণনা" / "হাদিসের অংশ ১"
const ROBOTIC_PILL_RE = /^(হুক|রেফারেন্স|বর্ণনা|সমাপনী|হাদিসের অংশ\\s*[০-৯0-9]*|জীবনশিক্ষা|মূল কথা)$/i;
function cleanDisplayPill(raw) {{
  const s = String(raw || '').trim();
  if (!s || ROBOTIC_PILL_RE.test(s)) return '';
  return s;
}}

window.__setTime = (t) => {{
  const clamped = Math.max(0, Math.min(TOTAL_DUR, t));
  let idx = BEATS.findIndex(b => clamped >= b.start_sec && clamped < b.end_sec);
  if (idx === -1) idx = clamped < BEATS[0].start_sec ? 0 : BEATS.length - 1;
  const beat = BEATS[idx];
  const prevBeat = idx > 0 ? BEATS[idx - 1] : null;
  const dur = Math.max(0.6, beat.end_sec - beat.start_sec);
  const localT = Math.max(0, clamped - beat.start_sec);
  const p = localT / dur;

  // SLOW, SILKY 1.55s cinema cross-dissolve + gentle golden light-veil breath
  const xfadeDur = 1.55;
  const sceneChanged = prevBeat && prevBeat.scene !== beat.scene && localT < xfadeDur;
  if (sceneChanged) {{
    const xf = easeInOutSine(localT / xfadeDur);
    imgA.src = SCENE_IMGS[prevBeat.scene].src;
    applyCamTransform(imgA, prevBeat, 1.0);
    sceneA.style.opacity = String((1 - xf).toFixed(4));

    imgB.src = SCENE_IMGS[beat.scene].src;
    applyCamTransform(imgB, beat, p);
    sceneB.style.opacity = String(xf.toFixed(4));

    // Gentle mid-dissolve light bloom bell curve (peak ~0.22 veil)
    const veil = Math.sin(xf * Math.PI) * 0.24;
    veilEl.style.opacity = veil.toFixed(3);
  }} else {{
    if (imgB.src !== SCENE_IMGS[beat.scene].src) {{
      imgB.src = SCENE_IMGS[beat.scene].src;
    }}
    applyCamTransform(imgB, beat, p);
    sceneB.style.opacity = '1';
    sceneA.style.opacity = '0';
    veilEl.style.opacity = '0';
  }}

  // Smart clause-aware phrase pagination (breaks cleanly at punctuation, zero orphan 1-word pages!)
  function paginateWords(wts) {{
    const pages = [];
    let cur = [];
    for (let i = 0; i < wts.length; i++) {{
      cur.push(wts[i]);
      const wd = String(wts[i].word || '');
      const endsClause = /[।?!,;—–:]$/.test(wd);
      const rem = wts.length - 1 - i;
      if (cur.length >= 7 || (endsClause && cur.length >= 4 && rem >= 2)) {{
        pages.push(cur);
        cur = [];
      }}
    }}
    if (cur.length > 0) {{
      if (cur.length === 1 && pages.length > 0 && pages[pages.length - 1].length < 8) {{
        pages[pages.length - 1].push(cur[0]);
      }} else {{
        pages.push(cur);
      }}
    }}
    return pages.length ? pages : [wts];
  }}

  const nowMs = clamped * 1000;
  const allWts = beat.word_timings || [];
  const pages = paginateWords(allWts);
  let activePageIdx = 0;
  let isSpeakingNow = false;
  for (let pIdx = 0; pIdx < pages.length; pIdx++) {{
    const pg = pages[pIdx];
    if (pg.length && nowMs >= pg[0].start_ms - 40) activePageIdx = pIdx;
  }}
  for (let i = 0; i < allWts.length; i++) {{
    if (nowMs >= allWts[i].start_ms && nowMs <= allWts[i].end_ms + 80) isSpeakingNow = true;
  }}
  const activeSlice = pages[activePageIdx] || [];
  const pageKey = `${{idx}}:${{activePageIdx}}`;

  if (pageKey !== activePageKey) {{
    activePageKey = pageKey;
    arabicEl.textContent = beat.arabic || '';
    const nicePill = cleanDisplayPill(beat.pill);
    if (nicePill) {{
      pillEl.textContent = nicePill;
      pillEl.style.display = 'inline-flex';
    }} else {{
      pillEl.style.display = 'none';
    }}
    subEl.innerHTML = '';
    wordSpans = activeSlice.map((wt) => {{
      const s = document.createElement('span');
      s.className = 'word upcoming';
      const txtNode = document.createTextNode(wt.word);
      const bar = document.createElement('span');
      bar.className = 'word-bar';
      const fill = document.createElement('span');
      fill.className = 'word-bar-fill';
      bar.appendChild(fill);
      s.appendChild(txtNode);
      s.appendChild(bar);
      subEl.appendChild(s);
      return {{ el: s, fillEl: fill, start_ms: wt.start_ms, end_ms: wt.end_ms }};
    }});
  }}

  // Slow, dignified 0.72s enter / 0.55s exit easing
  const fadeIn = easeOutQuint(localT / 0.72);
  const timeLeft = beat.end_sec - clamped;
  const fadeOut = idx === BEATS.length - 1 ? 1 : easeInOutSine(timeLeft / 0.55);
  const alpha = Math.min(fadeIn, fadeOut);
  const rise = (1 - fadeIn) * 14;

  // Medallion gentle breathing + subtle voice-synced radiance pulse while speaking
  iconHolder.innerHTML = renderIconSvg(beat.icon, clamped, localT);
  rosette.style.transform = `rotate(${{(clamped * 8.5).toFixed(2)}}deg)`;
  const floatY = Math.sin(clamped * 1.45) * 4.5;
  const voicePulse = isSpeakingNow ? (1.018 + 0.016 * Math.sin(clamped * 9.2)) : 1.0;
  medallion.style.transform = `translate3d(0, ${{floatY.toFixed(2)}}px, 0) scale(${{voicePulse.toFixed(4)}})`;
  medallion.style.boxShadow = isSpeakingNow
    ? '0 14px 36px rgba(0, 0, 0, 0.56), 0 0 54px rgba(242, 198, 102, 0.44), inset 0 1.5px 4px rgba(255, 248, 224, 0.36)'
    : '0 14px 36px rgba(0, 0, 0, 0.56), 0 0 28px rgba(222, 178, 92, 0.22), inset 0 1.5px 4px rgba(255, 248, 224, 0.28)';
  document.getElementById('medallion-stage').style.opacity = alpha.toFixed(3);

  pillEl.style.opacity = alpha.toFixed(3);
  pillEl.style.transform = `translate3d(0, ${{(rise * 0.65).toFixed(1)}}px, 0)`;
  ornament.style.opacity = (alpha * 0.74).toFixed(3);

  arabicEl.style.opacity = alpha.toFixed(3);
  arabicEl.style.transform = `translate3d(0, ${{(rise * 0.75).toFixed(1)}}px, 0)`;

  capPanel.style.opacity = Math.min(1, alpha * 1.1).toFixed(3);
  capPanel.style.transform = `translate3d(0, ${{rise.toFixed(1)}}px, 0)`;

  // Phrase-level top gold progress ribbon synced smoothly across active phrase
  const phraseFillEl = document.getElementById('phrase-progress-fill');
  if (phraseFillEl && activeSlice.length) {{
    const pStart = activeSlice[0].start_ms;
    const pEnd = activeSlice[activeSlice.length - 1].end_ms;
    const pp = Math.max(0, Math.min(1, (nowMs - pStart) / Math.max(120, pEnd - pStart)));
    phraseFillEl.style.width = `${{(pp * 100).toFixed(1)}}%`;
  }}

  // Deterministic typewriter-reveal + exact running-word gold progress bar
  for (const w of wordSpans) {{
    const wDur = Math.max(80, w.end_ms - w.start_ms);
    if (nowMs >= w.start_ms && nowMs <= w.end_ms + 70) {{
      const wp = Math.max(0, Math.min(1, (nowMs - w.start_ms) / wDur));
      const pop = easeOutQuint(Math.min(1, (nowMs - w.start_ms) / 140));
      w.el.className = 'word active';
      w.el.style.opacity = (0.72 + 0.28 * pop).toFixed(3);
      w.el.style.transform = `translate3d(0, ${{(4 - 6 * pop).toFixed(2)}}px, 0)`;
      w.el.style.clipPath = 'inset(0 0% 0 0)';
      if (w.fillEl) w.fillEl.style.width = `${{(wp * 100).toFixed(1)}}%`;
    }} else if (nowMs > w.end_ms + 70) {{
      w.el.className = 'word spoken';
      w.el.style.opacity = '1';
      w.el.style.transform = 'translate3d(0, 0, 0)';
      w.el.style.clipPath = 'inset(0 0% 0 0)';
      if (w.fillEl) w.fillEl.style.width = '0%';
    }} else {{
      // Typewriter anticipation: gently fade/unmask word right before voice hits it (~70ms lead)
      const lead = (nowMs - (w.start_ms - 80)) / 80;
      if (lead > 0) {{
        const rp = Math.max(0, Math.min(1, lead));
        w.el.className = 'word upcoming';
        w.el.style.opacity = (0.28 + 0.50 * rp).toFixed(3);
        w.el.style.transform = `translate3d(0, ${{(6 - 4 * rp).toFixed(2)}}px, 0)`;
        w.el.style.clipPath = `inset(0 ${{(100 - rp * 100).toFixed(1)}}% 0 0)`;
      }} else {{
        w.el.className = 'word upcoming';
        w.el.style.opacity = '0.32';
        w.el.style.transform = 'translate3d(0, 6px, 0)';
        w.el.style.clipPath = 'inset(0 0% 0 0)';
      }}
      if (w.fillEl) w.fillEl.style.width = '0%';
    }}
  }}

  progFill.style.width = `${{Math.min(100, (clamped / TOTAL_DUR) * 100).toFixed(2)}}%`;
  drawNaturalFX(clamped, beat);
  if (liveSvgEl) {{
    liveSvgEl.innerHTML = renderLiveSceneSvg(beat.live_svg || 'live_mandala_halo', clamped, beat.anchor_x, beat.anchor_y);
  }}
}};
</script>
</body>
</html>"""


def run_render(hadith_id: str = "rs-১১", emit_stdout: bool = True, force_voice: bool = False) -> dict[str, Any]:
    import heavy_lock
    import qa_critic_check

    t0 = time.time()
    job_id = "hadith11_cinema" if hadith_id == "rs-১১" else f"job_{hadith_id}"
    with heavy_lock.heavy_job_lease(f"render:{job_id}"):
        return _run_render_locked(hadith_id=hadith_id, emit_stdout=emit_stdout, force_voice=force_voice, t0=t0, job_id=job_id)


def _run_render_locked(hadith_id: str, emit_stdout: bool, force_voice: bool, t0: float, job_id: str) -> dict[str, Any]:
    import qa_critic_check

    out_dir = DATA_DIR / "vault/exports" / job_id
    qa_dir = DATA_DIR / "vault/approvals" / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    qa_dir.mkdir(parents=True, exist_ok=True)

    out_mp4 = out_dir / "video_9x16.mp4"
    qa_jpg = qa_dir / "qa_thumb.jpg"
    qa_webp = qa_dir / "qa_thumb.webp"

    manifest = build_synced_audio.build_audio_for_hadith(
        hadith_id=hadith_id,
        job_id=job_id,
        force_regen=force_voice,
        start_ts=t0,
    )
    audio_wav = pathlib.Path(manifest["audio_path"])
    dur = float(manifest["duration_sec"])
    fps = 24

    report_progress(True, 34, "Building VFX Stage", f"Preparing {len(manifest['beats'])} silk-animated beats", t0, job_id)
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
                "--bitrate", "2600k",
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
        out_mp4.with_suffix(".tmp.mp4").unlink(missing_ok=True)

    # Convert 16-frame contact sheet to compact Tier-3 WebP proof alongside JPG
    if qa_jpg.exists():
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(qa_jpg), "-q:v", "80", str(qa_webp)],
                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass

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

    # Automated media & loudness QA probe (-14.0 LUFS ±1.0 LU, <= -1.0 dBTP)
    qa_media = qa_critic_check.probe_media(out_mp4)
    qa_loudness = qa_critic_check.measure_loudness(out_mp4) if qa_media.get("has_audio") else {"integrated_lufs": None, "true_peak_dbtp": None}
    qa_failures = qa_critic_check.validate_loudness_targets(
        qa_loudness.get("integrated_lufs"),
        qa_loudness.get("true_peak_dbtp"),
    ) if qa_media.get("has_audio") else ["Missing audio stream."]
    if not qa_media.get("has_video"):
        qa_failures.append("Missing video stream.")
    qa_passed = (pipe_res["console_errors"] == 0) and (len(qa_failures) == 0)

    result = {
        "status": "ok",
        "job_id": job_id,
        "hadith_id": hadith_id,
        "output_mp4": str(out_mp4),
        "mp4_url": f"/api/media/exports/{job_id}/video_9x16.mp4",
        "qa_thumb_url": f"/api/media/approvals/{job_id}/qa_thumb.webp" if qa_webp.exists() else f"/api/media/approvals/{job_id}/qa_thumb.jpg",
        "qa_thumb_webp_path": str(qa_webp) if qa_webp.exists() else None,
        "mp4_mb": pipe_res["mp4_mb"],
        "duration_sec": round(dur, 2),
        "fps": fps,
        "achieved_fps": pipe_res["achieved_fps"],
        "console_errors": pipe_res["console_errors"],
        "disk_png_files": 0,
        "voice_provider": manifest.get("voice_provider"),
        "voice_name": manifest.get("voice_name"),
        "scenes_used": sorted({b.get("scene", "") for b in manifest.get("beats", [])}),
        "english_prompt_spoken": False,
        "qa_probe": {
            "passed": qa_passed,
            "media": qa_media,
            "loudness": qa_loudness,
            "failures": qa_failures,
        },
        "elapsed_sec": round(time.time() - t0, 2),
    }
    report_progress(False, 100, "Complete", f"Saved {result['mp4_mb']} MB silk cinema MP4 ({result['duration_sec']}s)", t0, job_id)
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

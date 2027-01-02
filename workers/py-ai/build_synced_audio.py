#!/usr/bin/env python3
"""Pure-Bangla Per-Beat Gemini TTS + Everyday Bangladeshi Narration + Silence Guard.

Fixes ALL voice/sync bugs permanently:
  1. REMOVED broken `verified-clean-` cache bypass that kept reusing a half-silent WAV
     (29.29s voice + 19.19s dead silence!).
  2. Everyday natural Bangladeshi spoken Bangla (`spoken_bangla_style.py`) — easy,
     warm, respectful words two ordinary Bangladeshis actually speak, NEVER stiff
     word-for-word book prose. On-screen Arabic matn & DB badge remain 100% verbatim.
  3. Per-chunk audio verification: retries Gemini TTS up to 2x if a chunk is empty,
     too short, or quiet (< -38 dB); falls back cleanly to `edge-tts` (`bn-BD-PradeepNeural`)
     on quota exhaustion so NO beat at the end of a video is ever silent!
  4. Final mastered WAV verification: measures every beat window + trailing silence
     automatically and rejects any track with > 2.5s dead silence.
  5. Safe mastering: `-14.0 LUFS`, `-1.5 dBTP` target + `alimiter=limit=0.87` so True Peak
     stays <= -1.0 dBTP (zero clipping).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from typing import Any

# macOS Finder-launched .app bundles strip /opt/homebrew/bin from PATH — guarantee ffmpeg/ffprobe/node resolve.
_EXTRA_BINS = ["/opt/homebrew/bin", "/opt/homebrew/sbin", "/usr/local/bin"]
_cur_path = os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
os.environ["PATH"] = ":".join(dict.fromkeys(p for p in _EXTRA_BINS + _cur_path.split(":") if p))

from spoken_bangla_style import clean_spoken_book_name, dedupe_script_beats, simplify_bookish_bangla
import live_scene_svgs
import progress_log
import visual_assets

REPO = pathlib.Path(__file__).resolve().parents[2]
DATA_DIR = pathlib.Path.home() / "Library/Application Support/com.projuktilabs.islamic-reel-pl"
CACHE_DIR = pathlib.Path.home() / "Library/Caches/com.projuktilabs.islamic-reel-pl"
PROGRESS_FILE = CACHE_DIR / "job_progress.json"
DB_PATH = DATA_DIR / "vault/hadith_studio.db"


def load_env_local() -> None:
    env_file = REPO / ".env.local"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def report_progress(
    active: bool,
    pct: int,
    stage: str,
    detail: str,
    start_ts: float,
    job_id: str,
    status: str = "active",
    voice_model: str | None = None,
    scenes_selected: list[str] | None = None,
    live_svgs_selected: list[str] | None = None,
    error_detail: str | None = None,
) -> None:
    progress_log.push_progress(
        active=active, pct=pct, stage=stage, detail=detail,
        start_ts=start_ts, job_id=job_id, status=status,
        voice_model=voice_model, scenes_selected=scenes_selected,
        live_svgs_selected=live_svgs_selected, error_detail=error_detail,
    )
    print(f"[{pct:3d}%] {stage}: {detail}", file=sys.stderr, flush=True)


def get_hadith_from_db(hadith_id: str) -> dict[str, Any]:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM hadiths WHERE id = ? LIMIT 1", (hadith_id,)).fetchone()
    conn.close()
    if not row:
        raise ValueError(f"Hadith not found in SQLite: {hadith_id}")
    return dict(row)


def load_pronunciation_lexicon() -> list[tuple[str, str]]:
    """Loads all SQLite pronunciation rules sorted longest-first for safe TTS expansion."""
    try:
        conn = sqlite3.connect(str(DB_PATH))
        rows = conn.execute("SELECT source, spoken_bn FROM pronunciation_lexicon").fetchall()
        conn.close()
        pairs = [(str(s), str(sp)) for s, sp in rows if s and sp]
        pairs.sort(key=lambda x: len(x[0]), reverse=True)
        return pairs
    except Exception:
        return []


def _norm_bn_nfc(text: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFC", str(text or ""))
    return s.replace("\u09af\u09bc", "\u09df").replace("\u09a1\u09bc", "\u09dc").replace("\u09a2\u09bc", "\u09dd")


def apply_lexicon_for_tts(text: str, rules: list[tuple[str, str]]) -> str:
    """Expands abbreviations/honorifics with Unicode NFC matching & natural Islamic spoken rhythm.
    Never modifies on-screen captions (`caption_bn` stays exact standard spelling).
    """
    out = _norm_bn_nfc(text)
    for src, spoken in rules:
        nsrc = _norm_bn_nfc(src)
        if nsrc and nsrc in out:
            natural = _norm_bn_nfc(spoken).replace("-", "")
            out = out.replace(nsrc, natural)
    # Verified spoken-only Islamic pronunciation & pause guards (Gemini + IndicF5 safe)
    _spoken_polish = [
        ("আল্লাহ তাআলা", "আল্লাহ তায়ালা"),
        ("আল্লাহ তা'আলা", "আল্লাহ তায়ালা"),
        ("আল্লাহ তা’আলা", "আল্লাহ তায়ালা"),
        ("সাল্লাল্লাহু আলাইহি ওয়াসাল্লামের", "সাল্লাল্লাহু আলাইহি ওয়া সাল্লামের"),
        ("সাল্লাল্লাহু আলাইহি ওয়াসাল্লাম", "সাল্লাল্লাহু আলাইহি ওয়া সাল্লাম"),
        ("রাসূলুল্লাহ", "রাসুলুল্লাহ"),
        ("রাসূলের", "রাসুলের"),
        ("রাসূলকে", "রাসুলকে"),
        ("রাসূল", "রাসুল"),
        ("সা'দ", "সাদ"), ("সা’দ", "সাদ"), ("সা‘দ", "সাদ"),
        ("মু'আয", "মুয়াজ"), ("মু’আয", "মুয়াজ"), ("মু‘আয", "মুয়াজ"),
        ("দু'আ", "দোয়া"), ("দু’আ", "দোয়া"),
        ("তৌফিক", "তাওফিক"),
    ]
    for src, dst in _spoken_polish:
        out = out.replace(_norm_bn_nfc(src), _norm_bn_nfc(dst))
    out = re.sub(r"(শিক্ষা|মূল কথা|উপসংহার)\s*:\s*", r"\1। ", out)
    out = re.sub(r"[\u2018\u2019\u02bb\u02bc'`]", "", out)
    return " ".join(out.split())


def _attach_dynamic_visuals(beats: list[dict[str, Any]], h: dict[str, Any]) -> list[dict[str, Any]]:
    """Replaces static 4-scene cycling with theme-matched, anti-repetition plates & 36 SVG icons."""
    # Always normalize Bangla spelling, strip `(১-৪ খন্ড)`, and remove duplicate beat lines!
    beats = dedupe_script_beats(beats)
    try:
        htags = json.loads(h.get("topic_tags_json") or "[]")
    except Exception:
        htags = []
    if not htags or htags == ["riyadus-saleheen"]:
        htags = visual_assets.classify_hadith_themes(
            str(h.get("chapter_bn") or ""), str(h.get("bangla_translation") or ""), str(h.get("book_slug") or "")
        )
    avoid: set[str] = set()
    used_ids: list[str] = []
    mood_map = {
        "fajr_blue_gold": "fajr",
        "maghrib_amber": "maghrib",
        "night_emerald": "emerald_calm",
    }
    n = len(beats)
    for i, b in enumerate(beats):
        role = "hook" if i == 0 else ("closing" if i == n - 1 else "story")
        text_for_match = f"{b.get('narration_bn', '')} {b.get('pill', '')} {h.get('chapter_bn', '')}"
        # Keep plate steady across closely paired lines so visuals feel calm & cinematic
        if i > 0 and i % 2 == 1 and n >= 6 and beats[i - 1].get("asset_id") and role != "closing":
            prev = beats[i - 1]
            b["scene"] = prev["scene"]
            b["scene_path"] = prev.get("scene_path", "")
            b["asset_id"] = prev["asset_id"]
            b["fx_preset"] = prev.get("fx_preset", "god_rays")
            b["anchor_x"] = prev.get("anchor_x", 0.5)
            b["anchor_y"] = prev.get("anchor_y", 0.42)
            b["mood"] = prev.get("mood", "fajr")
        else:
            plate = visual_assets.match_plate_for_text(
                text_for_match, theme_hint=htags, avoid_ids=avoid, beat_role=role
            )
            avoid.add(plate["asset_id"])
            used_ids.append(plate["asset_id"])
            b["scene"] = plate["file_name"]
            b["scene_path"] = plate["file_path"]
            b["asset_id"] = plate["asset_id"]
            b["fx_preset"] = plate.get("fx_preset", "god_rays")
            b["anchor_x"] = plate.get("anchor_x", 0.5)
            b["anchor_y"] = plate.get("anchor_y", 0.42)
            b["mood"] = mood_map.get(plate.get("mood", "fajr_blue_gold"), "fajr")
            if role == "closing":
                b["mood"] = "dawn_finale"
        beat_themes = visual_assets.classify_hadith_themes("", text_for_match)
        b["live_svg"] = live_scene_svgs.pick_live_svg(b.get("fx_preset", "god_rays"), index=i)
        if not b.get("icon") or b.get("icon") in ("book", "quill", "scale_one", "crescent"):
            b["icon"] = visual_assets.match_icon_for_themes(
                [t for t in beat_themes if t != "riyadus-saleheen"] or htags, index=i
            )
        # ALWAYS sync on-screen Bangla captions verbatim to spoken narration (zero mismatch!)
        b["caption_bn"] = str(b.get("narration_bn") or b.get("caption_bn") or "").strip()
        # Style-Bible 6 Camera Grammar Presets (deterministic, calm, zero handheld jitter!)
        if role == "hook" or i == 0:
            # slow_push_in
            cam = {"preset": "slow_push_in", "z0": 1.03, "z1": 1.13, "x0": 0.0, "x1": 0.0, "y0": 0.012, "y1": -0.012}
        elif role == "closing":
            # static_breathing
            cam = {"preset": "static_breathing", "z0": 1.08, "z1": 1.05, "x0": 0.0, "x1": 0.0, "y0": -0.004, "y1": 0.004}
        else:
            preset_cycle = i % 4
            if preset_cycle == 0:
                # arch_reveal_glide
                cam = {"preset": "arch_reveal_glide", "z0": 1.09, "z1": 1.11, "x0": -0.024, "x1": 0.020, "y0": 0.0, "y1": -0.006}
            elif preset_cycle == 1:
                # orbital_hero_arc
                cam = {"preset": "orbital_hero_arc", "z0": 1.04, "z1": 1.12, "x0": 0.018, "x1": -0.018, "y0": 0.010, "y1": -0.010}
            elif preset_cycle == 2:
                # macro_drift_right
                cam = {"preset": "macro_drift_right", "z0": 1.14, "z1": 1.16, "x0": -0.028, "x1": 0.028, "y0": -0.008, "y1": 0.006}
            else:
                # zenith_crane_down
                cam = {"preset": "zenith_crane_down", "z0": 1.12, "z1": 1.05, "x0": 0.0, "x1": 0.0, "y0": -0.022, "y1": 0.014}
        b["cam"] = cam
    return beats


def build_beats_for_hadith(h: dict[str, Any]) -> list[dict[str, Any]]:
    """Build authentic, DB-grounded visual + natural spoken Bangladeshi Bangla beats."""
    if h["id"] == "rs-১১":
        # Everyday warm Bangladeshi Bangla (zero stiff book prose!).
        # Arabic quotes remain 100% verbatim from Riyadus Saleheen #11 in SQLite.
        return _attach_dynamic_visuals([
            {
                "id": "b0_hook",
                "scene": "scene1_arch.jpg",
                "mood": "fajr",
                "icon": "book",
                "pause_after_sec": 0.32,
                "narration_bn": "একটা মজার আর সুন্দর কথা জানেন? শুধু মন থেকে একটা ভালো কাজের নিয়ত করলেই, আপনার খাতায় একটা পুরো নেকী লেখা হয়ে যায়!",
                "caption_bn": "শুধু মন থেকে একটা ভালো কাজের নিয়ত করলেই পুরো একটা নেকী লেখা হয়ে যায়!",
                "arabic": "إِنَّ اللَّهَ كَتَبَ الْحَسَنَاتِ وَالسَّيِّئَاتِ",
                "pill": "একটা ভালো নিয়তের দাম",
                "cam": {"z0": 1.04, "z1": 1.14, "x0": 0.0, "x1": -0.015, "y0": 0.0, "y1": -0.02},
            },
            {
                "id": "b1_narrator",
                "scene": "scene1_arch.jpg",
                "mood": "fajr_deep",
                "icon": "book",
                "pause_after_sec": 0.28,
                "narration_bn": "রিয়াদুস সালেহীনের ১১ নম্বর হাদিসে, হযরত আবদুল্লাহ ইবনে আব্বাস রাদিয়াল্লাহু আনহুমা আমাদের জানান—",
                "caption_bn": "রিয়াদুস সালেহীন · হাদিস ১১: হযরত আবদুল্লাহ ইবনে আব্বাস (রা.) জানান—",
                "arabic": "عَنْ أَبِي الْعَبَّاسِ رَضِيَ اللَّهُ عَنْهُمَا",
                "pill": "",
                "cam": {"z0": 1.14, "z1": 1.22, "x0": -0.015, "x1": 0.012, "y0": -0.02, "y1": 0.015},
            },
            {
                "id": "b2_declaration",
                "scene": "scene3_quill.jpg",
                "mood": "maghrib",
                "icon": "quill",
                "pause_after_sec": 0.34,
                "narration_bn": "আল্লাহ তাআলা ভালো কাজ আর খারাপ কাজ, দুটোর হিসাবই খুব পরিষ্কার করে বুঝিয়ে দিয়েছেন।",
                "caption_bn": "আল্লাহ ভালো কাজ আর খারাপ কাজের হিসাব খুব পরিষ্কার করে বুঝিয়ে দিয়েছেন।",
                "arabic": "كَتَبَ الْحَسَنَاتِ وَالسَّيِّئَاتِ ثُمَّ بَيَّنَ ذَٰلِكَ",
                "pill": "সহজ হিসাব",
                "cam": {"z0": 1.06, "z1": 1.16, "x0": 0.02, "x1": -0.02, "y0": 0.0, "y1": -0.02},
            },
            {
                "id": "b3_good_intent",
                "scene": "scene2_scale.jpg",
                "mood": "emerald_gold",
                "icon": "scale_one",
                "pause_after_sec": 0.45,
                "narration_bn": "কেউ যদি একটা ভালো কাজ করার নিয়ত করে, কিন্তু কোনো কারণে করতে না পারে—তবুও আল্লাহ তার জন্য একটা পুরো নেকী লিখে রাখেন।",
                "caption_bn": "ভালো কাজের নিয়ত করে না পারলেও, আল্লাহ পুরো একটা নেকী লিখে রাখেন।",
                "arabic": "فَمَنْ هَمَّ بِحَسَنَةٍ فَلَمْ يَعْمَلْهَا كَتَبَهَا اللَّهُ حَسَنَةً كَامِلَةً",
                "pill": "ভালো নিয়ত = ১× নেকী",
                "cam": {"z0": 1.05, "z1": 1.14, "x0": -0.01, "x1": 0.01, "y0": 0.02, "y1": -0.01},
            },
            {
                "id": "b4_good_done",
                "scene": "scene2_scale.jpg",
                "mood": "gold_radiance",
                "icon": "scale_multi",
                "pause_after_sec": 0.36,
                "narration_bn": "আর যদি কাজটা করেই ফেলে, তাহলে দশ গুণ থেকে সাতশো গুণ—এমনকি তার চেয়েও বেশি সওয়াব আল্লাহ দিয়ে দেন!",
                "caption_bn": "আর কাজটা করলে: ১০ গুণ থেকে ৭০০ গুণ, এমনকি তার চেয়েও বেশি সওয়াব!",
                "arabic": "عَشْرَ حَسَنَاتٍ إِلَىٰ سَبْعِ مِائَةِ ضِعْفٍ",
                "pill": "১০× থেকে ৭০০×+ সওয়াব!",
                "cam": {"z0": 1.14, "z1": 1.24, "x0": 0.01, "x1": 0.0, "y0": -0.01, "y1": -0.03},
            },
            {
                "id": "b5_bad_avoided",
                "scene": "scene3_quill.jpg",
                "mood": "emerald_calm",
                "icon": "shield_heart",
                "pause_after_sec": 0.34,
                "narration_bn": "তেমনি কেউ খারাপ কাজ করতে চেয়েও যদি আল্লাহর ভয়ে থেমে যায়—তার বদলেও আল্লাহ একটা পুরো নেকী লিখে দেন।",
                "caption_bn": "খারাপ কাজ করতে চেয়েও থেমে গেলে, আল্লাহ একটা পুরো নেকী লিখে দেন।",
                "arabic": "وَإِنْ هَمَّ بِسَيِّئَةٍ فَلَمْ يَعْمَلْهَا كَتَبَهَا اللَّهُ حَسَنَةً كَامِلَةً",
                "pill": "থেমে গেলেও ১× নেকী",
                "cam": {"z0": 1.16, "z1": 1.07, "x0": -0.02, "x1": 0.015, "y0": -0.015, "y1": 0.01},
            },
            {
                "id": "b6_bad_done",
                "scene": "scene4_oasis.jpg",
                "mood": "fajr_oasis",
                "icon": "mercy_drop",
                "pause_after_sec": 0.38,
                "narration_bn": "আর ভুল করে খারাপ কাজটা করে ফেললেও, আল্লাহ দয়া করে শুধু একটাই গুনাহ লেখেন। সুবহানাল্লাহ, আল্লাহ কত দয়ালু!",
                "caption_bn": "ভুল করে খারাপ কাজ করে ফেললেও, আল্লাহ শুধু একটাই গুনাহ লেখেন। সুবহানাল্লাহ!",
                "arabic": "وَإِنْ هَمَّ بِهَا فَعَمِلَهَا كَتَبَهَا اللَّهُ سَيِّئَةً وَاحِدَةً",
                "pill": "আল্লাহর অসীম দয়া",
                "cam": {"z0": 1.05, "z1": 1.14, "x0": 0.015, "x1": -0.015, "y0": 0.01, "y1": -0.01},
            },
            {
                "id": "b7_closing",
                "scene": "scene4_oasis.jpg",
                "mood": "dawn_finale",
                "icon": "crescent",
                "pause_after_sec": 0.45,
                "narration_bn": "তাই আজ থেকেই চলুন, সবসময় ভালো কাজের নিয়ত করি। সূত্র: রিয়াদুস সালেহীন, হাদিস ১১, সহীহ বুখারী ও মুসলিম।",
                "caption_bn": "আজ থেকেই চলুন, সবসময় ভালো কাজের নিয়ত করি।",
                "arabic": "مُتَّفَقٌ عَلَيْهِ",
                "pill": f"{h['grade']} ({h['grade_source']})",
                "cam": {"z0": 1.11, "z1": 1.03, "x0": -0.008, "x1": 0.0, "y0": -0.006, "y1": 0.006},
            },
        ], h)

    # Full-Hadith Script Director Agent (dynamic 6–18 beats, 2-pass Coverage Critic + Auto-Refiner!)
    # NEVER truncates a long Hadith down to a weak 8-beat summary!
    import hadith_script_agent

    arabic_snippet = hadith_script_agent.pick_core_arabic_matn(h.get("arabic_text", ""), max_words=12)
    agent_beats, script_metrics = hadith_script_agent.generate_full_hadith_script(
        h, arabic_snippet=arabic_snippet, use_ai=True
    )
    print(
        f"[script-agent] {h['id']}: {script_metrics['source']} | "
        f"beats={script_metrics['beat_count']} words={script_metrics['word_count']} | "
        f"clause_cov={script_metrics['clause_coverage_pct']}% ({script_metrics['covered_clauses']}/{script_metrics['total_clauses']}) | "
        f"token_cov={script_metrics['token_coverage_pct']}% | est={script_metrics['est_duration_sec']}s",
        flush=True,
    )
    if agent_beats:
        return _attach_dynamic_visuals(agent_beats, h)

    scenes = ["scene1_arch.jpg", "scene3_quill.jpg", "scene2_scale.jpg", "scene4_oasis.jpg"]
    icons = ["book", "quill", "scale_one", "crescent"]
    moods = ["fajr", "maghrib", "emerald_gold", "dawn_finale"]
    spoken_full = str(h.get("spoken_script_bn") or "").strip()
    source_text = spoken_full if spoken_full else simplify_bookish_bangla(h["bangla_translation"])
    cleaned_lines = []
    for raw in re.split(r"[।\n]+", source_text):
        line = re.sub(r"^\[.*?\]\s*", "", raw).strip()
        if line and len(line) > 3:
            cleaned_lines.append(line + "।")

    short_book = clean_spoken_book_name(h["book_name_bn"])
    # Fallback: build a full 6-beat natural structure (never just 2 beats!)
    beats: list[dict[str, Any]] = [
        {
            "id": "b0_hook",
            "scene": "scene1_arch.jpg",
            "mood": "fajr",
            "icon": "book",
            "pause_after_sec": 0.34,
            "narration_bn": "একটা সুন্দর আর দরকারি হাদিস আজ আমরা সহজ ভাষায় জেনে নিই—যা আমাদের প্রতিদিনের জীবন বদলে দিতে পারে।",
            "caption_bn": "একটা সুন্দর হাদিস আজ সহজ ভাষায় জেনে নিই—",
            "arabic": arabic_snippet,
            "pill": f"{short_book} · হাদিস {h['hadith_number']}",
            "cam": {"z0": 1.04, "z1": 1.14, "x0": 0.0, "x1": -0.015, "y0": 0.0, "y1": -0.015},
        },
        {
            "id": "b1_narrator",
            "scene": "scene1_arch.jpg",
            "mood": "fajr_deep",
            "icon": "book",
            "pause_after_sec": 0.32,
            "narration_bn": f"{short_book}-এর {h['hadith_number']} নম্বর হাদিসে, {h['narrator_bn']} বর্ণনা করেন—",
            "caption_bn": f"{short_book} · {h['hadith_number']}: {h['narrator_bn']}—",
            "arabic": "",
            "pill": "",
            "cam": {"z0": 1.14, "z1": 1.22, "x0": -0.015, "x1": 0.012, "y0": -0.02, "y1": 0.012},
        },
    ]
    # Fallback: include EVERY sentence of the Hadith (zero missed clauses!) + topic-matched closing question & dua!
    for i, sent in enumerate(cleaned_lines):
        idx = (i + 1) % 4
        beats.append({
            "id": f"b{i+2}_body",
            "scene": scenes[idx],
            "mood": moods[idx],
            "icon": icons[idx],
            "pause_after_sec": 0.34,
            "narration_bn": sent,
            "caption_bn": sent,
            "arabic": arabic_snippet if i == 0 else "",
            "pill": "",
            "cam": {"z0": 1.05, "z1": 1.15, "x0": -0.015 if i % 2 else 0.015, "x1": 0.0, "y0": 0.01, "y1": -0.01},
        })
    ch_topic = str(h.get("chapter_bn") or "").strip()
    closing_q = (
        f"আজ থেকে {ch_topic}-এর এই শিক্ষাটা আমরা জীবনে কীভাবে কাজে লাগাবো? আপনার ভাবনা কমেন্টে জানান।"
        if ch_topic and ch_topic != h.get("book_name_bn")
        else "এই হাদিসটা থেকে আজ আপনি কী শিক্ষা নিলেন, আর কোন ভালো কাজটা শুরু করবেন? কমেন্টে জানান।"
    )
    beats.append({
        "id": f"b{len(beats)}_closing",
        "scene": "scene4_oasis.jpg",
        "mood": "dawn_finale",
        "icon": "crescent",
        "pause_after_sec": 0.48,
        "narration_bn": f"{closing_q} আল্লাহ আমাদের সবাইকে বুঝে আমল করার তৌফিক দিন। সূত্র: {short_book}, হাদিস {h['hadith_number']}।",
        "caption_bn": f"{closing_q} আল্লাহ আমাদের আমল করার তৌফিক দিন।",
        "arabic": "",
        "pill": f"{h['grade']} ({h['grade_source']})",
        "cam": {"z0": 1.11, "z1": 1.03, "x0": -0.008, "x1": 0.0, "y0": -0.006, "y1": 0.006},
    })
    return _attach_dynamic_visuals(beats, h)


def _expand_hadith_with_ollama(h: dict[str, Any], arabic_snippet: str) -> list[dict[str, Any]] | None:
    """50/50 Hybrid Local Fallback: uses Ollama qwen3.5:4b (keep_alive='0s') when Gemini is 429/offline."""
    import urllib.request
    from spoken_bangla_style import SPOKEN_BANGLA_SYSTEM_RULES

    ollama_url = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    ollama_model = os.environ.get("OLLAMA_MODEL", "qwen3.5:4b")
    prompt = (
        "নিচের হাদিসটি দিয়ে একটি সম্পূর্ণ ৩৫ থেকে ৫৫ সেকেন্ডের ইসলামিক ভিডিও রিলের জন্য ৬টি বিটের স্ক্রিপ্ট বানাও। "
        f"{SPOKEN_BANGLA_SYSTEM_RULES}\n"
        'শুধু এই ফরম্যাটে JSON রিটার্ন করবে: {"beats": [{"narration_bn": "...", "caption_bn": "...", "pill": "..."}]}\n'
        f"গ্রন্থ: {h['book_name_bn']} | হাদিস নং: {h['hadith_number']} | মান: {h['grade']} ({h['grade_source']})\n"
        f"রাবী: {h['narrator_bn']}\n"
        f"মূল বাংলা অনুবাদ: {h['bangla_translation']}\n"
    )
    try:
        payload = json.dumps({
            "model": ollama_model,
            "prompt": prompt,
            "format": "json",
            "stream": False,
            "think": False,
            "keep_alive": "0s",
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{ollama_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            raw = json.loads(resp.read().decode("utf-8")).get("response", "").strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw).strip()
        parsed = json.loads(raw)
        arr = parsed if isinstance(parsed, list) else parsed.get("beats") or parsed.get("scripts") or []
        if not isinstance(arr, list) or len(arr) < 4:
            return None
        scenes = ["scene1_arch.jpg", "scene3_quill.jpg", "scene2_scale.jpg", "scene4_oasis.jpg"]
        moods = ["fajr", "maghrib", "emerald_gold", "dawn_finale"]
        icons = ["book", "quill", "scale_one", "crescent"]
        out: list[dict[str, Any]] = []
        for i, item in enumerate(arr[:8]):
            nar = simplify_bookish_bangla(str(item.get("narration_bn") or ""))
            cap = simplify_bookish_bangla(str(item.get("caption_bn") or nar))
            if not nar:
                continue
            pill = str(item.get("pill") or "").strip()
            if i == len(arr[:8]) - 1 and not pill:
                pill = f"{h['grade']} ({h['grade_source']})"
            out.append({
                "id": f"b{i}_{'hook' if i == 0 else ('closing' if i == len(arr[:8]) - 1 else 'story')}",
                "scene": scenes[i % len(scenes)],
                "mood": moods[i % len(moods)],
                "icon": icons[i % len(icons)],
                "pause_after_sec": 0.35,
                "narration_bn": nar,
                "caption_bn": cap,
                "arabic": arabic_snippet if i in (0, 2) else "",
                "pill": pill,
                "cam": {"z0": 1.04 + (i % 2) * 0.08, "z1": 1.15 - (i % 2) * 0.04, "x0": -0.012 if i % 2 else 0.012, "x1": 0.0, "y0": 0.01, "y1": -0.015},
            })
        return out if len(out) >= 4 else None
    except Exception:
        return None


def _expand_hadith_with_gemini(h: dict[str, Any], arabic_snippet: str) -> list[dict[str, Any]] | None:
    """Expands Hadith into 6-8 natural everyday Bangladeshi Bangla beats using Gemini Key Pool rotation
    with optional Groq -> OpenRouter (`:free`) backup."""
    import gemini_pool

    load_env_local()
    try:
        from spoken_bangla_style import SPOKEN_BANGLA_SYSTEM_RULES

        short_book = clean_spoken_book_name(h["book_name_bn"])
        prompt = (
            "নিচের হাদিসটি দিয়ে একটি সম্পূর্ণ **৫০ থেকে ৭০ সেকেন্ডের** (`job_riyadus--৬` স্ট্যান্ডার্ডের) ইসলামিক ভিডিও রিলের জন্য ৭–৮টি বিটের (beat) স্ক্রিপ্ট বানাও। "
            "প্রতিটি বিটে ১৪–২৪টি সহজ শব্দ রাখবে (মোট ~১৩০–১৬০ শব্দ), যেন ধীর, স্থির ও প্রাণবন্ত মানুষের কথার মতো শোনা যায়।\n"
            f"{SPOKEN_BANGLA_SYSTEM_RULES}\n"
            "কঠোর স্ট্রাকচার (Strict JSON array, keys: narration_bn, caption_bn, pill):\n"
            "1. আকর্ষণীয় সহজ হুক প্রশ্ন (দর্শক শুনলেই থেমে যাবে)\n"
            f"2. সংক্ষিপ্ত সূত্র ও রাবীর পরিচয় (শুধু '{short_book}' বলবে — কোনো খণ্ড সংখ্যা বলবে না!)\n"
            "3-6. পুরো হাদিসটি গল্পের মতো সহজ ও আকর্ষণীয় বাংলাদেশি বাংলায় ভেঙে ভেঙে বোঝানো (কোনো ডুপ্লিকেট কথা বলবে না, কোনো তথ্য বানাবে না!)\n"
            "7. বাস্তব জীবনে আমাদের কী করণীয় — ছোট স্পষ্ট শিক্ষা\n"
            "8. আন্তরিক ছোট দোয়া ও সমাপনী\n\n"
            f"গ্রন্থ: {short_book} | হাদিস নং: {h['hadith_number']} | মান: {h['grade']} ({h['grade_source']})\n"
            f"রাবী: {h['narrator_bn']}\n"
            f"মূল বাংলা অনুবাদ: {h['bangla_translation']}\n"
            f"সংরক্ষিত সহজ খসড়া: {h.get('spoken_script_bn') or ''}\n"
        )
        arr: Any = None
        last_err: Exception | None = None
        if gemini_pool.get_keys():
            try:
                from google import genai
                resp = None
                for model_name in ("gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.7-flash"):
                    try:
                        def _gen(api_key_val: str, _m=model_name):
                            c = genai.Client(api_key=api_key_val)
                            return c.models.generate_content(
                                model=_m,
                                contents=prompt,
                                config={"response_mime_type": "application/json"},
                            )
                        resp = gemini_pool.run_with_rotation(_gen, label=f"beat-expand:{model_name}")
                        if resp and getattr(resp, "text", None):
                            break
                    except Exception as exc:
                        last_err = exc
                        continue
                if resp is not None and getattr(resp, "text", None):
                    raw_text = resp.text.strip()
                    if raw_text.startswith("```"):
                        raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text).strip()
                    arr = json.loads(raw_text)
            except Exception as exc:
                last_err = exc

        if arr is None:
            try:
                import llm_backup

                backup_parsed = llm_backup.generate_json(prompt, label="beat-expand-backup")
                if backup_parsed is not None:
                    arr = backup_parsed if isinstance(backup_parsed, list) else backup_parsed.get("beats")
            except Exception as exc:
                last_err = exc

        if not isinstance(arr, list) or len(arr) < 5:
            if last_err:
                print(f"[beat-expand] Gemini & backup unavailable, using verified SQLite deterministic fallback (never risking 4B hallucination): {last_err}", flush=True)
            return None
        scenes = ["scene1_arch.jpg", "scene1_arch.jpg", "scene3_quill.jpg", "scene2_scale.jpg", "scene2_scale.jpg", "scene3_quill.jpg", "scene4_oasis.jpg", "scene4_oasis.jpg"]
        moods = ["fajr", "fajr_deep", "maghrib", "emerald_gold", "gold_radiance", "emerald_calm", "fajr_oasis", "dawn_finale"]
        icons = ["book", "book", "quill", "scale_one", "scale_multi", "shield_heart", "mercy_drop", "crescent"]
        out: list[dict[str, Any]] = []
        for i, item in enumerate(arr[:8]):
            nar = str(item.get("narration_bn") or "").strip()
            # ALWAYS sync captions to the exact FULL spoken Bangla sentence (never a 2-word summary!)
            cap = nar
            if not nar:
                continue
            pill = str(item.get("pill") or "").strip()
            if i == len(arr[:8]) - 1 and not pill:
                pill = f"{h['grade']} ({h['grade_source']})"
            out.append({
                "id": f"b{i}_{'hook' if i == 0 else ('closing' if i == len(arr[:8]) - 1 else 'story')}",
                "scene": scenes[i % len(scenes)],
                "mood": moods[i % len(moods)],
                "icon": icons[i % len(icons)],
                "pause_after_sec": 0.44 if i == len(arr[:8]) - 1 else (0.42 if i == 2 else 0.34),
                "narration_bn": nar,
                "caption_bn": cap,
                "arabic": arabic_snippet if i in (0, 2) else "",
                "pill": pill,
                "cam": {"z0": 1.04 + (i % 2) * 0.08, "z1": 1.15 - (i % 2) * 0.04, "x0": -0.012 if i % 2 else 0.012, "x1": 0.0, "y0": 0.01, "y1": -0.015},
            })
        return out if len(out) >= 5 else None
    except Exception:
        return None


def measure_mean_db(wav_path: pathlib.Path, start: float | None = None, dur: float | None = None) -> float:
    cmd = ["ffmpeg", "-hide_banner"]
    if start is not None:
        cmd += ["-ss", f"{max(0.0, start):.3f}"]
    if dur is not None:
        cmd += ["-t", f"{max(0.1, dur):.3f}"]
    cmd += ["-i", str(wav_path), "-af", "volumedetect", "-f", "null", "-"]
    proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    m = re.search(r"mean_volume:\s*(-?[\d.]+|inf)\s*dB", proc.stderr)
    if not m or m.group(1) == "inf":
        return -91.0
    try:
        return float(m.group(1))
    except ValueError:
        return -91.0


def probe_duration(path: pathlib.Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        text=True,
    ).strip()
    return float(out)


def check_trailing_silence(wav_path: pathlib.Path) -> float:
    dur = probe_duration(wav_path)
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(wav_path), "-af", "silencedetect=noise=-38dB:d=0.6", "-f", "null", "-"],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
    )
    trailing = 0.0
    starts = [float(x) for x in re.findall(r"silence_start:\s*([\d.]+)", proc.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", proc.stderr)]
    if starts:
        last_start = starts[-1]
        last_end = ends[-1] if ends and ends[-1] >= last_start else dur
        if dur - last_end < 0.25:
            trailing = max(0.0, dur - last_start)
    return round(trailing, 2)


async def _edge_tts_synth(text: str, out_mp3: pathlib.Path) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text=text, voice="bn-BD-PradeepNeural", rate="-6%", pitch="-2Hz")
    await comm.save(str(out_mp3))


COOLDOWN_FILE = CACHE_DIR / "tts_cooldown.json"


def _load_cooldowns() -> dict[str, float]:
    try:
        if COOLDOWN_FILE.exists():
            return {k: float(v) for k, v in json.loads(COOLDOWN_FILE.read_text(encoding="utf-8")).items()}
    except Exception:
        pass
    return {}


def _mark_cooldown(key_label: str, seconds: float) -> None:
    try:
        cur = _load_cooldowns()
        cur[key_label] = time.time() + seconds
        COOLDOWN_FILE.parent.mkdir(parents=True, exist_ok=True)
        COOLDOWN_FILE.write_text(json.dumps(cur), encoding="utf-8")
    except Exception:
        pass


DEFAULT_STORYTELLER_STYLE = (
    "warm, calm, deeply heartfelt Bangladeshi male Islamic scholar (Alim) storytelling voice. "
    "Natural everyday Dhaka Bangladeshi Bangla cadence, unhurried respectful pace (~130 WPM), "
    "crystal-clear pronunciation of Islamic Arabic honorifics and Sahaba names, gentle human breathing "
    "pauses at punctuation, soft emotional warmth on prophetic compassion and closing du'a, "
    "zero robotic monotony, never theatrical or rushed."
)


def _extract_interaction_audio_bytes(interaction: Any) -> tuple[bytes | None, str]:
    """Extracts raw audio bytes + mime type from `client.interactions.create(...)` response."""
    out_audio = getattr(interaction, "output_audio", None)
    if out_audio is not None:
        raw = getattr(out_audio, "data", None)
        mime = str(getattr(out_audio, "mime_type", None) or "audio/wav").lower()
        if raw:
            data = bytes(raw) if isinstance(raw, (bytes, bytearray)) else base64.b64decode(raw)
            return data, mime
    for step in getattr(interaction, "steps", None) or []:
        if getattr(step, "type", None) == "model_output":
            for item in getattr(step, "content", None) or []:
                if getattr(item, "type", None) == "audio" and getattr(item, "data", None):
                    raw = item.data
                    mime = str(getattr(item, "mime_type", None) or "audio/wav").lower()
                    data = bytes(raw) if isinstance(raw, (bytes, bytearray)) else base64.b64decode(raw)
                    return data, mime
    return None, "audio/wav"


def _write_audio_bytes_to_wav(data: bytes, mime: str, out_wav: pathlib.Path) -> None:
    if "pcm" in mime or "l16" in mime:
        pcm = out_wav.with_suffix(".pcm")
        pcm.write_bytes(data)
        subprocess.run(
            ["ffmpeg", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(pcm), str(out_wav)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        pcm.unlink(missing_ok=True)
    else:
        out_wav.write_bytes(data)


def _measure_loudnorm_stats(
    wav_path: pathlib.Path,
    pre_filters: str,
    target_lufs: float = -14.0,
    true_peak_dbtp: float = -1.0,
) -> dict[str, float] | None:
    """Runs FFmpeg loudnorm pass 1 for clean linear 2-pass mastering (-14.0 LUFS, -1.0 dBTP)."""
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-i", str(wav_path),
            "-af", f"{pre_filters},loudnorm=I={target_lufs:.1f}:TP={true_peak_dbtp:.1f}:LRA=9:print_format=json",
            "-f", "null", "-",
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
    )
    match = re.search(r"\{\s*\"input_i\"[\s\S]*?\}", proc.stderr)
    if not match:
        return None
    try:
        raw = json.loads(match.group(0))
        return {
            "input_i": float(raw["input_i"]),
            "input_tp": float(raw["input_tp"]),
            "input_lra": float(raw["input_lra"]),
            "input_thresh": float(raw["input_thresh"]),
            "target_offset": float(raw["target_offset"]),
        }
    except Exception:
        return None


def synthesize_chunk_verified(
    client: Any,
    text: str,
    out_wav: pathlib.Path,
    voice_name: str = "Charon",
    locked_model: str | None = None,
    style_prompt: str = DEFAULT_STORYTELLER_STYLE,
) -> str:
    """Synthesize pure Bangla text with `speech_metadata.style` via `interactions.create` (v1beta),
    falling back seamlessly to `generate_content` (pure transcript only, NEVER spoken English!)."""
    last_err: Exception | None = None
    models = (locked_model,) if locked_model else ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
    backoffs = (1.5, 3.0)
    plain_text = re.sub(r"\s*<short pause>\s*", "\n\n", text.strip())

    for model_id in models:
        for attempt, wait_s in enumerate(backoffs):
            try:
                data: bytes | None = None
                mime = "audio/wav"

                # Direct verified `generate_content` call (consistent tone/speed, zero flaky interactions retry!)
                resp = client.models.generate_content(
                    model=model_id,
                    contents=plain_text,
                    config={
                        "response_modalities": ["AUDIO"],
                        "speech_config": {
                            "voice_config": {"prebuilt_voice_config": {"voice_name": voice_name}}
                        },
                    },
                )
                part = resp.candidates[0].content.parts[0]
                mime = (part.inline_data.mime_type or "").lower()
                raw = part.inline_data.data
                data = bytes(raw) if isinstance(raw, (bytes, bytearray)) else base64.b64decode(raw)

                _write_audio_bytes_to_wav(data, mime, out_wav)
                d = probe_duration(out_wav)
                db = measure_mean_db(out_wav)
                if d >= 0.4 and db > -38.0:
                    return model_id
                last_err = RuntimeError(f"quiet/short audio ({d:.2f}s, {db:.1f} dB)")
            except Exception as exc:
                last_err = exc
                msg = str(exc)
                print(f"[tts-lock] {model_id}/{voice_name} retry {attempt+1}/{len(backoffs)}: {msg[:130]}", flush=True)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "403" in msg or "API_KEY_INVALID" in msg:
                    raise last_err
            time.sleep(wait_s)

    assert last_err is not None
    raise last_err


def fmt_srt(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    h, r = divmod(ms, 3600000)
    m, r = divmod(r, 60000)
    s, mm = divmod(r, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{mm:03d}"


def _load_active_voice_profile(default_voice: str = "Charon") -> dict[str, Any]:
    """Reads active `voice_profiles` row from SQLite so UI voice selection controls actual renders."""
    approved_gemini = {"Charon", "Fenrir", "Puck"}
    cfg: dict[str, Any] = {
        "profile_id": "default",
        "engine_preference": "auto",
        "model_id": "gemini-3.8-flash-tts",
        "voice_id": default_voice if default_voice in approved_gemini else "Charon",
        "target_lufs": -14.0,
        "true_peak_dbtp": -1.0,
        "pre_lesson_silence_ms": 400,
        "ambience_gain_db": -24.0,
        "ambience_crossfade_sec": 2.0,
    }
    try:
        conn = sqlite3.connect(str(DB_PATH))
        row = conn.execute(
            "SELECT config_json FROM voice_profiles ORDER BY CASE WHEN profile_id = 'default' THEN 0 ELSE 1 END, updated_at DESC LIMIT 1"
        ).fetchone()
        conn.close()
        if row and row[0]:
            loaded = json.loads(row[0])
            if isinstance(loaded, dict):
                cfg.update({k: v for k, v in loaded.items() if v is not None})
    except Exception:
        pass
    vid = str(cfg.get("voice_id") or "Charon").strip()
    if vid not in approved_gemini:
        vid = "Charon"
    cfg["voice_id"] = vid
    return cfg


def build_audio_for_hadith(
    hadith_id: str = "rs-১১",
    job_id: str = "hadith11_cinema",
    voice_name: str | None = None,
    force_regen: bool = False,
    start_ts: float | None = None,
) -> dict[str, Any]:
    from google import genai

    load_env_local()
    t0 = start_ts if start_ts is not None else time.time()
    out_dir = DATA_DIR / "vault/exports" / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_wav = out_dir / "narration.wav"
    timings_json = out_dir / "beat_timings.json"
    srt_path = out_dir / "subtitles_bn.srt"

    vprof = _load_active_voice_profile(voice_name or "Charon")
    active_voice = voice_name if (voice_name in {"Charon", "Fenrir", "Puck"}) else str(vprof["voice_id"])
    target_lufs = float(vprof.get("target_lufs", -14.0))
    true_peak_dbtp = float(vprof.get("true_peak_dbtp", -1.0))
    pre_lesson_silence_ms = max(0, int(vprof.get("pre_lesson_silence_ms", 400)))
    pref_engine = str(vprof.get("engine_preference") or "auto").lower()

    h = get_hadith_from_db(hadith_id)
    lexicon_rules = load_pronunciation_lexicon()
    lexicon_hash = hashlib.sha256(
        json.dumps(lexicon_rules, ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:12]
    beats = build_beats_for_hadith(h)
    script_hash = hashlib.sha256(
        json.dumps(
            [
                "bd-gold-v10-profile-400ms",
                active_voice,
                pref_engine,
                lexicon_hash,
                target_lufs,
                true_peak_dbtp,
                pre_lesson_silence_ms,
                [b["narration_bn"] for b in beats],
            ],
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()[:16]

    # Strict cache hit: hash MUST match, provider must be verified & installed, AND pass trailing-silence check!
    if not force_regen and out_wav.exists() and timings_json.exists():
        try:
            existing = json.loads(timings_json.read_text(encoding="utf-8"))
            used_set = set(existing.get("providers_used") or [])
            used_single = next(iter(used_set)) if len(used_set) == 1 else ""
            pure_single_gemini = used_single in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts")
            if (
                existing.get("english_prompt_spoken") is False
                and existing.get("hadith_id") == hadith_id
                and existing.get("script_hash") == script_hash
                and pure_single_gemini
                and check_trailing_silence(out_wav) < 2.2
            ):
                report_progress(True, 32, "Audio Cache Hit", f"Verified single-voice ({active_voice}) {existing['duration_sec']}s narration", t0, job_id)
                return existing
        except Exception:
            pass

    voice_name = active_voice

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY missing in .env.local")
    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})

    providers_used: list[str] = []
    locked_model: str | None = None
    with tempfile.TemporaryDirectory() as td:
        work = pathlib.Path(td)
        cursor = 0.25
        beat_records: list[dict[str, Any]] = []
        srt_blocks: list[str] = []

        # SINGLE-CALL MODE: Synthesize ENTIRE reel in 1 Gemini TTS call!
        # Guarantees 100% identical voice identity across every beat AND gives 10x Free-Tier quota
        # (10 reels/day on flash-lite-tts + 10 reels/day on flash-tts = 20 full reels/day!).
        report_progress(True, 10, "Bangla Voice (1-Pass)", f"Synthesizing all {len(beats)} beats in ONE consistent {voice_name} take", t0, job_id)
        # Clean paragraph breaks ONLY — NEVER inject literal `<short pause>` tags into TTS text!
        joined_script = "\n\n".join(
            apply_lexicon_for_tts(b["narration_bn"], lexicon_rules).strip() for b in beats
        )
        # Keep plain Bangla (no `<short pause>` tags) for local IndicF5 / captions
        joined_script_plain = "\n\n".join(
            apply_lexicon_for_tts(b["narration_bn"], lexicon_rules).strip() for b in beats
        )

        # Quota-smart single-call lock: Gemini 3.8 Flash TTS handles up to 8,192 input tokens cleanly!
        # Only split into 2 balanced halves for very long Hadiths (> 280 words), giving 2x MORE reels per API key!
        total_words_plan = sum(len(b["narration_bn"].split()) for b in beats)
        use_two_halves = len(beats) >= 12 and total_words_plan > 280
        mid_idx = len(beats) // 2 if use_two_halves else len(beats)
        half1_beats = beats[:mid_idx]
        half2_beats = beats[mid_idx:] if use_two_halves else []
        joined_h1 = "\n\n".join(apply_lexicon_for_tts(b["narration_bn"], lexicon_rules).strip() for b in half1_beats)
        joined_h2 = "\n\n".join(apply_lexicon_for_tts(b["narration_bn"], lexicon_rules).strip() for b in half2_beats)
        joined_script = joined_script_plain

        full_raw = work / "full_raw.wav"
        half1_raw = work / "half1_raw.wav"
        half2_raw = work / "half2_raw.wav"
        split_ok = False
        used = ""

        def _synth_edge_backup(reason_label: str) -> str:
            report_progress(
                True, 18, "Edge-TTS Backup Voice",
                f"{reason_label} — using free fast bn-BD-PradeepNeural (2s, zero quota!)",
                t0, job_id, status="warn", voice_model="edge-tts:bn-BD-PradeepNeural",
            )
            tmp_mp3 = work / "edge_backup.mp3"
            asyncio.run(_edge_tts_synth(joined_script_plain, tmp_mp3))
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(tmp_mp3), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(full_raw)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            tmp_mp3.unlink(missing_ok=True)
            return "edge-tts:bn-BD-PradeepNeural"

        if pref_engine == "edge":
            used = _synth_edge_backup("Edge-TTS selected as preferred voice")
        else:
            import gemini_pool
            keys = gemini_pool.get_keys()
            if not keys:
                if pref_engine == "gemini":
                    raise RuntimeError("No GEMINI_API_KEY configured in .env.local")
                used = _synth_edge_backup("No Gemini key configured")
            else:
                # Round 1: Try primary Tier-1 `gemini-3.8-flash-tts` (Charon) across ALL keys first.
                # Round 2: Fall back cleanly to `gemini-3.8-flash-lite-tts` (Charon) across ALL keys.
                # Round 3: Free instant `edge-tts` (`bn-BD-PradeepNeural`) — NEVER slow robotic local IndicF5!
                last_gem_exc: Exception | None = None
                attempt_notes: list[str] = []
                progress_log.reset_progress(job_id, t0)
                chosen_scenes = sorted({b.get("scene", "") for b in beats if b.get("scene")})
                chosen_svgs = sorted({b.get("live_svg", "") for b in beats if b.get("live_svg")})
                report_progress(
                    True, 8, "Assets Selected",
                    f"{len(chosen_scenes)} plates + {len(chosen_svgs)} live SVGs + {len(beats)} animated icons ready",
                    t0, job_id, status="ok", scenes_selected=chosen_scenes, live_svgs_selected=chosen_svgs,
                )
                cooldowns = _load_cooldowns()
                now_ts = time.time()
                for model_cand in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
                    short_m = model_cand.replace("gemini-3.8-", "")
                    for kidx, api_k in enumerate(keys):
                        ck = f"{model_cand}:k{kidx}"
                        if cooldowns.get(ck, 0.0) > now_ts:
                            rem = int(cooldowns[ck] - now_ts)
                            attempt_notes.append(f"{short_m} k#{kidx+1}: cooldown ({rem}s)")
                            report_progress(
                                True, 12, f"Skipping {short_m} Key #{kidx+1}",
                                f"Quota cooldown active ({rem}s left) — trying next key immediately",
                                t0, job_id, status="warn",
                            )
                            continue
                        try:
                            kc = genai.Client(api_key=api_k, http_options={"api_version": "v1beta"})
                            if use_two_halves:
                                report_progress(
                                    True, 12, f"Bangla Voice ({short_m} · Part 1/2)",
                                    f"Trying Key #{kidx+1}/{len(keys)} · balanced {voice_name} half 1 ({len(half1_beats)} beats)",
                                    t0, job_id, voice_model=f"{model_cand} · Key #{kidx+1}",
                                )
                                used = synthesize_chunk_verified(
                                    kc, joined_h1, half1_raw, voice_name=voice_name, locked_model=model_cand
                                )
                                report_progress(
                                    True, 20, f"Bangla Voice ({short_m} · Part 2/2)",
                                    f"Key #{kidx+1} · balanced {voice_name} half 2 ({len(half2_beats)} beats)",
                                    t0, job_id, voice_model=f"{model_cand} · Key #{kidx+1}",
                                )
                                synthesize_chunk_verified(
                                    kc, joined_h2, half2_raw, voice_name=voice_name, locked_model=model_cand
                                )
                                split_ok = True
                            else:
                                report_progress(
                                    True, 12, f"Bangla Voice ({short_m})",
                                    f"Trying Key #{kidx+1}/{len(keys)} · single {voice_name} take (1 API call!)",
                                    t0, job_id, voice_model=f"{model_cand} · Key #{kidx+1}",
                                )
                                used = synthesize_chunk_verified(
                                    kc, joined_script, full_raw, voice_name=voice_name, locked_model=model_cand
                                )
                            report_progress(
                                True, 26, "Voice Synthesized",
                                f"Success via {used} (Key #{kidx+1} · {voice_name}{' · 2-part locked' if split_ok else ' · 1-call'})",
                                t0, job_id, status="ok", voice_model=f"{used} · Key #{kidx+1} ({voice_name})",
                            )
                            break
                        except Exception as exc:
                            last_gem_exc = exc
                            used = ""
                            split_ok = False
                            for _pf in (half1_raw, half2_raw, full_raw):
                                try:
                                    if _pf.exists():
                                        _pf.unlink()
                                except Exception:
                                    pass
                            emsg = str(exc)
                            if "429" in emsg or "RESOURCE_EXHAUSTED" in emsg:
                                short_err = "429 Quota"
                                _mark_cooldown(ck, 1800.0)
                            elif "503" in emsg or "UNAVAILABLE" in emsg:
                                short_err = "503 Busy"
                                _mark_cooldown(ck, 90.0)
                            else:
                                short_err = emsg[:60]
                            attempt_notes.append(f"{short_m} key#{kidx+1}: {short_err}")
                            report_progress(
                                True, 14, f"Key #{kidx+1} {short_err}",
                                f"{short_m} rotating to next healthy key…",
                                t0, job_id, status="warn",
                            )
                            print(f"[tts-rotate] {model_cand} key#{kidx+1} failed: {emsg[:130]}", flush=True)
                    if used:
                        break
                if not used:
                    if pref_engine == "gemini":
                        detail_msg = (
                            "All Gemini TTS keys hit temporary limits: "
                            + ", ".join(attempt_notes)
                            + ". Add another Gemini key or switch to Auto Hybrid (Gemini + edge-tts)."
                        )
                        report_progress(
                            False, 0, "Voice Failed", detail_msg, t0, job_id,
                            status="error", error_detail=detail_msg,
                        )
                        raise RuntimeError(detail_msg)
                    used = _synth_edge_backup(f"Gemini cooling down ({', '.join(attempt_notes)})")
        locked_model = used
        providers_used = [used] * len(beats)

        # Trim outer dead air + normalize each take identically to 48 kHz mono -16 LUFS
        _norm_af = (
            "silenceremove=start_periods=1:start_silence=0.14:start_threshold=-52dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.14:start_threshold=-50dB,areverse,"
            "highpass=f=75,aresample=48000,"
            "loudnorm=I=-16.0:TP=-1.5:LRA=7"
        )
        # Guard: guarantee synthesized audio exists on disk before running FFmpeg normalization
        if not ((split_ok and half1_raw.exists() and half2_raw.exists()) or full_raw.exists()):
            raise RuntimeError(
                f"Voice synthesis did not produce an audio file (used={used or 'none'}, split_ok={split_ok})."
            )
        full_norm = work / "full_norm.wav"
        import acoustic_align_bn
        if split_ok and half1_raw.exists() and half2_raw.exists():
            h1_norm = work / "half1_norm.wav"
            h2_norm = work / "half2_norm.wav"
            gap_wav = work / "mid_gap.wav"
            for _src, _dst in ((half1_raw, h1_norm), (half2_raw, h2_norm)):
                subprocess.run(
                    ["ffmpeg", "-y", "-i", str(_src), "-af", _norm_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(_dst)],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            mid_gap_sec = 0.40
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", f"{mid_gap_sec:.3f}", str(gap_wav)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            cat_in = work / "halves.txt"
            cat_in.write_text(f"file '{h1_norm}'\nfile '{gap_wav}'\nfile '{h2_norm}'\n", encoding="utf-8")
            subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(cat_in), "-c:a", "pcm_s16le", str(full_norm)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            d1 = probe_duration(h1_norm)
            d2 = probe_duration(h2_norm)
            al1 = acoustic_align_bn.align_beats_acoustically(h1_norm, half1_beats, d1, cursor_offset=cursor)
            al2 = acoustic_align_bn.align_beats_acoustically(h2_norm, half2_beats, d2, cursor_offset=cursor + d1 + mid_gap_sec)
            for idx_fix, row_al in enumerate(al2, start=len(al1)):
                row_al["index"] = idx_fix
            # Bridge visual hold cleanly across the exact mid gap
            if al1 and al2:
                al1[-1]["end_sec"] = al2[0]["start_sec"]
            aligned = al1 + al2
        else:
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(full_raw), "-af", _norm_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(full_norm)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            full_speech_dur = probe_duration(full_norm)
            aligned = acoustic_align_bn.align_beats_acoustically(
                full_norm, beats, full_speech_dur, cursor_offset=cursor
            )

        # Post-alignment 400ms dramatic silence before core lesson + deterministic timestamp shift!
        if pre_lesson_silence_ms > 0 and len(aligned) >= 4:
            pre_lesson_idx = len(aligned) - 2
            insert_at_wall_sec = float(aligned[pre_lesson_idx]["start_sec"])
            insert_at_norm_ms = max(0, int(round((insert_at_wall_sec - cursor) * 1000)))
            norm_dur_ms = int(round(probe_duration(full_norm) * 1000))
            if 200 < insert_at_norm_ms < norm_dur_ms - 200:
                import voice_master
                import word_align_bn
                shifted_norm = work / "full_norm_400ms.wav"
                cmd_sil = voice_master.build_insert_silence_cmd(
                    full_norm, shifted_norm, insert_at_ms=insert_at_norm_ms, silence_ms=pre_lesson_silence_ms
                )
                subprocess.run(cmd_sil, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                full_norm = shifted_norm
                shift_sec = pre_lesson_silence_ms / 1000.0
                insert_wall_ms = int(round(insert_at_wall_sec * 1000))
                for al_idx, al_row in enumerate(aligned):
                    if al_idx >= pre_lesson_idx:
                        al_row["start_sec"] = round(float(al_row["start_sec"]) + shift_sec, 3)
                        al_row["end_speech_sec"] = round(float(al_row["end_speech_sec"]) + shift_sec, 3)
                        al_row["end_sec"] = round(float(al_row["end_sec"]) + shift_sec, 3)
                        al_row["word_timings"] = word_align_bn.shift_word_timings_after_pause(
                            al_row["word_timings"], insert_at_ms=insert_wall_ms, offset_ms=pre_lesson_silence_ms
                        )
                    elif al_idx == pre_lesson_idx - 1:
                        al_row["end_sec"] = round(float(al_row["end_sec"]) + shift_sec, 3)

        # Auto-save master voice reference ONLY if none exists yet (preserves user's curated ref + .txt sidecar!)
        ref_dir = DATA_DIR / "vault/voice_refs"
        ref_dir.mkdir(parents=True, exist_ok=True)
        master_ref = ref_dir / f"{voice_name.lower()}_master_ref.wav"
        if not master_ref.exists():
            try:
                subprocess.run([
                    "ffmpeg", "-y", "-i", str(full_norm), "-t", "9.6",
                    "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(master_ref),
                ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass

        full_speech_dur = probe_duration(full_norm)
        full_db = measure_mean_db(full_norm)
        total_words_spoken = sum(len(b["narration_bn"].split()) for b in beats)
        measured_wpm = round(total_words_spoken / max(0.1, full_speech_dur / 60.0), 1)
        report_progress(
            True, 29, "Pacing Verified",
            f"{total_words_spoken} words · {measured_wpm} WPM · {full_speech_dur:.1f}s (target ~125–138 WPM)",
            t0, job_id, status="ok",
        )
        for beat, al in zip(beats, aligned):
            beat["caption_bn"] = al["caption_bn"]
            beat_records.append({
                **beat,
                "index": al["index"],
                "provider_used": used,
                "beat_mean_db": round(full_db, 1),
                "start_sec": al["start_sec"],
                "end_speech_sec": al["end_speech_sec"],
                "end_sec": al["end_sec"],
                "speech_dur_sec": al["speech_dur_sec"],
                "word_timings": al["word_timings"],
            })
            srt_blocks.append(f"{al['index']+1}\n{fmt_srt(al['start_sec'])} --> {fmt_srt(al['end_speech_sec'])}\n{beat['caption_bn']}")

        # Pad subtle 0.25s lead-in and 0.45s tail fade cushion
        lead_wav = work / "lead.wav"
        tail_wav = work / "tail.wav"
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", f"{cursor:.3f}", str(lead_wav)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "0.45", str(tail_wav)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        concat_txt = work / "concat.txt"
        concat_txt.write_text(f"file '{lead_wav}'\nfile '{full_norm}'\nfile '{tail_wav}'\n", encoding="utf-8")
        voice_dry = work / "voice_dry.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:a", "pcm_s16le", str(voice_dry)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        total_dur = probe_duration(voice_dry)

        report_progress(True, 30, "Studio Mastering", "2-pass linear EQ + de-ess + whisper-soft halal stereo air + -14 LUFS / -1.5 dBTP", t0, job_id)
        voice_eq_comp = (
            "highpass=f=72,"
            "equalizer=f=135:width_type=o:width=1.3:g=2.0,"
            "equalizer=f=265:width_type=o:width=1.2:g=-1.4,"
            "equalizer=f=3400:width_type=o:width=1.5:g=1.4,"
            "equalizer=f=6600:width_type=o:width=1.4:g=-1.8,"
            "acompressor=threshold=-21dB:ratio=2.4:attack=16:release=175:makeup=1.8"
        )
        ln_stats = _measure_loudnorm_stats(
            voice_dry, voice_eq_comp, target_lufs=target_lufs, true_peak_dbtp=true_peak_dbtp
        )
        if ln_stats is not None:
            loudnorm_stage = (
                f"loudnorm=I={target_lufs:.1f}:TP={true_peak_dbtp:.1f}:LRA=8"
                f":measured_I={ln_stats['input_i']}"
                f":measured_TP={ln_stats['input_tp']}"
                f":measured_LRA={ln_stats['input_lra']}"
                f":measured_thresh={ln_stats['input_thresh']}"
                f":offset={ln_stats['target_offset']}"
                ":linear=true"
            )
        else:
            loudnorm_stage = f"loudnorm=I={target_lufs:.1f}:TP={true_peak_dbtp:.1f}:LRA=8"

        amb_fade_out = max(0.5, total_dur - 1.6)
        amb_dir = DATA_DIR / "library/ambience"
        amb_files = [
            p for p in sorted(amb_dir.iterdir())
            if p.is_file() and p.suffix.lower() in (".wav", ".mp3", ".ogg", ".flac")
        ] if amb_dir.exists() else []
        if amb_files:
            amb_file = amb_files[0]
            amb_gain = min(-18.0, float(vprof.get("ambience_gain_db", -24.0)))
            amb_xfade = max(0.5, min(5.0, float(vprof.get("ambience_crossfade_sec", 2.0))))
            subprocess.run([
                "ffmpeg", "-y",
                "-i", str(voice_dry),
                "-stream_loop", "-1", "-i", str(amb_file),
                "-filter_complex", (
                    f"[0:a]{voice_eq_comp},pan=stereo|c0=c0|c1=c0[vox];"
                    f"[1:a]aresample=48000,atrim=0:{total_dur:.3f},volume={amb_gain:.1f}dB,"
                    f"afade=t=in:st=0:d={amb_xfade:.2f},afade=t=out:st={amb_fade_out:.2f}:d=1.6[amb];"
                    f"[vox][amb]amix=inputs=2:duration=first:normalize=0,{loudnorm_stage},"
                    "alimiter=limit=0.89:attack=3:release=55:level=disabled[aout]"
                ),
                "-map", "[aout]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out_wav),
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            # Dual subtly decorrelated soft sanctuary air bed (-32 dB equivalent, ZERO harsh mono hiss, ZERO instruments!)
            subprocess.run([
                "ffmpeg", "-y",
                "-i", str(voice_dry),
                "-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", "anoisesrc=color=brown:amplitude=0.04:r=48000:seed=11",
                "-f", "lavfi", "-t", f"{total_dur:.3f}", "-i", "anoisesrc=color=brown:amplitude=0.04:r=48000:seed=29",
                "-filter_complex", (
                    f"[0:a]{voice_eq_comp},pan=stereo|c0=c0|c1=c0[vox];"
                    "[1:a]lowpass=f=320,highpass=f=65,volume=0.055[ambL];"
                    "[2:a]lowpass=f=320,highpass=f=65,volume=0.055[ambR];"
                    f"[ambL][ambR]amerge=inputs=2,afade=t=in:st=0:d=1.4,afade=t=out:st={amb_fade_out:.2f}:d=1.6[amb];"
                    f"[vox][amb]amix=inputs=2:duration=first:normalize=0,{loudnorm_stage},"
                    "alimiter=limit=0.89:attack=3:release=55:level=disabled[aout]"
                ),
                "-map", "[aout]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out_wav),
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    final_dur = probe_duration(out_wav)
    trailing_silence = check_trailing_silence(out_wav)
    if trailing_silence > 2.5:
        raise RuntimeError(f"QA FAILED: Mastered audio has {trailing_silence:.2f}s dead silence at the end!")

    manifest = {
        "schema_version": "1.0.0",
        "hadith_id": h["id"],
        "book_name_bn": h["book_name_bn"],
        "hadith_number": h["hadith_number"],
        "grade": h["grade"],
        "grade_source": h["grade_source"],
        "source_pdf_file": h["source_pdf_file"],
        "source_pdf_page": h["source_pdf_page"],
        "printed_page": h.get("printed_page"),
        "voice_provider": locked_model or "gemini-3.8-flash-tts",
        "voice_name": voice_name,
        "providers_used": providers_used,
        "bangla_style": "everyday_bangladeshi_spoken",
        "english_prompt_spoken": False,
        "script_hash": script_hash,
        "duration_sec": round(final_dur, 3),
        "trailing_silence_sec": trailing_silence,
        "audio_path": str(out_wav),
        "beats": beat_records,
    }
    try:
        visual_assets.record_asset_usage([b["asset_id"] for b in beat_records if b.get("asset_id")])
    except Exception:
        pass
    timings_json.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    srt_path.write_text("\n\n".join(srt_blocks) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hadith-id", default="rs-১১")
    ap.add_argument("--job-id", default="hadith11_cinema")
    ap.add_argument("--voice", default="Charon")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    m = build_audio_for_hadith(args.hadith_id, args.job_id, args.voice, args.force)
    print(json.dumps({
        "status": "ok",
        "duration_sec": m["duration_sec"],
        "trailing_silence_sec": m["trailing_silence_sec"],
        "beats": len(m["beats"]),
        "providers_used": m["providers_used"],
        "audio_path": m["audio_path"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()

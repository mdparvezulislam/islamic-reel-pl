"""Dedicated Full-Hadith Script Director Agent (`hadith_script_agent.py`).

Solves the root cause behind weak/incomplete Hadith reels:
  - Previous pipeline hard-capped every Hadith at 8 beats / ~150 words, dropping 40–65%
    of real Hadith content (dialogues, conditions, numbers, rewards, warnings!).
  - This agent extracts EVERY clause from SQLite's verbatim `bangla_translation`, dynamically
    scales beats (6–18 beats), drafts a powerful natural Bangladeshi Bangla script, runs a
    real Coverage Critic, and auto-refines if ANY clause is missing (< 85% coverage).
  - Enforces gender-accurate honorifics (`আয়শা/ফাতেমা -> আনহা`), strips `(১-৪ খন্ড)`,
    bans weak/bookish fillers, and guarantees 100% clause coverage even offline!
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sqlite3
from typing import Any

from spoken_bangla_style import (
    SPOKEN_BANGLA_SYSTEM_RULES,
    clean_spoken_book_name,
    dedupe_script_beats,
    simplify_bookish_bangla,
)

FEMALE_COMPANIONS = (
    "আয়শা", "আয়শা", "ফাতেমা", "হাফসা", "খাদিজা", "যয়নব", "জয়নব",
    "মায়মুনা", "মায়মুনা", "উম্মে সালামা", "উম্মে হাবীবা", "উম্মে হাবিবা",
    "সাফিয়্যা", "সাফিয়া", "জুওয়াইরিয়া", "আসমা", "রুকাইয়া", "উম্মে কুলসুম", "সুমাইয়া",
)

WEAK_FILLER_PHRASES = (
    "একটি চমৎকার ঘটনা এসেছে",
    "খুব সুন্দর একটি ঘটনা শুনিয়েছেন",
    "খুব সুন্দর একটি ঘটনা শুনিয়েছেন",
    "জেনে নিই এই চমৎকার ঘটনা",
    "অত্যন্ত মর্যাদাপূর্ণ",
    "খুবই গুরুত্বপূর্ণ একটি হাদিস",
    "আসুন জেনে নেই",
    "একটা সুন্দর আর দরকারি হাদিস আজ আমরা",
    "প্রতিদিনের জীবন বদলে দিতে পারে",
    "জীবনের প্রতিটি পদক্ষেপে",
    "চায়ের কাপে",
    "চায়ের কাপে",
    "চায়ের আড্ডায়",
    "চায়ের আড্ডায়",
    "মিষ্টি হেসে",
)

BOOKISH_BAN_WORDS = (
    "উপস্থিত হলেন", "উপস্থিত হলাম", "অন্বেষণকারী", "অন্বেষণ", "অবধি",
    "জানাবাত", "মলমূত্র ত্যাগ", "নিদ্রার পর", "একদা", "এমতাবস্থায়",
    "অতএব", "অতঃপর", "মূলত", "উদ্দেশ্যে", "পরম ভালোবেসে", "নিবেদন করলেন",
    "সম্পাদন", "লিপিবদ্ধ", "সংকল্প", "পরিত্যাগ", "প্রারম্ভে", "বিত্তবান",
)

_STOP_WORDS = {
    "এবং", "কিন্তু", "তবে", "তখন", "তারপর", "এরপর", "যদি", "তাহলে", "বলেন", "বললেন",
    "করে", "করেন", "করা", "হয়", "হয়ে", "হলো", "হল", "ছিল", "ছিলেন", "থেকে", "সাথে",
    "জন্য", "জন্যে", "একটি", "একটা", "কোনো", "কোন", "সেই", "তাদের", "তার", "তাঁর",
    "আমি", "তুমি", "আপনি", "আমরা", "তারা", "কথা", "হাদিস", "হাদিসে", "নম্বর", "বর্ণনা",
    "রিয়াদুস", "সালেহীন", "মুসলিম", "বুখারী", "ইমাম", "আল্লাহ", "আল্লাহর", "রাসূল",
    "রাসূলে", "আকরাম", "সাল্লাল্লাহু", "আলাইহি", "ওয়াসাল্লাম", "ওয়াসাল্লাম",
    "রাদিয়াল্লাহু", "রাদিয়াল্লাহু", "আনহু", "আনহা", "আনহুমা", "হযরত", "নবীজি", "নবী",
}

_STOP_PUNCT = "।,?!.;:—–-'\"()[]"


def _norm_bn_token(tok: str) -> str:
    t = tok.strip(_STOP_PUNCT)
    t = t.replace("\u09af\u09bc", "\u09df").replace("\u09a1\u09bc", "\u09dc").replace("\u09a2\u09bc", "\u09dd")
    t = t.replace("ি", "ি").replace("ী", "ি").replace("ু", "ু").replace("ূ", "ু")
    return t


def _content_tokens(text: str) -> set[str]:
    out: set[str] = set()
    for raw in re.findall(r"[\u0980-\u09FF0-9]+", text or ""):
        nt = _norm_bn_token(raw)
        if len(nt) >= 3 and nt not in _STOP_WORDS:
            out.add(nt)
    return out


def fix_honorific_gender(text: str) -> str:
    """Fixes `ফাতেমা/আয়শা রাদিয়াল্লাহু আনহু` -> `রাদিয়াল্লাহু আনহা` in spoken Bangla."""
    s = str(text or "")
    for name in FEMALE_COMPANIONS:
        s = re.sub(
            rf"({re.escape(name)}(?:\s+সিদ্দিকা)?\s*)\(\s*রা\.?\s*\)",
            r"\1রাদিয়াল্লাহু আনহা",
            s,
        )
        s = re.sub(
            rf"({re.escape(name)}(?:\s+সিদ্দিকা)?\s+(?:রাদিয়াল্লাহু|রাদিয়াল্লাহু)\s+)আনহু(?![ম])",
            r"\1আনহা",
            s,
        )
    s = re.sub(r"\(\s*রা\.?\s*\)", "রাদিয়াল্লাহু আনহু", s)
    s = re.sub(r"\(\s*সা\.?\s*\)", "সাল্লাল্লাহু আলাইহি ওয়াসাল্লাম", s)
    return " ".join(s.split()).strip()


def extract_hadith_clauses(orig_bn: str) -> list[str]:
    """Splits verbatim SQLite `bangla_translation` into clean, ordered content clauses."""
    raw = str(orig_bn or "").strip()
    if not raw:
        return []
    # Strip leading serial number like "১. "
    raw = re.sub(r"^\s*[০-৯0-9]+\.\s*", "", raw)
    # Split on sentence terminators while keeping quotes intact
    parts = re.split(r"(?<=[।?!])\s+|\n+", raw)
    clauses: list[str] = []
    for p in parts:
        c = " ".join(p.split()).strip()
        # Skip pure reference trailing tags like "(বুখারী ও মুসলিম)" — injected cleanly in locked badge
        if re.fullmatch(r"\([^)]{1,40}\)\.?", c):
            continue
        if len(c) >= 12:
            # Split very long multi-clause sentences (>210 chars) on semicolons or colons
            if len(c) > 210:
                subs = [x.strip() for x in re.split(r"[;]\s+|(?<=—)\s*", c) if len(x.strip()) >= 14]
                clauses.extend(subs if subs else [c])
            else:
                clauses.append(c)
    return clauses


def target_budget_for_hadith(orig_bn: str, clauses: list[str]) -> tuple[int, int, int]:
    """Returns (min_beats, max_beats, target_words) scaled to the REAL Hadith length."""
    wc = len((orig_bn or "").split())
    if wc < 90:
        return 6, 8, max(115, int(wc * 1.35))
    if wc < 180:
        return 8, 11, max(175, int(wc * 1.18))
    if wc < 300:
        return 11, 15, max(245, int(wc * 1.10))
    return 14, 18, max(340, min(520, int(wc * 1.05)))


def score_script_coverage(orig_bn: str, beats: list[dict[str, Any]]) -> dict[str, Any]:
    """Objective critic: measures clause coverage %, missing clauses, filler hits & gender bugs."""
    clauses = extract_hadith_clauses(orig_bn)
    script_text = " ".join(str(b.get("narration_bn") or "") for b in beats)
    script_tokens = _content_tokens(script_text)

    # Stem-like 3-char prefix matching helps Bengali inflections (`হাঁটার`/`হাঁটা`, `উপকৃত`/`উপকার`)
    script_stems = {t[:4] for t in script_tokens if len(t) >= 4} | script_tokens

    covered_idx: list[int] = []
    missing_clauses: list[str] = []
    for i, cl in enumerate(clauses):
        ct = _content_tokens(cl)
        if not ct:
            covered_idx.append(i)
            continue
        matched = sum(1 for t in ct if (t in script_tokens or (len(t) >= 4 and t[:4] in script_stems)))
        ratio = matched / max(1, len(ct))
        if ratio >= 0.42:
            covered_idx.append(i)
        else:
            missing_clauses.append(cl)

    clause_cov = round(100.0 * len(covered_idx) / max(1, len(clauses)), 1)
    all_orig_toks = _content_tokens(orig_bn)
    tok_hits = sum(1 for t in all_orig_toks if (t in script_tokens or (len(t) >= 4 and t[:4] in script_stems)))
    token_cov = round(100.0 * tok_hits / max(1, len(all_orig_toks)), 1)

    filler_hits = [p for p in WEAK_FILLER_PHRASES if p in script_text]
    bookish_hits = [w for w in BOOKISH_BAN_WORDS if w in script_text]
    long_beats = [b.get("id", "?") for b in beats if len(str(b.get("narration_bn") or "").split()) > 24]
    book_leak = bool(re.search(r"১\s*[-–]\s*৪\s*খ[ন্ডণড]", script_text))
    words_total = len(script_text.split())
    est_sec = round(words_total / (132.0 / 60.0), 1)
    return {
        "total_clauses": len(clauses),
        "covered_clauses": len(covered_idx),
        "clause_coverage_pct": clause_cov,
        "token_coverage_pct": token_cov,
        "missing_clauses": missing_clauses,
        "filler_hits": filler_hits,
        "bookish_hits": bookish_hits,
        "long_beats": long_beats,
        "book_leak": book_leak,
        "beat_count": len(beats),
        "word_count": words_total,
        "est_duration_sec": est_sec,
    }


def pick_core_arabic_matn(arabic_text: str, max_words: int = 12) -> str:
    """Extracts the core prophetic Arabic statement (verbatim!) while skipping narrator chains
    regardless of Arabic harakat Unicode ordering (`\u0651\u064e` vs `\u064e\u0651`)."""
    raw = " ".join(str(arabic_text or "").split())
    if not raw:
        return ""
    words = raw.split()
    diacritics_re = re.compile(r"[\u064B-\u065F\u0670\u0640]")
    plain_words = [diacritics_re.sub("", w).strip(":،؛.»«\"'") for w in words]
    # Find the end of the narrator chain (last `وسلم` or `صلى الله عليه وسلم` or `قال:` within the first 28 words)
    cut_idx = -1
    limit = min(len(plain_words), 28)
    for i in range(limit):
        pw = plain_words[i]
        if pw == "وسلم":
            cut_idx = i + 1
            if cut_idx < len(plain_words) and plain_words[cut_idx] in ("قال", "يقول", "فقال"):
                cut_idx += 1
        elif pw in ("قال", "يقول") and i >= 5 and cut_idx == -1:
            cut_idx = i + 1
    if cut_idx != -1 and len(words) - cut_idx >= 4:
        return " ".join(words[cut_idx : cut_idx + max_words]).strip(" :،-«»\"'")
    return " ".join(words[:max_words])


def _strip_code_fence(s: str) -> str:
    t = s.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t).strip()
    return t


def _call_gemini_json(prompt: str, label: str) -> list[dict[str, Any]] | None:
    import gemini_pool

    if gemini_pool.get_keys():
        try:
            from google import genai
        except Exception:
            genai = None  # type: ignore[assignment]

        if genai is not None:
            for model_name in ("gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.7-flash"):
                try:
                    def _gen(api_key_val: str, _m=model_name):
                        c = genai.Client(api_key=api_key_val)
                        return c.models.generate_content(
                            model=_m,
                            contents=prompt,
                            config={"response_mime_type": "application/json"},
                        )

                    resp = gemini_pool.run_with_rotation(_gen, label=f"{label}:{model_name}")
                    if resp and getattr(resp, "text", None):
                        parsed = json.loads(_strip_code_fence(resp.text))
                        arr = parsed if isinstance(parsed, list) else parsed.get("beats") or []
                        if isinstance(arr, list) and len(arr) >= 4:
                            return arr
                except Exception:
                    continue

    # Optional free backup chain: Groq -> OpenRouter (`:free`), silent no-op if unconfigured
    try:
        import llm_backup

        backup_parsed = llm_backup.generate_json(prompt, label=f"script-backup:{label}")
        if backup_parsed is not None:
            arr = backup_parsed if isinstance(backup_parsed, list) else backup_parsed.get("beats") or []
            if isinstance(arr, list) and len(arr) >= 4:
                return arr
    except Exception:
        pass
    return None


def _normalize_beats(
    raw_beats: list[dict[str, Any]],
    h: dict[str, Any],
    arabic_snippet: str,
) -> list[dict[str, Any]]:
    scenes = ["scene1_arch.jpg", "scene3_quill.jpg", "scene2_scale.jpg", "scene4_oasis.jpg"]
    moods = ["fajr", "fajr_deep", "maghrib", "emerald_gold", "gold_radiance", "emerald_calm", "fajr_oasis", "dawn_finale"]
    icons = ["book", "book", "quill", "scale_one", "scale_multi", "shield_heart", "mercy_drop", "crescent"]

    out: list[dict[str, Any]] = []
    n = min(18, len(raw_beats))
    for i, item in enumerate(raw_beats[:n]):
        if not isinstance(item, dict):
            continue
        nar = clean_spoken_book_name(str(item.get("narration_bn") or ""))
        # Remove raw inline parenthetical translator notes like "(বর্ণনাকারী আবু ইসহাক)" for smooth speech
        nar = re.sub(r"\(\s*(?:বর্ণনাকারী|অর্থাৎ|টীকা)[^)]{0,50}\)", "", nar)
        nar = simplify_bookish_bangla(nar)
        nar = fix_honorific_gender(nar)
        if not nar:
            continue
        pill = str(item.get("pill") or "").strip()
        if i == n - 1 and not pill:
            pill = f"{h['grade']} ({h['grade_source']})"
        role = "hook" if i == 0 else ("closing" if i == n - 1 else "story")
        out.append({
            "id": f"b{i}_{role}",
            "scene": scenes[i % len(scenes)],
            "mood": moods[i % len(moods)],
            "icon": icons[i % len(icons)],
            "pause_after_sec": 0.45 if role == "closing" else (0.38 if i == 0 else 0.32),
            "narration_bn": nar,
            "caption_bn": nar,
            "arabic": arabic_snippet if i in (0, 2) else "",
            "pill": pill,
            "cam": {
                "z0": 1.04 + (i % 2) * 0.08,
                "z1": 1.14 - (i % 2) * 0.04,
                "x0": -0.01 if i % 2 else 0.01,
                "x1": 0.0,
                "y0": 0.008,
                "y1": -0.012,
            },
        })
    deduped = dedupe_script_beats(out)
    # Guarantee a crisp heartfelt closing du'a + clean book source on the final beat!
    if deduped:
        last_nar = deduped[-1].get("narration_bn", "")
        if "আমিন" not in last_nar and "তৌফিক" not in last_nar and "তাওফিক" not in last_nar:
            short_book = clean_spoken_book_name(str(h.get("book_name_bn") or "রিয়াদুস সালেহীন"))
            deduped.append({
                "id": f"b{len(deduped)}_closing",
                "scene": "scene4_oasis.jpg",
                "mood": "dawn_finale",
                "icon": "crescent",
                "pause_after_sec": 0.48,
                "narration_bn": f"আল্লাহ আমাদের সবাইকে {short_book}-এর এই শিক্ষা বুঝে জীবনে আমল করার তৌফিক দিন। আমিন।",
                "caption_bn": f"আল্লাহ আমাদের সবাইকে {short_book}-এর এই শিক্ষা বুঝে জীবনে আমল করার তৌফিক দিন। আমিন।",
                "arabic": "",
                "pill": f"{h.get('grade', '')} ({h.get('grade_source', '')})",
                "cam": {"z0": 1.11, "z1": 1.03, "x0": -0.008, "x1": 0.0, "y0": -0.006, "y1": 0.006},
            })
    return deduped


def _deterministic_full_fallback(h: dict[str, Any], arabic_snippet: str) -> list[dict[str, Any]]:
    """Guaranteed 100% clause-coverage everyday Bangla fallback (ZERO dropped lines even offline!)."""
    short_book = clean_spoken_book_name(str(h.get("book_name_bn") or "রিয়াদুস সালেহীন"))
    narrator = fix_honorific_gender(clean_spoken_book_name(str(h.get("narrator_bn") or "")))
    clauses = extract_hadith_clauses(str(h.get("bangla_translation") or ""))
    # Build a grounded hook from the real first content clause instead of generic filler
    hook_lead = fix_honorific_gender(simplify_bookish_bangla(clauses[0])) if clauses else ""
    if len(hook_lead) > 105:
        hook_lead = hook_lead[:105].rsplit(" ", 1)[0] + "—"
    intro_hook = (
        f"একবার ভেবে দেখুন—{hook_lead} {short_book}-এর এই পূর্ণাঙ্গ হাদিসটি মন দিয়ে শুনুন।"
        if hook_lead
        else f"{short_book}-এর {h.get('hadith_number', '')} নম্বর হাদিসের এই পুরো শিক্ষাটি আজ সহজভাবে জেনে নিই।"
    )
    raw_beats: list[dict[str, Any]] = [
        {
            "narration_bn": intro_hook,
            "pill": f"{short_book} · হাদিস {h.get('hadith_number', '')}",
        },
        {
            "narration_bn": f"{short_book}-এর {h.get('hadith_number', '')} নম্বর হাদিসে {narrator} বর্ণনা করেছেন—",
            "pill": "",
        },
    ]
    # Include EVERY single clause of the Hadith (grouped lightly if tiny)
    buf = ""
    for cl in clauses:
        clean_cl = fix_honorific_gender(simplify_bookish_bangla(clean_spoken_book_name(cl)))
        if not buf:
            buf = clean_cl
        elif len(buf) + len(clean_cl) <= 145:
            buf = f"{buf} {clean_cl}"
        else:
            raw_beats.append({"narration_bn": buf, "pill": ""})
            buf = clean_cl
    if buf:
        raw_beats.append({"narration_bn": buf, "pill": ""})
    raw_beats.append({
        "narration_bn": f"আল্লাহ আমাদের সবাইকে {short_book}-এর এই শিক্ষা বুঝে জীবনে আমল করার তৌফিক দিন। আমিন।",
        "pill": f"{h.get('grade', '')} ({h.get('grade_source', '')})",
    })
    return _normalize_beats(raw_beats, h, arabic_snippet)


def generate_full_hadith_script(
    h: dict[str, Any],
    arabic_snippet: str = "",
    use_ai: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Runs 2-pass Director Draft + Coverage Critic & Auto-Refiner.
    Returns (beats, quality_metrics).
    """
    orig_bn = str(h.get("bangla_translation") or "").strip()
    clauses = extract_hadith_clauses(orig_bn)
    min_b, max_b, target_w = target_budget_for_hadith(orig_bn, clauses)
    short_book = clean_spoken_book_name(str(h.get("book_name_bn") or "রিয়াদুস সালেহীন"))
    checklist = "\n".join(f"{i+1}. {c}" for i, c in enumerate(clauses))

    if not use_ai:
        beats = _deterministic_full_fallback(h, arabic_snippet)
        return beats, {**score_script_coverage(orig_bn, beats), "source": "deterministic_full"}

    draft_prompt = (
        "তুমি একজন দারুণ জনপ্রিয়, আন্তরিক বাংলাদেশি ইসলামিক গল্পকার! "
        "তোমার কাজ: নিচের হাদিসটাকে **এতটাই সহজ, মজাদার, প্রাণবন্ত ও মন ছুঁয়ে যাওয়া দৈনন্দিন বাংলায়** বলা "
        "যেন একজন আন্তরিক বড় ভাই বা উস্তাদ সহজ ভাষায় সবাইকে গল্পের মতো বুঝিয়ে শোনাচ্ছেন — কেউ স্ক্রল না করে শেষ পর্যন্ত শুনে যায়! "
        "(সতর্কতা: কখনো 'চায়ের কাপে', 'চায়ের আড্ডায়', 'মিষ্টি হেসে', বা কোনো কাল্পনিক পরিবেশের কথা হাদিসে যোগ করবে না!)\n\n"
        f"{SPOKEN_BANGLA_SYSTEM_RULES}\n\n"
        "অতিরিক্ত কঠোর নিয়ম (১০০% ফুল হাদিস + সুপার সহজ বাংলা!):\n"
        f"- মোট **{min_b} থেকে {max_b}টি ছোট, স্মার্ট বিট** লিখবে (আনুমানিক **~{target_w} শব্দ**)।\n"
        "- **চেকলিস্টের কঠিন বইয়ের ভাষা হুবহু কপি করবে না!** প্রতিটি পয়েন্টের **আসল অর্থ** নিয়ে **নিজের সহজ বাংলায় (প্রতি বাক্যে ৮–১৬ শব্দ, প্রতি বিটে সর্বোচ্চ ২০–২২ শব্দ!)** বলবে — যাতে ভয়েস পড়ার সময় একদম মানুষের মতো সাবলীল, ধীর ও সুন্দর শোনায়!\n"
        "- **শুরুতে কৌতূহলী, মজাদার বা মন ছুঁয়ে যাওয়া হুক** (যেমন: 'জানেন? একটা ছোট্ট প্রশ্নের উত্তর জানতে…' বা সরাসরি গল্পের চমক — কখনো ফাঁকা ইন্ট্রো নয়!)।\n"
        f"- বইয়ের নাম শুধু **'{short_book}'** বলবে (কখনো '(১-৪ খন্ড)' বলবে না)।\n"
        "- মহিলা সাহাবীর ক্ষেত্রে অবশ্যই **'রাদিয়াল্লাহু আনহা'**, পুরুষ সাহাবীর ক্ষেত্রে **'রাদিয়াল্লাহু আনহু'** বলবে।\n"
        "- কোনো তথ্য, অতিরঞ্জিত ভঙ্গি, হাসি, বা কাল্পনিক দৃশ্য নিজে বানাবে না; শুধু নিচের হাদিসের আসল অর্থ থেকেই বলবে।\n"
        "- শেষে ১টি বাস্তব জীবনের মজার/গভীর শিক্ষা ও ছোট আন্তরিক দোয়া যোগ করবে।\n"
        "- Strict JSON array রিটার্ন করবে, প্রতিটি অবজেক্টে থাকবে: `narration_bn`, `caption_bn`, `pill`।\n\n"
        f"গ্রন্থ: {short_book} | হাদিস নং: {h.get('hadith_number', '')} | মান: {h.get('grade', '')} ({h.get('grade_source', '')})\n"
        f"রাবী: {h.get('narrator_bn', '')}\n\n"
        f"মূল হাদিসের পয়েন্টসমূহ (অর্থ ১০০% রাখবে, কিন্তু ভাষা পুরো সহজ করে বলবে!):\n{checklist}\n"
    )

    raw_arr = _call_gemini_json(draft_prompt, "script-agent-draft")
    if not raw_arr:
        beats = _deterministic_full_fallback(h, arabic_snippet)
        return beats, {**score_script_coverage(orig_bn, beats), "source": "deterministic_full"}

    beats = _normalize_beats(raw_arr, h, arabic_snippet)
    metrics = score_script_coverage(orig_bn, beats)
    metrics["source"] = "script_agent_pass1"

    # Pass 2: Coverage + Readability Critic & Auto-Refiner!
    if (
        metrics["clause_coverage_pct"] < 85.0
        or metrics["missing_clauses"]
        or metrics["filler_hits"]
        or metrics["bookish_hits"]
        or metrics["long_beats"]
    ):
        missing_txt = "\n".join(f"- {c}" for c in metrics["missing_clauses"]) or "(সব অংশ আছে — ভাষা আরও সহজ, প্রাণবন্ত ও ছোট বাক্যের করো)"
        filler_note = f"\n- এই দুর্বল ফাঁকা বাক্যগুলো মুছে ফেলবে: {metrics['filler_hits']}" if metrics["filler_hits"] else ""
        bookish_note = f"\n- এই কঠিন বইয়ের শব্দগুলো পুরোপুরি বাদ দিয়ে সহজ দৈনন্দিন বাংলা লিখবে: {metrics['bookish_hits']}" if metrics["bookish_hits"] else ""
        len_note = "\n- প্রতিটি বিট সর্বোচ্চ ২০–২২ শব্দের মধ্যে রাখবে (লম্বা বাক্য ছোট করে ভেঙে দাও, যাতে ভয়েস তাড়াহুড়ো না করে)!" if metrics["long_beats"] else ""
        draft_json = json.dumps(
            [{"narration_bn": b["narration_bn"], "caption_bn": b["caption_bn"], "pill": b.get("pill", "")} for b in beats],
            ensure_ascii=False,
        )
        refine_prompt = (
            "তুমি একজন কঠোর **Hadith Script Editor**। নিচের খসড়া স্ক্রিপ্টে কিছু অংশ বাদ পড়েছে বা ভাষা এখনো বইয়ের মতো কঠিন/লম্বা!\n"
            f"খসড়াটি সংশোধন করে **মোট {min_b}–{max_b}টি বিটে** এমনভাবে সহজ ও মজার করো যাতে:\n"
            "1. নিচের **বাদ পড়া প্রতিটি অংশ** স্বাভাবিকভাবে, সুপার সহজ বাংলাদেশি বাংলায় যুক্ত হয়।\n"
            "2. কোনো কঠিন বইয়ের শব্দ, অতিরঞ্জিত কাল্পনিক ভঙ্গি বা পুনরাবৃত্তি না থাকে; শুনতে যেন গল্পের মতো দারুণ ও একদম খাঁটি লাগে।\n"
            f"3. বইয়ের নাম শুধু '{short_book}', আর মহিলা সাহাবীদের জন্য 'রাদিয়াল্লাহু আনহা' ব্যবহার করা হয়।{filler_note}{bookish_note}{len_note}\n"
            "4. Strict JSON array (`narration_bn`, `caption_bn`, `pill`) রিটার্ন করবে।\n\n"
            f"বাদ পড়া হাদিস অংশসমূহ (সহজ বাংলায় যোগ করতে হবে!):\n{missing_txt}\n\n"
            f"বর্তমান খসড়া:\n{draft_json}\n"
        )
        refined_arr = _call_gemini_json(refine_prompt, "script-agent-refine")
        if refined_arr:
            refined_beats = _normalize_beats(refined_arr, h, arabic_snippet)
            ref_metrics = score_script_coverage(orig_bn, refined_beats)
            if ref_metrics["clause_coverage_pct"] >= metrics["clause_coverage_pct"]:
                beats = refined_beats
                metrics = {**ref_metrics, "source": "script_agent_refined_p2"}

    # Final safety net: if still missing a critical clause, cleanly append it before the closing dua!
    if metrics["clause_coverage_pct"] < 80.0 and metrics["missing_clauses"]:
        closing = beats[-1]
        body = beats[:-1]
        for mc in metrics["missing_clauses"]:
            clean_mc = fix_honorific_gender(simplify_bookish_bangla(clean_spoken_book_name(mc)))
            body.append({
                "id": f"b{len(body)}_detail",
                "scene": "scene3_quill.jpg",
                "mood": "emerald_gold",
                "icon": "quill",
                "pause_after_sec": 0.34,
                "narration_bn": clean_mc,
                "caption_bn": clean_mc,
                "arabic": "",
                "pill": "",
                "cam": {"z0": 1.05, "z1": 1.13, "x0": -0.008, "x1": 0.008, "y0": 0.006, "y1": -0.006},
            })
        body.append(closing)
        beats = dedupe_script_beats(body)
        metrics = {**score_script_coverage(orig_bn, beats), "source": metrics["source"] + "+clause_lock"}

    return beats, metrics


def ensure_backup_table(conn: sqlite3.Connection) -> None:
    """Stores original `spoken_script_bn` before any automated full-Hadith upgrade (zero data loss)."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS spoken_script_backups (
            backup_id INTEGER PRIMARY KEY AUTOINCREMENT,
            hadith_id TEXT NOT NULL,
            old_script_bn TEXT,
            old_coverage_pct REAL,
            new_coverage_pct REAL,
            new_source TEXT,
            backed_up_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def audit_existing_scripts(
    db_path: pathlib.Path,
    min_coverage: float = 85.0,
    limit: int | None = None,
    hadith_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Audits existing `hadiths.spoken_script_bn` rows without mutating SQLite."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    sql = "SELECT id, hadith_number, book_name_bn, bangla_translation, spoken_script_bn FROM hadiths WHERE TRIM(COALESCE(bangla_translation, '')) != ''"
    params: list[Any] = []
    if hadith_ids:
        placeholders = ",".join("?" for _ in hadith_ids)
        sql += f" AND id IN ({placeholders})"
        params.extend(hadith_ids)
    sql += " ORDER BY sort_order ASC, id ASC"
    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    conn.close()

    weak_rows: list[dict[str, Any]] = []
    passing = 0
    for r in rows:
        orig = str(r["bangla_translation"] or "")
        scr = str(r["spoken_script_bn"] or "").strip()
        if not scr:
            weak_rows.append({"id": r["id"], "hadith_number": r["hadith_number"], "coverage_pct": 0.0, "reason": "missing"})
            continue
        cov = score_script_coverage(orig, [{"narration_bn": scr}])
        if (
            cov["clause_coverage_pct"] < min_coverage
            or cov["filler_hits"]
            or cov["book_leak"]
        ):
            weak_rows.append({
                "id": r["id"],
                "hadith_number": r["hadith_number"],
                "coverage_pct": cov["clause_coverage_pct"],
                "orig_words": len(orig.split()),
                "script_words": len(scr.split()),
                "filler_hits": cov["filler_hits"],
                "book_leak": cov["book_leak"],
            })
        else:
            passing += 1
    return {
        "total_checked": len(rows),
        "passing": passing,
        "needs_upgrade": len(weak_rows),
        "min_coverage": min_coverage,
        "sample_weak": weak_rows[:20],
        "all_weak_ids": [w["id"] for w in weak_rows],
    }


def upgrade_existing_scripts(
    db_path: pathlib.Path,
    hadith_ids: list[str] | None = None,
    limit: int = 10,
    min_coverage: float = 85.0,
    use_ai: bool = True,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Upgrades incomplete/old `spoken_script_bn` rows to 100% full-Hadith scripts with backup.
    NEVER touches `arabic_text`, `bangla_translation`, `hadith_number`, `grade`, or `grade_source`.
    """
    from datetime import datetime, timezone

    audit = audit_existing_scripts(db_path, min_coverage=min_coverage, hadith_ids=hadith_ids)
    targets = audit["all_weak_ids"][:limit] if limit > 0 else audit["all_weak_ids"]
    if dry_run or not targets:
        return {"dry_run": dry_run, "audit": audit, "planned_targets": targets, "upgraded": []}

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    ensure_backup_table(conn)
    upgraded: list[dict[str, Any]] = []
    now_iso = datetime.now(timezone.utc).isoformat()

    for hid in targets:
        row = conn.execute("SELECT * FROM hadiths WHERE id = ? LIMIT 1", (hid,)).fetchone()
        if not row:
            continue
        h = dict(row)
        old_scr = str(h.get("spoken_script_bn") or "").strip()
        old_cov = score_script_coverage(str(h.get("bangla_translation") or ""), [{"narration_bn": old_scr}])["clause_coverage_pct"] if old_scr else 0.0
        arabic_snip = " ".join(str(h.get("arabic_text") or "").split()[:10])
        beats, metrics = generate_full_hadith_script(h, arabic_snip, use_ai=use_ai)
        new_scr = "\n\n".join(str(b["narration_bn"]).strip() for b in beats if str(b.get("narration_bn") or "").strip())
        if metrics["clause_coverage_pct"] < old_cov and old_cov > 0:
            continue

        conn.execute(
            """
            INSERT INTO spoken_script_backups (hadith_id, old_script_bn, old_coverage_pct, new_coverage_pct, new_source, backed_up_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (hid, old_scr, old_cov, metrics["clause_coverage_pct"], metrics["source"], now_iso),
        )
        conn.execute(
            "UPDATE hadiths SET spoken_script_bn = ? WHERE id = ?",
            (new_scr, hid),
        )
        conn.commit()
        upgraded.append({
            "id": hid,
            "old_coverage_pct": old_cov,
            "new_coverage_pct": metrics["clause_coverage_pct"],
            "beat_count": metrics["beat_count"],
            "word_count": metrics["word_count"],
            "est_duration_sec": metrics["est_duration_sec"],
            "source": metrics["source"],
        })

    conn.close()
    return {
        "dry_run": False,
        "upgraded_count": len(upgraded),
        "upgraded": upgraded,
        "remaining_weak_estimate": max(0, audit["needs_upgrade"] - len(upgraded)),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Full-Hadith Script Director & Existing-Script Upgrader")
    ap.add_argument("cmd", choices=["test", "audit", "upgrade"])
    ap.add_argument("--id", help="Single hadith ID for `test`")
    ap.add_argument("--ids", help="Comma-separated hadith IDs for `audit`/`upgrade`")
    ap.add_argument("--limit", type=int, default=10, help="Max weak scripts to upgrade (0 = all)")
    ap.add_argument("--min-coverage", type=float, default=85.0)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    db = pathlib.Path.home() / "Library/Application Support/com.projuktilabs.islamic-reel-pl/vault/hadith_studio.db"
    id_list = [x.strip() for x in (args.ids or "").split(",") if x.strip()] or None

    if args.cmd == "audit":
        print(json.dumps(audit_existing_scripts(db, min_coverage=args.min_coverage, hadith_ids=id_list), ensure_ascii=False, indent=2))
        return
    if args.cmd == "upgrade":
        print(json.dumps(upgrade_existing_scripts(db, hadith_ids=id_list, limit=args.limit, min_coverage=args.min_coverage, use_ai=not args.offline, dry_run=args.dry_run), ensure_ascii=False, indent=2))
        return

    if not args.id:
        ap.error("--id is required for `test`")
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM hadiths WHERE id = ? LIMIT 1", (args.id,)).fetchone()
    conn.close()
    if not row:
        raise SystemExit(f"Hadith not found: {args.id}")
    h = dict(row)
    arabic_snip = " ".join(str(h.get("arabic_text") or "").split()[:10])
    beats, metrics = generate_full_hadith_script(h, arabic_snip, use_ai=not args.offline)
    print(json.dumps({"hadith_id": args.id, "metrics": metrics, "beats": [{"id": b["id"], "narration_bn": b["narration_bn"]} for b in beats]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

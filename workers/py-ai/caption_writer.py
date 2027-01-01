#!/usr/bin/env python3
"""Human-Editorial, Zero-Emoji, Viral-Hook Bangla Social Copywriter (`hms`).

Single source of truth for YouTube Shorts Title, Facebook/YouTube Description,
and Verbatim Arabic First Comment across Direct Publish, Auto-Publish, Telegram,
and the Desktop Studio UI.

Hard Rules:
  - ZERO emojis (no ✨, 📌, 👇, 📖, 🎬, etc.)
  - ZERO AI-slop phrasing or clickbait distortion
  - ZERO duplicated book names in Titles or Chapter lines
  - Authentic, natural, emotionally resonant Bangladeshi Bangla viral hook
  - 100% verbatim Arabic text, Bangla translation, narrator, and `grade (grade_source)` from SQLite
  - Cached per export (`publish_copy.json`) so UI modals load instantly at 0 ms
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import sqlite3
from typing import Any

DATA_DIR = pathlib.Path.home() / "Library/Application Support/com.projuktilabs.islamic-reel-pl"
DB_PATH = DATA_DIR / "vault/hadith_studio.db"
EXPORTS_DIR = DATA_DIR / "vault/exports"

_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0001F1E0-\U0001F1FF"
    "\U00002B00-\U00002BFF"
    "\U0000FE0F"
    "\U0000200D"
    "]+",
    flags=re.UNICODE,
)


def strip_emojis(text: str) -> str:
    cleaned = _EMOJI_RE.sub("", text or "")
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return "\n".join(line.strip() for line in cleaned.splitlines()).strip()


def _clean_chapter(chapter_bn: str, book_name_bn: str) -> str:
    ch = (chapter_bn or "").strip()
    bk = (book_name_bn or "").strip()
    if not ch or ch == bk:
        return ""
    # Skip redundant book-title prefixes
    if ch.replace("রিয়াদুস সালেহীন", "").replace("রিয়াদুস সালেহীন", "").strip(" ()১-৪খন্ড:") == "":
        return ""
    return ch


def _extract_hook_and_lesson(beats: list[dict[str, Any]], h: dict[str, Any]) -> tuple[str, str]:
    hook = ""
    lesson = ""
    if beats:
        raw_hook = str(beats[0].get("narration_bn") or beats[0].get("caption_bn") or "").strip()
        raw_hook = strip_emojis(raw_hook)
        # Keep the sharpest first question or opening clause (never bloated)
        parts = [p.strip() for p in re.split(r"(?<=[?।!—])\s*", raw_hook) if p.strip()]
        if parts:
            hook = parts[0]
            if len(hook) < 28 and len(parts) > 1:
                hook = f"{hook} {parts[1]}"
        # Pick core lesson sentence near the end (excluding closing citation/dua boilerplate)
        for b in reversed(beats[1:-1]):
            cand = strip_emojis(str(b.get("narration_bn") or b.get("caption_bn") or "").strip())
            if cand and len(cand) >= 24 and "সূত্র:" not in cand and "হাদিস নম্বর" not in cand:
                lesson = cand
                break
    if not hook:
        ch = _clean_chapter(str(h.get("chapter_bn") or ""), str(h.get("book_name_bn") or ""))
        if ch:
            hook = f"{ch} — একটি হাদিস যা মনকে স্থির করে দেবে।"
        else:
            snippet = strip_emojis(str(h.get("bangla_translation") or ""))
            first_sent = re.split(r"[।\n]+", snippet)[0].strip()
            hook = (first_sent[:96].rstrip(" ,;—") + "।") if first_sent else "আমাদের প্রতিদিনের জীবনের জন্য একটি জরুরি হাদিস।"
    if not lesson:
        trans = strip_emojis(str(h.get("bangla_translation") or ""))
        sents = [s.strip() for s in re.split(r"[।\n]+", trans) if len(s.strip()) > 20]
        if len(sents) >= 2:
            lesson = sents[1][:160].rstrip(" ,;—") + "।"
    return hook.strip(), lesson.strip()


def _build_first_comment(h: dict[str, Any]) -> str:
    from spoken_bangla_style import clean_spoken_book_name
    book = clean_spoken_book_name(str(h.get("book_name_bn") or "").strip())
    num = str(h.get("hadith_number") or "").strip()
    chapter = _clean_chapter(str(h.get("chapter_bn") or ""), book)
    narrator = str(h.get("narrator_bn") or "").strip()
    grade = str(h.get("grade") or "").strip()
    grade_source = str(h.get("grade_source") or "").strip()
    arabic = str(h.get("arabic_text") or "").strip()
    bangla = str(h.get("bangla_translation") or "").strip()

    lines = ["সম্পূর্ণ হাদিস ও সূত্র"]
    ref_line = f"গ্রন্থ: {book}" + (f" | হাদিস নং: {num}" if num else "")
    lines.append(ref_line)
    if chapter:
        lines.append(f"অধ্যায়: {chapter}")
    if narrator:
        lines.append(f"রাবী: {narrator}")
    if grade:
        lines.append(f"মান: {grade}" + (f" ({grade_source})" if grade_source else ""))
    if arabic:
        lines.append("")
        lines.append("মূল আরবি:")
        lines.append(arabic)
    if bangla:
        lines.append("")
        lines.append("বাংলা অনুবাদ:")
        lines.append(bangla)
    return "\n".join(lines)


def _smart_hashtags(h: dict[str, Any]) -> str:
    try:
        tags = json.loads(h.get("topic_tags_json") or "[]")
    except Exception:
        tags = []
    topic_map = {
        "sabr": "#ধৈর্য #সবর",
        "tawbah": "#তাওবা #ক্ষমা",
        "sadaqah": "#সদকা #দান",
        "salah_quran": "#নামাজ #কুরআন",
        "ramadan_night": "#রমজান #রোজা",
        "niyyah": "#নিয়ত #ইখলাস",
        "truth_amanah": "#সত্যতা #আমানত",
        "family_neighbor": "#পরিবার #প্রতিবেশী",
        "akhirah_time": "#আখিরাত #জীবনশিক্ষা",
        "forgiveness_mercy": "#রহমত #ক্ষমা",
        "halal_justice": "#হালাল #ইনসাফ",
        "knowledge_path": "#ইলম #হেদায়েত",
    }
    extras = []
    for t in tags:
        if t in topic_map:
            extras.append(topic_map[t])
            if len(extras) >= 2:
                break
    base = "#হাদিস #বাংলাহাদিস #সহীহহাদিস"
    eng = "#Hadith #BanglaHadith #IslamicReminder #Shorts"
    return " ".join(p for p in [base, *extras, eng] if p)


def _sanitize_copy_payload(parsed: Any) -> dict[str, str] | None:
    if not isinstance(parsed, dict):
        return None
    title = strip_emojis(str(parsed.get("title") or ""))
    hook = strip_emojis(str(parsed.get("hook") or ""))
    body = strip_emojis(str(parsed.get("body") or ""))
    # Reject stray non-Bangla English leakage inside title/hook (other than #Shorts)
    title_no_tag = re.sub(r"#\w+", "", title)
    if re.search(r"[A-Za-z]{2,}", title_no_tag):
        return None
    # Strip duplicate "first comment" CTA if the model echoed it inside body
    body = re.sub(r"সম্পূর্ণ\s+আরবি\s+হাদিস[^।\n]*কমেন্টে[^।\n]*[।]?", "", body).strip()
    body = re.sub(r"[ \t]{2,}", " ", body).strip()
    if len(title) >= 12 and len(hook) >= 12:
        return {"title": title[:96], "hook": hook, "body": body}
    return None


def _try_gemini_copy(h: dict[str, Any], beats: list[dict[str, Any]]) -> dict[str, str] | None:
    context_narration = " ".join(str(b.get("narration_bn") or "") for b in beats[:6]).strip()
    prompt = (
        "তুমি একজন দক্ষ ও মার্জিত বাংলাদেশি ইসলামিক কন্টেন্ট এডিটর। নিচের হাদিসটির জন্য Facebook Reels ও YouTube Shorts-এর "
        "সেরা, স্বাভাবিক, মানুষের লেখা মনে হয় এমন Title ও Caption লেখো।\n\n"
        "কঠোর নিয়ম (একটাও ভঙ্গ করা যাবে না):\n"
        "১. কোনো ইমোজি (emoji) ব্যবহার করবে না — একদম শূন্য ইমোজি।\n"
        "২. কোনো এআই-স্টাইল কৃত্রিম বাক্য, অতিরিক্ত বিস্ময়বোধক চিহ্ন বা ক্লিকবেইট লিখবে না।\n"
        "৩. Title-এ কখনো গ্রন্থের নাম দুইবার লিখবে না। Title হবে ৭৫ অক্ষরের মধ্যে শক্তিশালী একটি প্রশ্ন বা জীবনঘনিষ্ঠ হুক (শেষে '| হাদিস নং' থাকবে)।\n"
        "৪. Caption-এ থাকবে:\n"
        "   - প্রথম লাইন: দারুণ স্বাভাবিক একটি হুক (যা মানুষ পড়ে থেমে যাবে)\n"
        "   - body: ১–২ ছোট লাইন হাদিসের আসল বাস্তব শিক্ষা (নিজে থেকে কিছু বানাবে না, কমেন্টের কথা body-তে লিখবে না)\n"
        "৫. কোনো ইংরেজি শব্দ লিখবে না (একদম খাঁটি বাংলা)।\n"
        '৬. শুধু এই JSON রিটার্ন করবে: {"title": "...", "hook": "...", "body": "..."}\n\n'
        f"গ্রন্থ: {h.get('book_name_bn', '')} | হাদিস নং: {h.get('hadith_number', '')} | মান: {h.get('grade', '')} ({h.get('grade_source', '')})\n"
        f"রাবী: {h.get('narrator_bn', '')}\n"
        f"হাদিসের মূল অনুবাদ: {str(h.get('bangla_translation') or '')[:450]}\n"
        f"ভিডিওর কথা: {context_narration[:450]}\n"
    )
    try:
        import gemini_pool
        from google import genai
    except Exception:
        gemini_pool = None  # type: ignore[assignment]
        genai = None  # type: ignore[assignment]

    if gemini_pool is not None and genai is not None and gemini_pool.get_keys():
        for model_name in ("gemini-3.5-flash-lite", "gemini-3.6-flash"):
            try:
                def _call(api_k: str) -> str:
                    client = genai.Client(api_key=api_k)
                    resp = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config={"response_mime_type": "application/json"},
                    )
                    return (getattr(resp, "text", None) or "").strip()

                raw = gemini_pool.run_with_rotation(_call, label=f"copy:{model_name}")
                if raw.startswith("```"):
                    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw).strip()
                cleaned = _sanitize_copy_payload(json.loads(raw))
                if cleaned:
                    return cleaned
            except Exception:
                continue

    # Optional free backup chain: Groq -> OpenRouter (`:free`), silent no-op if unconfigured
    try:
        import llm_backup

        backup_parsed = llm_backup.generate_json(prompt, label="copy-backup")
        cleaned = _sanitize_copy_payload(backup_parsed)
        if cleaned:
            return cleaned
    except Exception:
        pass
    return None


def build_publish_copy(
    h: dict[str, Any],
    beats: list[dict[str, Any]] | None = None,
    use_ai: bool = True,
) -> dict[str, Any]:
    from spoken_bangla_style import clean_spoken_book_name
    beats = beats or []
    num = str(h.get("hadith_number") or "").strip()
    book = clean_spoken_book_name(str(h.get("book_name_bn") or "হাদিস").strip())
    hashtags = _smart_hashtags(h)
    first_comment = _build_first_comment(h)

    ai_copy = _try_gemini_copy(h, beats) if use_ai else None
    if ai_copy:
        title_base = ai_copy["title"].split("|")[0].strip().rstrip("।")
        if len(title_base) > 68:
            title_base = title_base[:68].rsplit(" ", 1)[0].rstrip(" ,;—")
        ref_tag = f"হাদিস {num}" if num else book
        title = f"{title_base} | {ref_tag} #Shorts"
        hook = ai_copy["hook"]
        body = ai_copy["body"]
        source = "gemini_editorial"
    else:
        hook, lesson = _extract_hook_and_lesson(beats, h)
        # Keep title sharp, unique, and zero-duplication
        title_core = hook.rstrip("।").strip()
        if len(title_core) > 64:
            title_core = title_core[:64].rsplit(" ", 1)[0].rstrip(" ,;—")
        ref_tag = f"হাদিস {num}" if num else book
        title = f"{title_core} | {ref_tag} #Shorts"
        body = lesson
        source = "deterministic_editorial"

    cta = "সম্পূর্ণ আরবি হাদিস, বাংলা অনুবাদ ও বিশুদ্ধ সূত্র প্রথম কমেন্টে দেওয়া হয়েছে।"
    desc_parts = [hook]
    if body and body != hook:
        desc_parts.append("")
        desc_parts.append(body)
    desc_parts.extend(["", cta, "", hashtags])
    description = strip_emojis("\n".join(desc_parts))

    return {
        "schema_version": "1.0.0",
        "title": strip_emojis(title),
        "hook": strip_emojis(hook),
        "description": description,
        "first_comment": first_comment,
        "hashtags": hashtags,
        "emoji_free": True,
        "source": source,
    }


def get_or_build_publish_copy(
    job_id: str,
    hadith: dict[str, Any] | None = None,
    use_ai: bool = False,
    force: bool = False,
    db_path: pathlib.Path = DB_PATH,
) -> dict[str, Any]:
    safe_job = pathlib.Path(job_id).name
    exp_dir = EXPORTS_DIR / safe_job
    cache_path = exp_dir / "publish_copy.json"

    if not force and cache_path.exists():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            if cached.get("emoji_free") and cached.get("title") and cached.get("description"):
                return cached
        except Exception:
            pass

    bt_path = exp_dir / "beat_timings.json"
    meta: dict[str, Any] = {}
    if bt_path.exists():
        try:
            meta = json.loads(bt_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    h = hadith or {}
    if not h:
        hid = str(meta.get("hadith_id") or ("rs-১১" if safe_job == "hadith11_cinema" else safe_job.removeprefix("job_")))
        if db_path.exists():
            conn = sqlite3.connect(str(db_path))
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM hadiths WHERE id = ? LIMIT 1", (hid,)).fetchone()
            conn.close()
            if row:
                h = dict(row)

    copy = build_publish_copy(h, beats=meta.get("beats") or [], use_ai=use_ai)
    if exp_dir.exists():
        try:
            cache_path.write_text(json.dumps(copy, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    return copy


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--job-id", required=True)
    ap.add_argument("--ai", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    print(json.dumps(get_or_build_publish_copy(args.job_id, use_ai=args.ai, force=args.force), ensure_ascii=False, indent=2))

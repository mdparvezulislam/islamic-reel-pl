"""Hybrid Gemini + Ollama Alim-style Bangla Script Builder & Deterministic Grounding Verifier.

Structure (4-beat Islamic Reel):
  1. Hook (reflective Bangla opening)
  2. Locked Hadith & `grade_source` (verbatim Arabic, translation, book, number, grade (grade_source))
  3. Everyday Example (relatable daily life scenario)
  4. Core Life Lesson (humble, practical takeaway)

MANDATORY RULES:
  - Ollama calls ALWAYS pass `"keep_alive": "0s"` to free M1 8GB RAM immediately.
  - NEVER fabricate or alter `arabic_text`, `bangla_translation`, `hadith_number`, `grade`, or `grade_source`.
  - ALWAYS display `grade_source` alongside `grade` (never bare "সহীহ").
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

BANGLA_TO_ASCII = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
ARABIC_INDIC_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

ALLOWED_OLLAMA_MODELS = ("qwen3:4b", "qwen3.5:4b")
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
DEFAULT_GEMINI_MODEL = "gemini-helium"

# Detects explicit Hadith number mentions in generated scripts.
_SCRIPT_HADITH_NUM_RE = re.compile(
    r"(?:হাদিস|হাদীস|হাদিস\s*নং|হাদীস\s*নং|হাদিস\s*নম্বর|হাদীস\s*নম্বর|hadith(?:\s*no\.?|\s*number)?|حديث|رقم)"
    r"\s*[:\-–—.]?\s*([০-৯٠-٩0-9]+(?:\s*[/\-]\s*[০-৯٠-٩0-9]+)?)",
    re.IGNORECASE,
)

# Arabic block detector for checking whether script altered locked Arabic matn.
_ARABIC_BLOCK_RE = re.compile(r"[\u0600-\u06FF][\u0600-\u06FF\s،؛؟.ـ]{10,}")


def normalize_digits_ascii(value: str) -> str:
    """Normalize Bangla and Arabic-Indic digits to ASCII for strict verification."""
    return str(value).translate(BANGLA_TO_ASCII).translate(ARABIC_INDIC_TO_ASCII).strip()


def _normalize_arabic_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _normalize_text_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def build_locked_reference_badge(hadith: dict[str, Any]) -> str:
    """Format DB-locked badge that ALWAYS includes grade_source."""
    grade = str(hadith.get("grade", "")).strip()
    grade_source = str(hadith.get("grade_source", "")).strip()
    if not grade or not grade_source:
        raise ValueError("Both 'grade' and 'grade_source' are required to build a reference badge.")
    book = str(hadith.get("book_name_bn", "")).strip()
    number = str(hadith.get("hadith_number", "")).strip()
    return f"{book}, হাদিস নং {number} — মান: {grade} ({grade_source})"


def build_script_prompt(
    hadith: dict[str, Any],
    angle: str = "দৈনন্দিন জীবনে আত্মশুদ্ধি",
    duration_sec: int = 30,
) -> str:
    """Build a strict zero-hallucination Alim-style Bangla script prompt."""
    badge = build_locked_reference_badge(hadith)
    return (
        "আপনি একজন শান্ত, প্রাজ্ঞ ও বিশ্বস্ত বাংলাদেশি আলেম ও স্ক্রিপ্টরাইটার।\n"
        f"লক্ষ্য দৈর্ঘ্য: ~{duration_sec} সেকেন্ড (৪টি স্পষ্ট অংশ)।\n"
        f"বিষয়/অ্যাঙ্গেল: {angle}\n\n"
        "=== কঠোর সত্যতা নিয়ম (কোনো পরিবর্তন নিষিদ্ধ) ===\n"
        "১. নিচের আরবি মতন, বাংলা অনুবাদ, হাদিস নম্বর, মান ও মানদাতার নাম হুবহু অপরিবর্তিত রাখবেন।\n"
        "২. কখনোই শুধু 'সহীহ' লিখবেন না; অবশ্যই মানদাতাসহ লিখবেন (যেমন: সহীহ (ইমাম বুখারী))।\n"
        "৩. কোনো অতিরিক্ত হাদিস নম্বর, কাহিনি বা অপ্রমাণিত তথ্য বানাবেন না।\n\n"
        f"আরবি মতন (লকড): {hadith['arabic_text']}\n"
        f"বাংলা অনুবাদ (লকড): {hadith['bangla_translation']}\n"
        f"রেফারেন্স ব্যাজ (লকড): {badge}\n\n"
        "স্ক্রিপ্টের বাধ্যতামূলক কাঠামো:\n"
        "[১. হুক]: দর্শকের মনোযোগ কাড়ার মতো একটি সংক্ষিপ্ত ও হৃদয়গ্রাহী প্রশ্ন বা ভাবনা।\n"
        "[২. মূল হাদিস ও সনদ]: লকড আরবি মতন, বাংলা অনুবাদ ও পূর্ণ রেফারেন্স ব্যাজ।\n"
        "[৩. দৈনন্দিন উদাহরণ]: আমাদের আজকের জীবনের একটি সহজ ও বাস্তব উদাহরণ।\n"
        "[৪. মূল শিক্ষা]: নম্র ও আমলযোগ্য একটি সংক্ষিপ্ত জীবন-শিক্ষা।\n"
    )


def build_ollama_payload(
    prompt: str,
    model: str = "qwen3:4b",
    temperature: float = 0.3,
    num_predict: int = 700,
) -> dict[str, Any]:
    """Construct an Ollama /api/generate payload that ALWAYS sets keep_alive='0s'."""
    if not prompt.strip():
        raise ValueError("Prompt must not be empty.")
    return {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "0s",  # MANDATORY: release M1 8GB Unified RAM immediately after call
        "options": {
            "temperature": temperature,
            "num_predict": num_predict,
        },
    }


def call_ollama(
    prompt: str,
    model: str = "qwen3:4b",
    ollama_url: str = DEFAULT_OLLAMA_URL,
    timeout_sec: int = 120,
) -> dict[str, Any]:
    """Call local Ollama instance with mandatory keep_alive='0s'."""
    payload = build_ollama_payload(prompt, model=model)
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        ollama_url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Ollama request failed at {ollama_url}: {exc}") from exc
    return {
        "provider": "ollama",
        "model": model,
        "keep_alive": payload["keep_alive"],
        "script_text": str(data.get("response", "")).strip(),
    }


def call_gemini(prompt: str, model: str = DEFAULT_GEMINI_MODEL) -> dict[str, Any]:
    """Call Gemini via google-genai SDK when GEMINI_API_KEY is configured."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in environment.")
    try:
        from google import genai  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "google-genai SDK is not installed. Install with `pip install google-genai`."
        ) from exc

    client = genai.Client(api_key=api_key)
    interaction = client.interactions.create(model=model, input=prompt)
    text = getattr(interaction, "output_text", None) or ""
    return {
        "provider": "gemini",
        "model": model,
        "script_text": str(text).strip(),
    }


def build_template_script(hadith: dict[str, Any], angle: str = "দৈনন্দিন জীবনে আমল") -> str:
    """Deterministic offline 4-beat Alim-style Bangla script using strictly locked DB fields."""
    badge = build_locked_reference_badge(hadith)
    narrator = str(hadith.get("narrator_bn", "")).strip()
    narrator_line = f"{narrator} থেকে বর্ণিত। " if narrator else ""
    return (
        f"[১. হুক]\n"
        f"আমাদের ব্যস্ত জীবনে কি কখনো থেমে ভেবে দেখেছি—{angle} কীভাবে আমাদের পরকালকে বদলে দিতে পারে?\n\n"
        f"[২. মূল হাদিস ও সনদ]\n"
        f"{hadith['arabic_text']}\n"
        f"{narrator_line}রাসূলুল্লাহ সাল্লাল্লাহু আলাইহি ওয়া সাল্লাম বলেছেন: \"{hadith['bangla_translation']}\"\n"
        f"রেফারেন্স: {badge}।\n\n"
        f"[৩. দৈনন্দিন উদাহরণ]\n"
        f"প্রতিদিন কাজ, পরিবার ও সময়ের চাপে আমরা অনেক সময় মূল উদ্দেশ্য ভুলে যাই; অথচ ছোট একটি আন্তরিক আমলই হৃদয়কে শান্ত ও অর্থবহ করে তোলে।\n\n"
        f"[৪. মূল শিক্ষা]\n"
        f"তাই আসুন, আজ থেকেই এই হাদিসের আলোকে নিজের নিয়ত ও আমলকে সুন্দর করে সাজাই। আল্লাহ আমাদের তাওফিক দান করুন।\n"
    )


def verify_script_grounding(hadith: dict[str, Any], script_text: str) -> dict[str, Any]:
    """Deterministically verify that a generated script obeys Hadith authenticity locks.

    Returns:
        Dict with `grounding_pct` (0–100), `passed`, `checks`, `flags`,
        `mismatched_hadith_numbers`, `missing_grade_source`, and `arabic_altered`.
    """
    flags: list[str] = []
    text = script_text or ""
    text_norm = _normalize_text_ws(text)

    expected_num_raw = str(hadith.get("hadith_number", "")).strip()
    expected_num_ascii = normalize_digits_ascii(expected_num_raw)
    expected_grade = str(hadith.get("grade", "")).strip()
    expected_grade_source = str(hadith.get("grade_source", "")).strip()
    expected_book = str(hadith.get("book_name_bn", "")).strip()
    expected_arabic = _normalize_arabic_ws(str(hadith.get("arabic_text", "")))
    expected_bn = _normalize_text_ws(str(hadith.get("bangla_translation", "")))

    # 1. Hadith number exact match + detect any fabricated/mismatched Hadith numbers.
    mentioned_nums = [normalize_digits_ascii(m.group(1)) for m in _SCRIPT_HADITH_NUM_RE.finditer(text)]
    mismatched_nums = sorted({n for n in mentioned_nums if n != expected_num_ascii})
    text_digits_ascii = normalize_digits_ascii(text)
    hadith_num_present = bool(expected_num_ascii) and (expected_num_ascii in mentioned_nums or expected_num_ascii in text_digits_ascii)
    if not hadith_num_present:
        flags.append(f"Missing locked Hadith number: {expected_num_raw}")
    if mismatched_nums:
        flags.append(
            f"Fabricated/mismatched Hadith number(s) detected: {', '.join(mismatched_nums)} "
            f"(expected {expected_num_ascii})"
        )
    hadith_number_ok = hadith_num_present and not mismatched_nums

    # 2. Grade & mandatory grade_source check.
    grade_present = bool(expected_grade) and (expected_grade in text_norm)
    grade_source_present = bool(expected_grade_source) and (expected_grade_source in text_norm)
    missing_grade_source = not grade_source_present
    if not grade_present:
        flags.append(f"Missing locked Hadith grade: {expected_grade}")
    if missing_grade_source:
        flags.append(f"Missing mandatory grade_source attribution: {expected_grade_source}")

    # 3. Book name check.
    book_present = bool(expected_book) and (expected_book in text_norm)
    if not book_present:
        flags.append(f"Missing source book name: {expected_book}")

    # 4. Locked Arabic matn exact check.
    arabic_exact = bool(expected_arabic) and (expected_arabic in _normalize_arabic_ws(text))
    arabic_blocks = [_normalize_arabic_ws(b) for b in _ARABIC_BLOCK_RE.findall(text)]
    arabic_altered = False
    if not arabic_exact:
        arabic_altered = True
        if arabic_blocks:
            flags.append("Arabic matn appears altered or does not match locked Hadith record.")
        else:
            flags.append("Missing locked Arabic matn.")
    elif any(block not in expected_arabic and expected_arabic not in block for block in arabic_blocks):
        arabic_altered = True
        flags.append("Extra unverified Arabic block detected in script.")

    # 5. Bangla translation grounding (exact substring or >= 90% token overlap).
    bn_exact = bool(expected_bn) and (expected_bn in text_norm)
    bn_tokens = [t for t in re.split(r"[\s।,;:!?\"'“”‘’()—–-]+", expected_bn) if len(t) >= 2]
    if bn_tokens:
        matched_tokens = sum(1 for t in bn_tokens if t in text_norm)
        bn_overlap = matched_tokens / len(bn_tokens)
    else:
        bn_overlap = 0.0
    bn_ok = bn_exact or bn_overlap >= 0.90
    if not bn_ok:
        flags.append(f"Locked Bangla translation grounding low ({bn_overlap * 100:.1f}% token overlap).")

    # Weighted grounding score out of 100.0 (all critical authenticity checks must pass for 100%).
    weights = {
        "hadith_number_ok": 25.0,
        "grade_present": 10.0,
        "grade_source_present": 20.0,
        "book_present": 10.0,
        "arabic_exact": 20.0,
        "bangla_translation_ok": 15.0,
    }
    checks = {
        "hadith_number_ok": hadith_number_ok,
        "grade_present": grade_present,
        "grade_source_present": grade_source_present,
        "book_present": book_present,
        "arabic_exact": arabic_exact and not arabic_altered,
        "bangla_translation_ok": bn_ok,
    }
    grounding_pct = round(sum(weights[k] for k, ok in checks.items() if ok), 2)
    passed = all(checks.values()) and not mismatched_nums and not missing_grade_source and not arabic_altered

    return {
        "grounding_pct": grounding_pct,
        "passed": passed,
        "checks": checks,
        "bangla_token_overlap": round(bn_overlap, 4),
        "mismatched_hadith_numbers": mismatched_nums,
        "missing_grade_source": missing_grade_source,
        "arabic_altered": arabic_altered,
        "flags": flags,
    }


def generate_script(
    hadith: dict[str, Any],
    provider: str = "template",
    angle: str = "দৈনন্দিন জীবনে আত্মশুদ্ধি",
    ollama_model: str = "qwen3:4b",
    duration_sec: int = 30,
) -> dict[str, Any]:
    """Generate an Alim-style Bangla script and run deterministic grounding verification."""
    prompt = build_script_prompt(hadith, angle=angle, duration_sec=duration_sec)
    meta: dict[str, Any] = {}

    if provider == "template":
        script_text = build_template_script(hadith, angle=angle)
        used_provider = "template"
    elif provider == "ollama":
        res = call_ollama(prompt, model=ollama_model)
        script_text = res["script_text"]
        used_provider = "ollama"
        meta = {"model": res["model"], "keep_alive": res["keep_alive"]}
    elif provider == "gemini":
        res = call_gemini(prompt)
        script_text = res["script_text"]
        used_provider = "gemini"
        meta = {"model": res["model"]}
    elif provider == "auto":
        if os.environ.get("GEMINI_API_KEY", "").strip():
            res = call_gemini(prompt)
            script_text = res["script_text"]
            used_provider = "gemini"
            meta = {"model": res["model"]}
        else:
            res = call_ollama(prompt, model=ollama_model)
            script_text = res["script_text"]
            used_provider = "ollama"
            meta = {"model": res["model"], "keep_alive": res["keep_alive"]}
    else:
        raise ValueError(f"Unsupported provider '{provider}'. Choose template | ollama | gemini | auto.")

    verification = verify_script_grounding(hadith, script_text)
    return {
        "provider": used_provider,
        "hadith_id": hadith.get("id"),
        "script_text": script_text,
        "verification": verification,
        **meta,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build & verify an Alim-style Bangla Hadith script.")
    parser.add_argument("--hadith-json", required=True, type=Path, help="Path to locked HadithRecord JSON.")
    parser.add_argument("--provider", choices=["template", "ollama", "gemini", "auto"], default="template")
    parser.add_argument("--ollama-model", default="qwen3:4b", choices=list(ALLOWED_OLLAMA_MODELS))
    parser.add_argument("--angle", default="দৈনন্দিন জীবনে আত্মশুদ্ধি")
    parser.add_argument("--duration-sec", type=int, default=30)
    parser.add_argument("--out", type=Path, required=False)
    args = parser.parse_args()

    hadith = json.loads(args.hadith_json.read_text(encoding="utf-8"))
    result = generate_script(
        hadith,
        provider=args.provider,
        angle=args.angle,
        ollama_model=args.ollama_model,
        duration_sec=args.duration_sec,
    )
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(output, encoding="utf-8")
    else:
        print(output)
    return 0 if result["verification"]["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

"""Shared Natural Everyday Bangladeshi Spoken Bangla rules & prompt builders.

Enforces the user's non-negotiable voice rule across ALL pipelines:
  - On-screen DB-locked Arabic & reference badge stay 100% VERBATIM from SQLite.
  - Spoken narration (`narration_bn`, `spoken_script_bn`) MUST be written in
    easy, natural, everyday Bangladeshi Bangla with correct spelling — the way
    two ordinary Bangladeshi people actually talk respectfully — NEVER heavy
    word-for-word archaic book prose!
"""

from __future__ import annotations

import re

SPOKEN_BANGLA_SYSTEM_RULES = (
    "কঠোর ভাষা ও গল্প বলার নীতি (gold standard — `job_riyadus--৬` এর মতো মান বজায় রাখবে):\n"
    "১. বইয়ের ভাষা হুবহু word-to-word পড়বে না।\n"
    "২. লেখাটা সহজ করে আন্তরিক গল্পের মতো বলবে — যেন দুজন সাধারণ বাংলাদেশি মানুষ সম্মানের সাথে স্বাভাবিকভাবে কথা বলছে।\n"
    "৩. শুদ্ধ ও প্রমিত বাংলা বানান রাখবে, কিন্তু কঠিন ও পুরনো বইয়ের শব্দ বাদ দেবে "
    "(যেমন: 'অতএব', 'অতঃপর', 'সম্পাদন', 'লিপিবদ্ধ', 'বিনিময়ে', 'সংকল্প', 'ইচ্ছা পোষণ', "
    "'বিবৃত', 'মহামান্বিত প্রভু', 'পরিপ্রেক্ষিতে', 'প্রভৃতি', 'পরিত্যাগ', 'প্রারম্ভে')।\n"
    "৪. এর বদলে দৈনন্দিন সহজ শব্দ ব্যবহার করবে "
    "(যেমন: 'তাই', 'এরপর', 'করা', 'লিখে রাখা', 'বদলে', 'নিয়ত', 'বলা', 'আল্লাহ তাআলা', 'ছেড়ে দেওয়া', 'শুরুতে')।\n"
    "৫. **কোনো ডুপ্লিকেট বা পুনরাবৃত্তি থাকবে না:** একই কথা বা তথ্য দুই বিটে বারবার বলবে না — প্রতিটি বিটে গল্প এক ধাপ এগোবে।\n"
    "৬. **বইয়ের সংক্ষিপ্ত সুন্দর নাম:** কখনো '(১-৪ খন্ড)', '(১ম-৪র্থ খন্ড)' বা খণ্ড নম্বর বলবে না — শুধু সহজ নাম বলবে (যেমন: 'রিয়াদুস সালেহীন')।\n"
    "৭. **গতি ও পূর্ণাঙ্গ দৈর্ঘ্য (NO hard cap!):** হাদিসের আসল দৈর্ঘ্য অনুযায়ী ৬ থেকে ১৮টি বিট ব্যবহার করবে "
    "(ছোট হাদিস: ৬–৮ বিট, মাঝারি: ৮–১১ বিট, বড়: ১১–১৫ বিট, খুব বড়: ১৪–১৮ বিট), "
    "প্রতি বিটে ১৫–২৬টি সহজ শব্দ, যাতে ধীর, স্থির ও প্রাণবন্ত মানুষসুলভ গতিতে (~১২৫–১৩৮ WPM) শোনা যায় — কখনো হাদিস কেটে ছোট করবে না!\n"
    "৮. হাদিসের আসল অর্থ, নম্বর, রাবী বা গ্রেড কখনো বদলাবে না বা নতুন কিছু বানাবে না।\n"
    "৯. **সম্পূর্ণ হাদিস কভার করবে:** হাদিসের কোনো গুরুত্বপূর্ণ অংশ, উদাহরণ, শর্ত, বা শেষের কথা বাদ দেবে না।\n"
    "১০. **বিষয়ভিত্তিক সমাপনী (Closing):** শেষে ১টি হৃদয়স্পর্শী জীবনশিক্ষা ও ছোট আন্তরিক দোয়া যোগ করবে।"
)


def clean_spoken_book_name(book_name_bn: str) -> str:
    """Strips volume ranges like `(১-৪ খন্ড)` for natural speech & clean badges.
    Never modifies the verbatim `book_name_bn` column stored in SQLite.
    """
    out = (book_name_bn or "").strip()
    out = re.sub(r"\s*[\(\[]\s*[০-৯0-9মর্থদয়]+\s*[-–— থেকে]+\s*[০-৯0-9মর্থদয়]+\s*(?:খণ্ড|খন্ড|পর্ব|vol\.?)?\s*[\)\]]", "", out, flags=re.IGNORECASE)
    out = re.sub(r"\s*[\(\[]\s*(?:খণ্ড|খন্ড)\s*[০-৯0-9]+\s*[\)\]]", "", out)
    out = out.replace("রিয়াদুস সালেহিন", "রিয়াদুস সালেহীন").replace("রিয়াদুস সালেহীন", "রিয়াদুস সালেহীন").replace("রিয়াদুস সালেহিন", "রিয়াদুস সালেহীন")
    return " ".join(out.split()).strip(" -–—·|,")


def dedupe_script_beats(beats: list[dict]) -> list[dict]:
    """Removes repeated or near-duplicate narration lines across beats (keeps hook & closing)."""
    if len(beats) <= 2:
        return beats
    seen_sets: list[set[str]] = []
    cleaned: list[dict] = []
    for idx, b in enumerate(beats):
        nar = clean_spoken_book_name(str(b.get("narration_bn") or ""))
        nar = simplify_bookish_bangla(nar)
        if not nar:
            continue
        words = {w.strip("।,?!.;:—-'\"") for w in nar.split() if len(w.strip("।,?!.;:—-'\"")) > 2}
        is_edge = idx == 0 or idx == len(beats) - 1
        dup = False
        if not is_edge and len(words) >= 5:
            for prev_w in seen_sets:
                if not prev_w:
                    continue
                overlap = len(words & prev_w) / max(1, min(len(words), len(prev_w)))
                if overlap >= 0.72:
                    dup = True
                    break
        if dup:
            continue
        seen_sets.append(words)
        nb = dict(b)
        nb["narration_bn"] = nar
        nb["caption_bn"] = nar
        cleaned.append(nb)
    return cleaned if len(cleaned) >= 2 else beats

BOOKISH_REPLACEMENTS: list[tuple[str, str]] = [
    ("একদা ", "একদিন "),
    ("একদা,", "একদিন,"),
    ("উপস্থিত ছিলেন", "বসে ছিলেন"),
    ("নিবেদন করলেন", "বললেন"),
    ("নিবেদন করলাম", "বললাম"),
    ("অতএব,", "তাই,"),
    ("অতএব ", "তাই "),
    ("সুতরাং,", "তাই,"),
    ("সুতরাং ", "তাই "),
    ("অতঃপর", "এরপর"),
    ("সম্পাদন করেনি", "করতে পারেনি"),
    ("সম্পাদন করে", "করে ফেলে"),
    ("সম্পাদন করা", "করা"),
    ("লিপিবদ্ধ করার আদেশ দেন", "লিখে রাখতে বলেন"),
    ("লিপিবদ্ধ করেন", "লিখে রাখেন"),
    ("লিপিবদ্ধ করা", "লিখে রাখা"),
    ("বিনিময়ে", "বদলে"),
    ("ইচ্ছা পোষণ করেও", "ইচ্ছা করেও"),
    ("সংকল্প করেও", "নিয়ত করেও"),
    ("সংকল্প ব্যক্ত করেও", "নিয়ত করেও"),
    ("পরিত্যাগ করে", "ছেড়ে দেয়"),
    ("পরিত্যাগ করা", "ছেড়ে দেওয়া"),
    ("মহামান্বিত প্রভু", "আল্লাহ তাআলা"),
    ("প্রারম্ভে", "শুরুতে"),
    ("ক্ষমা প্রার্থনা", "মাফ চাওয়া"),
    ("ইহা", "এটা"),
    ("তাহা", "তা"),
    ("যাহা", "যা"),
    ("উহা", "ওটা"),
    ("করিয়া", "করে"),
    ("বলিয়া", "বলে"),
    ("যাইয়া", "গিয়ে"),
    ("হইয়া", "হয়ে"),
    ("ততক্ষন", "ততক্ষণ"),
    ("যতক্ষন", "যতক্ষণ"),
    ("ক্ষন", "ক্ষণ"),
    ("নামায", "নামাজ"),
    ("ওযু", "অজু"),
    ("অযু", "অজু"),
    ("রোযা", "রোজা"),
    ("যাকাত", "জাকাত"),
    ("হুযুর", "হুজুর"),
    ("মজলিস", "মজলিস"),
    ("কোরআন", "কুরআন"),
    ("জামা’আত", "জামাত"),
    ("জামা'আত", "জামাত"),
    ("দো’আ", "দোয়া"),
    ("দো'আ", "দোয়া"),
    ("রাদ্বিয়াল্লাহু", "রাদিয়াল্লাহু"),
    ("রাদিআল্লাহু", "রাদিয়াল্লাহু"),
    ("রাদিয়াল্লাহ ", "রাদিয়াল্লাহু "),
    ("সাল্লাল্লাহ ", "সাল্লাল্লাহু "),
    ("ওয়াসাল্লাম", "ওয়াসাল্লাম"),
    ("রিয়াদুস সালেহিন", "রিয়াদুস সালেহীন"),
    ("রিয়াদুস সালেহীন", "রিয়াদুস সালেহীন"),
    ("রিয়াদুস সালেহিন", "রিয়াদুস সালেহীন"),
    ("মুহামমাদ", "মুহাম্মদ"),
    ("ইহা ", "এটা "),
    (" (১-৪ খন্ড)", ""),
    (" (১-৪ খণ্ড)", ""),
    ("(১-৪ খন্ড)", ""),
    ("(১-৪ খণ্ড)", ""),
    ("১-৪ খন্ড", ""),
    ("১-৪ খণ্ড", ""),
]


def simplify_bookish_bangla(text: str) -> str:
    """Deterministic cleanup & standard Bangla spelling normalization for SPOKEN narration only.
    Never modifies verbatim SQLite `arabic_text` or `bangla_translation`.
    """
    out = text.strip()
    for src, dst in BOOKISH_REPLACEMENTS:
        out = out.replace(src, dst)
    # Normalize Bengali nukta/ya forms (য+় -> য়, ড+় -> ড়, ঢ+় -> ঢ়)
    out = out.replace("\u09af\u09bc", "\u09df").replace("\u09a1\u09bc", "\u09dc").replace("\u09a2\u09bc", "\u09dd")
    return " ".join(out.split())


def build_spoken_script_prompt(h: dict) -> str:
    return (
        "তুমি একজন সহজ-সরল, আন্তরিক বাংলাদেশি ইসলামিক আলোচক। "
        "নিচের সহীহ হাদিসটি পড়ে একটি ৩০–৪৫ সেকেন্ডের ভিডিওর জন্য ভয়েসওভার স্ক্রিপ্ট লেখো।\n\n"
        f"{SPOKEN_BANGLA_SYSTEM_RULES}\n\n"
        "ফরম্যাট (শুধু বাংলা, কোনো ইংরেজি নির্দেশ বা মেটা-কথা লিখবে না):\n"
        "[হুক]\n(১টি সহজ প্রশ্ন বা কথা যা দর্শকের মন ছুঁয়ে যায়)\n\n"
        "[হাদিস কথা]\n(সহজ ও স্বাভাবিক বাংলায় মূল হাদিসটি বুঝিয়ে বলো — সূত্রসহ)\n\n"
        "[নীরব বিরতি +400ms]\n\n"
        "[মূল শিক্ষা]\n(বাস্তব জীবনে আমরা কীভাবে এটা মেনে চলব — ২টি সহজ বাক্য)\n\n"
        "[শেষ কথা]\n(ছোট একটি দোয়া বা কল্যাণের ডাক + সূত্র)\n\n"
        f"গ্রন্থ: {h.get('book_name_bn', '')} | হাদিস নং: {h.get('hadith_number', '')} | "
        f"মান: {h.get('grade', '')} ({h.get('grade_source', '')})\n"
        f"রাবী: {h.get('narrator_bn', '')}\n"
        f"মূল বাংলা অনুবাদ (শুধু অর্থ বোঝার জন্য, হুবহু কপি করবে না): {h.get('bangla_translation', '')}\n"
    )

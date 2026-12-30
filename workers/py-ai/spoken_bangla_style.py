"""Shared Natural Everyday Bangladeshi Spoken Bangla rules & prompt builders.

Enforces the user's non-negotiable voice rule across ALL pipelines:
  - On-screen DB-locked Arabic & reference badge stay 100% VERBATIM from SQLite.
  - Spoken narration (`narration_bn`, `spoken_script_bn`) MUST be written in
    easy, natural, everyday Bangladeshi Bangla with correct spelling — the way
    two ordinary Bangladeshi people actually talk respectfully — NEVER heavy
    word-for-word archaic book prose!
"""

from __future__ import annotations

SPOKEN_BANGLA_SYSTEM_RULES = (
    "কঠোর ভাষা নীতি (অবশ্যই মানতে হবে):\n"
    "১. বইয়ের ভাষা হুবহু word-to-word পড়বে না।\n"
    "২. লেখাটা সহজ করে বলবে — যেন দুজন সাধারণ বাংলাদেশি মানুষ সম্মানের সাথে স্বাভাবিকভাবে কথা বলছে।\n"
    "৩. শুদ্ধ বাংলা বানান রাখবে, কিন্তু কঠিন ও পুরনো বইয়ের শব্দ বাদ দেবে "
    "(যেমন: 'অতএব', 'অতঃপর', 'সম্পাদন', 'লিপিবদ্ধ', 'বিনিময়ে', 'সংকল্প', 'ইচ্ছা পোষণ', "
    "'বিবৃত', 'মহামান্বিত প্রভু', 'পরিপ্রেক্ষিতে', 'প্রভৃতি', 'পরিত্যাগ', 'প্রারম্ভে')।\n"
    "৪. এর বদলে দৈনন্দিন সহজ শব্দ ব্যবহার করবে "
    "(যেমন: 'তাই', 'এরপর', 'করা', 'লিখে রাখা', 'বদলে', 'নিয়ত', 'বলা', 'আল্লাহ তাআলা', 'ছেড়ে দেওয়া', 'শুরুতে')।\n"
    "৫. বাক্য ছোট ও স্বাভাবিক রাখবে যাতে শুনতে আন্তরিক ও সহজে বোঝা যায়।\n"
    "৬. হাদিসের আসল অর্থ, নম্বর, রাবী বা গ্রেড কখনো বদলাবে না বা নতুন কিছু বানাবে না।"
)

BOOKISH_REPLACEMENTS: list[tuple[str, str]] = [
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
]


def simplify_bookish_bangla(text: str) -> str:
    """Light deterministic cleanup for fallback scripts when LLM isn't invoked."""
    out = text.strip()
    for src, dst in BOOKISH_REPLACEMENTS:
        out = out.replace(src, dst)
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

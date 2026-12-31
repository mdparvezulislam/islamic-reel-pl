"""36 Crisp Animated Gold & Emerald Islamic Symbolic SVG Icons & Ornaments.

Every icon uses purely symbolic, ethics-safe Islamic geometry/objects (zero human
faces, zero prophets/companions). Stored cleanly in Python + exported to
`assets-core/svg_icons/` and `library/svg_icons/` for universal reuse across
every video, preview, and UI card.
"""

from __future__ import annotations

import json
import pathlib
from typing import Any

SVG_DEFS = """<defs>
  <linearGradient id="ig-gold" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="#FFF5D4"/>
    <stop offset="46%" stop-color="#EFC66B"/>
    <stop offset="100%" stop-color="#A6701E"/>
  </linearGradient>
  <linearGradient id="ig-emerald" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" stop-color="#8EF2C9"/>
    <stop offset="55%" stop-color="#2FA67E"/>
    <stop offset="100%" stop-color="#0E4A39"/>
  </linearGradient>
  <linearGradient id="ig-amber" x1="0%" y1="0%" x2="0%" y2="100%">
    <stop offset="0%" stop-color="#FFE9A8"/>
    <stop offset="100%" stop-color="#D47E28"/>
  </linearGradient>
  <filter id="ig-glow" x="-30%" y="-30%" width="160%" height="160%">
    <feGaussianBlur stdDeviation="2.4" result="b"/>
    <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>"""

# Static clean SVG files exported for UI/asset catalog + dynamic animated JS formulas
ICON_CATALOG: list[dict[str, Any]] = [
    {"id": "book", "title_bn": "উন্মুক্ত হাদিস গ্রন্থ", "title_en": "Open Hadith Book", "themes": ["salah_quran", "knowledge_path", "universal_sanctuary"]},
    {"id": "rehal", "title_bn": "কাঠের রেহাল", "title_en": "Carved Rehal", "themes": ["salah_quran", "niyyah"]},
    {"id": "quill", "title_bn": "খাগের কলম ও কালি", "title_en": "Reed Pen", "themes": ["truth_amanah", "knowledge_path", "niyyah"]},
    {"id": "scroll", "title_bn": "মার্জিত স্ক্রল", "title_en": "Parchment Scroll", "themes": ["knowledge_path", "truth_amanah", "halal_justice"]},
    {"id": "scale_one", "title_bn": "আমলের পাল্লা (সমতা)", "title_en": "Balanced Scale", "themes": ["halal_justice", "truth_amanah", "niyyah"]},
    {"id": "scale_multi", "title_bn": "আমলের পাল্লা (বহুগুণ)", "title_en": "Weighted Good Scale", "themes": ["niyyah", "sadaqah", "akhirah_time"]},
    {"id": "hourglass", "title_bn": "সোনালী বালুঘড়ি", "title_en": "Hourglass of Time", "themes": ["akhirah_time", "sabr"]},
    {"id": "shield_heart", "title_bn": "সংরক্ষিত অন্তর", "title_en": "Guarded Heart Shield", "themes": ["niyyah", "sabr", "forgiveness_mercy"]},
    {"id": "mercy_drop", "title_bn": "রহমতের ফোঁটা", "title_en": "Mercy Water Drop", "themes": ["tawbah", "forgiveness_mercy", "nature_water"]},
    {"id": "rain_cloud", "title_bn": "রহমতের বৃষ্টি", "title_en": "Mercy Rain", "themes": ["tawbah", "nature_water", "sadaqah"]},
    {"id": "crescent", "title_bn": "বাঁকা চাঁদ ও তারা", "title_en": "Crescent & Star", "themes": ["ramadan_night", "universal_sanctuary", "hajj_haram"]},
    {"id": "lantern", "title_bn": "ঝুলন্ত লণ্ঠন", "title_en": "Brass Lantern", "themes": ["ramadan_night", "family_neighbor", "niyyah"]},
    {"id": "oil_lamp", "title_bn": "নূরের প্রদীপ", "title_en": "Oil Lamp", "themes": ["niyyah", "knowledge_path", "ramadan_night"]},
    {"id": "mihrab", "title_bn": "মাশরাবিয়া মেহরাব", "title_en": "Mihrab Arch", "themes": ["salah_quran", "hajj_haram", "universal_sanctuary"]},
    {"id": "mosque_dome", "title_bn": "মসজিদের গম্বুজ", "title_en": "Mosque Dome", "themes": ["salah_quran", "hajj_haram", "ramadan_night"]},
    {"id": "tasbih", "title_bn": "তাসবিহ দানা", "title_en": "Tasbih Beads", "themes": ["salah_quran", "ramadan_night", "tawbah"]},
    {"id": "seed_sprout", "title_bn": "অঙ্কুরিত বীজ", "title_en": "Sprouting Seed", "themes": ["sadaqah", "nature_water", "tawbah"]},
    {"id": "olive_tree", "title_bn": "সদকার বৃক্ষ", "title_en": "Olive Tree", "themes": ["sadaqah", "nature_water", "akhirah_time"]},
    {"id": "water_pitcher", "title_bn": "পানির পাত্র", "title_en": "Water Pitcher", "themes": ["sadaqah", "nature_water", "family_neighbor"]},
    {"id": "dates_bowl", "title_bn": "খেজুরের বাটি", "title_en": "Bowl of Dates", "themes": ["ramadan_night", "sadaqah", "family_neighbor"]},
    {"id": "dawn_sun", "title_bn": "ভোরের উদয়", "title_en": "Rising Dawn", "themes": ["tawbah", "akhirah_time", "universal_sanctuary"]},
    {"id": "open_door", "title_bn": "তাওবার দরজা", "title_en": "Open Door", "themes": ["tawbah", "forgiveness_mercy", "family_neighbor"]},
    {"id": "mountain", "title_bn": "অটল পাহাড়", "title_en": "Steadfast Mountain", "themes": ["sabr", "nature_water", "hajj_haram"]},
    {"id": "lighthouse", "title_bn": "হেদায়েতের বাতিঘর", "title_en": "Guiding Lighthouse", "themes": ["sabr", "knowledge_path", "niyyah"]},
    {"id": "compass", "title_bn": "পথনির্দেশক কম্পাস", "title_en": "Brass Compass", "themes": ["knowledge_path", "hajj_haram", "akhirah_time"]},
    {"id": "road_horizon", "title_bn": "সফর ও দিগন্ত", "title_en": "Path to Horizon", "themes": ["knowledge_path", "akhirah_time", "sabr"]},
    {"id": "key_lock", "title_bn": "আমানতের চাবি", "title_en": "Trust Key", "themes": ["truth_amanah", "tawbah", "halal_justice"]},
    {"id": "wax_seal", "title_bn": "মোম-সিল ওয়াদা", "title_en": "Promise Seal", "themes": ["truth_amanah", "halal_justice"]},
    {"id": "bridge", "title_bn": "সম্পর্কের সেতু", "title_en": "Stone Bridge", "themes": ["family_neighbor", "forgiveness_mercy"]},
    {"id": "home_arch", "title_bn": "পরিবারের নীড়", "title_en": "Home Courtyard", "themes": ["family_neighbor", "sadaqah"]},
    {"id": "mirror_pool", "title_bn": "স্বচ্ছ পানির আয়না", "title_en": "Still Water Mirror", "themes": ["forgiveness_mercy", "niyyah", "nature_water"]},
    {"id": "olive_leaf", "title_bn": "শান্তির পাতা", "title_en": "Peace Leaf", "themes": ["forgiveness_mercy", "nature_water", "akhirah_time"]},
    {"id": "pillar", "title_bn": "ন্যায়ের স্তম্ভ", "title_en": "Pillar of Justice", "themes": ["halal_justice", "sabr", "salah_quran"]},
    {"id": "coin_ring", "title_bn": "হালাল উপার্জন", "title_en": "Halal Coin Ring", "themes": ["halal_justice", "sadaqah"]},
    {"id": "star_eight", "title_bn": "নূরের অষ্টকোণ", "title_en": "Rub el Hizb Star", "themes": ["niyyah", "universal_sanctuary", "ramadan_night"]},
    {"id": "wave_calm", "title_bn": "শান্ত ঢেউ", "title_en": "Calm Waves", "themes": ["nature_water", "forgiveness_mercy", "sabr"]},
]

# Clean static SVG bodies (viewBox 0 0 80 80) for standalone icon catalog export
STATIC_ICON_PATHS: dict[str, str] = {
    "book": '<path d="M40 24c-9-7-19-8-30-5v35c11-3 21-1 30 6 9-7 19-9 30-6V19c-11-3-21-2-30 5z" fill="url(#ig-gold)" stroke="#FFF4D2" stroke-width="1.3"/><path d="M40 27c-8-5-16-6-25-4v26c9-2 17-1 25 5V27z" fill="#FFF4DC" opacity="0.9"/><path d="M40 27c8-5 16-6 25-4v26c-9-2-17-1-25 5V27z" fill="#EBD8A7" opacity="0.9"/><path d="M22 66l18-10 18 10" stroke="url(#ig-gold)" stroke-width="4.6" stroke-linecap="round" fill="none"/>',
    "rehal": '<path d="M16 62L40 42l24 20M22 44l18 14 18-14" stroke="url(#ig-gold)" stroke-width="4.2" stroke-linecap="round" fill="none"/><path d="M18 32c8-6 15-6 22 0 7-6 14-6 22 0v10c-8-4-15-4-22 2-7-6-14-6-22-2V32z" fill="url(#ig-emerald)" stroke="#FFF2CE" stroke-width="1.3"/>',
    "quill": '<path d="M14 65 Q30 59 58 64" stroke="#FFE6A2" stroke-width="2.6" fill="none" stroke-linecap="round"/><path d="M62 11C40 13 21 31 15 62l22-8c19-7 27-24 25-43z" fill="url(#ig-gold)" stroke="#FFF4D4" stroke-width="1.3"/><path d="M15 62L46 28" stroke="#FFF9E4" stroke-width="2.2" stroke-linecap="round"/>',
    "scroll": '<rect x="18" y="18" width="44" height="44" rx="4" fill="#F8E9C8" stroke="url(#ig-gold)" stroke-width="2.4"/><rect x="12" y="14" width="56" height="10" rx="5" fill="url(#ig-gold)"/><rect x="12" y="56" width="56" height="10" rx="5" fill="url(#ig-gold)"/><path d="M26 34h28M26 42h28M26 50h18" stroke="#8C5D18" stroke-width="2.2" stroke-linecap="round"/>',
    "scale_one": '<rect x="37" y="13" width="6" height="51" rx="3" fill="url(#ig-gold)"/><ellipse cx="40" cy="65" rx="18" ry="5" fill="url(#ig-gold)"/><rect x="11" y="21" width="58" height="5.5" rx="2.7" fill="url(#ig-gold)"/><path d="M16 26l-8 20h16l-8-20zM64 26l-8 20h16l-8-20z" fill="rgba(255,232,172,0.22)" stroke="url(#ig-gold)" stroke-width="1.8"/><ellipse cx="16" cy="46" rx="10" ry="3.5" fill="url(#ig-gold)"/><ellipse cx="64" cy="46" rx="10" ry="3.5" fill="url(#ig-emerald)"/>',
    "scale_multi": '<circle cx="40" cy="40" r="29" fill="none" stroke="#FFE394" stroke-width="1.4" opacity="0.55"/><rect x="37" y="13" width="6" height="51" rx="3" fill="url(#ig-gold)"/><ellipse cx="40" cy="65" rx="18" ry="5" fill="url(#ig-gold)"/><g transform="rotate(7 40 24)"><rect x="11" y="21" width="58" height="5.5" rx="2.7" fill="url(#ig-gold)"/><path d="M16 26l-8 20h16l-8-20zM64 26l-8 20h16l-8-20z" fill="rgba(255,232,172,0.26)" stroke="url(#ig-gold)" stroke-width="1.8"/><ellipse cx="16" cy="46" rx="10" ry="3.5" fill="url(#ig-gold)"/><ellipse cx="64" cy="46" rx="10" ry="3.5" fill="url(#ig-emerald)" stroke="#FFF2C6" stroke-width="1.3"/></g>',
    "hourglass": '<rect x="18" y="12" width="44" height="6" rx="3" fill="url(#ig-gold)"/><rect x="18" y="62" width="44" height="6" rx="3" fill="url(#ig-gold)"/><path d="M24 18h32c0 12-12 18-16 22 4 4 16 10 16 22H24c0-12 12-18 16-22-4-4-16-10-16-22z" fill="rgba(255,244,212,0.14)" stroke="url(#ig-gold)" stroke-width="2.2"/><path d="M30 24h20c-1 6-7 10-10 12-3-2-9-6-10-12zM28 60c2-7 8-10 12-12 4 2 10 5 12 12H28z" fill="url(#ig-amber)"/>',
    "shield_heart": '<path d="M40 9L14 20v20c0 17 11 26 26 32 15-6 26-15 26-32V20L40 9z" fill="url(#ig-gold)" stroke="#FFF4D2" stroke-width="1.5"/><path d="M40 16L20 24v16c0 13 8 20 20 25 12-5 20-12 20-25V24L40 16z" fill="url(#ig-emerald)"/><path d="M40 28l3.5 8 8.5 1-6.5 5.8 1.8 8.2L40 46.5 32.7 51l1.8-8.2L28 37l8.5-1L40 28z" fill="#FFE8A6"/>',
    "mercy_drop": '<ellipse cx="40" cy="62" rx="22" ry="6" fill="none" stroke="#FFE4A0" stroke-width="1.6" opacity="0.65"/><path d="M40 12C29 29 21 39 21 50a19 19 0 0038 0c0-11-8-21-19-38z" fill="url(#ig-gold)" stroke="#FFF5D6" stroke-width="1.4"/><path d="M33 44c0-7 4-13 7-18" stroke="#FFF9E6" stroke-width="2.4" stroke-linecap="round" opacity="0.8"/>',
    "rain_cloud": '<path d="M22 42h36a11 11 0 001-22 15 15 0 00-29-3 10 10 0 00-8 25z" fill="url(#ig-gold)" opacity="0.9"/><path d="M26 50l-3 11M40 50l-3 14M54 50l-3 11" stroke="url(#ig-emerald)" stroke-width="3.2" stroke-linecap="round"/>',
    "crescent": '<path d="M47 11a28 28 0 1018 50A22 22 0 1147 11z" fill="url(#ig-gold)" stroke="#FFF4D4" stroke-width="1.4"/><path d="M57 16l3 7 7 3-7 3-3 7-3-7-7-3 7-3 3-7z" fill="url(#ig-emerald)" stroke="#FFF4D4" stroke-width="1.2"/>',
    "lantern": '<path d="M40 8v9M31 17h18l4 8H27l4-8z" stroke="url(#ig-gold)" stroke-width="2.4" fill="url(#ig-gold)"/><rect x="24" y="25" width="32" height="33" rx="6" fill="rgba(255,216,122,0.22)" stroke="url(#ig-gold)" stroke-width="2.6"/><path d="M40 34c4 5 6 8 6 11a6 6 0 11-12 0c0-3 2-6 6-11z" fill="url(#ig-amber)" filter="url(#ig-glow)"/><path d="M26 58h28l-5 8H31l-5-8z" fill="url(#ig-gold)"/>',
    "oil_lamp": '<ellipse cx="40" cy="60" rx="20" ry="6" fill="url(#ig-gold)"/><path d="M18 48c6 10 38 10 44 0-6-8-12-10-22-10s-16 2-22 10z" fill="url(#ig-gold)" stroke="#FFF4D4" stroke-width="1.2"/><path d="M40 16c5 7 8 12 8 16a8 8 0 11-16 0c0-4 3-9 8-16z" fill="url(#ig-amber)" filter="url(#ig-glow)"/>',
    "mihrab": '<path d="M18 68V34C18 20 30 14 40 8c10 6 22 12 22 26v34H18z" fill="rgba(255,232,174,0.16)" stroke="url(#ig-gold)" stroke-width="2.8"/><path d="M26 68V37c0-10 8-14 14-19 6 5 14 9 14 19v31H26z" fill="url(#ig-emerald)" opacity="0.65"/><circle cx="40" cy="36" r="5" fill="#FFE8A6"/>',
    "mosque_dome": '<path d="M14 54c0-18 14-24 26-34 12 10 26 16 26 34H14z" fill="url(#ig-gold)" stroke="#FFF4D4" stroke-width="1.4"/><rect x="12" y="54" width="56" height="10" rx="2" fill="url(#ig-emerald)" stroke="url(#ig-gold)" stroke-width="1.4"/><path d="M40 12v8M37 13a4 4 0 105 4" stroke="#FFF4D4" stroke-width="2" fill="none"/>',
    "tasbih": '<circle cx="40" cy="38" r="21" fill="none" stroke="url(#ig-gold)" stroke-width="2" stroke-dasharray="1 10" stroke-linecap="round"/><circle cx="40" cy="17" r="4" fill="url(#ig-emerald)"/><circle cx="55" cy="23" r="4" fill="url(#ig-gold)"/><circle cx="61" cy="38" r="4" fill="url(#ig-gold)"/><circle cx="55" cy="53" r="4" fill="url(#ig-gold)"/><circle cx="25" cy="53" r="4" fill="url(#ig-gold)"/><circle cx="19" cy="38" r="4" fill="url(#ig-gold)"/><circle cx="25" cy="23" r="4" fill="url(#ig-gold)"/><path d="M40 59v12M36 69l4 4 4-4" stroke="url(#ig-gold)" stroke-width="2.4" stroke-linecap="round" fill="none"/>',
    "seed_sprout": '<path d="M16 62c14-4 34-4 48 0" stroke="url(#ig-gold)" stroke-width="3.6" stroke-linecap="round"/><path d="M40 60V34" stroke="url(#ig-emerald)" stroke-width="3.6" stroke-linecap="round"/><path d="M40 42C24 42 18 28 18 22c12 0 22 8 22 20zM40 36c0-14 10-22 22-22 0 12-8 22-22 22z" fill="url(#ig-emerald)" stroke="#FFF2C8" stroke-width="1.2"/>',
    "olive_tree": '<path d="M36 64V40h8v24M24 64h32" stroke="url(#ig-gold)" stroke-width="3.5" stroke-linecap="round" fill="none"/><circle cx="40" cy="28" r="18" fill="url(#ig-emerald)" stroke="url(#ig-gold)" stroke-width="1.6"/><circle cx="28" cy="36" r="11" fill="url(#ig-emerald)" opacity="0.9"/><circle cx="52" cy="36" r="11" fill="url(#ig-emerald)" opacity="0.9"/>',
    "water_pitcher": '<path d="M32 16h16l-2 10c10 4 14 14 12 26-2 8-8 12-18 12s-16-4-18-12c-2-12 2-22 12-26l-2-10z" fill="url(#ig-gold)" stroke="#FFF4D2" stroke-width="1.3"/><path d="M54 32c8 0 10 12 2 18" stroke="url(#ig-gold)" stroke-width="3.2" fill="none"/><path d="M22 24c-6 4-9 10-9 18" stroke="#8EF2C9" stroke-width="2.6" stroke-linecap="round" fill="none"/>',
    "dates_bowl": '<path d="M16 42h48c-2 16-12 22-24 22S18 58 16 42z" fill="url(#ig-gold)" stroke="#FFF4D4" stroke-width="1.4"/><ellipse cx="32" cy="38" rx="9" ry="5" fill="#6B3D1A" stroke="#F4CF80" stroke-width="1"/><ellipse cx="47" cy="37" rx="9" ry="5" fill="#5A3013" stroke="#F4CF80" stroke-width="1"/><ellipse cx="40" cy="32" rx="8" ry="5" fill="#7D4920" stroke="#FFE7A6" stroke-width="1"/>',
    "dawn_sun": '<path d="M10 56h60" stroke="url(#ig-gold)" stroke-width="2.8" stroke-linecap="round"/><path d="M20 56a20 20 0 0140 0" fill="url(#ig-amber)" stroke="#FFF4D4" stroke-width="1.4"/><path d="M40 16v12M19 25l8 8M61 25l-8 8M10 42h10M60 42h10" stroke="#FFE59D" stroke-width="2.6" stroke-linecap="round"/>',
    "open_door": '<path d="M20 68V26c0-10 10-16 20-16s20 6 20 16v42H20z" fill="rgba(255,228,154,0.22)" stroke="url(#ig-gold)" stroke-width="2.6"/><path d="M20 26l16 8v34l-16-4V26z" fill="url(#ig-gold)"/><circle cx="31" cy="48" r="2.2" fill="#473010"/><path d="M44 26l10 12-10 14" stroke="#FFF4D2" stroke-width="2" fill="none" opacity="0.8"/>',
    "mountain": '<path d="M8 62L31 20l13 24 8-13 20 31H8z" fill="url(#ig-gold)" stroke="#FFF4D2" stroke-width="1.3"/><path d="M31 20l7 13-7 3-7-3 7-13z" fill="#FFF7DE"/><path d="M8 62h64" stroke="url(#ig-emerald)" stroke-width="3" stroke-linecap="round"/>',
    "lighthouse": '<path d="M33 64l4-36h6l4 36H33z" fill="url(#ig-gold)" stroke="#FFF4D2" stroke-width="1.2"/><rect x="31" y="20" width="18" height="9" rx="2" fill="url(#ig-emerald)"/><circle cx="40" cy="24" r="4" fill="#FFF6C8" filter="url(#ig-glow)"/><path d="M31 24L10 15v18l21-9zM49 24l21-9v18l-21-9z" fill="rgba(255,232,158,0.34)"/>',
    "compass": '<circle cx="40" cy="40" r="26" fill="rgba(16,24,22,0.55)" stroke="url(#ig-gold)" stroke-width="2.8"/><path d="M40 20l6 20-6 20-6-20 6-20z" fill="url(#ig-gold)"/><path d="M40 20l6 20-6-3-6 3 6-20z" fill="url(#ig-emerald)"/><circle cx="40" cy="40" r="3" fill="#FFF6D6"/>',
    "road_horizon": '<path d="M10 38h60" stroke="#FFE59D" stroke-width="2" opacity="0.65"/><path d="M14 68L36 38h8l22 30H14z" fill="url(#ig-gold)" opacity="0.88"/><path d="M40 42v24" stroke="#1E180B" stroke-width="2.4" stroke-dasharray="5 5"/>',
    "key_lock": '<circle cx="28" cy="40" r="14" fill="none" stroke="url(#ig-gold)" stroke-width="4.5"/><path d="M42 40h26M58 40v11M65 40v8" stroke="url(#ig-gold)" stroke-width="4.5" stroke-linecap="round"/><circle cx="28" cy="40" r="5" fill="url(#ig-emerald)"/>',
    "wax_seal": '<circle cx="40" cy="36" r="18" fill="url(#ig-amber)" stroke="#FFF2CC" stroke-width="2"/><path d="M32 52l-5 17 13-7 13 7-5-17" fill="url(#ig-gold)"/><path d="M40 26l3 7 7 1-5 5 1 7-6-3.5L34 46l1-7-5-5 7-1 3-7z" fill="#FFF4D2"/>',
    "bridge": '<path d="M10 52h60" stroke="url(#ig-gold)" stroke-width="4.5" stroke-linecap="round"/><path d="M14 52V36c14 0 18-10 26-10s12 10 26 10v16" fill="none" stroke="url(#ig-gold)" stroke-width="2.8"/><path d="M22 52a18 14 0 0136 0" fill="url(#ig-emerald)" opacity="0.5"/>',
    "home_arch": '<path d="M16 40L40 16l24 24v26H16V40z" fill="url(#ig-gold)" stroke="#FFF4D4" stroke-width="1.4"/><path d="M32 66V48a8 8 0 0116 0v18H32z" fill="url(#ig-emerald)"/>',
    "mirror_pool": '<ellipse cx="40" cy="40" rx="28" ry="18" fill="url(#ig-emerald)" opacity="0.65" stroke="url(#ig-gold)" stroke-width="2.5"/><ellipse cx="40" cy="40" rx="16" ry="9" fill="none" stroke="#FFF4D4" stroke-width="1.6" opacity="0.8"/><path d="M34 38h12" stroke="#FFE8A6" stroke-width="2.2" stroke-linecap="round"/>',
    "olive_leaf": '<path d="M18 62C18 32 36 16 62 16c0 26-16 44-44 46z" fill="url(#ig-emerald)" stroke="url(#ig-gold)" stroke-width="2"/><path d="M18 62L58 20" stroke="#FFF4D4" stroke-width="2" stroke-linecap="round"/>',
    "pillar": '<rect x="22" y="14" width="36" height="8" rx="2" fill="url(#ig-gold)"/><rect x="28" y="22" width="24" height="36" fill="url(#ig-emerald)" stroke="url(#ig-gold)" stroke-width="1.8"/><path d="M36 22v36M44 22v36" stroke="#FFF4D4" stroke-width="1.2" opacity="0.5"/><rect x="20" y="58" width="40" height="8" rx="2" fill="url(#ig-gold)"/>',
    "coin_ring": '<circle cx="40" cy="40" r="24" fill="url(#ig-gold)" stroke="#FFF4D2" stroke-width="2"/><circle cx="40" cy="40" r="16" fill="none" stroke="#8C5D18" stroke-width="1.8" stroke-dasharray="4 3"/><path d="M40 28l3.5 8 8.5 1-6.5 5.8 1.8 8.2L40 46.5 32.7 51l1.8-8.2L28 37l8.5-1L40 28z" fill="url(#ig-emerald)"/>',
    "star_eight": '<rect x="21" y="21" width="38" height="38" fill="none" stroke="url(#ig-gold)" stroke-width="2.8"/><rect x="21" y="21" width="38" height="38" transform="rotate(45 40 40)" fill="none" stroke="url(#ig-gold)" stroke-width="2.8"/><circle cx="40" cy="40" r="9" fill="url(#ig-emerald)" stroke="#FFF4D4" stroke-width="1.5"/>',
    "wave_calm": '<path d="M12 32c8-8 16 8 24 0s16 8 24 0 8 4 8 4M12 46c8-8 16 8 24 0s16 8 24 0" fill="none" stroke="url(#ig-gold)" stroke-width="3.2" stroke-linecap="round"/><path d="M16 58c8-6 16 6 24 0s16 6 24 0" fill="none" stroke="url(#ig-emerald)" stroke-width="2.6" stroke-linecap="round"/>',
}


def build_static_svg(icon_id: str) -> str:
    body = STATIC_ICON_PATHS.get(icon_id) or STATIC_ICON_PATHS["star_eight"]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 80" width="80" height="80">{SVG_DEFS}{body}</svg>\n'


def export_svg_library(repo_dir: pathlib.Path, vault_dir: pathlib.Path) -> list[dict[str, Any]]:
    """Exports all 36 reusable crisp gold/emerald SVG icons + manifest.json."""
    repo_dir.mkdir(parents=True, exist_ok=True)
    vault_dir.mkdir(parents=True, exist_ok=True)
    exported: list[dict[str, Any]] = []
    for meta in ICON_CATALOG:
        svg_text = build_static_svg(meta["id"])
        filename = f"{meta['id']}.svg"
        rp = repo_dir / filename
        vp = vault_dir / filename
        rp.write_text(svg_text, encoding="utf-8")
        vp.write_text(svg_text, encoding="utf-8")
        exported.append({**meta, "file_name": filename, "repo_path": str(rp), "vault_path": str(vp)})
    manifest = {"schema_version": "1.0.0", "count": len(exported), "icons": exported}
    (repo_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (vault_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return exported


def js_icon_renderer_source() -> str:
    """Returns JS code providing animated versions of all 36 SVG icons for `window.__setTime(t)`."""
    paths_json = json.dumps(STATIC_ICON_PATHS, ensure_ascii=False)
    defs_json = json.dumps(SVG_DEFS, ensure_ascii=False)
    return f"""
const ICON_DEFS = {defs_json};
const ICON_PATHS = {paths_json};
function renderIconSvg(kind, t, localT) {{
  const key = ICON_PATHS[kind] ? kind : 'star_eight';
  const breathe = 1 + 0.045 * Math.sin(t * 1.9);
  const sway = Math.sin(t * 1.15) * (key.includes('scale') ? 3.2 : (key === 'lantern' ? 3.6 : 1.6));
  const lift = Math.sin(t * 1.45) * 2.2;
  const glowRing = `<circle cx="40" cy="40" r="${{(28 + Math.sin(t * 1.8) * 3).toFixed(1)}}" fill="none" stroke="rgba(255,228,154,0.22)" stroke-width="1.2"/>`;
  return `<svg viewBox="0 0 80 80" width="76" height="76">${{ICON_DEFS}}${{glowRing}}<g transform="translate(40 ${{(40 + lift).toFixed(2)}}) rotate(${{sway.toFixed(2)}}) scale(${{breathe.toFixed(3)}}) translate(-40 -40)">${{ICON_PATHS[key]}}</g></svg>`;
}}
"""


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parents[2]
    data_dir = pathlib.Path.home() / "Library/Application Support/com.projuktilabs.islamic-reel-pl"
    res = export_svg_library(root / "assets-core/svg_icons", data_dir / "library/svg_icons")
    print(f"Exported {len(res)} animated Islamic SVG icons.")

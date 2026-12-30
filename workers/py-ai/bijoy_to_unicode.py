"""Pure-Python Bijoy (SutonnyMJ) to Unicode Bangla converter.

Handles common SutonnyMJ vowel signs (কার), pre-base kar reordering
(ি, ে, ৈ, ো, ৌ), reph (র্), conjunct glyphs, phola signs, Bangla digits,
and Dari punctuation without any external dependencies.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Pre-base vowel signs (কার) that appear BEFORE the consonant/conjunct in Bijoy
# visual order and MUST move AFTER the consonant/conjunct in Unicode logical order.
PRE_BASE_KARS: frozenset[str] = frozenset({"ি", "ে", "ৈ"})

# Post-base vowel signs that combine with pre-base 'ে' in Bijoy to form 'ো' / 'ৌ'.
E_KAR_COMBINATIONS: dict[str, str] = {
    "া": "ো",
    "ৗ": "ৌ",
}

# All Unicode Bangla consonants (ব্যঞ্জনবর্ণ) used when scanning clusters.
BANGLA_CONSONANTS: frozenset[str] = frozenset(
    "কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহড়ঢ়য়ৎ"
    + "কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহড়ঢ়য়"
)

# Multi-character Bijoy sequences mapped BEFORE single-character tokens.
# Ordered longest-first at runtime.
MULTI_CHAR_MAP: dict[str, str] = {
    # Vowel combinations with অ / আ
    "Av": "আ",
    "A": "অ",
    # Common SutonnyMJ conjuncts & special glyphs
    "¶": "ক্ষ",
    "ÿ": "ক্ষ",
    "Á": "জ্ঞ",
    "±": "ক্ত",
    "µ": "ক্র",
    "K¬": "ক্ল",
    "½": "ঙ্গ",
    "¼": "ঙ্ক",
    "”P": "চ্চ",
    "”Q": "চ্ছ",
    "¾": "জ্জ",
    "Â": "ঞ্চ",
    "Ã": "ঞ্জ",
    "Æ": "ট্ট",
    "Ç": "ড্ড",
    "È": "ণ্ঠ",
    "Ð": "ণ্ড",
    "Ë": "ত্ত",
    "Í": "ত্থ",
    "Î": "ত্র",
    "Ï": "দ্দ",
    "×": "দ্ধ",
    "Ø": "দ্ব",
    "`ª": "দ্র",
    "šÍ": "ন্ত",
    "š’": "ন্থ",
    "›`": "ন্দ",
    "Ü": "ন্ধ",
    "bœ": "ন্ন",
    "b¥": "ন্ম",
    "ß": "প্ত",
    "cÖ": "প্র",
    "c¬": "প্ল",
    "e×": "ব্ধ",
    "eª": "ব্র",
    "e¬": "ব্ল",
    "¤¢": "ম্ভ",
    "¤§": "ম্ম",
    "¤ª": "ম্র",
    "jø": "ল্ল",
    "ð": "শ্চ",
    "kø": "শ্ল",
    "ô": "ষ্ঠ",
    "ó": "ষ্ট",
    "ò": "ষ্ণ",
    "®ú": "ষ্প",
    "®‹": "স্ক",
    "¯Í": "স্ত",
    "¯’": "স্থ",
    "¯œ": "স্ন",
    "¯ú": "স্প",
    "¯ª": "স্র",
    "¯^": "স্ব",
    "n¥": "হ্ম",
    "nª": "হ্র",
    "nœ": "হ্ন",
    # Common multi-byte consonant forms in SutonnyMJ
    "Z¡": "ত্ব",
    "š‘": "ন্তু",
    "›`ª": "ন্দ্র",
    "”Q¡": "চ্ছ্ব",
    "wµ": "ক্রি",
    "cwi": "পরি",
    "cÖwZ": "প্রতি",
    "iv": "রা",
    "nv": "হা",
    "qv": "য়া",
    "Kv": "কা",
    "mv": "সা",
    "gv": "মা",
    "ev": "বা",
    "Zv": "তা",
    "bv": "না",
    "dv": "ফা",
    "cv": "পা",
    "Lv": "খা",
    "Mv": "গা",
    "Nv": "ঘা",
    "Pv": "চা",
    "Qv": "ছা",
    "Rv": "জা",
    "Sv": "ঝা",
    "Uv": "টা",
    "Vv": "ঠা",
    "Wv": "ডা",
    "Xv": "ঢা",
    "Yv": "ণা",
    "Tv": "থা",
    "`v": "দা",
    "av": "ধা",
    "fv": "ভা",
    "hv": "যা",
    "jv": "লা",
    "kv": "শা",
    "lv": "ষা",
    "‡K": "কে",
    "‡M": "গে",
    "‡N": "ঘে",
    "‡P": "চে",
    "‡Q": "ছে",
    "‡R": "জে",
    "‡Z": "তে",
    "‡`": "দে",
    "‡a": "ধে",
    "‡b": "নে",
    "‡c": "পে",
    "‡d": "ফে",
    "‡e": "বে",
    "‡f": "ভে",
    "‡g": "মে",
    "‡h": "যে",
    "‡i": "রে",
    "‡j": "লে",
    "‡k": "শে",
    "‡m": "সে",
    "‡n": "হে",
}

# Single-character Bijoy (SutonnyMJ) -> Unicode mapping.
SINGLE_CHAR_MAP: dict[str, str] = {
    # Independent vowels
    "A": "অ",
    "B": "ই",
    "C": "ঈ",
    "D": "উ",
    "E": "ঊ",
    "F": "ঋ",
    "G": "এ",
    "H": "ঐ",
    "I": "ও",
    "J": "ঔ",
    # Consonants
    "K": "ক",
    "L": "খ",
    "M": "গ",
    "N": "ঘ",
    "O": "ঙ",
    "P": "চ",
    "Q": "ছ",
    "R": "জ",
    "S": "ঝ",
    "T": "ঞ",
    "U": "ট",
    "V": "ঠ",
    "W": "ড",
    "X": "ঢ",
    "Y": "ণ",
    "Z": "ত",
    "_": "থ",
    "`": "দ",
    "a": "ধ",
    "b": "ন",
    "c": "প",
    "d": "ফ",
    "e": "ব",
    "f": "ভ",
    "g": "ম",
    "h": "য",
    "i": "র",
    "j": "ল",
    "k": "শ",
    "l": "ষ",
    "m": "স",
    "n": "হ",
    "o": "ড়",
    "p": "ঢ়",
    "q": "য়",
    "r": "ৎ",
    # Nasal / visarga / chandrabindu / hasanta
    "s": "ং",
    "t": "ঃ",
    "u": "ঁ",
    "†": "ে",
    "‡": "ে",
    "ˆ": "ৈ",
    "‰": "ৈ",
    # Vowel signs (কার)
    "v": "া",
    "w": "ি",
    "x": "ী",
    "y": "ু",
    "z": "ূ",
    "~": "ূ",
    "„": "ৃ",
    "…": "ৃ",
    "Š": "ৗ",
    # Phola & special combining markers
    "¨": "্য",
    "ª": "্র",
    "«": "্র",
    "Ö": "্র",
    "¦": "্ব",
    "^": "্ব",
    "œ": "্ন",
    "¥": "্ম",
    "ø": "্ল",
    "¬": "্ল",
    "Ÿ": "্ব",
    # Reph marker (moved BEFORE preceding consonant/conjunct in post-pass)
    "©": "\uE000",  # internal sentinel for reph 'র্'
    # Hasanta / conjunct joiner
    "&": "্",
    # Punctuation
    "|": "।",
    "\\|": "।",
}

DIGIT_MAP: dict[str, str] = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")

# Compile longest-first token regex.
_ALL_TOKENS = sorted(
    set(MULTI_CHAR_MAP.keys()) | set(SINGLE_CHAR_MAP.keys()),
    key=len,
    reverse=True,
)
_TOKEN_MAP = {**SINGLE_CHAR_MAP, **MULTI_CHAR_MAP}
_TOKEN_PATTERN = re.compile("|".join(re.escape(k) for k in _ALL_TOKENS))

# Unique SutonnyMJ visual markers rarely found in clean Unicode Bangla.
_BIJOY_MARKER_RE = re.compile(r"[‡†‰ˆ¨©ª«ÖAv]|(?<![A-Za-z])[Kwxy][KLMNOPQRSTUVWXYZ_`a-q]")


def _is_bangla_consonant(ch: str) -> bool:
    return ch in BANGLA_CONSONANTS or ("\u0995" <= ch <= "\u09B9") or ch in ("ড়", "ঢ়", "য়", "ড়", "ঢ়", "য়")


def _reorder_pre_base_kars(text: str) -> str:
    """Reorder pre-base vowel signs (ি, ে, ৈ) after consonant/conjunct clusters.

    Also folds visual 'ে + consonant_cluster + া' -> 'consonant_cluster + ো'
    and 'ে + consonant_cluster + ৗ' -> 'consonant_cluster + ৌ'.
    """
    chars = list(text)
    out: list[str] = []
    i = 0
    n = len(chars)

    while i < n:
        ch = chars[i]
        if ch in PRE_BASE_KARS and i + 1 < n and _is_bangla_consonant(chars[i + 1]):
            kar = ch
            # Consume full consonant/conjunct cluster (C (্ C)*)
            j = i + 1
            cluster = [chars[j]]
            j += 1
            while j < n:
                if chars[j] == "্" and j + 1 < n and _is_bangla_consonant(chars[j + 1]):
                    cluster.append("্")
                    cluster.append(chars[j + 1])
                    j += 2
                elif chars[j] == "\u09BC":  # nukta
                    cluster.append(chars[j])
                    j += 1
                else:
                    break
            # Fold ে + cluster + া/ৗ into ো/ৌ
            if kar == "ে" and j < n and chars[j] in E_KAR_COMBINATIONS:
                kar = E_KAR_COMBINATIONS[chars[j]]
                j += 1
            out.extend(cluster)
            out.append(kar)
            i = j
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _reorder_reph(text: str) -> str:
    """Move Bijoy reph sentinel ('\uE000') BEFORE the preceding consonant/conjunct cluster."""
    out: list[str] = []
    for ch in text:
        if ch != "\uE000":
            out.append(ch)
            continue

        # Walk backward over any trailing vowel signs and the consonant cluster.
        idx = len(out)
        # Skip trailing vowel signs / chandrabindu / anusvara
        while idx > 0 and out[idx - 1] in "ািীুূৃেৈোৌৗংঃঁ":
            idx -= 1
        # Step back over the cluster (C (্ C)*)
        if idx > 0 and _is_bangla_consonant(out[idx - 1]):
            idx -= 1
            while idx >= 2 and out[idx - 1] == "্" and _is_bangla_consonant(out[idx - 2]):
                idx -= 2
            out.insert(idx, "র্")
        else:
            out.append("র্")
    return "".join(out)


def _normalize_bangla_unicode(text: str) -> str:
    """Apply minor cleanup for visual sequences produced by SutonnyMJ."""
    # Collapse duplicate hasanta and convert precomposed ো/ৌ sequences.
    text = text.replace("্্", "্")
    text = text.replace("ো", "ো").replace("ৌ", "ৌ")
    # Remove any stray sentinel.
    text = text.replace("\uE000", "র্")
    return text


def looks_like_bijoy(text: str) -> bool:
    """Heuristic detector returning True when text appears to be SutonnyMJ/Bijoy encoded."""
    stripped = text.strip()
    if not stripped:
        return False
    bangla_chars = sum(1 for c in stripped if "\u0980" <= c <= "\u09FF")
    ratio = bangla_chars / len(stripped)
    if ratio >= 0.35:
        return False
    markers = len(_BIJOY_MARKER_RE.findall(stripped))
    return markers >= 2 or any(m in stripped for m in ("‡", "†", "‰", "¨", "©", "ª", "Av"))


def bijoy_to_unicode(text: str, convert_digits: bool = True) -> str:
    """Convert SutonnyMJ (Bijoy) encoded text into valid Unicode Bangla.

    Preserves clean whitespace and handles vowel signs, pre-base kar reordering,
    reph (র্), common conjuncts, and optional Bangla digit conversion.
    """
    if not text:
        return ""

    # Step 1: Map Bijoy glyph tokens longest-first.
    mapped = _TOKEN_PATTERN.sub(lambda m: _TOKEN_MAP[m.group(0)], text)

    # Step 2: Reorder pre-base vowel signs (ি, ে, ৈ) and fold ো / ৌ.
    reordered = _reorder_pre_base_kars(mapped)

    # Step 3: Reorder reph (র্) BEFORE its consonant/conjunct cluster.
    with_reph = _reorder_reph(reordered)

    # Step 4: Normalize duplicates and optionally convert ASCII digits.
    normalized = _normalize_bangla_unicode(with_reph)
    if convert_digits:
        normalized = normalized.translate(DIGIT_MAP)
    return normalized


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert Bijoy (SutonnyMJ) text to Unicode Bangla.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--text", help="Raw Bijoy string to convert.")
    group.add_argument("--file", type=Path, help="UTF-8/Latin-1 text file to convert.")
    parser.add_argument("--keep-digits", action="store_true", help="Do not convert ASCII digits to Bangla.")
    args = parser.parse_args()

    raw = args.text if args.text is not None else args.file.read_text(encoding="utf-8", errors="replace")
    print(bijoy_to_unicode(raw, convert_digits=not args.keep_digits))
    return 0


if __name__ == "__main__":
    sys.exit(main())

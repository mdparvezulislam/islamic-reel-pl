#!/usr/bin/env python3
"""Dynamic Local Visual Asset Registry, 626-Hadith Auto-Tagger & Anti-Repetition Matcher.

Manages the SQLite `visual_assets` table in `vault/hadith_studio.db`, seeds the
4 curated core plates + 36 animated Islamic SVG icons, auto-tags all Hadiths with
canonical visual motifs, and chooses the best non-repetitive photorealistic plate
+ SVG icon + FX preset for every beat in every video.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import sqlite3
from datetime import datetime, timezone
from typing import Any

import svg_icon_library

REPO = pathlib.Path(__file__).resolve().parents[2]
CORE_SCENES_DIR = REPO / "assets-core/scenes"
DATA_DIR = pathlib.Path.home() / "Library/Application Support/com.projuktilabs.islamic-reel-pl"
DB_PATH = DATA_DIR / "vault/hadith_studio.db"
PLATES_DIR = DATA_DIR / "library/scene_plates"
SVG_VAULT_DIR = DATA_DIR / "library/svg_icons"
SVG_REPO_DIR = REPO / "assets-core/svg_icons"

# Canonical motif keyword map distilled directly from the 626 Riyadus Saleheen Hadiths
MOTIF_KEYWORDS: dict[str, list[str]] = {
    "akhirah_time": ["মৃত্যু", "কবর", "আখিরাত", "কিয়ামত", "কিয়ামত", "জান্নাত", "জাহান্নাম", "দুনিয়া", "দুনিয়া", "বয়স", "সময়", "সময়", "ক্ষতি"],
    "forgiveness_mercy": ["রাগ", "ক্রোধ", "বিনয়", "বিনয়", "অহংকার", "সালাম", "হাসি", "নম্র", "দয়া", "দয়া", "মাফ", "সহনশীল"],
    "sadaqah": ["দান", "সদকা", "সাদাকা", "যাকাত", "জাকাত", "খরচ", "রিযিক", "রিজিক", "ভিক্ষা", "গরীব", "দরিদ্র", "উপকার"],
    "truth_amanah": ["সত্য", "মিথ্যা", "আমানত", "খেয়ানত", "গীবত", "জিহ্বা", "জবান", "চুপ", "নীরব", "কথা", "প্রতিশ্রুতি", "ওয়াদা", "অঙ্গিকার"],
    "family_neighbor": ["মাতা", "পিতা", "মা-", "বাবা", "স্ত্রী", "সন্তান", "প্রতিবেশী", "আত্মীয়", "আত্মীয়", "এতিম", "ইয়াতীম", "পরিবার", "ভরণ পোষণ"],
    "nature_water": ["গাছ", "বৃক্ষ", "পানি", "নদী", "সমুদ্র", "পাখি", "বৃষ্টি", "আকাশ", "জমিন", "পাহাড়", "পাহাড়", "বাগান", "ফল", "খেজুর", "ফসল"],
    "salah_quran": ["নামায", "নামাজ", "সালাত", "মসজিদ", "কুরআন", "কোরআন", "যিকির", "জিকির", "সিজদা", "রুকু", "ওযু", "অজু", "তাসবিহ"],
    "halal_justice": ["হালাল", "হারাম", "সুদ", "ব্যবসা", "বিচার", "শাসক", "ইনসাফ", "ন্যায়", "ন্যায়", "হক", "আদালত", "ঘুষ"],
    "ramadan_night": ["রোযা", "রোজা", "সিয়াম", "সিয়াম", "রমজান", "রমযান", "ইফতার", "সেহরি", "তাহাজ্জুদ", "রাত", "কদর", "রাত্রি"],
    "knowledge_path": ["রাস্তা", "পথ", "সফর", "ভ্রমণ", "জ্ঞান", "ইলম", "আলেম", "হিদায়াত", "হেদায়েত", "নক্ষত্র", "শিক্ষা", "তালাশ"],
    "hajj_haram": ["হজ্জ", "হজ্ব", "কাবা", "মক্কা", "মদীনা", "মদিনা", "উমরাহ", "তাওয়াফ", "হারামাইন"],
    "niyyah": ["নিয়ত", "নিয়ত", "ইখলাস", "অন্তর", "ক্বলব", "কলব", "হৃদয়", "হৃদয়", "আলো", "নূর", "একনিষ্ঠ"],
    "tawbah": ["তাওবা", "তওবা", "ক্ষমা", "মাগফিরাত", "দোয়া", "দোয়া", "রহমত", "রহম", "কান্না", "ইস্তিগফার"],
    "sabr": ["সবর", "ধৈর্য", "বিপদ", "মুসিবত", "পরীক্ষা", "কষ্ট", "দুঃখ", "মুজাহাদা", "সাহস", "তাওয়াক্কুল"],
}

MOTIF_DEFAULT_ICONS: dict[str, list[str]] = {
    "akhirah_time": ["hourglass", "dawn_sun", "road_horizon", "olive_leaf"],
    "forgiveness_mercy": ["mirror_pool", "olive_leaf", "open_door", "mercy_drop"],
    "sadaqah": ["seed_sprout", "olive_tree", "water_pitcher", "scale_multi"],
    "truth_amanah": ["quill", "key_lock", "wax_seal", "scale_one"],
    "family_neighbor": ["home_arch", "bridge", "lantern", "dates_bowl"],
    "nature_water": ["rain_cloud", "mercy_drop", "wave_calm", "olive_tree"],
    "salah_quran": ["rehal", "mihrab", "mosque_dome", "tasbih"],
    "halal_justice": ["scale_one", "pillar", "coin_ring", "scroll"],
    "ramadan_night": ["crescent", "lantern", "dates_bowl", "tasbih"],
    "knowledge_path": ["compass", "scroll", "quill", "road_horizon"],
    "hajj_haram": ["mosque_dome", "mihrab", "compass", "dawn_sun"],
    "niyyah": ["oil_lamp", "shield_heart", "book", "star_eight"],
    "tawbah": ["open_door", "rain_cloud", "mercy_drop", "dawn_sun"],
    "sabr": ["mountain", "lighthouse", "shield_heart", "wave_calm"],
    "universal_sanctuary": ["book", "crescent", "star_eight", "mihrab"],
}

CORE_SEED_PLATES: list[dict[str, Any]] = [
    {
        "asset_id": "plate_core_arch_rehal",
        "file_name": "scene1_arch.jpg",
        "title_en": "Sunlit Mosque Arch & Rehal",
        "title_bn": "আলোকিত মসজিদের খিলান ও রেহাল",
        "theme_tags": ["salah_quran", "niyyah", "knowledge_path", "universal_sanctuary"],
        "mood": "fajr_blue_gold",
        "fx_preset": "god_rays",
        "anchor_x": 0.42,
        "anchor_y": 0.42,
        "model_id": "curated-core",
    },
    {
        "asset_id": "plate_core_scale_deeds",
        "file_name": "scene2_scale.jpg",
        "title_en": "Antique Brass Scale of Deeds",
        "title_bn": "আমলের সোনালী দাঁড়িপাল্লা",
        "theme_tags": ["halal_justice", "truth_amanah", "akhirah_time", "niyyah"],
        "mood": "night_emerald",
        "fx_preset": "flame_flicker",
        "anchor_x": 0.50,
        "anchor_y": 0.40,
        "model_id": "curated-core",
    },
    {
        "asset_id": "plate_core_quill_lantern",
        "file_name": "scene3_quill.jpg",
        "title_en": "Reed Pen, Scroll & Brass Lantern",
        "title_bn": "খাগের কলম, স্ক্রল ও লণ্ঠন",
        "theme_tags": ["truth_amanah", "knowledge_path", "niyyah", "salah_quran"],
        "mood": "maghrib_amber",
        "fx_preset": "flame_flicker",
        "anchor_x": 0.68,
        "anchor_y": 0.34,
        "model_id": "curated-core",
    },
    {
        "asset_id": "plate_core_dawn_oasis",
        "file_name": "scene4_oasis.jpg",
        "title_en": "Peaceful Courtyard Pool at Dawn",
        "title_bn": "ভোরের শান্ত উঠান ও পুকুর",
        "theme_tags": ["forgiveness_mercy", "tawbah", "nature_water", "sadaqah", "universal_sanctuary"],
        "mood": "fajr_blue_gold",
        "fx_preset": "water_ripple",
        "anchor_x": 0.50,
        "anchor_y": 0.66,
        "model_id": "curated-core",
    },
]


def _sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS visual_assets (
            asset_id TEXT PRIMARY KEY,
            asset_type TEXT NOT NULL CHECK(asset_type IN ('plate','svg_icon','ornament','mask')),
            title_en TEXT NOT NULL,
            title_bn TEXT NOT NULL,
            file_name TEXT NOT NULL,
            file_path TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            theme_tags_json TEXT NOT NULL DEFAULT '[]',
            mood TEXT NOT NULL DEFAULT 'fajr_blue_gold',
            fx_preset TEXT NOT NULL DEFAULT 'god_rays',
            anchor_x REAL NOT NULL DEFAULT 0.5,
            anchor_y REAL NOT NULL DEFAULT 0.42,
            model_id TEXT NOT NULL DEFAULT 'curated-core',
            prompt TEXT NOT NULL DEFAULT '',
            ethics_verified INTEGER NOT NULL DEFAULT 1,
            use_count INTEGER NOT NULL DEFAULT 0,
            last_used_at TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_va_type_verified ON visual_assets(asset_type, ethics_verified)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_va_mood ON visual_assets(mood)")
    conn.commit()


def register_plate(
    *,
    asset_id: str,
    src_path: pathlib.Path,
    title_en: str,
    title_bn: str,
    theme_tags: list[str],
    mood: str,
    fx_preset: str,
    anchor_x: float = 0.5,
    anchor_y: float = 0.42,
    model_id: str = "gemini-nano-banana-3",
    prompt: str = "",
    ethics_verified: int = 1,
    file_name: str | None = None,
    db_path: pathlib.Path = DB_PATH,
) -> dict[str, Any]:
    PLATES_DIR.mkdir(parents=True, exist_ok=True)
    ext = src_path.suffix.lower() if src_path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") else ".jpg"
    fname = file_name or f"{asset_id}{ext}"
    dest = PLATES_DIR / fname
    if src_path.resolve() != dest.resolve():
        shutil.copy2(src_path, dest)
    digest = _sha256(dest)
    now = _now()
    conn = sqlite3.connect(str(db_path))
    ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO visual_assets (
            asset_id, asset_type, title_en, title_bn, file_name, file_path, sha256,
            theme_tags_json, mood, fx_preset, anchor_x, anchor_y, model_id, prompt,
            ethics_verified, created_at
        ) VALUES (?, 'plate', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(asset_id) DO UPDATE SET
            title_en=excluded.title_en,
            title_bn=excluded.title_bn,
            file_name=excluded.file_name,
            file_path=excluded.file_path,
            sha256=excluded.sha256,
            theme_tags_json=excluded.theme_tags_json,
            mood=excluded.mood,
            fx_preset=excluded.fx_preset,
            anchor_x=excluded.anchor_x,
            anchor_y=excluded.anchor_y,
            model_id=excluded.model_id,
            prompt=excluded.prompt,
            ethics_verified=excluded.ethics_verified
        """,
        (
            asset_id, title_en, title_bn, fname, str(dest), digest,
            json.dumps(theme_tags, ensure_ascii=False), mood, fx_preset,
            float(anchor_x), float(anchor_y), model_id, prompt, int(ethics_verified), now,
        ),
    )
    conn.commit()
    conn.close()
    return {"asset_id": asset_id, "file_path": str(dest), "sha256": digest}


def seed_all_defaults(db_path: pathlib.Path = DB_PATH) -> dict[str, Any]:
    """Seeds the 4 core plates + 36 animated Islamic SVG icons into SQLite & Vault."""
    PLATES_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    ensure_schema(conn)
    conn.close()

    plates_seeded = 0
    for item in CORE_SEED_PLATES:
        src = CORE_SCENES_DIR / item["file_name"]
        if src.exists():
            register_plate(
                asset_id=item["asset_id"],
                src_path=src,
                title_en=item["title_en"],
                title_bn=item["title_bn"],
                theme_tags=item["theme_tags"],
                mood=item["mood"],
                fx_preset=item["fx_preset"],
                anchor_x=item["anchor_x"],
                anchor_y=item["anchor_y"],
                model_id=item["model_id"],
                file_name=item["file_name"],
                db_path=db_path,
            )
            plates_seeded += 1

    icons = svg_icon_library.export_svg_library(SVG_REPO_DIR, SVG_VAULT_DIR)
    conn = sqlite3.connect(str(db_path))
    now = _now()
    for ic in icons:
        vp = pathlib.Path(ic["vault_path"])
        conn.execute(
            """
            INSERT INTO visual_assets (
                asset_id, asset_type, title_en, title_bn, file_name, file_path, sha256,
                theme_tags_json, mood, fx_preset, anchor_x, anchor_y, model_id, prompt,
                ethics_verified, created_at
            ) VALUES (?, 'svg_icon', ?, ?, ?, ?, ?, ?, 'universal', 'none', 0.5, 0.5, 'svg-procedural', '', 1, ?)
            ON CONFLICT(asset_id) DO UPDATE SET
                file_path=excluded.file_path,
                sha256=excluded.sha256,
                theme_tags_json=excluded.theme_tags_json,
                title_bn=excluded.title_bn,
                title_en=excluded.title_en
            """,
            (
                f"icon_{ic['id']}", ic["title_en"], ic["title_bn"], ic["file_name"],
                str(vp), _sha256(vp), json.dumps(ic["themes"], ensure_ascii=False), now,
            ),
        )
    conn.commit()
    conn.close()
    return {"plates_seeded": plates_seeded, "svg_icons_seeded": len(icons)}


def classify_hadith_themes(chapter_bn: str, bangla_translation: str, book_slug: str = "") -> list[str]:
    text = f"{chapter_bn or ''} {bangla_translation or ''}"
    scores: list[tuple[int, str]] = []
    for motif, kws in MOTIF_KEYWORDS.items():
        hits = sum(1 for k in kws if k in text)
        if hits > 0:
            scores.append((hits, motif))
    scores.sort(key=lambda x: (-x[0], x[1]))
    tags = [m for _, m in scores[:4]]
    if not tags:
        tags = ["universal_sanctuary"]
    if book_slug and book_slug not in tags:
        tags.insert(0, book_slug)
    return tags


def auto_tag_all_hadiths(db_path: pathlib.Path = DB_PATH) -> dict[str, Any]:
    """Classifies all Hadiths in SQLite with real visual motif tags (preserves verbatim Hadith fields)."""
    conn = sqlite3.connect(str(db_path))
    rows = conn.execute("SELECT id, book_slug, chapter_bn, bangla_translation FROM hadiths").fetchall()
    counts: dict[str, int] = {}
    updates: list[tuple[str, str]] = []
    for hid, slug, ch, bn in rows:
        tags = classify_hadith_themes(ch or "", bn or "", slug or "")
        for t in tags:
            if t != slug:
                counts[t] = counts.get(t, 0) + 1
        updates.append((json.dumps(tags, ensure_ascii=False), hid))
    conn.executemany("UPDATE hadiths SET topic_tags_json = ? WHERE id = ?", updates)
    conn.commit()
    conn.close()
    return {"tagged_hadiths": len(updates), "motif_distribution": dict(sorted(counts.items(), key=lambda x: -x[1]))}


def list_verified_plates(db_path: pathlib.Path = DB_PATH) -> list[dict[str, Any]]:
    if not db_path.exists():
        return []
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    ensure_schema(conn)
    rows = conn.execute(
        "SELECT * FROM visual_assets WHERE asset_type = 'plate' AND ethics_verified = 1 ORDER BY use_count ASC, created_at DESC"
    ).fetchall()
    conn.close()
    out = []
    for r in rows:
        fp = pathlib.Path(r["file_path"])
        if not fp.exists():
            continue
        out.append({
            "asset_id": r["asset_id"],
            "file_name": r["file_name"],
            "file_path": str(fp),
            "title_en": r["title_en"],
            "title_bn": r["title_bn"],
            "theme_tags": json.loads(r["theme_tags_json"] or "[]"),
            "mood": r["mood"],
            "fx_preset": r["fx_preset"],
            "anchor_x": float(r["anchor_x"]),
            "anchor_y": float(r["anchor_y"]),
            "use_count": int(r["use_count"]),
        })
    return out


def match_plate_for_text(
    text: str,
    theme_hint: list[str] | None = None,
    avoid_ids: set[str] | None = None,
    beat_role: str = "story",
    db_path: pathlib.Path = DB_PATH,
) -> dict[str, Any]:
    """Selects the most fitting verified photorealistic plate with anti-repetition rotation."""
    plates = list_verified_plates(db_path)
    if not plates:
        # Fallback cleanly to curated core arch
        return {
            "asset_id": "plate_core_arch_rehal",
            "file_name": "scene1_arch.jpg",
            "file_path": str(CORE_SCENES_DIR / "scene1_arch.jpg"),
            "mood": "fajr_blue_gold",
            "fx_preset": "god_rays",
            "anchor_x": 0.42,
            "anchor_y": 0.42,
            "theme_tags": ["universal_sanctuary"],
        }

    detected = set(classify_hadith_themes("", text))
    if theme_hint:
        detected.update(t for t in theme_hint if t != "riyadus-saleheen")
    detected.discard("riyadus-saleheen")
    avoid = avoid_ids or set()

    def score(p: dict[str, Any]) -> tuple[float, int, str]:
        ptags = set(p["theme_tags"])
        overlap = len(detected & ptags)
        if beat_role == "closing" and ("forgiveness_mercy" in ptags or "tawbah" in ptags or "nature_water" in ptags):
            overlap += 1.5
        if beat_role == "hook" and ("salah_quran" in ptags or "niyyah" in ptags or "akhirah_time" in ptags):
            overlap += 0.8
        penalized = -5.0 if p["asset_id"] in avoid else 0.0
        # Prefer least-used plates so consecutive videos always look fresh & monetization-safe!
        freshness = -0.35 * p["use_count"]
        return (overlap + penalized + freshness, -p["use_count"], p["asset_id"])

    chosen = max(plates, key=score)
    return chosen


def match_icon_for_themes(themes: list[str], index: int = 0) -> str:
    clean = [t for t in themes if t in MOTIF_DEFAULT_ICONS]
    pool: list[str] = []
    for t in clean:
        pool.extend(MOTIF_DEFAULT_ICONS[t])
    if not pool:
        pool = MOTIF_DEFAULT_ICONS["universal_sanctuary"]
    return pool[index % len(pool)]


def record_asset_usage(asset_ids: list[str], db_path: pathlib.Path = DB_PATH) -> None:
    if not asset_ids or not db_path.exists():
        return
    now = _now()
    conn = sqlite3.connect(str(db_path))
    ensure_schema(conn)
    for aid in set(asset_ids):
        conn.execute(
            "UPDATE visual_assets SET use_count = use_count + 1, last_used_at = ? WHERE asset_id = ?",
            (now, aid),
        )
    conn.commit()
    conn.close()


def summary(db_path: pathlib.Path = DB_PATH) -> dict[str, Any]:
    conn = sqlite3.connect(str(db_path))
    ensure_schema(conn)
    plates = conn.execute("SELECT COUNT(*), SUM(ethics_verified) FROM visual_assets WHERE asset_type='plate'").fetchone()
    icons = conn.execute("SELECT COUNT(*) FROM visual_assets WHERE asset_type='svg_icon'").fetchone()
    moods = conn.execute("SELECT mood, COUNT(*) FROM visual_assets WHERE asset_type='plate' GROUP BY mood").fetchall()
    conn.close()
    return {
        "plates_total": int(plates[0] or 0),
        "plates_verified": int(plates[1] or 0),
        "svg_icons_total": int(icons[0] or 0),
        "mood_counts": dict(moods),
        "plates_dir": str(PLATES_DIR),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
    sub.add_parser("autotag")
    sub.add_parser("summary")
    sub.add_parser("list")
    args = ap.parse_args()
    if args.cmd == "seed":
        out = seed_all_defaults()
    elif args.cmd == "autotag":
        out = auto_tag_all_hadiths()
    elif args.cmd == "summary":
        out = summary()
    else:
        out = list_verified_plates()
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

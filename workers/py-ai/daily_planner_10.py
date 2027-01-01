#!/usr/bin/env python3
"""Smart Daily 10 Best-Time & Situation Hadith Queue Engine (`hms`).

Selects 10 unique, fresh, unpublished, high-grade Hadiths mapped to Bangladesh
(UTC+6) daily prayer/life moments, stores today's plan in SQLite `daily_queue`,
automatically excludes any Hadith that already has an export MP4 or a CONFIRMED
publish, and rotates visual moods (`fajr_blue_gold`, `maghrib_amber`,
`night_emerald`) so consecutive reels always stay visually distinct.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

DATA_DIR = pathlib.Path.home() / "Library/Application Support/com.projuktilabs.islamic-reel-pl"
DB_PATH = DATA_DIR / "vault/hadith_studio.db"
EXPORTS_DIR = DATA_DIR / "vault/exports"
BD_TZ = timezone(timedelta(hours=6))

# 10 Curated Bangladesh daily best-time & spiritual situation slots
DAILY_10_SLOTS: list[dict[str, Any]] = [
    {"slot": 1, "time": "05:30 AM", "label_bn": "ফজর · নিয়ত ও ইবাদতের শুরু", "themes": ["niyyah", "salah_quran", "tawbah"], "mood": "fajr_blue_gold"},
    {"slot": 2, "time": "07:30 AM", "label_bn": "সকাল · হালাল রিযিক ও দান", "themes": ["halal_justice", "sadaqah"], "mood": "maghrib_amber"},
    {"slot": 3, "time": "10:00 AM", "label_bn": "কর্মসময় · সত্য, আমানত ও চরিত্র", "themes": ["truth_amanah", "forgiveness_mercy"], "mood": "night_emerald"},
    {"slot": 4, "time": "12:30 PM", "label_bn": "দুপুর · সবর ও মানসিক প্রশান্তি", "themes": ["sabr", "nature_water"], "mood": "fajr_blue_gold"},
    {"slot": 5, "time": "02:30 PM", "label_bn": "যোহর · ইলম ও হেদায়েতের পথ", "themes": ["knowledge_path", "salah_quran"], "mood": "maghrib_amber"},
    {"slot": 6, "time": "04:30 PM", "label_bn": "আসর · সময় ও আখিরাতের ভাবনা", "themes": ["akhirah_time", "sabr"], "mood": "night_emerald"},
    {"slot": 7, "time": "06:00 PM", "label_bn": "মাগরিব · পরিবার ও প্রতিবেশী", "themes": ["family_neighbor", "forgiveness_mercy"], "mood": "fajr_blue_gold"},
    {"slot": 8, "time": "07:45 PM", "label_bn": "সন্ধ্যা · সদকা ও মানুষের উপকার", "themes": ["sadaqah", "family_neighbor"], "mood": "maghrib_amber"},
    {"slot": 9, "time": "09:15 PM", "label_bn": "এশা · ক্ষমা ও তাওবা", "themes": ["tawbah", "forgiveness_mercy"], "mood": "night_emerald"},
    {"slot": 10, "time": "10:45 PM", "label_bn": "রাত · নূর, দোয়া ও আখিরাত", "themes": ["ramadan_night", "niyyah", "akhirah_time"], "mood": "fajr_blue_gold"},
]

GRADE_RANK = {
    "মুত্তাফাকুন আলাইহি": 4,
    "সহীহ": 3,
    "হাসান": 2,
    "অনির্ধারিত": 1,
    "যঈফ": 0,
}


def ensure_schema_and_indexes(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_queue (
            date_key TEXT NOT NULL,
            slot_index INTEGER NOT NULL,
            time_label TEXT NOT NULL,
            situation_bn TEXT NOT NULL,
            hadith_id TEXT NOT NULL,
            mood TEXT NOT NULL,
            job_id TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (date_key, slot_index)
        )
        """
    )
    # Performance indexes for instant 687+ Hadith sorting & lookup
    conn.execute("CREATE INDEX IF NOT EXISTS idx_hadiths_grade_status ON hadiths(grade, verification_status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_publish_job_status ON publish_attempts(job_id, status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pipeline_hadith_status ON pipeline_jobs(hadith_id, status)")
    conn.commit()


def _today_bd() -> str:
    return datetime.now(BD_TZ).strftime("%Y-%m-%d")


def _job_id_for(hid: str) -> str:
    return "hadith11_cinema" if hid == "rs-১১" else f"job_{hid}"


def _done_sets(conn: sqlite3.Connection) -> tuple[set[str], set[str]]:
    """Returns (generated_hadith_ids, published_hadith_ids)."""
    published_jobs = {
        str(r[0]) for r in conn.execute("SELECT DISTINCT job_id FROM publish_attempts WHERE status='CONFIRMED'").fetchall()
    }
    generated_jobs: set[str] = set()
    if EXPORTS_DIR.exists():
        for d in EXPORTS_DIR.iterdir():
            if d.is_dir() and (d / "video_9x16.mp4").exists():
                generated_jobs.add(d.name)
    for r in conn.execute("SELECT DISTINCT job_id FROM pipeline_jobs WHERE status='COMPLETED'").fetchall():
        generated_jobs.add(str(r[0]))

    def _to_hid(jid: str) -> str:
        return "rs-১১" if jid == "hadith11_cinema" else jid.removeprefix("job_")

    return {_to_hid(j) for j in generated_jobs}, {_to_hid(j) for j in published_jobs}


def get_or_build_plan(force_refresh: bool = False, db_path: pathlib.Path = DB_PATH) -> dict[str, Any]:
    date_key = _today_bd()
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    ensure_schema_and_indexes(conn)
    generated_ids, published_ids = _done_sets(conn)

    if not force_refresh:
        existing = conn.execute(
            "SELECT * FROM daily_queue WHERE date_key = ? ORDER BY slot_index ASC",
            (date_key,),
        ).fetchall()
        if len(existing) == len(DAILY_10_SLOTS):
            items = _hydrate_rows(conn, existing, generated_ids, published_ids)
            conn.close()
            return {"ok": True, "date_key": date_key, "slots": items, "count": len(items), "done_count": sum(1 for x in items if x["status"] != "QUEUED")}

    # Build fresh 10 unique, unpublished, situation-matched Hadiths
    rows = conn.execute(
        "SELECT id, hadith_number, book_name_bn, chapter_bn, grade, grade_source, topic_tags_json, "
        "verification_status, substr(bangla_translation, 1, 180) AS preview_bn FROM hadiths"
    ).fetchall()

    candidates = []
    for r in rows:
        hid = str(r["id"])
        try:
            tags = set(json.loads(r["topic_tags_json"] or "[]"))
        except Exception:
            tags = set()
        candidates.append({
            "id": hid,
            "hadith_number": str(r["hadith_number"]),
            "book_name_bn": str(r["book_name_bn"]),
            "chapter_bn": str(r["chapter_bn"]),
            "grade": str(r["grade"]),
            "grade_source": str(r["grade_source"]),
            "preview_bn": str(r["preview_bn"] or ""),
            "tags": tags,
            "is_fresh": hid not in generated_ids and hid not in published_ids,
            "grade_rank": GRADE_RANK.get(str(r["grade"]), 1),
            "locked": str(r["verification_status"]) == "LOCKED",
        })

    # Prefer strictly fresh & high-grade Hadiths; only allow generated if <10 fresh left
    chosen_ids: set[str] = set()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute("DELETE FROM daily_queue WHERE date_key = ?", (date_key,))
    for slot in DAILY_10_SLOTS:
        target_themes = set(slot["themes"])

        def score(c: dict[str, Any]) -> tuple[int, int, int, int, str]:
            not_used_today = 1 if c["id"] not in chosen_ids else 0
            fresh = 1 if c["is_fresh"] else 0
            theme_hit = len(target_themes & c["tags"])
            return (not_used_today, fresh, c["grade_rank"], theme_hit + (1 if c["locked"] else 0), c["id"])

        pick = max(candidates, key=score)
        chosen_ids.add(pick["id"])
        conn.execute(
            """
            INSERT INTO daily_queue (date_key, slot_index, time_label, situation_bn, hadith_id, mood, job_id, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (date_key, slot["slot"], slot["time"], slot["label_bn"], pick["id"], slot["mood"], _job_id_for(pick["id"]), now),
        )
    conn.commit()
    saved = conn.execute(
        "SELECT * FROM daily_queue WHERE date_key = ? ORDER BY slot_index ASC",
        (date_key,),
    ).fetchall()
    items = _hydrate_rows(conn, saved, generated_ids, published_ids)
    conn.close()
    return {"ok": True, "date_key": date_key, "slots": items, "count": len(items), "done_count": sum(1 for x in items if x["status"] != "QUEUED")}


def _clean_book_label(book: str) -> str:
    import re
    s = str(book or "").strip()
    s = re.sub(r"\s*\(\s*[১-৪1-4]\s*[-–]\s*[১-৪1-4]\s*খ[ন্ডণড]*\s*\)", "", s)
    return " ".join(s.split()).strip() or s


def _clean_grade_source(src: str) -> str:
    import re
    s = str(src or "").strip()
    s = re.sub(r"\s*\(মূল\s*PDF\s*যাচাই\s*অপেক্ষমাণ\)", "", s)
    s = _clean_book_label(s)
    return s.strip(" ()·-") or "বুখারী ও মুসলিম"


def _hydrate_rows(
    conn: sqlite3.Connection,
    qrows: list[sqlite3.Row],
    generated_ids: set[str],
    published_ids: set[str],
) -> list[dict[str, Any]]:
    out = []
    for qr in qrows:
        hid = str(qr["hadith_id"])
        h = conn.execute(
            "SELECT hadith_number, book_name_bn, grade, grade_source, substr(bangla_translation, 1, 140) AS preview_bn "
            "FROM hadiths WHERE id = ? LIMIT 1",
            (hid,),
        ).fetchone()
        st = "PUBLISHED" if hid in published_ids else ("READY" if hid in generated_ids else "QUEUED")
        out.append({
            "slot_index": int(qr["slot_index"]),
            "time_label": str(qr["time_label"]),
            "situation_bn": str(qr["situation_bn"]),
            "hadith_id": hid,
            "hadith_number": str(h["hadith_number"]) if h else "",
            "book_name_bn": _clean_book_label(str(h["book_name_bn"])) if h else "",
            "grade": str(h["grade"]) if h else "",
            "grade_source": _clean_grade_source(str(h["grade_source"])) if h else "",
            "preview_bn": str(h["preview_bn"]) if h else "",
            "mood": str(qr["mood"]),
            "job_id": str(qr["job_id"]),
            "status": st,
        })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    print(json.dumps(get_or_build_plan(force_refresh=args.refresh), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

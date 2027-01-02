#!/usr/bin/env python3
"""Serial Resumable Background Book Indexer (`hms`).

Processes large scanned/unicode Hadith PDFs (e.g., 858-page Riyadus Saleheen)
STEADILY & SERIALLY page-by-page, persisting progress in SQLite after every
single page so:
  - You can Start / Pause / Resume anytime without losing progress.
  - Hadiths appear live in the Vault sorted serially by page & Hadith number.
  - Every extracted Hadith ALSO stores a separate `spoken_script_bn` written in
    easy, warm, natural everyday Bangladeshi Bangla (NEVER altering verbatim
    `arabic_text`, `bangla_translation`, `hadith_number`, `grade`, or `grade_source`!).
  - Gentle rate-limiting keeps Mac Mini M1 (8GB RAM) cool and avoids API 429 spikes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone

from spoken_bangla_style import SPOKEN_BANGLA_SYSTEM_RULES, simplify_bookish_bangla

APP_BUNDLE_ID = "com.projuktilabs.islamic-reel-pl"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA_DIR = pathlib.Path(
    os.environ.get(
        "ISLAMIC_REEL_DATA_DIR",
        str(pathlib.Path.home() / "Library/Application Support" / APP_BUNDLE_ID),
    )
)
DB_PATH = DATA_DIR / "vault/hadith_studio.db"


def load_env_local() -> None:
    env_file = REPO_ROOT / ".env.local"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=15000;")
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS book_index_progress (
            pdf_file TEXT PRIMARY KEY,
            total_pages INTEGER NOT NULL DEFAULT 0,
            last_completed_page INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'IDLE' CHECK(status IN ('IDLE','RUNNING','PAUSED','COMPLETED','ERROR')),
            pause_requested INTEGER NOT NULL DEFAULT 0,
            worker_pid INTEGER,
            hadiths_found INTEGER NOT NULL DEFAULT 0,
            pages_skipped INTEGER NOT NULL DEFAULT 0,
            errors_count INTEGER NOT NULL DEFAULT 0,
            last_message TEXT,
            updated_at TEXT NOT NULL
        );
        """
    )
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(hadiths)").fetchall()}
    if "spoken_script_bn" not in cols:
        conn.execute("ALTER TABLE hadiths ADD COLUMN spoken_script_bn TEXT;")
    if "sort_order" not in cols:
        conn.execute("ALTER TABLE hadiths ADD COLUMN sort_order INTEGER DEFAULT 0;")
    conn.commit()


def sanitize_hadith_number(raw: str | None, pnum: int) -> str:
    """Clean OCR noise (e.g. `৩}}^{৬` -> `৩৬`, `p43` -> `পৃ.43`) before storing in SQLite."""
    s = re.sub(r"[}{^\[\]`~*|<>\\]", "", str(raw or "")).strip()
    if not s or re.fullmatch(r"p\d+", s, flags=re.IGNORECASE):
        return f"পৃ.{pnum}"
    bn_digits = "০১২৩৪৫৬৭৮৯"
    m = re.search(r"[০-৯0-9]+", s)
    if m:
        num = m.group(0)
        # Convert ASCII digits to Bangla digits for consistent serial Vault sorting
        num = num.translate(str.maketrans("0123456789", bn_digits))
        if len(num) <= 6:
            return num
    return f"পৃ.{pnum}"


def bn_digits_to_int(raw: str) -> int:
    bn_map = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
    digits = re.findall(r"\d+", (raw or "").translate(bn_map))
    return int(digits[0]) if digits else 999999


def is_pid_alive(pid: int | None) -> bool:
    if not pid or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def get_status(pdf_file: str | None = None) -> dict:
    conn = connect_db()
    ensure_schema(conn)
    if pdf_file:
        rows = conn.execute("SELECT * FROM book_index_progress WHERE pdf_file = ?", (pdf_file,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM book_index_progress ORDER BY updated_at DESC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        if d["status"] == "RUNNING" and not is_pid_alive(d.get("worker_pid")):
            d["status"] = "PAUSED"
            conn.execute(
                "UPDATE book_index_progress SET status='PAUSED', worker_pid=NULL, last_message='Worker stopped — ready to resume' WHERE pdf_file=?",
                (d["pdf_file"],),
            )
            conn.commit()
        total = max(1, int(d.get("total_pages") or 1))
        d["pct"] = round(min(100.0, (int(d.get("last_completed_page") or 0) / total) * 100.0), 1)
        out.append(d)
    conn.close()
    return {"ok": True, "jobs": out}


def request_pause(pdf_file: str) -> dict:
    conn = connect_db()
    ensure_schema(conn)
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "UPDATE book_index_progress SET pause_requested=1, status='PAUSED', last_message='Pause requested — stopping after current page', updated_at=? WHERE pdf_file=?",
        (now, pathlib.Path(pdf_file).name),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "pdf_file": pathlib.Path(pdf_file).name, "status": "PAUSED"}


def run_indexer(pdf_file: str, start_page: int | None = None, max_pages: int = 20, delay_sec: float = 1.5) -> dict:
    import pymupdf
    from google import genai
    from google.genai import types
    import gemini_pool

    load_env_local()
    if not gemini_pool.get_keys():
        raise RuntimeError("GEMINI_API_KEY is missing in .env.local")

    safe_name = pathlib.Path(pdf_file).name
    pdf_path = DATA_DIR / "vault/books_pdf" / safe_name
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    doc = pymupdf.open(str(pdf_path))
    total_pages = len(doc)

    conn = connect_db()
    ensure_schema(conn)
    now = datetime.now(timezone.utc).isoformat()

    row = conn.execute("SELECT * FROM book_index_progress WHERE pdf_file = ?", (safe_name,)).fetchone()
    if start_page is not None and start_page >= 1:
        cursor = start_page
    elif row and int(row["last_completed_page"] or 0) > 0:
        cursor = int(row["last_completed_page"]) + 1
    else:
        cursor = 1

    book_row = conn.execute(
        "SELECT book_slug, book_name_bn, book_name_en, edition FROM books WHERE pdf_file = ? LIMIT 1",
        (safe_name,),
    ).fetchone()
    ed_row = conn.execute(
        "SELECT edition_id FROM editions WHERE source_pdf_file = ? LIMIT 1",
        (safe_name,),
    ).fetchone()

    book_slug = book_row["book_slug"] if book_row else re.sub(r"[^a-z0-9]+", "-", pathlib.Path(safe_name).stem.lower())
    book_name_bn = book_row["book_name_bn"] if book_row else safe_name
    book_name_en = book_row["book_name_en"] if book_row else safe_name
    edition_label = book_row["edition"] if book_row else "Imported PDF"
    edition_id = ed_row["edition_id"] if ed_row else f"{book_slug}:default"

    hadiths_found_base = int(conn.execute("SELECT COUNT(*) FROM hadiths WHERE source_pdf_file=?", (safe_name,)).fetchone()[0])

    conn.execute(
        """
        INSERT INTO book_index_progress (
            pdf_file, total_pages, last_completed_page, status, pause_requested,
            worker_pid, hadiths_found, pages_skipped, errors_count, last_message, updated_at
        ) VALUES (?, ?, ?, 'RUNNING', 0, ?, ?, 0, 0, ?, ?)
        ON CONFLICT(pdf_file) DO UPDATE SET
          total_pages=excluded.total_pages,
          status='RUNNING',
          pause_requested=0,
          worker_pid=excluded.worker_pid,
          hadiths_found=excluded.hadiths_found,
          last_message=excluded.last_message,
          updated_at=excluded.updated_at
        """,
        (safe_name, total_pages, max(0, cursor - 1), os.getpid(), hadiths_found_base, f"Starting serial scan at page {cursor}/{total_pages}", now),
    )
    conn.commit()

    processed = 0
    added_total = 0
    skipped_total = 0
    errors_total = 0
    end_page = min(total_pages, cursor + max(1, max_pages) - 1) if max_pages > 0 else total_pages

    try:
        for pnum in range(cursor, end_page + 1):
            pause_chk = conn.execute("SELECT pause_requested FROM book_index_progress WHERE pdf_file=?", (safe_name,)).fetchone()
            if pause_chk and int(pause_chk["pause_requested"] or 0) == 1:
                conn.execute(
                    "UPDATE book_index_progress SET status='PAUSED', worker_pid=NULL, last_message=?, updated_at=? WHERE pdf_file=?",
                    (f"Paused cleanly at page {pnum - 1}/{total_pages}", datetime.now(timezone.utc).isoformat(), safe_name),
                )
                conn.commit()
                break

            try:
                with tempfile.TemporaryDirectory() as td:
                    img_path = pathlib.Path(td) / f"p{pnum}.png"
                    doc[pnum - 1].get_pixmap(dpi=165).save(str(img_path))
                    img_bytes = img_path.read_bytes()

                prompt = (
                    f"Extract ALL clearly readable FULL Hadiths visible on this scanned Bangla/Arabic book page (PDF page {pnum}). "
                    "CRITICAL: Return [] if this page is a Cover, Preface, Index, or Table of Contents (সূচীপত্র — short lines ending in '/ page_number' are NOT Hadiths!). "
                    "A real Hadith MUST contain a full Hadith text/translation paragraph.\n"
                    "Return a strict JSON array. Keys for each Hadith object:\n"
                    "- hadith_number (exact printed number string, e.g. '১', '১১')\n"
                    "- chapter_bn (chapter heading if visible, else '')\n"
                    "- narrator_bn (narrator name if printed, else '')\n"
                    "- arabic_text (ONLY if printed on this page, verbatim Arabic; else '')\n"
                    "- bangla_translation (accurate verbatim Bangla translation from the page)\n"
                    "- spoken_script_bn (SHORT 2-4 sentences explaining this Hadith in EASY, NATURAL everyday Bangladeshi Bangla "
                    "with correct spelling — like two ordinary Bangladeshis talking respectfully, NO heavy book words like অতএব/সম্পাদন/লিপিবদ্ধ/বিনিময়ে!)\n"
                    "- printed_page (printed page number if visible, else null)\n"
                    "- grade_if_printed (one of সহীহ, হাসান, যঈফ, মুত্তাফাকুন আলাইহি, or null if not printed)\n"
                    "- grade_source_if_printed (source like বুখারী ও মুসলিম if printed, else null)\n"
                    "NEVER hallucinate text not visible on the page.\n\n"
                    f"{SPOKEN_BANGLA_SYSTEM_RULES}"
                )

                resp = None
                last_api_err: Exception | None = None
                for attempt in range(3):
                    try:
                        import model_policy

                        def _call_page(api_key_val: str):
                            c = genai.Client(api_key=api_key_val)
                            return c.models.generate_content(
                                model=model_policy.OCR_VISION_FALLBACK,
                                contents=[types.Part.from_bytes(data=img_bytes, mime_type="image/png"), prompt],
                                config=types.GenerateContentConfig(response_mime_type="application/json"),
                            )
                        resp = gemini_pool.run_with_rotation(_call_page, label=f"indexer-p{pnum}")
                        break
                    except Exception as api_exc:
                        last_api_err = api_exc
                        msg = str(api_exc)
                        if any(k in msg for k in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "DEADLINE", "timeout")):
                            wait_s = [8, 20, 45][attempt]
                            conn.execute(
                                "UPDATE book_index_progress SET last_message=?, updated_at=? WHERE pdf_file=?",
                                (f"Rate limit on page {pnum} — waiting {wait_s}s (retry {attempt+1}/3)", datetime.now(timezone.utc).isoformat(), safe_name),
                            )
                            conn.commit()
                            time.sleep(wait_s)
                        else:
                            raise
                if resp is None:
                    raise RuntimeError(f"Page {pnum} failed after retries: {last_api_err}")
                raw_txt = getattr(resp, "text", None) or ""
                if not raw_txt.strip():
                    items = []
                else:
                    cleaned_txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_txt.strip()).strip()
                    try:
                        items = json.loads(cleaned_txt)
                    except json.JSONDecodeError:
                        items = []
                if not isinstance(items, list):
                    items = [items] if isinstance(items, dict) else []

                # Hard code-level TOC / সূচীপত্র guard
                if len(items) > 10:
                    items = []

                page_added = 0
                ts_now = datetime.now(timezone.utc).isoformat()
                for item in items:
                    bangla = str(item.get("bangla_translation") or "").strip()
                    # Reject short lines or TOC rows ending in `/ 770` or `/ ৭৭০`
                    if len(bangla) < 60 or re.search(r"/\s*[০-৯0-9]{1,4}\s*$", bangla):
                        continue
                    hnum = sanitize_hadith_number(item.get("hadith_number"), pnum)
                    arabic = str(item.get("arabic_text") or "").strip() or "— (আরবি পাঠ মূল স্ক্যান পৃষ্ঠায় দেখুন)"
                    chapter = str(item.get("chapter_bn") or book_name_bn).strip()
                    narrator = str(item.get("narrator_bn") or "মূল পৃষ্ঠায় দ্রষ্টব্য").strip()
                    spoken = str(item.get("spoken_script_bn") or "").strip() or simplify_bookish_bangla(bangla)
                    printed = str(item.get("printed_page")).strip() if item.get("printed_page") else None
                    grade = str(item.get("grade_if_printed") or "অনির্ধারিত").strip()
                    if grade not in ("সহীহ", "হাসান", "যঈফ", "মুত্তাফাকুন আলাইহি", "অনির্ধারিত"):
                        grade = "অনির্ধারিত"
                    grade_source = str(
                        item.get("grade_source_if_printed") or f"{book_name_bn} (মূল PDF যাচাই অপেক্ষমাণ)"
                    ).strip()
                    sha = hashlib.sha256(f"{arabic} {bangla}".encode("utf-8")).hexdigest()
                    hid = f"{book_slug[:8]}-{hnum}"
                    sort_ord = bn_digits_to_int(hnum)

                    # Reuse existing row ID for same edition + hadith_number (prevents duplicates!)
                    ex = conn.execute(
                        "SELECT id, verification_status FROM hadiths WHERE edition_id = ? AND hadith_number = ? LIMIT 1",
                        (edition_id, hnum),
                    ).fetchone()
                    if ex:
                        hid = str(ex["id"])
                    if ex and ex["verification_status"] == "LOCKED":
                        conn.execute(
                            "UPDATE hadiths SET spoken_script_bn=?, sort_order=? WHERE id=?",
                            (spoken, sort_ord, hid),
                        )
                    else:
                        conn.execute(
                            """
                            INSERT INTO hadiths (
                                id, edition_id, book_slug, book_name_bn, book_name_en, edition,
                                chapter_bn, hadith_number, narrator_bn, grade, grade_source,
                                arabic_text, bangla_translation, spoken_script_bn, sort_order,
                                source_pdf_file, source_pdf_page, printed_page, bbox_json,
                                sha256_hash, simhash_hex, hijri_tags_json, topic_tags_json,
                                verification_status, created_at, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(id) DO UPDATE SET
                              chapter_bn=excluded.chapter_bn,
                              narrator_bn=excluded.narrator_bn,
                              arabic_text=excluded.arabic_text,
                              bangla_translation=excluded.bangla_translation,
                              spoken_script_bn=excluded.spoken_script_bn,
                              sort_order=excluded.sort_order,
                              printed_page=excluded.printed_page,
                              updated_at=excluded.updated_at
                            """,
                            (
                                hid, edition_id, book_slug, book_name_bn, book_name_en, edition_label,
                                chapter, hnum, narrator, grade, grade_source,
                                arabic, bangla, spoken, sort_ord,
                                safe_name, pnum, printed, None, sha, sha[:16],
                                '["daily"]', f'["{book_slug}"]', "RAW", ts_now, ts_now,
                            ),
                        )
                    page_added += 1
                    added_total += 1

                if page_added == 0:
                    skipped_total += 1
                processed += 1
                total_in_db = int(conn.execute("SELECT COUNT(*) FROM hadiths WHERE source_pdf_file=?", (safe_name,)).fetchone()[0])
                conn.execute(
                    """
                    UPDATE book_index_progress
                    SET last_completed_page=?, hadiths_found=?, pages_skipped=pages_skipped+?,
                        last_message=?, updated_at=?
                    WHERE pdf_file=?
                    """,
                    (
                        pnum,
                        total_in_db,
                        1 if page_added == 0 else 0,
                        f"Page {pnum}/{total_pages}: {page_added} Hadith(s) saved" if page_added else f"Page {pnum}/{total_pages}: skipped (cover/TOC/blank)",
                        ts_now,
                        safe_name,
                    ),
                )
                conn.commit()
            except Exception as exc:
                errors_total += 1
                conn.execute(
                    "UPDATE book_index_progress SET errors_count=errors_count+1, last_message=?, updated_at=? WHERE pdf_file=?",
                    (f"Page {pnum} error: {str(exc)[:140]}", datetime.now(timezone.utc).isoformat(), safe_name),
                )
                conn.commit()

            if pnum < end_page and delay_sec > 0:
                time.sleep(delay_sec)

        final_row = conn.execute("SELECT last_completed_page, status FROM book_index_progress WHERE pdf_file=?", (safe_name,)).fetchone()
        if final_row and final_row["status"] == "RUNNING":
            done = int(final_row["last_completed_page"] or 0) >= total_pages
            conn.execute(
                "UPDATE book_index_progress SET status=?, worker_pid=NULL, last_message=?, updated_at=? WHERE pdf_file=?",
                (
                    "COMPLETED" if done else "PAUSED",
                    f"Completed all {total_pages} pages!" if done else f"Batch finished at page {final_row['last_completed_page']}/{total_pages} — click Resume to continue serially",
                    datetime.now(timezone.utc).isoformat(),
                    safe_name,
                ),
            )
            conn.commit()
    finally:
        doc.close()
        conn.close()

    return {
        "ok": True,
        "pdf_file": safe_name,
        "processed_pages": processed,
        "hadiths_added": added_total,
        "pages_skipped": skipped_total,
        "errors": errors_total,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("status")
    st.add_argument("--file", default=None)
    pa = sub.add_parser("pause")
    pa.add_argument("--file", required=True)
    ru = sub.add_parser("run")
    ru.add_argument("--file", required=True)
    ru.add_argument("--start", type=int, default=None)
    ru.add_argument("--max-pages", type=int, default=15)
    ru.add_argument("--delay", type=float, default=1.2)
    args = ap.parse_args()

    if args.cmd == "status":
        print(json.dumps(get_status(args.file), ensure_ascii=False))
    elif args.cmd == "pause":
        print(json.dumps(request_pause(args.file), ensure_ascii=False))
    elif args.cmd == "run":
        print(json.dumps(run_indexer(args.file, args.start, args.max_pages, args.delay), ensure_ascii=False))


if __name__ == "__main__":
    main()

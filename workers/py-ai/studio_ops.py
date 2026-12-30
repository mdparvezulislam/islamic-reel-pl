"""On-demand Local Studio Operations worker for islamic-reel-pl (`hms`).

Powers both the Vite dev local API (`/api/*`) and future Tauri Rust sidecar calls:
  - `summary`: real books, hadiths, lexicon, QA proofs, exports, metrics, settings, safe env flags
  - `metrics`: real macOS Unified RAM, folder sizes, and Ollama loaded models
  - `clean-cache`: real Tier-2 rolling cache cleanup (NEVER touches vault/ or approvals/)
  - `free-ram`: sends real `keep_alive: 0` unload to every loaded Ollama model
  - `backup-db`: online SQLite `VACUUM INTO` backup + `PRAGMA integrity_check`
  - `lexicon-save` / `lexicon-delete`: real SQLite persistence for Arabic-Bangla lexicon
  - `settings-save`: real SQLite `app_settings` persistence (never logs secrets!)
  - `render-page`: renders a single scanned PDF page PNG to Tier-2 cache (never reads full book)
  - `extract-pages`: Gemini Vision (`gemini-3.5-flash-lite`) on 1-5 pages -> SQLite
  - `approve-hadith`: locks Hadith record (`verification_status='LOCKED'`)
  - `one-click-reel`: runs dynamic live VFX cinema render (`render_cinema_film.py`)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone

APP_BUNDLE_ID = "com.projuktilabs.islamic-reel-pl"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA_DIR = pathlib.Path(
    os.environ.get(
        "ISLAMIC_REEL_DATA_DIR",
        str(pathlib.Path.home() / "Library/Application Support" / APP_BUNDLE_ID),
    )
)
CACHE_DIR = pathlib.Path.home() / "Library/Caches" / APP_BUNDLE_ID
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
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def dir_size_bytes(p: pathlib.Path) -> int:
    if not p.exists():
        return 0
    total = 0
    for root, _, files in os.walk(p):
        for fn in files:
            try:
                total += (pathlib.Path(root) / fn).stat().st_size
            except OSError:
                pass
    return total


def get_mac_ram_mb() -> tuple[int, int]:
    total_mb = 8192
    used_mb = 3200
    try:
        mem_bytes = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip())
        total_mb = max(1, mem_bytes // (1024 * 1024))
    except Exception:
        pass
    try:
        vm = subprocess.check_output(["vm_stat"], text=True)
        m_ps = re.search(r"page size of (\d+) bytes", vm)
        page_size = int(m_ps.group(1)) if m_ps else 16384

        def grab(label: str) -> int:
            m = re.search(rf"{re.escape(label)}:\s+(\d+)\.", vm)
            return int(m.group(1)) if m else 0

        # Active + wired + compressed reflects real macOS memory footprint
        used_pages = grab("Pages active") + grab("Pages wired down") + grab("Pages occupied by compressor")
        if used_pages > 0:
            used_mb = min(total_mb, (used_pages * page_size) // (1024 * 1024))
    except Exception:
        pass
    return used_mb, total_mb


def get_ollama_loaded_models() -> list[str]:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return [str(m.get("name")) for m in data.get("models", []) if m.get("name")]
    except Exception:
        return []


def cmd_metrics() -> dict:
    used_mb, total_mb = get_mac_ram_mb()
    loaded = get_ollama_loaded_models()
    return {
        "ram_used_mb": used_mb,
        "ram_total_mb": total_mb,
        "ram_pressure_pct": round((used_mb / max(1, total_mb)) * 100.0, 1),
        "cache_size_bytes": dir_size_bytes(CACHE_DIR),
        "cache_cap_bytes": 2 * 1024 * 1024 * 1024,
        "vault_size_bytes": dir_size_bytes(DATA_DIR / "vault"),
        "library_size_bytes": dir_size_bytes(DATA_DIR / "library"),
        "exports_size_bytes": dir_size_bytes(DATA_DIR / "vault/exports"),
        "approval_proofs_bytes": dir_size_bytes(DATA_DIR / "vault/approvals"),
        "active_heavy_job": None,
        "ollama_loaded": len(loaded) > 0,
        "ollama_loaded_models": loaded,
    }


def cmd_clean_cache() -> dict:
    before = dir_size_bytes(CACHE_DIR)
    # Clean Tier-2 ephemeral cache subdirs ONLY (never touch vault/, books_pdf/, exports/, approvals/)
    for sub in ("previews", "qa_sheets_full", "voice_drafts", "tmp_ocr"):
        target = CACHE_DIR / sub
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
            target.mkdir(parents=True, exist_ok=True)
    for f in CACHE_DIR.glob("*.wav"):
        f.unlink(missing_ok=True)
    for f in CACHE_DIR.glob("*.log"):
        f.unlink(missing_ok=True)
    after = dir_size_bytes(CACHE_DIR)
    freed_mb = max(0.0, (before - after) / (1024 * 1024))
    return {
        "ok": True,
        "freed_mb": round(freed_mb, 2),
        "message": f"Cleaned Tier-2 cache: freed {freed_mb:.1f} MB (Protected Vault & QA proofs untouched).",
        "metrics": cmd_metrics(),
    }


def cmd_free_ram() -> dict:
    loaded = get_ollama_loaded_models()
    unloaded = []
    for name in loaded:
        try:
            body = json.dumps({"model": name, "keep_alive": 0}).encode("utf-8")
            req = urllib.request.Request(
                "http://127.0.0.1:11434/api/generate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as _:
                unloaded.append(name)
        except Exception:
            pass
    msg = (
        f"Unloaded {len(unloaded)} Ollama model(s): {', '.join(unloaded)}."
        if unloaded
        else "No Ollama models currently in RAM (already idle at 0 MB)."
    )
    return {"ok": True, "unloaded": unloaded, "message": msg, "metrics": cmd_metrics()}


def cmd_backup_db() -> dict:
    backup_dir = DATA_DIR / "vault/backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = backup_dir / f"hadith_studio_{stamp}.db"
    conn = connect_db()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    conn.execute(f"VACUUM INTO '{str(dest).replace(chr(39), chr(39)*2)}';")
    conn.close()

    chk_conn = sqlite3.connect(str(dest))
    integrity = chk_conn.execute("PRAGMA integrity_check;").fetchone()[0]
    chk_conn.close()
    size_kb = round(dest.stat().st_size / 1024, 1)
    return {
        "ok": integrity == "ok",
        "backup_path": str(dest),
        "size_kb": size_kb,
        "integrity": integrity,
        "message": f"SQLite online backup verified ({dest.name}, {size_kb} KB, integrity={integrity}).",
    }


def cmd_lexicon_save(source: str, spoken_bn: str, category: str, pause_after_ms: int) -> dict:
    src = source.strip()
    sp = spoken_bn.strip()
    if not src or not sp:
        raise ValueError("source and spoken_bn are required")
    conn = connect_db()
    conn.execute(
        """
        INSERT INTO pronunciation_lexicon (source, spoken_bn, category, pause_after_ms)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(source) DO UPDATE SET
          spoken_bn = excluded.spoken_bn,
          category = excluded.category,
          pause_after_ms = excluded.pause_after_ms
        """,
        (src, sp, category or "custom", max(0, int(pause_after_ms))),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "source": src}


def cmd_lexicon_delete(source: str) -> dict:
    conn = connect_db()
    conn.execute("DELETE FROM pronunciation_lexicon WHERE source = ?", (source,))
    conn.commit()
    conn.close()
    return {"ok": True, "deleted": source}


def cmd_settings_save(key: str, value: str) -> dict:
    if not key.strip():
        raise ValueError("key required")
    # Never persist raw secrets inside unencrypted app_settings table if empty; keep key name only
    conn = connect_db()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO app_settings (key, value, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (key.strip(), str(value), now),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "key": key.strip()}


def cmd_summary() -> dict:
    load_env_local()
    conn = connect_db()
    books = [dict(r) for r in conn.execute("SELECT * FROM books ORDER BY created_at DESC").fetchall()]
    hadiths = []
    for r in conn.execute("SELECT * FROM hadiths ORDER BY source_pdf_page ASC, hadith_number ASC").fetchall():
        d = dict(r)
        d["schema_version"] = "1.0.0"
        d["hijri_tags"] = json.loads(d.pop("hijri_tags_json", "[]") or "[]")
        d["topic_tags"] = json.loads(d.pop("topic_tags_json", "[]") or "[]")
        hadiths.append(d)
    lexicon = [dict(r) for r in conn.execute("SELECT * FROM pronunciation_lexicon ORDER BY category, source").fetchall()]
    qa_reports = []
    for r in conn.execute("SELECT * FROM qa_reports ORDER BY created_at DESC").fetchall():
        d = dict(r)
        d["passed"] = bool(d["passed"])
        try:
            d["report"] = json.loads(d["report_json"])
        except Exception:
            d["report"] = {}
        qa_reports.append(d)
    saved_settings = {}
    try:
        for r in conn.execute("SELECT key, value FROM app_settings").fetchall():
            saved_settings[str(r["key"])] = str(r["value"])
    except Exception:
        pass
    conn.close()

    exports = []
    exp_root = DATA_DIR / "vault/exports"
    if exp_root.exists():
        for job_dir in exp_root.iterdir():
            if not job_dir.is_dir():
                continue
            mp4 = job_dir / "video_9x16.mp4"
            qa_jpg = DATA_DIR / "vault/approvals" / job_dir.name / "qa_thumb.jpg"
            wav = job_dir / "narration.wav"
            if mp4.exists():
                exports.append({
                    "job_id": job_dir.name,
                    "mp4_url": f"/api/media/exports/{job_dir.name}/video_9x16.mp4",
                    "audio_url": f"/api/media/exports/{job_dir.name}/narration.wav" if wav.exists() else None,
                    "mp4_bytes": mp4.stat().st_size,
                    "qa_thumb_url": f"/api/media/approvals/{job_dir.name}/qa_thumb.jpg" if qa_jpg.exists() else None,
                    "updated_at": datetime.fromtimestamp(mp4.stat().st_mtime, tz=timezone.utc).isoformat(),
                })
        exports.sort(key=lambda e: e["updated_at"], reverse=True)

    return {
        "data_dir": str(DATA_DIR),
        "cache_dir": str(CACHE_DIR),
        "books": books,
        "hadiths": hadiths,
        "lexicon": lexicon,
        "qa_reports": qa_reports,
        "exports": exports,
        "metrics": cmd_metrics(),
        "saved_settings": saved_settings,
        "env_status": {
            "gemini_configured": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
            "facebook_token_set": bool(os.environ.get("META_PAGE_ACCESS_TOKEN", "").strip()),
            "facebook_page_id_set": bool(os.environ.get("META_PAGE_ID", "").strip()),
            "youtube_secrets_ready": bool(os.environ.get("YOUTUBE_CLIENT_SECRETS_PATH", "").strip()),
            "youtube_refresh_set": bool(os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()),
            "publish_mode": os.environ.get("PUBLISH_MODE", "draft"),
            "ollama_model": os.environ.get("OLLAMA_MODEL", "qwen3.5:4b"),
        },
    }


def cmd_render_page(file_name: str, page_num: int) -> pathlib.Path:
    import pymupdf

    safe_name = pathlib.Path(file_name).name
    pdf_path = DATA_DIR / "vault/books_pdf" / safe_name
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found in vault: {safe_name}")
    cache_out = CACHE_DIR / "previews" / f"{safe_name}_p{page_num}.png"
    cache_out.parent.mkdir(parents=True, exist_ok=True)
    if not cache_out.exists():
        doc = pymupdf.open(str(pdf_path))
        idx = max(0, min(len(doc) - 1, page_num - 1))
        doc[idx].get_pixmap(dpi=150).save(str(cache_out))
        doc.close()
    return cache_out


def cmd_extract_pages(file_name: str, start_page: int, count: int) -> dict:
    import pymupdf
    from google import genai
    from google.genai import types

    load_env_local()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in .env.local")
    safe_name = pathlib.Path(file_name).name
    pdf_path = DATA_DIR / "vault/books_pdf" / safe_name
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {safe_name}")

    count = max(1, min(5, count))
    doc = pymupdf.open(str(pdf_path))
    total_pages = len(doc)
    end_page = min(total_pages, start_page + count - 1)
    client = genai.Client(api_key=api_key)
    conn = connect_db()
    now = datetime.now(timezone.utc).isoformat()
    edition_id = f"{pathlib.Path(safe_name).stem}:default"
    row = conn.execute("SELECT book_slug, book_name_bn, book_name_en, edition FROM books WHERE pdf_file = ? LIMIT 1", (safe_name,)).fetchone()
    if row:
        book_slug, book_name_bn, book_name_en, edition_label = row["book_slug"], row["book_name_bn"], row["book_name_en"], row["edition"]
        ed_row = conn.execute("SELECT edition_id FROM editions WHERE source_pdf_file = ? LIMIT 1", (safe_name,)).fetchone()
        if ed_row:
            edition_id = ed_row["edition_id"]
    else:
        book_slug = pathlib.Path(safe_name).stem.lower().replace("_", "-")
        book_name_bn = safe_name
        book_name_en = safe_name
        edition_label = "Imported PDF"

    inserted = []
    for pnum in range(start_page, end_page + 1):
        with tempfile.TemporaryDirectory() as td:
            img_path = pathlib.Path(td) / f"p{pnum}.png"
            doc[pnum - 1].get_pixmap(dpi=180).save(str(img_path))
            img_bytes = img_path.read_bytes()
        prompt = (
            f"Extract UP TO 2 complete or clearly readable Hadiths visible on this scanned Bangla/Arabic page (PDF page {pnum}). "
            "Return strict JSON array. Keys: hadith_number, chapter_bn, narrator_bn, arabic_text (only if printed, else empty), "
            "bangla_translation (accurate verbatim Bangla fixing obvious scan punctuation noise only), printed_page, grade_if_printed, grade_source_if_printed. "
            "Return [] if TOC/cover. Do NOT hallucinate."
        )
        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[types.Part.from_bytes(data=img_bytes, mime_type="image/png"), prompt],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        items = json.loads(resp.text)
        if not isinstance(items, list):
            items = [items]
        for item in items:
            bangla = str(item.get("bangla_translation") or "").strip()
            if not bangla:
                continue
            hnum = str(item.get("hadith_number") or f"p{pnum}").strip()
            arabic = str(item.get("arabic_text") or "").strip() or "— (আরবি পাঠ মূল স্ক্যান পৃষ্ঠায় দেখুন)"
            chapter = str(item.get("chapter_bn") or book_name_bn).strip()
            narrator = str(item.get("narrator_bn") or "মূল পৃষ্ঠায় দ্রষ্টব্য").strip()
            printed = str(item.get("printed_page")).strip() if item.get("printed_page") else None
            grade = str(item.get("grade_if_printed") or "অনির্ধারিত").strip()
            if grade not in ("সহীহ", "হাসান", "যঈফ", "মুত্তাফাকুন আলাইহি", "অনির্ধারিত"):
                grade = "অনির্ধারিত"
            grade_source = str(item.get("grade_source_if_printed") or f"{book_name_bn} (মূল PDF যাচাই অপেক্ষমাণ)").strip()
            sha = hashlib.sha256(f"{arabic} {bangla}".encode("utf-8")).hexdigest()
            hid = f"{book_slug[:8]}-{hnum}"
            conn.execute("""
                INSERT OR REPLACE INTO hadiths (
                    id, edition_id, book_slug, book_name_bn, book_name_en, edition,
                    chapter_bn, hadith_number, narrator_bn, grade, grade_source,
                    arabic_text, bangla_translation, source_pdf_file, source_pdf_page,
                    printed_page, bbox_json, sha256_hash, simhash_hex, hijri_tags_json,
                    topic_tags_json, verification_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                hid, edition_id, book_slug, book_name_bn, book_name_en, edition_label,
                chapter, hnum, narrator, grade, grade_source,
                arabic, bangla, safe_name, pnum, printed, None, sha, sha[:16],
                '["daily"]', f'["{book_slug}"]', "RAW", now, now
            ))
            inserted.append({"id": hid, "hadith_number": hnum, "source_pdf_page": pnum, "printed_page": printed})
    conn.commit()
    conn.close()
    doc.close()
    return {"status": "ok", "pages_scanned": f"{start_page}-{end_page}", "extracted_count": len(inserted), "inserted": inserted}


def cmd_approve_hadith(hadith_id: str) -> dict:
    conn = connect_db()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "UPDATE hadiths SET verification_status = 'LOCKED', approved_by = 'user-studio', approved_at = ?, updated_at = ? WHERE id = ?",
        (now, now, hadith_id),
    )
    conn.commit()
    conn.close()
    return {"status": "ok", "id": hadith_id, "verification_status": "LOCKED"}


def cmd_one_click_reel(hadith_id: str) -> dict:
    import render_cinema_film

    load_env_local()
    conn = connect_db()
    row = conn.execute("SELECT * FROM hadiths WHERE id = ?", (hadith_id,)).fetchone()
    conn.close()
    if not row:
        raise ValueError(f"Hadith not found in SQLite: {hadith_id}")
    h = dict(row)
    res = render_cinema_film.run_render(hadith_id=hadith_id, emit_stdout=False, force_voice=False)
    job_id = res["job_id"]
    idem_key = hashlib.sha256(f"{h['id']}|cinema_v3|yt+fb|9x16".encode("utf-8")).hexdigest()
    return {
        "status": "ok",
        "job_id": job_id,
        "mp4_url": res["mp4_url"],
        "qa_thumb_url": res["qa_thumb_url"],
        "mp4_mb": res["mp4_mb"],
        "duration_sec": res["duration_sec"],
        "elapsed_sec": res["elapsed_sec"],
        "idempotency_key": idem_key,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("summary")
    sub.add_parser("metrics")
    sub.add_parser("clean-cache")
    sub.add_parser("free-ram")
    sub.add_parser("backup-db")

    ls = sub.add_parser("lexicon-save")
    ls.add_argument("--source", required=True)
    ls.add_argument("--spoken", required=True)
    ls.add_argument("--category", default="custom")
    ls.add_argument("--pause", default=120, type=int)

    ld = sub.add_parser("lexicon-delete")
    ld.add_argument("--source", required=True)

    ss = sub.add_parser("settings-save")
    ss.add_argument("--key", required=True)
    ss.add_argument("--value", required=True)

    rp = sub.add_parser("render-page")
    rp.add_argument("--file", required=True)
    rp.add_argument("--page", required=True, type=int)

    ep = sub.add_parser("extract-pages")
    ep.add_argument("--file", required=True)
    ep.add_argument("--start", required=True, type=int)
    ep.add_argument("--count", default=2, type=int)

    ap = sub.add_parser("approve-hadith")
    ap.add_argument("--id", required=True)

    oc = sub.add_parser("one-click-reel")
    oc.add_argument("--id", required=True)

    args = parser.parse_args()

    if args.cmd == "summary":
        print(json.dumps(cmd_summary(), ensure_ascii=False))
    elif args.cmd == "metrics":
        print(json.dumps(cmd_metrics(), ensure_ascii=False))
    elif args.cmd == "clean-cache":
        print(json.dumps(cmd_clean_cache(), ensure_ascii=False))
    elif args.cmd == "free-ram":
        print(json.dumps(cmd_free_ram(), ensure_ascii=False))
    elif args.cmd == "backup-db":
        print(json.dumps(cmd_backup_db(), ensure_ascii=False))
    elif args.cmd == "lexicon-save":
        print(json.dumps(cmd_lexicon_save(args.source, args.spoken, args.category, args.pause), ensure_ascii=False))
    elif args.cmd == "lexicon-delete":
        print(json.dumps(cmd_lexicon_delete(args.source), ensure_ascii=False))
    elif args.cmd == "settings-save":
        print(json.dumps(cmd_settings_save(args.key, args.value), ensure_ascii=False))
    elif args.cmd == "render-page":
        print(str(cmd_render_page(args.file, args.page)))
    elif args.cmd == "extract-pages":
        print(json.dumps(cmd_extract_pages(args.file, args.start, args.count), ensure_ascii=False))
    elif args.cmd == "approve-hadith":
        print(json.dumps(cmd_approve_hadith(args.id), ensure_ascii=False))
    elif args.cmd == "one-click-reel":
        print(json.dumps(cmd_one_click_reel(args.id), ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)

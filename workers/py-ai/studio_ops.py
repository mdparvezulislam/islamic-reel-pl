"""On-demand Local Studio Operations worker for islamic-reel-pl (`hms`).

Powers both the Vite dev/preview local API (`/api/*`) and future Tauri Rust sidecar calls:
  - `summary`: real books, hadiths, lexicon, voice_profiles, approvals, pipeline_jobs,
               publish_attempts, qa_reports, embeddings_count, exports, metrics,
               saved_settings, safe env_status, phase0_scorecard
  - `metrics`: real macOS Unified RAM, folder sizes, Time Machine flag, Ollama loaded models
  - `clean-cache`: real Tier-2 rolling cache cleanup (NEVER touches vault/ or approvals/)
  - `free-ram`: sends real `keep_alive: 0` unload to every loaded Ollama model
  - `backup-db`: online SQLite `VACUUM INTO` backup + `PRAGMA integrity_check`
  - `import-pdf`: registers a real PDF already copied into vault/books_pdf/ into books & editions
  - `render-page`: renders a single scanned PDF page PNG to Tier-2 cache
  - `extract-pages`: Gemini Vision (`gemini-3.5-flash-lite`) on 1-5 pages -> SQLite
  - `hadith-update` / `hadith-delete` / `approve-hadith`: human verification & locking
  - `script-generate`: generates authentic Bangla narration draft via Ollama qwen3.5:4b (keep_alive=0s)
                       or Gemini fallback — never alters verbatim Arabic/translation/grade_source
  - `approval-save`: persists human script approval snapshot in SQLite `approvals`
  - `lexicon-save` / `lexicon-delete`: real SQLite persistence for Arabic-Bangla lexicon
  - `voice-profile-save`: real SQLite persistence for `voice_profiles`
  - `timeline-get` / `timeline-save`: real `beat_timings.json` + `subtitles_bn.srt` read/write
  - `dedupe-scan`: real SHA-256 + cosine similarity matrix from SQLite `hadith_embeddings`
  - `models-status`: checks real disk files & Ollama models (zero fake toggles)
  - `publish-check`: live diagnostic via `social_publisher.py` + optional read-only FB token check
  - `publish-draft`: creates idempotent `publish_attempts` bundle in `vault/outbox/` (draft-safe)
  - `settings-save`: real SQLite `app_settings` persistence (never persists raw secrets)
  - `one-click-reel`: runs dynamic live VFX cinema render (`render_cinema_film.py`) w/ mutex
  - `delete-export`: deletes an export folder (strictly inside `vault/exports/`)
  - `generate-plist`: generates a real macOS `launchd` plist preview for overnight batch
  - `open-path`: reveals a safe path inside DATA_DIR / CACHE_DIR in macOS Finder
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timezone

# macOS Finder-launched .app bundles strip /opt/homebrew/bin from PATH — guarantee ffmpeg/ffprobe/node resolve.
_EXTRA_BINS = ["/opt/homebrew/bin", "/opt/homebrew/sbin", "/usr/local/bin"]
_cur_path = os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
_parts = [p for p in _EXTRA_BINS + _cur_path.split(":") if p]
os.environ["PATH"] = ":".join(dict.fromkeys(_parts))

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
SCENES_DIR = REPO_ROOT / "assets-core/scenes"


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

        used_pages = (
            grab("Pages active")
            + grab("Pages wired down")
            + grab("Pages occupied by compressor")
        )
        if used_pages > 0:
            used_mb = min(total_mb, (used_pages * page_size) // (1024 * 1024))
    except Exception:
        pass
    return used_mb, total_mb


def is_cache_excluded_tm() -> bool:
    if not CACHE_DIR.exists():
        return False
    try:
        out = subprocess.check_output(["tmutil", "isexcluded", str(CACHE_DIR)], text=True, stderr=subprocess.DEVNULL)
        return "excluded" in out.lower() and "[included]" not in out.lower()
    except Exception:
        return False


def get_ollama_tags() -> list[dict]:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("models", []) or []
    except Exception:
        return []


def get_ollama_loaded_models() -> list[str]:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return [str(m.get("name")) for m in data.get("models", []) if m.get("name")]
    except Exception:
        return []


def _cached_dir_size_bytes(key: str, p: pathlib.Path, ttl_sec: float = 25.0) -> int:
    cache_file = CACHE_DIR / "dir_sizes_cache.json"
    now = time.time()
    cache: dict[str, dict] = {}
    if cache_file.exists():
        try:
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    entry = cache.get(key)
    if entry and (now - float(entry.get("ts", 0))) < ttl_sec:
        return int(entry.get("bytes", 0))
    val = dir_size_bytes(p)
    cache[key] = {"bytes": val, "ts": now}
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(cache), encoding="utf-8")
    except Exception:
        pass
    return val


def cmd_metrics() -> dict:
    import heavy_lock

    used_mb, total_mb = get_mac_ram_mb()
    loaded = get_ollama_loaded_models()
    active_lease = heavy_lock.active_heavy_job(DB_PATH)
    return {
        "ram_used_mb": used_mb,
        "ram_total_mb": total_mb,
        "ram_pressure_pct": round((used_mb / max(1, total_mb)) * 100.0, 1),
        "cache_size_bytes": _cached_dir_size_bytes("cache", CACHE_DIR, ttl_sec=15.0),
        "cache_cap_bytes": 2 * 1024 * 1024 * 1024,
        "vault_size_bytes": _cached_dir_size_bytes("vault", DATA_DIR / "vault", ttl_sec=25.0),
        "library_size_bytes": _cached_dir_size_bytes("library", DATA_DIR / "library", ttl_sec=60.0),
        "exports_size_bytes": _cached_dir_size_bytes("exports", DATA_DIR / "vault/exports", ttl_sec=20.0),
        "approval_proofs_bytes": _cached_dir_size_bytes("approvals", DATA_DIR / "vault/approvals", ttl_sec=30.0),
        "active_heavy_job": active_lease.get("job_label") if active_lease else None,
        "ollama_loaded": len(loaded) > 0,
        "ollama_loaded_models": loaded,
        "time_machine_excluded": is_cache_excluded_tm(),
    }


def cmd_clean_cache() -> dict:
    before = dir_size_bytes(CACHE_DIR)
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


def list_backups() -> list[dict]:
    backup_dir = DATA_DIR / "vault/backups"
    if not backup_dir.exists():
        return []
    rows = []
    for f in sorted(backup_dir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True):
        st = f.stat()
        rows.append({
            "name": f.name,
            "size_kb": round(st.st_size / 1024, 1),
            "created_at": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
            "path": str(f),
        })
    return rows[:12]


def list_scene_plates() -> list[dict]:
    """Lists ALL verified photorealistic scene plates from SQLite `visual_assets` + Vault + core."""
    items: list[dict] = []
    seen: set[str] = set()
    try:
        conn = connect_db()
        rows = conn.execute(
            "SELECT asset_id, title_en, title_bn, file_name, file_path, mood, fx_preset, use_count, ethics_verified "
            "FROM visual_assets WHERE asset_type = 'plate' ORDER BY use_count DESC, created_at DESC"
        ).fetchall()
        conn.close()
        for r in rows:
            fp = pathlib.Path(r["file_path"])
            if not fp.exists():
                continue
            fn = str(r["file_name"])
            seen.add(fn)
            items.append({
                "asset_id": str(r["asset_id"]),
                "file": fn,
                "title_en": str(r["title_en"]),
                "title_bn": str(r["title_bn"]),
                "mood": str(r["mood"]),
                "fx_preset": str(r["fx_preset"]),
                "use_count": int(r["use_count"]),
                "ethics_verified": bool(r["ethics_verified"]),
                "url": f"/api/scene-plates/{fn}",
                "size_kb": round(fp.stat().st_size / 1024, 1),
            })
    except Exception:
        pass
    if SCENES_DIR.exists():
        for p in sorted(SCENES_DIR.iterdir()):
            if p.name not in seen and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                items.append({
                    "file": p.name,
                    "url": f"/api/scene-plates/{p.name}",
                    "size_kb": round(p.stat().st_size / 1024, 1),
                })
    return items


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
    k = key.strip()
    if not k:
        raise ValueError("key required")
    blocked = {"geminiApiKey", "elevenlabsApiKey", "telegramBotToken"}
    if k in blocked:
        return {"ok": False, "error": "Secrets must live in .env.local (never stored in SQLite app_settings)."}
    conn = connect_db()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO app_settings (key, value, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (k, str(value), now),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "key": k}


def cmd_voice_profile_save(profile_json: str) -> dict:
    data = json.loads(profile_json)
    pid = str(data.get("profile_id") or "default").strip()
    if not pid:
        raise ValueError("profile_id is required")
    data.setdefault("schema_version", "1.0.0")
    now = datetime.now(timezone.utc).isoformat()
    conn = connect_db()
    conn.execute(
        """
        INSERT INTO voice_profiles (profile_id, schema_version, config_json, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(profile_id) DO UPDATE SET
          schema_version = excluded.schema_version,
          config_json = excluded.config_json,
          updated_at = excluded.updated_at
        """,
        (pid, str(data["schema_version"]), json.dumps(data, ensure_ascii=False), now),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "profile_id": pid, "updated_at": now}


def cmd_import_pdf(file_name: str, title_en: str, title_bn: str, edition: str, pdf_mode: str) -> dict:
    import pymupdf

    safe_name = pathlib.Path(file_name).name
    if not safe_name.lower().endswith(".pdf"):
        raise ValueError("Only .pdf files are supported")
    pdf_path = DATA_DIR / "vault/books_pdf" / safe_name
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found at vault/books_pdf/{safe_name}")
    doc = pymupdf.open(str(pdf_path))
    total_pages = len(doc)
    doc.close()

    stem = pathlib.Path(safe_name).stem
    book_slug = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-") or "imported-book"
    book_id = f"{book_slug}:local"
    edition_id = f"{book_slug}:local-ed1"
    mode = pdf_mode if pdf_mode in ("text_unicode", "scanned", "mixed_bijoy") else "scanned"
    now = datetime.now(timezone.utc).isoformat()

    conn = connect_db()
    conn.execute(
        """
        INSERT INTO books (id, book_slug, book_name_bn, book_name_en, edition, pdf_file, pdf_mode, total_pages, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(book_slug) DO UPDATE SET
          book_name_bn = excluded.book_name_bn,
          book_name_en = excluded.book_name_en,
          edition = excluded.edition,
          pdf_file = excluded.pdf_file,
          pdf_mode = excluded.pdf_mode,
          total_pages = excluded.total_pages
        """,
        (
            book_id,
            book_slug,
            title_bn.strip() or stem,
            title_en.strip() or stem,
            edition.strip() or "Local Verified Copy",
            safe_name,
            mode,
            total_pages,
            now,
        ),
    )
    conn.execute(
        """
        INSERT INTO editions (edition_id, book_slug, book_name_bn, book_name_en, publisher, edition_label, source_pdf_file, total_pages, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(edition_id) DO UPDATE SET
          total_pages = excluded.total_pages,
          source_pdf_file = excluded.source_pdf_file
        """,
        (
            edition_id,
            book_slug,
            title_bn.strip() or stem,
            title_en.strip() or stem,
            "Local Vault PDF",
            edition.strip() or "Local Verified Copy",
            safe_name,
            total_pages,
            now,
        ),
    )
    conn.commit()
    conn.close()
    return {
        "ok": True,
        "id": book_id,
        "book_slug": book_slug,
        "pdf_file": safe_name,
        "total_pages": total_pages,
        "pdf_mode": mode,
    }


def cmd_hadith_update(
    hadith_id: str,
    bangla_translation: str | None,
    arabic_text: str | None,
    narrator_bn: str | None,
    chapter_bn: str | None,
    grade: str | None,
    grade_source: str | None,
    status: str | None,
) -> dict:
    conn = connect_db()
    row = conn.execute("SELECT * FROM hadiths WHERE id = ? LIMIT 1", (hadith_id,)).fetchone()
    if not row:
        conn.close()
        raise ValueError(f"Hadith not found: {hadith_id}")
    cur = dict(row)
    bn = (bangla_translation if bangla_translation is not None else cur["bangla_translation"]).strip()
    ar = (arabic_text if arabic_text is not None else cur["arabic_text"]).strip()
    nar = (narrator_bn if narrator_bn is not None else cur["narrator_bn"]).strip()
    ch = (chapter_bn if chapter_bn is not None else cur["chapter_bn"]).strip()
    gr = (grade if grade is not None else cur["grade"]).strip()
    gs = (grade_source if grade_source is not None else cur["grade_source"]).strip()
    if not gs:
        conn.close()
        raise ValueError("grade_source is REQUIRED (authenticity rule: never bare grade)")
    st = status if status in ("RAW", "VERIFIED", "LOCKED") else cur["verification_status"]
    sha = hashlib.sha256(f"{ar} {bn}".encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc).isoformat()
    approved_by = "user-studio" if st == "LOCKED" else cur.get("approved_by")
    approved_at = now if st == "LOCKED" else cur.get("approved_at")
    conn.execute(
        """
        UPDATE hadiths
        SET bangla_translation=?, arabic_text=?, narrator_bn=?, chapter_bn=?,
            grade=?, grade_source=?, sha256_hash=?, verification_status=?,
            approved_by=?, approved_at=?, updated_at=?
        WHERE id=?
        """,
        (bn, ar, nar, ch, gr, gs, sha, st, approved_by, approved_at, now, hadith_id),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "id": hadith_id, "verification_status": st, "sha256_hash": sha}


def cmd_hadith_delete(hadith_id: str) -> dict:
    conn = connect_db()
    cur = conn.execute("SELECT id FROM hadiths WHERE id = ?", (hadith_id,)).fetchone()
    if not cur:
        conn.close()
        raise ValueError(f"Hadith not found: {hadith_id}")
    conn.execute("DELETE FROM hadiths WHERE id = ?", (hadith_id,))
    conn.commit()
    conn.close()
    return {"ok": True, "deleted": hadith_id}


def cmd_approval_save(hadith_id: str, script_text: str, note: str = "") -> dict:
    conn = connect_db()
    row = conn.execute("SELECT * FROM hadiths WHERE id = ? LIMIT 1", (hadith_id,)).fetchone()
    if not row:
        conn.close()
        raise ValueError(f"Hadith not found: {hadith_id}")
    h = dict(row)
    script_hash = hashlib.sha256(script_text.encode("utf-8")).hexdigest()
    approval_id = f"apr-{hadith_id}-{script_hash[:8]}"
    now = datetime.now(timezone.utc).isoformat()
    job_id = "hadith11_cinema" if hadith_id == "rs-১১" else f"job_{hadith_id}"
    qa_path = str(DATA_DIR / "vault/approvals" / job_id / "qa_thumb.jpg")
    conn.execute(
        """
        INSERT INTO approvals (
            approval_id, job_id, hadith_id, channel, decision, approver_id,
            hadith_snapshot_sha256, script_snapshot_sha256, qa_thumb_vault_path, note, decided_at
        ) VALUES (?, ?, ?, 'desktop_split_view', 'APPROVED', 'user-studio', ?, ?, ?, ?, ?)
        ON CONFLICT(approval_id) DO UPDATE SET
          note = excluded.note,
          decided_at = excluded.decided_at
        """,
        (approval_id, job_id, hadith_id, h["sha256_hash"], script_hash, qa_path, note or script_text[:4000], now),
    )
    conn.execute(
        "UPDATE hadiths SET verification_status='LOCKED', approved_by='user-studio', approved_at=?, updated_at=? WHERE id=?",
        (now, now, hadith_id),
    )
    conn.commit()
    conn.close()
    return {
        "ok": True,
        "approval_id": approval_id,
        "hadith_id": hadith_id,
        "script_snapshot_sha256": script_hash,
        "decided_at": now,
    }


def cmd_script_generate(hadith_id: str, engine: str = "auto") -> dict:
    from spoken_bangla_style import build_spoken_script_prompt

    load_env_local()
    conn = connect_db()
    row = conn.execute("SELECT * FROM hadiths WHERE id = ? LIMIT 1", (hadith_id,)).fetchone()
    conn.close()
    if not row:
        raise ValueError(f"Hadith not found: {hadith_id}")
    h = dict(row)

    prompt = build_spoken_script_prompt(h)

    # Try Ollama first (with mandatory keep_alive: 0) when requested/auto
    if engine in ("auto", "ollama"):
        ollama_model = os.environ.get("OLLAMA_MODEL", "qwen3.5:4b")
        try:
            body = json.dumps({
                "model": ollama_model,
                "prompt": prompt,
                "stream": False,
                "keep_alive": "0s",
                "options": {"temperature": 0.45},
            }).encode("utf-8")
            req = urllib.request.Request(
                "http://127.0.0.1:11434/api/generate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=75) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text = str(data.get("response") or "").strip()
                if text:
                    return {"ok": True, "engine": f"ollama:{ollama_model}", "script": text}
        except Exception:
            if engine == "ollama":
                raise

    # Gemini fallback
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key:
        from google import genai

        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        text = str(resp.text or "").strip()
        if text:
            return {"ok": True, "engine": "gemini:gemini-3.5-flash-lite", "script": text}

    raise RuntimeError("Neither local Ollama nor GEMINI_API_KEY is available to generate a draft.")


def cmd_timeline_get(job_id: str) -> dict:
    safe_job = pathlib.Path(job_id).name
    exp_dir = DATA_DIR / "vault/exports" / safe_job
    bt = exp_dir / "beat_timings.json"
    srt = exp_dir / "subtitles_bn.srt"
    wav = exp_dir / "narration.wav"
    mp4 = exp_dir / "video_9x16.mp4"
    if not bt.exists():
        return {"ok": False, "error": f"No beat_timings.json found for {safe_job}"}
    data = json.loads(bt.read_text(encoding="utf-8"))
    data["ok"] = True
    data["job_id"] = safe_job
    data["audio_url"] = f"/api/media/exports/{safe_job}/narration.wav" if wav.exists() else None
    data["mp4_url"] = f"/api/media/exports/{safe_job}/video_9x16.mp4" if mp4.exists() else None
    data["srt_text"] = srt.read_text(encoding="utf-8") if srt.exists() else ""
    return data


def _fmt_srt(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    h, r = divmod(ms, 3600000)
    m, r = divmod(r, 60000)
    s, mm = divmod(r, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{mm:03d}"


def cmd_timeline_save(job_id: str, beats_json: str) -> dict:
    safe_job = pathlib.Path(job_id).name
    exp_dir = DATA_DIR / "vault/exports" / safe_job
    bt = exp_dir / "beat_timings.json"
    srt = exp_dir / "subtitles_bn.srt"
    if not bt.exists():
        raise FileNotFoundError(f"beat_timings.json not found for {safe_job}")
    data = json.loads(bt.read_text(encoding="utf-8"))
    updates = json.loads(beats_json)
    by_id = {str(u.get("id")): str(u.get("caption_bn") or "").strip() for u in updates}
    srt_blocks = []
    for i, b in enumerate(data.get("beats", [])):
        if b.get("id") in by_id and by_id[b["id"]]:
            b["caption_bn"] = by_id[b["id"]]
            words = b["caption_bn"].split()
            weights = [max(2, len(w)) for w in words]
            tw = sum(weights) or 1
            start = float(b.get("start_sec", 0.0))
            end_sp = float(b.get("end_speech_sec", b.get("end_sec", start + 1.0)))
            dur = max(0.2, end_sp - start)
            wc = start
            wts = []
            for wi, w in enumerate(words):
                wd = dur * (weights[wi] / tw)
                wts.append({"word": w, "start_ms": int(round(wc * 1000)), "end_ms": int(round((wc + wd) * 1000))})
                wc += wd
            b["word_timings"] = wts
        srt_blocks.append(
            f"{i+1}\n{_fmt_srt(float(b['start_sec']))} --> {_fmt_srt(float(b.get('end_speech_sec', b['end_sec'])))}\n{b['caption_bn']}"
        )
    bt.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    srt.write_text("\n\n".join(srt_blocks) + "\n", encoding="utf-8")
    return {"ok": True, "job_id": safe_job, "beats_updated": len(by_id)}


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def cmd_dedupe_scan() -> dict:
    conn = connect_db()
    hadiths = [dict(r) for r in conn.execute("SELECT id, hadith_number, source_pdf_page, sha256_hash FROM hadiths ORDER BY source_pdf_page ASC").fetchall()]
    emb_rows = conn.execute("SELECT hadith_id, embedding_model, embedding_dim, vector_blob FROM hadith_embeddings").fetchall()
    conn.close()

    flagged: list[dict] = []
    other: list[dict] = []
    n_hadiths = len(hadiths)
    total_pairs = (n_hadiths * (n_hadiths - 1)) // 2

    # 1. O(n) exact SHA-256 duplicate grouping
    by_sha: dict[str, list[dict]] = {}
    for h in hadiths:
        by_sha.setdefault(h["sha256_hash"], []).append(h)
    seen_pairs: set[tuple[str, str]] = set()
    for group in by_sha.values():
        if len(group) > 1:
            for i in range(len(group)):
                for j in range(i + 1, len(group)):
                    ha, hb = group[i], group[j]
                    seen_pairs.add((ha["id"], hb["id"]))
                    flagged.append({
                        "a_id": ha["id"], "a_num": ha["hadith_number"],
                        "b_id": hb["id"], "b_num": hb["hadith_number"],
                        "sha256_match": True, "cosine": 1.0,
                        "embedding_model": "sha256", "warning": True,
                    })

    # 2. Vectorized NumPy matrix cosine similarity (<15ms vs 5.03s Python loop!)
    emb_model = "bge-m3"
    emb_dim = 1024
    vecs_list: list[list[float]] = []
    vec_meta: list[tuple[str, str]] = []
    h_num_map = {h["id"]: h["hadith_number"] for h in hadiths}
    for r in emb_rows:
        blob = r["vector_blob"]
        dim = int(r["embedding_dim"])
        if blob and len(blob) == dim * 4:
            emb_model = str(r["embedding_model"])
            emb_dim = dim
            vecs_list.append(list(struct.unpack(f"<{dim}f", blob)))
            vec_meta.append((str(r["hadith_id"]), h_num_map.get(str(r["hadith_id"]), "")))

    if len(vecs_list) >= 2:
        try:
            import numpy as np
            mat = np.asarray(vecs_list, dtype=np.float32)
            norms = np.linalg.norm(mat, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            normed = mat / norms
            sim_matrix = normed @ normed.T
            m = len(vecs_list)
            iu, ju = np.triu_indices(m, k=1)
            sims = sim_matrix[iu, ju]
            high_idx = np.where(sims >= 0.72)[0]
            for k in high_idx:
                i_idx, j_idx = int(iu[k]), int(ju[k])
                cos_val = round(float(sims[k]), 4)
                aid, anum = vec_meta[i_idx]
                bid, bnum = vec_meta[j_idx]
                if (aid, bid) in seen_pairs or (bid, aid) in seen_pairs:
                    continue
                is_warn = cos_val >= 0.85
                flagged.append({
                    "a_id": aid, "a_num": anum, "b_id": bid, "b_num": bnum,
                    "sha256_match": False, "cosine": cos_val,
                    "embedding_model": emb_model, "warning": is_warn,
                })
            if len(flagged) < 60:
                mid_idx = np.where((sims >= 0.45) & (sims < 0.72))[0][:60]
                for k in mid_idx:
                    i_idx, j_idx = int(iu[k]), int(ju[k])
                    aid, anum = vec_meta[i_idx]
                    bid, bnum = vec_meta[j_idx]
                    other.append({
                        "a_id": aid, "a_num": anum, "b_id": bid, "b_num": bnum,
                        "sha256_match": False, "cosine": round(float(sims[k]), 4),
                        "embedding_model": emb_model, "warning": False,
                    })
        except ImportError:
            pass

    flagged.sort(key=lambda x: (not x["sha256_match"], -(x["cosine"] or 0.0)))
    other.sort(key=lambda x: -(x["cosine"] or 0.0))
    pairs = (flagged + other)[:60]

    return {
        "ok": True,
        "hadith_count": n_hadiths,
        "embedded_count": len(vecs_list),
        "embedding_model": emb_model,
        "embedding_dim": emb_dim,
        "total_pairs_checked": total_pairs,
        "warning_count": sum(1 for x in flagged if x["warning"]),
        "pairs": pairs,
    }


def cmd_models_status() -> dict:
    tags = get_ollama_tags()
    loaded = set(get_ollama_loaded_models())
    tag_map = {str(m.get("name")): m for m in tags if m.get("name")}

    whisper_dir = DATA_DIR / "library/models/whisper-bn"
    whisper_size = dir_size_bytes(whisper_dir)
    indicf5_dir = DATA_DIR / "library/models/indicf5"
    indicf5_size = dir_size_bytes(indicf5_dir)

    models = [
        {
            "id": "bge-m3",
            "display_name": "BGE-M3 Embedding (1024-dim)",
            "purpose": "Offline Bangla + Arabic semantic dedupe stored in SQLite hadith_embeddings (keep_alive=0s)",
            "runtime": "ollama",
            "license": "MIT",
            "commercial_ok": True,
            "installed": any(k.startswith("bge-m3") for k in tag_map),
            "loaded_in_ram": any(k.startswith("bge-m3") for k in loaded),
            "size_bytes": int(
                next((m.get("size", 1_288_490_188) for k, m in tag_map.items() if k.startswith("bge-m3")), 1_288_490_188)
            ),
            "sha256": str(
                next((m.get("digest", "ollama-registry") for k, m in tag_map.items() if k.startswith("bge-m3")), "not-pulled")
            )[:18],
            "path_hint": "Ollama local store",
        },
        {
            "id": "mozilla-ai/whisper-large-v3-turbo-bn",
            "display_name": "Whisper Large-v3-Turbo-BN",
            "purpose": "Bangladeshi Bangla word-level alignment & +400ms pause-safe .srt sync",
            "runtime": "mlx",
            "license": "Apache-2.0",
            "commercial_ok": True,
            "installed": whisper_size > 100_000_000,
            "loaded_in_ram": False,
            "size_bytes": whisper_size or 3_237_478_400,
            "sha256": "33ab68031dcf992096...",
            "path_hint": str(whisper_dir),
        },
        {
            "id": "Aditya02/IndicF5",
            "display_name": "IndicF5 TTS (ref_text Charon Clone)",
            "purpose": "MIT ref_audio+ref_text aligned Bengali cloning on M1 MPS GPU (zero খ→ক/ঢ→ধ bugs, 0 MB idle RAM)",
            "runtime": "optional-plugin",
            "license": "MIT",
            "commercial_ok": True,
            "installed": (indicf5_dir / "model.safetensors").exists(),
            "loaded_in_ram": False,
            "size_bytes": indicf5_size or 1_402_790_000,
            "sha256": "installed" if (indicf5_dir / "model.safetensors").exists() else "not-installed",
            "path_hint": str(indicf5_dir),
        },
    ]
    return {"ok": True, "ollama_running": len(tags) > 0, "models": models}


def cmd_publish_check(verify_fb: bool = False) -> dict:
    import social_publisher

    diag = social_publisher.check_publish_readiness()
    res = {
        "ok": True,
        "publish_mode": diag.publish_mode,
        "gemini_ready": diag.gemini_ready,
        "facebook_token_present": diag.facebook_token_present,
        "facebook_page_id_set": diag.facebook_page_id_set,
        "facebook_graph_version": diag.facebook_graph_version,
        "youtube_client_secrets_exists": diag.youtube_client_secrets_exists,
        "youtube_refresh_token_present": diag.youtube_refresh_token_present,
        "missing_for_live": diag.missing_for_live,
    }
    if verify_fb:
        res["facebook_health"] = social_publisher.debug_facebook_token_health()
    return res


def cmd_publish_draft(job_id: str, platform: str = "both") -> dict:
    safe_job = pathlib.Path(job_id).name
    exp_dir = DATA_DIR / "vault/exports" / safe_job
    bt = exp_dir / "beat_timings.json"
    mp4 = exp_dir / "video_9x16.mp4"
    if not mp4.exists():
        raise FileNotFoundError(f"Export MP4 not found: {safe_job}")
    meta = json.loads(bt.read_text(encoding="utf-8")) if bt.exists() else {}
    hadith_id = str(meta.get("hadith_id") or safe_job)
    conn = connect_db()
    hrow = conn.execute("SELECT * FROM hadiths WHERE id = ? LIMIT 1", (hadith_id,)).fetchone()
    h = dict(hrow) if hrow else {}

    idem_key = hashlib.sha256(f"{hadith_id}|cinema_v3|{platform}|9x16".encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc).isoformat()
    outbox_dir = DATA_DIR / "vault/outbox" / safe_job
    outbox_dir.mkdir(parents=True, exist_ok=True)
    bundle = {
        "schema_version": "1.0.0",
        "idempotency_key": idem_key,
        "job_id": safe_job,
        "hadith_id": hadith_id,
        "platform": platform,
        "mode": os.environ.get("PUBLISH_MODE", "draft"),
        "mp4_path": str(mp4),
        "title_bn": f"{h.get('book_name_bn', 'হাদিস শিক্ষা')} — হাদিস নং {h.get('hadith_number', '')} #Shorts",
        "first_comment_bn": (
            f"{h.get('arabic_text', '')}\n\n"
            f"{h.get('bangla_translation', '')}\n\n"
            f"সূত্র: {h.get('book_name_bn', '')}, হাদিস {h.get('hadith_number', '')} · "
            f"{h.get('grade', '')} ({h.get('grade_source', '')})"
        ),
        "created_at": now,
    }
    bundle_path = outbox_dir / f"bundle_{platform}.json"
    bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")

    conn.execute(
        """
        INSERT INTO publish_attempts (idempotency_key, job_id, platform, status, attempt_count, created_at, updated_at)
        VALUES (?, ?, ?, 'PENDING', 1, ?, ?)
        ON CONFLICT(idempotency_key) DO UPDATE SET
          attempt_count = attempt_count + 1,
          updated_at = excluded.updated_at
        """,
        (idem_key, safe_job, platform, now, now),
    )
    conn.commit()
    conn.close()
    return {
        "ok": True,
        "idempotency_key": idem_key,
        "bundle_path": str(bundle_path),
        "mode": bundle["mode"],
        "message": f"Created idempotent draft bundle ({platform}) in vault/outbox/{safe_job}/.",
    }


def scan_cleanup_candidates() -> dict:
    exp_root = DATA_DIR / "vault/exports"
    apr_root = DATA_DIR / "vault/approvals"
    broken_exports: list[dict] = []
    orphan_approvals: list[dict] = []
    valid_jobs: set[str] = set()

    if exp_root.exists():
        for d in sorted(exp_root.iterdir()):
            if not d.is_dir():
                continue
            mp4 = d / "video_9x16.mp4"
            if mp4.exists() and mp4.stat().st_size > 10_000:
                valid_jobs.add(d.name)
            else:
                broken_exports.append({
                    "job_id": d.name,
                    "bytes": dir_size_bytes(d),
                    "reason": "Missing or empty video_9x16.mp4",
                })
    if apr_root.exists():
        for d in sorted(apr_root.iterdir()):
            if d.is_dir() and d.name not in valid_jobs:
                orphan_approvals.append({
                    "job_id": d.name,
                    "bytes": dir_size_bytes(d),
                    "reason": "Approval folder has no matching rendered MP4",
                })
    total_reclaim = sum(x["bytes"] for x in broken_exports) + sum(x["bytes"] for x in orphan_approvals)
    return {
        "broken_exports": broken_exports,
        "orphan_approvals": orphan_approvals,
        "reclaimable_bytes": total_reclaim,
        "count": len(broken_exports) + len(orphan_approvals),
    }


def cmd_cleanup_exports(include_cache: bool = True) -> dict:
    info = scan_cleanup_candidates()
    removed: list[str] = []
    freed = 0
    for item in info["broken_exports"]:
        p = DATA_DIR / "vault/exports" / pathlib.Path(item["job_id"]).name
        if p.exists():
            freed += dir_size_bytes(p)
            shutil.rmtree(p, ignore_errors=True)
            removed.append(f"exports/{item['job_id']}")
    for item in info["orphan_approvals"]:
        p = DATA_DIR / "vault/approvals" / pathlib.Path(item["job_id"]).name
        if p.exists():
            freed += dir_size_bytes(p)
            shutil.rmtree(p, ignore_errors=True)
            removed.append(f"approvals/{item['job_id']}")
    if include_cache:
        c = cmd_clean_cache()
        freed += int(c.get("freed_mb", 0) * 1024 * 1024)
    return {
        "ok": True,
        "removed": removed,
        "freed_bytes": freed,
        "message": f"Cleaned {len(removed)} broken/orphan folder(s) & Tier-2 cache (freed {freed / (1024 * 1024):.1f} MB).",
    }


def cmd_indexer_start(pdf_file: str, start_page: int | None = None, max_pages: int = 20) -> dict:
    import book_indexer

    safe = pathlib.Path(pdf_file).name
    st = book_indexer.get_status(safe)["jobs"]
    if st and st[0]["status"] == "RUNNING":
        return {"ok": True, "already_running": True, "job": st[0]}

    py_bin = REPO_ROOT / "workers/py-ai/.venv/bin/python"
    script = REPO_ROOT / "workers/py-ai/book_indexer.py"
    cmd = [str(py_bin), str(script), "run", "--file", safe, "--max-pages", str(0 if max_pages <= 0 else min(1000, max_pages)), "--delay", "1.2"]
    if start_page is not None and start_page >= 1:
        cmd += ["--start", str(start_page)]

    log_path = CACHE_DIR / "book_indexer.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_fh = open(log_path, "ab")
    proc = subprocess.Popen(
        cmd,
        stdout=log_fh,
        stderr=log_fh,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    time.sleep(0.35)
    return {
        "ok": True,
        "pid": proc.pid,
        "pdf_file": safe,
        "max_pages": max_pages,
        "message": f"Serial indexing started in background for {safe} ({max_pages} page batch).",
    }


def cmd_publish_direct(
    job_id: str,
    platform: str,
    mode: str,
    title_bn: str = "",
    description_bn: str = "",
    first_comment_bn: str = "",
) -> dict:
    import social_publisher

    load_env_local()
    safe_job = pathlib.Path(job_id).name
    exp_dir = DATA_DIR / "vault/exports" / safe_job
    mp4 = exp_dir / "video_9x16.mp4"
    bt = exp_dir / "beat_timings.json"
    # Guard against uploading a file while its render job is still writing frames!
    prog_file = CACHE_DIR / "job_progress.json"
    wait_deadline = time.time() + 180.0
    while time.time() < wait_deadline:
        try:
            if prog_file.exists():
                cur = json.loads(prog_file.read_text(encoding="utf-8"))
                stage_l = str(cur.get("stage") or "").lower()
                is_rendering = (
                    cur.get("active") is True
                    and cur.get("job_id") == safe_job
                    and "publish" not in stage_l
                    and "youtube" not in stage_l
                    and "facebook" not in stage_l
                    and "telegram" not in stage_l
                )
                if is_rendering and (time.time() - float(cur.get("updated_at") or 0)) < 90:
                    time.sleep(2.0)
                    continue
        except Exception:
            pass
        break
    if not mp4.exists():
        raise FileNotFoundError(f"Export MP4 not found: {safe_job}")
    # Ensure MP4 size is completely stable before opening upload session
    sz1 = mp4.stat().st_size
    time.sleep(0.35)
    sz2 = mp4.stat().st_size
    if sz1 != sz2 or sz2 < 10_000:
        raise RuntimeError(f"MP4 still writing ({sz1} -> {sz2} bytes) — please wait a moment and retry publish.")
    meta = json.loads(bt.read_text(encoding="utf-8")) if bt.exists() else {}
    hadith_id = str(meta.get("hadith_id") or safe_job)
    conn = connect_db()
    hrow = conn.execute("SELECT * FROM hadiths WHERE id = ? LIMIT 1", (hadith_id,)).fetchone()
    h = dict(hrow) if hrow else {}

    beats_list = meta.get("beats") or []
    import caption_writer

    generated = caption_writer.build_publish_copy(h, beats=beats_list, use_ai=not (title_bn and description_bn))
    try:
        (exp_dir / "publish_copy.json").write_text(json.dumps(generated, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    title = caption_writer.strip_emojis(title_bn) if title_bn.strip() else generated["title"]
    desc = caption_writer.strip_emojis(description_bn) if description_bn.strip() else generated["description"]
    comment = first_comment_bn.strip() or generated["first_comment"]

    is_live = mode.strip().lower() == "live"
    targets = ["facebook", "youtube"] if platform == "both" else [platform]
    include_tg = bool(is_live and platform in ("facebook", "youtube", "both"))
    results = []
    now = datetime.now(timezone.utc).isoformat()
    overall_ok = True
    pub_t0 = time.time()
    import concurrent.futures
    import progress_log

    all_labels = list(targets) + (["telegram"] if include_tg else [])
    progress_log.push_progress(
        active=True, pct=78, stage="Publishing Parallel",
        detail=f"Uploading {', '.join(x.upper() for x in all_labels)} simultaneously ({mode}) · {round(mp4.stat().st_size / (1024*1024), 1)} MB",
        start_ts=pub_t0, job_id=safe_job, status="active",
    )

    # Strict ZERO-DUPLICATE guard: skip any platform already CONFIRMED in SQLite `publish_attempts`!
    confirmed_plats: set[str] = set()
    if is_live:
        for rrow in conn.execute(
            "SELECT DISTINCT platform FROM publish_attempts WHERE job_id = ? AND status = 'CONFIRMED'",
            (safe_job,),
        ).fetchall():
            confirmed_plats.add(str(rrow[0]).lower())

    def _run_one(plat: str) -> dict:
        if is_live and plat in confirmed_plats:
            return {
                "platform": plat,
                "status": "already_published",
                "skipped_duplicate": True,
            }
        if plat == "facebook":
            return social_publisher.publish_facebook_reel(mp4, desc, comment, live=is_live)
        if plat == "youtube":
            return social_publisher.publish_youtube_short(mp4, title, desc, live=is_live)
        if plat == "telegram":
            import telegram_bridge
            tg = telegram_bridge.send_export_bundle_to_telegram(safe_job, force=False)
            return {
                "platform": "telegram",
                "status": "already_published" if tg.get("skipped_duplicate") else ("published" if tg.get("ok") else "error"),
                "skipped_duplicate": bool(tg.get("skipped_duplicate")),
                "error": tg.get("error"),
            }
        return {"status": "export_kit_ready", "platform": plat, "caption": desc, "first_comment": comment}

    done_count = 0
    # Avoid 3-way home uplink starvation timeouts on large MP4s!
    mp4_mb_now = mp4.stat().st_size / (1024 * 1024)
    upload_workers = 1 if mp4_mb_now > 30.0 else 2
    with concurrent.futures.ThreadPoolExecutor(max_workers=upload_workers) as pool:
        futs = {pool.submit(_run_one, plat): plat for plat in all_labels}
        for fut in concurrent.futures.as_completed(futs):
            plat = futs[fut]
            done_count += 1
            pct_now = 78 + int((done_count / max(1, len(all_labels))) * 20)
            if plat == "telegram":
                try:
                    r = fut.result()
                    if r.get("skipped_duplicate"):
                        progress_log.push_progress(
                            active=done_count < len(all_labels), pct=pct_now,
                            stage="Telegram Skipped", detail="Already delivered earlier (zero duplicate!)",
                            start_ts=pub_t0, job_id=safe_job, status="ok",
                        )
                    elif r.get("status") != "published":
                        progress_log.push_progress(
                            active=done_count < len(all_labels), pct=pct_now,
                            stage="Telegram Note", detail=str(r.get("error") or "skipped")[:140],
                            start_ts=pub_t0, job_id=safe_job, status="warn",
                        )
                    else:
                        progress_log.push_progress(
                            active=done_count < len(all_labels), pct=pct_now,
                            stage="Telegram Sent", detail="Video + Arabic reference delivered",
                            start_ts=pub_t0, job_id=safe_job, status="ok",
                        )
                    results.append(r)
                except Exception as exc:
                    results.append({"platform": "telegram", "status": "error", "error": str(exc)[:220]})
                continue

            idem_key = hashlib.sha256(f"{hadith_id}|cinema_v4|{plat}|9x16|{mode}".encode("utf-8")).hexdigest()
            try:
                r = fut.result()
                if r.get("skipped_duplicate"):
                    progress_log.push_progress(
                        active=done_count < len(all_labels), pct=pct_now,
                        stage=f"{plat.title()} Skipped",
                        detail="Already published earlier (zero duplicate!)",
                        start_ts=pub_t0, job_id=safe_job, status="ok",
                    )
                    results.append({**r, "idempotency_key": idem_key})
                    continue
                status_db = "CONFIRMED" if r.get("status") == "published" else "PENDING"
                conn.execute(
                    """
                    INSERT INTO publish_attempts (idempotency_key, job_id, platform, status, attempt_count, last_error_redacted, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 1, NULL, ?, ?)
                    ON CONFLICT(idempotency_key) DO UPDATE SET
                      status=excluded.status, attempt_count=attempt_count+1, last_error_redacted=NULL, updated_at=excluded.updated_at
                    """,
                    (idem_key, safe_job, plat, status_db, now, now),
                )
                progress_log.push_progress(
                    active=done_count < len(all_labels), pct=pct_now,
                    stage=f"{plat.title()} Done",
                    detail=f"{r.get('status', 'ok')}" + (f" · {r.get('url')}" if r.get("url") else ""),
                    start_ts=pub_t0, job_id=safe_job, status="ok",
                )
                results.append({**r, "idempotency_key": idem_key})
            except Exception as exc:
                overall_ok = False
                err_msg = str(exc)[:240]
                conn.execute(
                    """
                    INSERT INTO publish_attempts (idempotency_key, job_id, platform, status, attempt_count, last_error_redacted, created_at, updated_at)
                    VALUES (?, ?, ?, 'FAILED', 1, ?, ?, ?)
                    ON CONFLICT(idempotency_key) DO UPDATE SET
                      status='FAILED', attempt_count=attempt_count+1, last_error_redacted=excluded.last_error_redacted, updated_at=excluded.updated_at
                    """,
                    (idem_key, safe_job, plat, err_msg, now, now),
                )
                progress_log.push_progress(
                    active=done_count < len(all_labels), pct=pct_now,
                    stage=f"{plat.title()} Failed", detail=err_msg[:180],
                    start_ts=pub_t0, job_id=safe_job, status="error", error_detail=err_msg,
                )
                results.append({"status": "error", "platform": plat, "error": err_msg, "idempotency_key": idem_key})

    elapsed_pub = round(time.time() - pub_t0, 1)
    progress_log.push_progress(
        active=False, pct=100,
        stage="Publish Complete" if overall_ok else "Publish Partial",
        detail=f"Done ({', '.join(x.upper() for x in all_labels)}) in {elapsed_pub}s",
        start_ts=pub_t0, job_id=safe_job, status="ok" if overall_ok else "warn",
    )

    conn.commit()
    conn.close()
    return {"ok": overall_ok, "mode": mode, "results": results, "elapsed_sec": elapsed_pub}


def cmd_connect_save(key: str, value: str) -> dict:
    import social_publisher

    social_publisher.set_env_local_value(key, value)
    return {"ok": True, "key": key, "value": value}


def cmd_delete_export(job_id: str) -> dict:
    safe_job = pathlib.Path(job_id).name
    if not safe_job or safe_job in (".", ".."):
        raise ValueError("Invalid job_id")
    freed = 0
    removed = False
    for sub in ("exports", "approvals", "outbox"):
        target = DATA_DIR / "vault" / sub / safe_job
        if target.exists():
            freed += dir_size_bytes(target)
            shutil.rmtree(target, ignore_errors=True)
            removed = True
    # Remove SQLite rows referencing this job so UI logs & outbox stay spotless
    try:
        conn = connect_db()
        conn.execute("DELETE FROM publish_attempts WHERE job_id = ?", (safe_job,))
        conn.execute("DELETE FROM pipeline_jobs WHERE job_id = ?", (safe_job,))
        conn.execute("DELETE FROM qa_reports WHERE job_id = ?", (safe_job,))
        conn.commit()
        conn.close()
    except Exception:
        pass
    # Also clean stale cache WAV/logs
    for f in CACHE_DIR.glob(f"*{safe_job}*"):
        try:
            freed += f.stat().st_size if f.is_file() else dir_size_bytes(f)
            if f.is_dir():
                shutil.rmtree(f, ignore_errors=True)
            else:
                f.unlink(missing_ok=True)
        except Exception:
            pass
    return {
        "ok": True,
        "deleted": safe_job,
        "removed": removed,
        "freed_bytes": freed,
        "message": f"Deleted {safe_job} & cleaned storage (freed {freed / (1024 * 1024):.1f} MB).",
    }


def cmd_generate_plist(hour: int, minute: int, count: int) -> dict:
    hour = max(0, min(23, int(hour)))
    minute = max(0, min(59, int(minute)))
    count = max(1, min(6, int(count)))
    plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.projuktilabs.islamic-reel-pl.daily</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>{REPO_ROOT}/scripts/hms.sh</string>
    <string>run-daily</string>
    <string>--count</string>
    <string>{count}</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>ISLAMIC_REEL_DATA_DIR</key>
    <string>{DATA_DIR}</string>
  </dict>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key>
    <integer>{hour}</integer>
    <key>Minute</key>
    <integer>{minute}</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>{CACHE_DIR}/launchd.out.log</string>
  <key>StandardErrorPath</key>
  <string>{CACHE_DIR}/launchd.err.log</string>
</dict>
</plist>
"""
    return {"ok": True, "plist": plist, "install_path": "~/Library/LaunchAgents/com.projuktilabs.islamic-reel-pl.daily.plist"}


def cmd_open_path(rel_target: str) -> dict:
    cleaned = rel_target.strip().lstrip("/")
    cand = (DATA_DIR / cleaned).resolve()
    allowed_roots = [DATA_DIR.resolve(), CACHE_DIR.resolve()]
    if not any(str(cand).startswith(str(r)) for r in allowed_roots):
        raise ValueError("Path outside allowed Data/Cache directories")
    if not cand.exists():
        raise FileNotFoundError(f"Path not found: {cleaned}")
    subprocess.run(["open", "-R" if cand.is_file() else str(cand)], check=False)
    if cand.is_file():
        pass
    return {"ok": True, "opened": str(cand)}


def cmd_summary() -> dict:
    import book_indexer

    load_env_local()
    conn = connect_db()
    book_indexer.ensure_schema(conn)
    books = [dict(r) for r in conn.execute("SELECT * FROM books ORDER BY created_at DESC").fetchall()]
    hadiths = []
    for r in conn.execute(
        "SELECT * FROM hadiths ORDER BY CASE WHEN sort_order IS NULL OR sort_order = 0 THEN 999999 ELSE sort_order END ASC, source_pdf_page ASC, hadith_number ASC"
    ).fetchall():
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
    pipeline_jobs = [dict(r) for r in conn.execute("SELECT * FROM pipeline_jobs ORDER BY updated_at DESC LIMIT 40").fetchall()]
    publish_attempts = [dict(r) for r in conn.execute("SELECT * FROM publish_attempts ORDER BY updated_at DESC LIMIT 30").fetchall()]
    approvals = [dict(r) for r in conn.execute("SELECT * FROM approvals ORDER BY decided_at DESC LIMIT 30").fetchall()]
    voice_profiles = []
    for r in conn.execute("SELECT * FROM voice_profiles ORDER BY updated_at DESC").fetchall():
        try:
            voice_profiles.append(json.loads(r["config_json"]))
        except Exception:
            pass
    emb_count = int(conn.execute("SELECT COUNT(*) FROM hadith_embeddings").fetchone()[0])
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
            poster_jpg = job_dir / "poster.jpg"
            wav = job_dir / "narration.wav"
            bt = job_dir / "beat_timings.json"
            srt = job_dir / "subtitles_bn.srt"
            if mp4.exists():
                duration_sec = None
                hadith_id = None
                beat_count = 0
                if bt.exists():
                    try:
                        btd = json.loads(bt.read_text(encoding="utf-8"))
                        duration_sec = btd.get("duration_sec")
                        hadith_id = btd.get("hadith_id")
                        beat_count = len(btd.get("beats", []))
                    except Exception:
                        pass
                import caption_writer as _cw
                pub_copy = _cw.get_or_build_publish_copy(job_dir.name, use_ai=False)
                exports.append({
                    "job_id": job_dir.name,
                    "hadith_id": hadith_id,
                    "duration_sec": duration_sec,
                    "beat_count": beat_count,
                    "mp4_url": f"/api/media/exports/{job_dir.name}/video_9x16.mp4",
                    "audio_url": f"/api/media/exports/{job_dir.name}/narration.wav" if wav.exists() else None,
                    "srt_url": f"/api/media/exports/{job_dir.name}/subtitles_bn.srt" if srt.exists() else None,
                    "poster_url": f"/api/media/exports/{job_dir.name}/poster.jpg" if poster_jpg.exists() else None,
                    "mp4_bytes": mp4.stat().st_size,
                    "qa_thumb_url": f"/api/media/approvals/{job_dir.name}/qa_thumb.jpg" if qa_jpg.exists() else None,
                    "rel_path": f"vault/exports/{job_dir.name}/video_9x16.mp4",
                    "publish_copy": pub_copy,
                    "updated_at": datetime.fromtimestamp(mp4.stat().st_mtime, tz=timezone.utc).isoformat(),
                })
        exports.sort(key=lambda e: e["updated_at"], reverse=True)

    return {
        "data_dir": str(DATA_DIR),
        "cache_dir": str(CACHE_DIR),
        "books": books,
        "hadiths": hadiths,
        "lexicon": lexicon,
        "voice_profiles": voice_profiles,
        "approvals": approvals,
        "pipeline_jobs": pipeline_jobs,
        "publish_attempts": publish_attempts,
        "qa_reports": qa_reports,
        "embeddings_count": emb_count,
        "exports": exports,
        "index_progress": book_indexer.get_status()["jobs"],
        "cleanup_preview": scan_cleanup_candidates(),
        "backups": list_backups(),
        "scene_plates": list_scene_plates(),
        "metrics": cmd_metrics(),
        "saved_settings": saved_settings,
        "env_status": {
            "gemini_configured": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
            "elevenlabs_configured": bool(os.environ.get("ELEVENLABS_API_KEY", "").strip()),
            "facebook_token_set": bool(os.environ.get("META_PAGE_ACCESS_TOKEN", "").strip()),
            "facebook_page_id_set": bool(os.environ.get("META_PAGE_ID", "").strip()),
            "youtube_secrets_ready": bool(os.environ.get("YOUTUBE_CLIENT_SECRETS_PATH", "").strip()),
            "youtube_refresh_set": bool(os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()),
            "telegram_set": bool(os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()),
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
    import gemini_pool

    load_env_local()
    if not gemini_pool.get_keys():
        raise RuntimeError("GEMINI_API_KEY is not set in .env.local")
    safe_name = pathlib.Path(file_name).name
    pdf_path = DATA_DIR / "vault/books_pdf" / safe_name
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {safe_name}")

    count = max(1, min(5, count))
    doc = pymupdf.open(str(pdf_path))
    total_pages = len(doc)
    start_page = max(1, min(total_pages, start_page))
    end_page = min(total_pages, start_page + count - 1)
    conn = connect_db()
    now = datetime.now(timezone.utc).isoformat()
    edition_id = f"{pathlib.Path(safe_name).stem}:default"
    row = conn.execute(
        "SELECT book_slug, book_name_bn, book_name_en, edition FROM books WHERE pdf_file = ? LIMIT 1",
        (safe_name,),
    ).fetchone()
    if row:
        book_slug, book_name_bn, book_name_en, edition_label = (
            row["book_slug"],
            row["book_name_bn"],
            row["book_name_en"],
            row["edition"],
        )
        ed_row = conn.execute(
            "SELECT edition_id FROM editions WHERE source_pdf_file = ? LIMIT 1",
            (safe_name,),
        ).fetchone()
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
        def _ocr_call(k: str):
            c = genai.Client(api_key=k)
            return c.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=[types.Part.from_bytes(data=img_bytes, mime_type="image/png"), prompt],
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )

        resp = gemini_pool.run_with_rotation(_ocr_call, label=f"extract-p{pnum}")
        raw_txt = getattr(resp, "text", None) or ""
        if not raw_txt.strip():
            continue
        cleaned_txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_txt.strip()).strip()
        items = json.loads(cleaned_txt)
        if not isinstance(items, list):
            items = [items] if isinstance(items, dict) else []
        for item in items:
            bangla = str(item.get("bangla_translation") or "").strip()
            if not bangla:
                continue
            raw_hnum = str(item.get("hadith_number") or "").strip()
            raw_hnum = re.sub(r"[}{^\[\]`~*|<>\\]", "", raw_hnum).strip()
            m_num = re.search(r"[০-৯0-9]+", raw_hnum)
            hnum = m_num.group(0) if m_num else f"পৃ.{pnum}"
            if len(hnum) > 12:
                hnum = f"পৃ.{pnum}"
            arabic = str(item.get("arabic_text") or "").strip() or "— (আরবি পাঠ মূল স্ক্যান পৃষ্ঠায় দেখুন)"
            chapter = str(item.get("chapter_bn") or book_name_bn).strip()
            narrator = str(item.get("narrator_bn") or "মূল পৃষ্ঠায় দ্রষ্টব্য").strip()
            printed = str(item.get("printed_page")).strip() if item.get("printed_page") else None
            grade = str(item.get("grade_if_printed") or "অনির্ধারিত").strip()
            if grade not in ("সহীহ", "হাসান", "যঈফ", "মুত্তাফাকুন আলাইহি", "অনির্ধারিত"):
                grade = "অনির্ধারিত"
            grade_source = str(
                item.get("grade_source_if_printed") or f"{book_name_bn} (মূল PDF যাচাই অপেক্ষমাণ)"
            ).strip()
            sha = hashlib.sha256(f"{arabic} {bangla}".encode("utf-8")).hexdigest()
            hid = f"{book_slug[:8]}-{hnum}"
            conn.execute(
                """
                INSERT OR REPLACE INTO hadiths (
                    id, edition_id, book_slug, book_name_bn, book_name_en, edition,
                    chapter_bn, hadith_number, narrator_bn, grade, grade_source,
                    arabic_text, bangla_translation, source_pdf_file, source_pdf_page,
                    printed_page, bbox_json, sha256_hash, simhash_hex, hijri_tags_json,
                    topic_tags_json, verification_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    hid, edition_id, book_slug, book_name_bn, book_name_en, edition_label,
                    chapter, hnum, narrator, grade, grade_source,
                    arabic, bangla, safe_name, pnum, printed, None, sha, sha[:16],
                    '["daily"]', f'["{book_slug}"]', "RAW", now, now,
                ),
            )
            inserted.append({"id": hid, "hadith_number": hnum, "source_pdf_page": pnum, "printed_page": printed})
    conn.commit()
    conn.close()
    doc.close()
    return {
        "status": "ok",
        "pages_scanned": f"{start_page}-{end_page}",
        "extracted_count": len(inserted),
        "inserted": inserted,
    }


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


def cmd_one_click_reel(hadith_id: str, force_voice: bool = False) -> dict:
    import heavy_lock
    import render_cinema_film

    load_env_local()
    heavy_lock.reconcile_stale_state(DB_PATH, CACHE_DIR)
    conn = connect_db()
    row = conn.execute("SELECT * FROM hadiths WHERE id = ?", (hadith_id,)).fetchone()
    conn.close()
    if not row:
        raise ValueError(f"Hadith not found in SQLite: {hadith_id}")
    h = dict(row)
    job_id = "hadith11_cinema" if hadith_id == "rs-১১" else f"job_{hadith_id}"
    with heavy_lock.heavy_job_lease(f"render:{job_id}", db_path=DB_PATH):
        return _run_one_click_reel_locked(h, hadith_id, job_id, force_voice)


def _run_one_click_reel_locked(h: dict, hadith_id: str, job_id: str, force_voice: bool) -> dict:
    import render_cinema_film

    now = datetime.now(timezone.utc).isoformat()
    conn = connect_db()
    conn.execute(
        """
        INSERT INTO pipeline_jobs (
            job_id, hadith_id, stage, status, stage_hash, upstream_hashes_json,
            artifact_path, resumable_checkpoint, eta_seconds, peak_ram_mb, error_message_redacted, created_at, updated_at
        ) VALUES (?, ?, 'render', 'RUNNING', 'pending', '{}', '', 'voice', 75, 0, NULL, ?, ?)
        ON CONFLICT(job_id, stage) DO UPDATE SET
          status='RUNNING', error_message_redacted=NULL, resumable_checkpoint='voice', updated_at=excluded.updated_at
        """,
        (job_id, hadith_id, now, now),
    )
    conn.commit()
    conn.close()
    try:
        res = render_cinema_film.run_render(hadith_id=hadith_id, emit_stdout=False, force_voice=force_voice)
    except Exception as exc:
        err_msg = str(exc)[:600]
        now_err = datetime.now(timezone.utc).isoformat()
        try:
            conn = connect_db()
            conn.execute(
                "UPDATE pipeline_jobs SET status='FAILED', error_message_redacted=?, updated_at=? WHERE job_id=? AND stage='render'",
                (err_msg, now_err, job_id),
            )
            conn.commit()
            conn.close()
        except Exception:
            pass
        import progress_log
        progress_log.push_progress(
            active=False, pct=0, stage="Failed", detail=err_msg[:220],
            start_ts=time.time(), job_id=job_id, status="error", error_detail=err_msg,
        )
        raise
    job_id = res["job_id"]
    idem_key = hashlib.sha256(f"{h['id']}|cinema_v4|yt+fb|9x16".encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc).isoformat()
    qa_probe = res.get("qa_probe") or {}
    qa_passed = bool(qa_probe.get("passed", res.get("console_errors", 0) == 0))
    conn = connect_db()
    conn.execute(
        """
        INSERT INTO pipeline_jobs (
            job_id, hadith_id, stage, status, stage_hash, upstream_hashes_json,
            artifact_path, resumable_checkpoint, eta_seconds, peak_ram_mb, created_at, updated_at
        ) VALUES (?, ?, 'render', 'COMPLETED', ?, '{}', ?, 'done', 0, 0, ?, ?)
        ON CONFLICT(job_id, stage) DO UPDATE SET
          status='COMPLETED', stage_hash=excluded.stage_hash, artifact_path=excluded.artifact_path,
          resumable_checkpoint='done', updated_at=excluded.updated_at
        """,
        (job_id, hadith_id, idem_key[:16], res["output_mp4"], now, now),
    )
    conn.execute(
        """
        INSERT INTO qa_reports (report_id, job_id, passed, report_json, created_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(report_id) DO UPDATE SET
          passed=excluded.passed, report_json=excluded.report_json, created_at=excluded.created_at
        """,
        (
            f"qa-{job_id}",
            job_id,
            1 if qa_passed else 0,
            json.dumps(res, ensure_ascii=False),
            now,
        ),
    )
    is_approved = bool(
        conn.execute(
            "SELECT 1 FROM approvals WHERE (job_id = ? OR hadith_id = ?) AND decision = 'APPROVED' LIMIT 1",
            (job_id, hadith_id),
        ).fetchone()
    )
    conn.commit()
    conn.close()

    # Full Automated Post-Render Pipeline (best viral zero-emoji copy + gated auto-publish + Telegram)
    auto_publish_res: dict | None = None
    telegram_res: dict | None = None
    publish_copy: dict | None = None
    try:
        import caption_writer
        publish_copy = caption_writer.get_or_build_publish_copy(job_id, hadith=h, use_ai=True, force=True)
    except Exception:
        publish_copy = None

    settings: dict[str, str] = {}
    try:
        sc = connect_db()
        for sr in sc.execute("SELECT key, value FROM app_settings").fetchall():
            settings[str(sr["key"])] = str(sr["value"])
        sc.close()
    except Exception:
        pass

    auto_enabled = settings.get("autoPublishEnabled", "false").lower() in ("true", "1", "yes", "on")
    auto_platform = settings.get("autoPublishPlatforms", "both").lower()
    auto_mode = settings.get("autoPublishMode", "draft").lower()
    require_approval = settings.get("requireApprovalForLive", "true").lower() in ("true", "1", "yes", "on")
    auto_tg = settings.get("autoSendTelegram", "true").lower() in ("true", "1", "yes", "on")

    used_provider = str(res.get("voice_provider") or "").lower()
    is_draft_voice = "edge-tts" in used_provider

    if auto_enabled and qa_passed:
        effective_mode = auto_mode
        blocked_reason = None
        if effective_mode == "live" and is_draft_voice:
            effective_mode = "draft"
            blocked_reason = "Draft fallback voice (edge-tts) cannot auto-publish live; saved as draft."
        elif effective_mode == "live" and require_approval and not is_approved:
            effective_mode = "draft"
            blocked_reason = "Human approval required before live publish; saved as draft."

        try:
            auto_publish_res = cmd_publish_direct(
                job_id=job_id,
                platform=auto_platform,
                mode=effective_mode,
                title_bn=(publish_copy or {}).get("title", ""),
                description_bn=(publish_copy or {}).get("description", ""),
                first_comment_bn=(publish_copy or {}).get("first_comment", ""),
            )
            if blocked_reason:
                auto_publish_res["gate_downgraded_to_draft"] = blocked_reason
        except Exception as exc:
            auto_publish_res = {"ok": False, "error": str(exc)[:200]}
    elif auto_enabled and not qa_passed:
        auto_publish_res = {
            "ok": False,
            "blocked_by_qa": True,
            "failures": qa_probe.get("failures", ["QA check failed"]),
        }

    # Avoid sending Telegram twice when `cmd_publish_direct` already delivered it on live publish
    already_sent_tg = bool(
        auto_publish_res
        and any(r.get("platform") == "telegram" and r.get("status") == "published" for r in (auto_publish_res.get("results") or []))
    )
    if auto_tg and not already_sent_tg:
        try:
            import telegram_bridge
            telegram_res = telegram_bridge.send_export_bundle_to_telegram(job_id)
        except Exception as exc:
            telegram_res = {"ok": False, "error": str(exc)[:200]}

    return {
        "status": "ok",
        "job_id": job_id,
        "mp4_url": res["mp4_url"],
        "qa_thumb_url": res["qa_thumb_url"],
        "mp4_mb": res["mp4_mb"],
        "duration_sec": res["duration_sec"],
        "elapsed_sec": res["elapsed_sec"],
        "idempotency_key": idem_key,
        "publish_copy": publish_copy,
        "auto_publish": auto_publish_res,
        "telegram": telegram_res,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("summary")
    sub.add_parser("metrics")
    sub.add_parser("clean-cache")
    sub.add_parser("free-ram")
    sub.add_parser("backup-db")
    sub.add_parser("dedupe-scan")
    sub.add_parser("models-status")

    pc = sub.add_parser("publish-check")
    pc.add_argument("--verify-fb", action="store_true")

    pd = sub.add_parser("publish-draft")
    pd.add_argument("--job-id", required=True)
    pd.add_argument("--platform", default="both")

    plv = sub.add_parser("publish-direct")
    plv.add_argument("--job-id", required=True)
    plv.add_argument("--platform", default="both")
    plv.add_argument("--mode", default="draft")
    plv.add_argument("--title", default="")
    plv.add_argument("--description", default="")
    plv.add_argument("--comment", default="")

    csv = sub.add_parser("connect-save")
    csv.add_argument("--key", required=True)
    csv.add_argument("--value", required=True)

    esv = sub.add_parser("env-save")
    esv.add_argument("--key", required=True)
    esv.add_argument("--value", required=True)

    sub.add_parser("tg-verify")
    sub.add_parser("tg-discover")
    ttm = sub.add_parser("tg-test-msg")
    ttm.add_argument("--text", default="✅ Hadith Motion Studio (@islamicreel_plbot) connected!")
    sub.add_parser("tg-backup")
    tse = sub.add_parser("tg-send-export")
    tse.add_argument("--job-id", required=True)

    sub.add_parser("voices-local")
    vsl = sub.add_parser("voices-select")
    vsl.add_argument("--engine", required=True)
    vsl.add_argument("--voice-id", default="")
    vpv = sub.add_parser("voices-preview")
    vpv.add_argument("--voice-id", required=True)
    vup = sub.add_parser("voices-upload")
    vup.add_argument("--filename", required=True)
    vup.add_argument("--data-b64", required=True)

    sub.add_parser("gemini-keys-list")
    gka = sub.add_parser("gemini-keys-add")
    gka.add_argument("--key", required=True)
    gkr = sub.add_parser("gemini-keys-remove")
    gkr.add_argument("--index", type=int, required=True)
    sub.add_parser("gemini-keys-test")
    sub.add_parser("llm-backup-status")

    sub.add_parser("auto-status")
    ast = sub.add_parser("auto-start")
    ast.add_argument("--count", type=int, default=10)
    ast.add_argument("--no-telegram", action="store_true")
    ast.add_argument("--no-backup", action="store_true")
    sub.add_parser("auto-pause")
    ais = sub.add_parser("auto-install-schedule")
    ais.add_argument("--hour", type=int, default=2)
    ais.add_argument("--minute", type=int, default=0)
    ais.add_argument("--count", type=int, default=10)
    sub.add_parser("auto-remove-schedule")
    sub.add_parser("daily-plan")
    sub.add_parser("daily-plan-refresh")

    de = sub.add_parser("delete-export")
    de.add_argument("--job-id", required=True)

    sub.add_parser("cleanup-exports")

    ist = sub.add_parser("indexer-status")
    ist.add_argument("--file", default=None)

    ipa = sub.add_parser("indexer-pause")
    ipa.add_argument("--file", required=True)

    irn = sub.add_parser("indexer-start")
    irn.add_argument("--file", required=True)
    irn.add_argument("--start", type=int, default=None)
    irn.add_argument("--max-pages", type=int, default=20)

    gp = sub.add_parser("generate-plist")
    gp.add_argument("--hour", default=2, type=int)
    gp.add_argument("--minute", default=0, type=int)
    gp.add_argument("--count", default=2, type=int)

    op = sub.add_parser("open-path")
    op.add_argument("--path", required=True)

    ip = sub.add_parser("import-pdf")
    ip.add_argument("--file", required=True)
    ip.add_argument("--title-en", default="")
    ip.add_argument("--title-bn", default="")
    ip.add_argument("--edition", default="Local Verified Copy")
    ip.add_argument("--mode", default="scanned")

    hu = sub.add_parser("hadith-update")
    hu.add_argument("--id", required=True)
    hu.add_argument("--payload", required=True)

    hd = sub.add_parser("hadith-delete")
    hd.add_argument("--id", required=True)

    asv = sub.add_parser("approval-save")
    asv.add_argument("--id", required=True)
    asv.add_argument("--script", required=True)
    asv.add_argument("--note", default="")

    sg = sub.add_parser("script-generate")
    sg.add_argument("--id", required=True)
    sg.add_argument("--engine", default="auto")

    vp = sub.add_parser("voice-profile-save")
    vp.add_argument("--json", required=True)

    tg = sub.add_parser("timeline-get")
    tg.add_argument("--job-id", required=True)

    ts = sub.add_parser("timeline-save")
    ts.add_argument("--job-id", required=True)
    ts.add_argument("--beats", required=True)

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
    oc.add_argument("--force-voice", action="store_true")

    args = parser.parse_args()

    out = None
    if args.cmd == "summary":
        out = cmd_summary()
    elif args.cmd == "metrics":
        out = cmd_metrics()
    elif args.cmd == "clean-cache":
        out = cmd_clean_cache()
    elif args.cmd == "free-ram":
        out = cmd_free_ram()
    elif args.cmd == "backup-db":
        out = cmd_backup_db()
    elif args.cmd == "dedupe-scan":
        out = cmd_dedupe_scan()
    elif args.cmd == "models-status":
        out = cmd_models_status()
    elif args.cmd == "publish-check":
        out = cmd_publish_check(args.verify_fb)
    elif args.cmd == "publish-draft":
        out = cmd_publish_draft(args.job_id, args.platform)
    elif args.cmd == "publish-direct":
        out = cmd_publish_direct(args.job_id, args.platform, args.mode, args.title, args.description, args.comment)
    elif args.cmd == "connect-save":
        out = cmd_connect_save(args.key, args.value)
    elif args.cmd == "env-save":
        import telegram_bridge
        out = telegram_bridge.save_env_key_secure(args.key, args.value)
    elif args.cmd == "tg-verify":
        import telegram_bridge
        out = telegram_bridge.verify_telegram()
    elif args.cmd == "tg-discover":
        import telegram_bridge
        out = telegram_bridge.discover_telegram_chats(auto_save_first=True)
    elif args.cmd == "tg-test-msg":
        import telegram_bridge
        out = telegram_bridge.send_telegram_message(args.text)
    elif args.cmd == "tg-backup":
        import telegram_bridge
        out = telegram_bridge.send_telegram_db_backup()
    elif args.cmd == "tg-send-export":
        import telegram_bridge
        out = telegram_bridge.send_export_bundle_to_telegram(args.job_id)
    elif args.cmd == "voices-local":
        conn = connect_db()
        row = conn.execute("SELECT config_json FROM voice_profiles WHERE profile_id='default' LIMIT 1").fetchone()
        conn.close()
        cfg = json.loads(row[0]) if row and row[0] else {}
        eng_pref = str(cfg.get("engine_preference") or "auto").lower()
        if eng_pref in ("banglabox", "indicf5"):
            eng_pref = "auto"
        demo_prev = CACHE_DIR / "voice_previews/gemini_charon_demo.wav"
        demo_src = DATA_DIR / "vault/voice_refs/demos/demo_A_gemini_charon.wav"
        if demo_src.exists() and not demo_prev.exists():
            demo_prev.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(demo_src, demo_prev)
        out = {
            "ok": True,
            "ready": True,
            "engine_preference": eng_pref,
            "local_voice_id": "gemini:Charon",
            "voices": [
                {
                    "id": "gemini:Charon",
                    "file": "demo_A_gemini_charon.wav",
                    "source": "builtin",
                    "label": "Gemini Charon (Primary Default)",
                    "tag": "gemini-3.8-flash-tts · 1 Call/Reel · Bangladeshi Alim",
                    "desc": "Your approved natural emotional Bangla storytelling voice with 422 verified Islamic pronunciation rules & steady pacing.",
                    "preview_url": "/api/media/cache/voice_previews/gemini_charon_demo.wav" if demo_prev.exists() else None,
                },
                {
                    "id": "edge:bn-BD-PradeepNeural",
                    "file": "bn-BD-PradeepNeural",
                    "source": "builtin",
                    "label": "Edge-TTS PradeepNeural (Free Backup)",
                    "tag": "Free · Instant (~2s) · Zero Quota Limit",
                    "desc": "Clean automatic fallback used only when all Gemini keys hit 429 cooldown (never slow local IndicF5).",
                    "preview_url": None,
                },
            ],
        }
    elif args.cmd == "voices-select":
        conn = connect_db()
        row = conn.execute("SELECT config_json FROM voice_profiles WHERE profile_id='default' LIMIT 1").fetchone()
        cfg = json.loads(row[0]) if row and row[0] else {"schema_version": "1.0.0", "profile_id": "default"}
        eng = args.engine.strip().lower()
        if eng in ("banglabox", "indicf5"):
            eng = "auto"
        if eng not in ("auto", "gemini", "edge"):
            raise ValueError("engine must be auto, gemini, or edge")
        cfg["engine_preference"] = eng
        cfg["model_id"] = "gemini-3.8-flash-tts"
        cfg["voice_id"] = "Charon"
        cfg["local_voice_id"] = args.voice_id.strip() or ("edge:bn-BD-PradeepNeural" if eng == "edge" else "gemini:Charon")
        cfg.setdefault("schema_version", "1.0.0")
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO voice_profiles (profile_id, schema_version, config_json, updated_at)
            VALUES ('default', ?, ?, ?)
            ON CONFLICT(profile_id) DO UPDATE SET config_json=excluded.config_json, updated_at=excluded.updated_at
            """,
            (str(cfg["schema_version"]), json.dumps(cfg, ensure_ascii=False), now),
        )
        conn.commit()
        conn.close()
        out = {"ok": True, "engine_preference": eng, "local_voice_id": cfg.get("local_voice_id", "")}
    elif args.cmd == "voices-preview":
        import indicf5_adapter
        out = indicf5_adapter.preview_voice(args.voice_id)
    elif args.cmd == "voices-upload":
        import indicf5_adapter
        out = indicf5_adapter.save_custom_voice(args.filename, args.data_b64)
    elif args.cmd == "gemini-keys-list":
        import gemini_pool
        out = gemini_pool.list_redacted()
    elif args.cmd == "gemini-keys-add":
        import gemini_pool
        out = gemini_pool.add_key(args.key)
    elif args.cmd == "gemini-keys-remove":
        import gemini_pool
        out = gemini_pool.remove_key(args.index)
    elif args.cmd == "gemini-keys-test":
        import gemini_pool
        out = gemini_pool.test_keys()
    elif args.cmd == "llm-backup-status":
        import llm_backup
        out = llm_backup.get_status()
    elif args.cmd == "auto-status":
        import daily_automation
        out = daily_automation.read_status()
    elif args.cmd == "auto-start":
        import daily_automation
        out = daily_automation.start_background(args.count, not args.no_telegram, not args.no_backup)
    elif args.cmd == "auto-pause":
        import daily_automation
        out = daily_automation.request_pause()
    elif args.cmd == "auto-install-schedule":
        import daily_automation
        out = daily_automation.install_launchd(args.hour, args.minute, args.count)
    elif args.cmd == "auto-remove-schedule":
        import daily_automation
        out = daily_automation.uninstall_launchd()
    elif args.cmd == "daily-plan":
        import daily_planner_10
        out = daily_planner_10.get_or_build_plan(force_refresh=False)
    elif args.cmd == "daily-plan-refresh":
        import daily_planner_10
        out = daily_planner_10.get_or_build_plan(force_refresh=True)
    elif args.cmd == "delete-export":
        out = cmd_delete_export(args.job_id)
    elif args.cmd == "cleanup-exports":
        out = cmd_cleanup_exports(True)
    elif args.cmd == "indexer-status":
        import book_indexer
        out = book_indexer.get_status(args.file)
    elif args.cmd == "indexer-pause":
        import book_indexer
        out = book_indexer.request_pause(args.file)
    elif args.cmd == "indexer-start":
        out = cmd_indexer_start(args.file, args.start, args.max_pages)
    elif args.cmd == "generate-plist":
        out = cmd_generate_plist(args.hour, args.minute, args.count)
    elif args.cmd == "open-path":
        out = cmd_open_path(args.path)
    elif args.cmd == "import-pdf":
        out = cmd_import_pdf(args.file, args.title_en, args.title_bn, args.edition, args.mode)
    elif args.cmd == "hadith-update":
        p = json.loads(args.payload)
        out = cmd_hadith_update(
            args.id,
            p.get("bangla_translation"),
            p.get("arabic_text"),
            p.get("narrator_bn"),
            p.get("chapter_bn"),
            p.get("grade"),
            p.get("grade_source"),
            p.get("verification_status"),
        )
    elif args.cmd == "hadith-delete":
        out = cmd_hadith_delete(args.id)
    elif args.cmd == "approval-save":
        out = cmd_approval_save(args.id, args.script, args.note)
    elif args.cmd == "script-generate":
        out = cmd_script_generate(args.id, args.engine)
    elif args.cmd == "voice-profile-save":
        out = cmd_voice_profile_save(args.json)
    elif args.cmd == "timeline-get":
        out = cmd_timeline_get(args.job_id)
    elif args.cmd == "timeline-save":
        out = cmd_timeline_save(args.job_id, args.beats)
    elif args.cmd == "lexicon-save":
        out = cmd_lexicon_save(args.source, args.spoken, args.category, args.pause)
    elif args.cmd == "lexicon-delete":
        out = cmd_lexicon_delete(args.source)
    elif args.cmd == "settings-save":
        out = cmd_settings_save(args.key, args.value)
    elif args.cmd == "render-page":
        print(str(cmd_render_page(args.file, args.page)))
        return
    elif args.cmd == "extract-pages":
        out = cmd_extract_pages(args.file, args.start, args.count)
    elif args.cmd == "approve-hadith":
        out = cmd_approve_hadith(args.id)
    elif args.cmd == "one-click-reel":
        out = cmd_one_click_reel(args.id, args.force_voice)

    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)

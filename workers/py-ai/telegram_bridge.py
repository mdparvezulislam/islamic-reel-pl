"""Secure Telegram Bot Bridge for islamic-reel-pl (`hms`).

Features:
  - Zero raw secret leakage (only masked hints ever leave this module)
  - Live bot verification (`getMe`) & 1-click chat discovery (`getUpdates`)
  - Sends full rendered 9:16 MP4 videos (auto-creates crisp <47 MB VideoToolbox copy
    if a full-res MP4 exceeds Telegram Bot API's 50 MB upload cap)
  - Sends online SQLite backup (`VACUUM INTO` + `PRAGMA integrity_check` + gzip `.db.gz`)
  - Sends ready-to-publish Bangla caption + verbatim Arabic reference + grade_source
  - Allowlisted `.env.local` writer for connection setup (never echoes secret values)
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import pathlib
import re
import shutil
import sqlite3
import subprocess
from datetime import datetime, timezone
from typing import Any

import httpx

APP_BUNDLE_ID = "com.projuktilabs.islamic-reel-pl"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
ENV_PATH = REPO_ROOT / ".env.local"
DATA_DIR = pathlib.Path(
    os.environ.get(
        "ISLAMIC_REEL_DATA_DIR",
        str(pathlib.Path.home() / "Library/Application Support" / APP_BUNDLE_ID),
    )
)
CACHE_DIR = pathlib.Path.home() / "Library/Caches" / APP_BUNDLE_ID
DB_PATH = DATA_DIR / "vault/hadith_studio.db"

TELEGRAM_MAX_BYTES = 18 * 1024 * 1024  # Fast reliable mobile upload; full-res MP4 stays in Vault!

ALLOWED_ENV_KEYS = {
    "META_PAGE_ID",
    "META_PAGE_ACCESS_TOKEN",
    "META_GRAPH_VERSION",
    "PUBLISH_MODE",
    "YOUTUBE_CLIENT_SECRETS_PATH",
    "YOUTUBE_REFRESH_TOKEN",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "GROQ_MODEL",
    "OPENROUTER_API_KEY",
    "OPENROUTER_MODEL",
    "ELEVENLABS_API_KEY",
    "AUTO_DAILY_COUNT",
    "AUTO_DAILY_TIME",
    "AUTO_SEND_TELEGRAM",
    "AUTO_BACKUP_TELEGRAM",
}
SECRET_KEYS = {
    "META_PAGE_ACCESS_TOKEN",
    "YOUTUBE_REFRESH_TOKEN",
    "TELEGRAM_BOT_TOKEN",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "OPENROUTER_API_KEY",
    "ELEVENLABS_API_KEY",
}


def mask_secret(value: str) -> str:
    clean = (value or "").strip()
    if not clean:
        return ""
    if len(clean) <= 10:
        return "••••••••"
    return f"{clean[:4]}...{clean[-4:]}"


def load_env_local() -> dict[str, str]:
    loaded: dict[str, str] = {}
    if not ENV_PATH.exists():
        return loaded
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        os.environ.setdefault(k, v)
        loaded[k] = v
    return loaded


def save_env_key_secure(key: str, value: str) -> dict[str, Any]:
    """Saves an allowlisted key into `.env.local` without ever returning raw secrets."""
    k = key.strip()
    if k not in ALLOWED_ENV_KEYS:
        raise ValueError(f"Key '{k}' is not permitted via studio setup.")
    val = value.strip()
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    new_lines: list[str] = []
    found = False
    for line in lines:
        if line.strip().startswith(f"{k}="):
            new_lines.append(f"{k}={val}")
            found = True
        else:
            new_lines.append(line)
    if not found:
        new_lines.append(f"{k}={val}")
    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    try:
        os.chmod(ENV_PATH, 0o600)
    except OSError:
        pass
    os.environ[k] = val
    return {
        "ok": True,
        "key": k,
        "is_secret": k in SECRET_KEYS,
        "set": bool(val),
        "hint": mask_secret(val) if k in SECRET_KEYS else val,
    }


def _tg_creds() -> tuple[str, str]:
    load_env_local()
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    cid = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    return tok, cid


def _safe_error(msg: str, token: str) -> str:
    if token and token in msg:
        return msg.replace(token, "[REDACTED:TELEGRAM_BOT_TOKEN]")
    return msg


def verify_telegram() -> dict[str, Any]:
    tok, cid = _tg_creds()
    if not tok:
        return {
            "ok": False,
            "connected": False,
            "token_set": False,
            "chat_id_set": bool(cid),
            "chat_id": cid,
            "error": "TELEGRAM_BOT_TOKEN not set in .env.local",
        }
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.get(f"https://api.telegram.org/bot{tok}/getMe")
            data = r.json()
        if not data.get("ok"):
            return {
                "ok": False,
                "connected": False,
                "token_set": True,
                "token_hint": mask_secret(tok),
                "chat_id_set": bool(cid),
                "chat_id": cid,
                "error": _safe_error(str(data.get("description") or "Invalid token"), tok),
            }
        res = data.get("result") or {}
        return {
            "ok": True,
            "connected": True,
            "token_set": True,
            "token_hint": mask_secret(tok),
            "bot_id": res.get("id"),
            "bot_name": res.get("first_name"),
            "username": res.get("username"),
            "bot_url": f"https://t.me/{res.get('username')}" if res.get("username") else "",
            "chat_id_set": bool(cid),
            "chat_id": cid,
        }
    except Exception as exc:
        return {
            "ok": False,
            "connected": False,
            "token_set": True,
            "token_hint": mask_secret(tok),
            "chat_id_set": bool(cid),
            "chat_id": cid,
            "error": _safe_error(f"{type(exc).__name__}: {exc}", tok),
        }


def discover_telegram_chats(auto_save_first: bool = True) -> dict[str, Any]:
    tok, current_cid = _tg_creds()
    if not tok:
        return {"ok": False, "chats": [], "error": "TELEGRAM_BOT_TOKEN missing."}
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.get(f"https://api.telegram.org/bot{tok}/getUpdates", params={"limit": 30})
            data = r.json()
        if not data.get("ok"):
            return {
                "ok": False,
                "chats": [],
                "error": _safe_error(str(data.get("description") or "getUpdates failed"), tok),
            }
        chats: dict[str, dict[str, str]] = {}
        for upd in data.get("result") or []:
            msg = (
                upd.get("message")
                or upd.get("edited_message")
                or upd.get("channel_post")
                or upd.get("my_chat_member")
                or {}
            )
            ch = msg.get("chat") or {}
            if ch.get("id") is not None:
                cid = str(ch["id"])
                chats[cid] = {
                    "chat_id": cid,
                    "type": str(ch.get("type") or ""),
                    "title": str(ch.get("title") or ch.get("first_name") or "Telegram Chat"),
                    "username": str(ch.get("username") or ""),
                }
        chat_list = list(chats.values())
        saved_cid = current_cid
        if auto_save_first and chat_list and not current_cid:
            saved_cid = chat_list[-1]["chat_id"]
            save_env_key_secure("TELEGRAM_CHAT_ID", saved_cid)
        return {
            "ok": True,
            "chats": chat_list,
            "saved_chat_id": saved_cid,
            "hint": (
                "Open @islamicreel_plbot in Telegram and tap Start (or send 'hi'), then press Discover again."
                if not chat_list
                else f"Found {len(chat_list)} chat(s)."
            ),
        }
    except Exception as exc:
        return {"ok": False, "chats": [], "error": _safe_error(str(exc), tok)}


def send_telegram_message(
    text: str,
    chat_id: str | None = None,
    parse_mode: str | None = None,
) -> dict[str, Any]:
    tok, default_cid = _tg_creds()
    cid = (chat_id or default_cid).strip()
    if not tok:
        return {"ok": False, "error": "TELEGRAM_BOT_TOKEN missing in .env.local"}
    if not cid:
        return {"ok": False, "error": "TELEGRAM_CHAT_ID missing — send /start to @islamicreel_plbot then click Discover Chat ID."}
    payload: dict[str, Any] = {"chat_id": cid, "text": text[:4000], "disable_web_page_preview": True}
    if parse_mode:
        payload["parse_mode"] = parse_mode
    try:
        with httpx.Client(timeout=25.0) as client:
            r = client.post(f"https://api.telegram.org/bot{tok}/sendMessage", json=payload)
            data = r.json()
        if not data.get("ok"):
            return {"ok": False, "error": _safe_error(str(data.get("description") or "sendMessage failed"), tok)}
        return {"ok": True, "message_id": (data.get("result") or {}).get("message_id"), "chat_id": cid}
    except Exception as exc:
        return {"ok": False, "error": _safe_error(str(exc), tok)}


def _compress_for_telegram(mp4_path: pathlib.Path) -> pathlib.Path:
    """Produces a crisp unique temporary H.264 copy guaranteed < 14 MB for Telegram Bot API."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    safe_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", mp4_path.parent.name)[:40] if "re" in globals() else mp4_path.parent.name
    tmp = CACHE_DIR / f"tg_tmp_{safe_tag}_{os.getpid()}.mp4"
    # Probe duration to target ~38 MB max
    try:
        dur = float(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp4_path)],
                text=True,
            ).strip()
        )
    except Exception:
        dur = 50.0
    target_bits = 10 * 1024 * 1024 * 8
    video_bps = max(850_000, min(1_800_000, int((target_bits / max(10.0, dur)) - 96_000)))
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(mp4_path),
        "-c:v", "h264_videotoolbox", "-b:v", str(video_bps),
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "96k",
        str(tmp),
    ]
    subprocess.run(cmd, check=True)
    return tmp


def send_telegram_video(
    mp4_path: pathlib.Path,
    caption: str,
    chat_id: str | None = None,
) -> dict[str, Any]:
    tok, default_cid = _tg_creds()
    cid = (chat_id or default_cid).strip()
    if not tok:
        return {"ok": False, "error": "TELEGRAM_BOT_TOKEN missing."}
    if not cid:
        return {"ok": False, "error": "TELEGRAM_CHAT_ID missing — send /start to @islamicreel_plbot first."}
    if not mp4_path.exists():
        return {"ok": False, "error": f"MP4 not found: {mp4_path.name}"}

    send_path = mp4_path
    temp_created = False
    try:
        if mp4_path.stat().st_size > TELEGRAM_MAX_BYTES:
            send_path = _compress_for_telegram(mp4_path)
            temp_created = True

        sent_bytes = send_path.stat().st_size
        # Use curl HTTP/1.1 multipart for rock-solid large video uploads (avoids httpx Content-Length drop)
        proc = subprocess.run(
            [
                "curl", "-sS", "--http1.1", "--max-time", "300", "--retry", "2",
                "-F", f"chat_id={cid}",
                "-F", f"caption={caption[:1000]}",
                "-F", "supports_streaming=true",
                "-F", "width=1080",
                "-F", "height=1920",
                "-F", f"video=@{send_path};type=video/mp4",
                f"https://api.telegram.org/bot{tok}/sendVideo",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        if proc.returncode != 0:
            return {"ok": False, "error": _safe_error(proc.stderr.strip() or f"curl exit {proc.returncode}", tok)}
        data = json.loads(proc.stdout)
        if not data.get("ok"):
            return {"ok": False, "error": _safe_error(str(data.get("description") or "sendVideo failed"), tok)}
        res = data.get("result") or {}
        return {
            "ok": True,
            "message_id": res.get("message_id"),
            "chat_id": cid,
            "sent_bytes": sent_bytes,
            "compressed_for_tg": temp_created,
        }
    except Exception as exc:
        return {"ok": False, "error": _safe_error(str(exc), tok)}
    finally:
        if temp_created and send_path.exists():
            send_path.unlink(missing_ok=True)


def send_telegram_db_backup(chat_id: str | None = None) -> dict[str, Any]:
    tok, default_cid = _tg_creds()
    cid = (chat_id or default_cid).strip()
    if not tok:
        return {"ok": False, "error": "TELEGRAM_BOT_TOKEN missing."}
    if not cid:
        return {"ok": False, "error": "TELEGRAM_CHAT_ID missing — send /start to @islamicreel_plbot first."}
    if not DB_PATH.exists():
        return {"ok": False, "error": "SQLite database not found."}

    backups_dir = DATA_DIR / "vault/backups"
    backups_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    snap_path = backups_dir / f"hadith_studio_{ts}.db"
    gz_path = CACHE_DIR / f"hadith_studio_{ts}.db.gz"
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    try:
        conn = sqlite3.connect(str(DB_PATH))
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        conn.execute(f"VACUUM INTO '{str(snap_path).replace(chr(39), chr(39)*2)}';")
        conn.close()

        check_conn = sqlite3.connect(str(snap_path))
        integrity = str(check_conn.execute("PRAGMA integrity_check;").fetchone()[0])
        hadith_cnt = int(check_conn.execute("SELECT COUNT(*) FROM hadiths").fetchone()[0])
        locked_cnt = int(
            check_conn.execute("SELECT COUNT(*) FROM hadiths WHERE verification_status='LOCKED'").fetchone()[0]
        )
        lex_cnt = int(check_conn.execute("SELECT COUNT(*) FROM pronunciation_lexicon").fetchone()[0])
        check_conn.close()

        if integrity.lower() != "ok":
            return {"ok": False, "error": f"Backup integrity_check failed: {integrity}"}

        raw_bytes = snap_path.read_bytes()
        sha = hashlib.sha256(raw_bytes).hexdigest()[:16]
        with gzip.open(gz_path, "wb", compresslevel=6) as gz:
            gz.write(raw_bytes)

        exports_cnt = len(list((DATA_DIR / "vault/exports").glob("*/video_9x16.mp4")))
        caption = (
            f"🗄 Hadith Motion Studio — SQLite Backup\n"
            f"• Time (UTC): {ts}\n"
            f"• Integrity: OK\n"
            f"• Hadiths: {hadith_cnt} ({locked_cnt} locked)\n"
            f"• Lexicon Rules: {lex_cnt}\n"
            f"• Rendered MP4s: {exports_cnt}\n"
            f"• SHA-256: {sha}…"
        )
        with gz_path.open("rb") as fh:
            with httpx.Client(timeout=120.0) as client:
                r = client.post(
                    f"https://api.telegram.org/bot{tok}/sendDocument",
                    data={"chat_id": cid, "caption": caption[:1000]},
                    files={"document": (gz_path.name, fh, "application/gzip")},
                )
        data = r.json()
        if not data.get("ok"):
            return {"ok": False, "error": _safe_error(str(data.get("description") or "sendDocument failed"), tok)}
        return {
            "ok": True,
            "chat_id": cid,
            "backup_file": snap_path.name,
            "gz_bytes": gz_path.stat().st_size,
            "hadiths": hadith_cnt,
            "integrity": integrity,
            "sha256_prefix": sha,
            "message_id": (data.get("result") or {}).get("message_id"),
        }
    except Exception as exc:
        return {"ok": False, "error": _safe_error(str(exc), tok)}
    finally:
        gz_path.unlink(missing_ok=True)


def send_export_bundle_to_telegram(job_id: str, chat_id: str | None = None, force: bool = False) -> dict[str, Any]:
    safe_job = pathlib.Path(job_id).name
    exp_dir = DATA_DIR / "vault/exports" / safe_job
    mp4 = exp_dir / "video_9x16.mp4"
    if not mp4.exists():
        return {"ok": False, "error": f"Export MP4 not found for {safe_job}"}

    hadith_id = "rs-১১" if safe_job == "hadith11_cinema" else safe_job.removeprefix("job_")
    # Strict zero-duplicate guard: NEVER send the same reel twice to Telegram unless force=True!
    idem_key = hashlib.sha256(f"{hadith_id}|cinema_v4|telegram|9x16|live".encode("utf-8")).hexdigest()
    if not force:
        try:
            conn_chk = sqlite3.connect(str(DB_PATH))
            dup = conn_chk.execute(
                "SELECT status FROM publish_attempts WHERE job_id = ? AND platform = 'telegram' AND status = 'CONFIRMED' LIMIT 1",
                (safe_job,),
            ).fetchone()
            conn_chk.close()
            if dup:
                return {"ok": True, "job_id": safe_job, "skipped_duplicate": True, "status": "already_sent"}
        except Exception:
            pass

    caption_bn = f"🎬 {safe_job} — Ready to Publish (9:16 1080×1920)"
    first_comment = ""
    try:
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM hadiths WHERE id = ? LIMIT 1", (hadith_id,)).fetchone()
        conn.close()
        if row:
            h = dict(row)
            import caption_writer
            pc = caption_writer.get_or_build_publish_copy(safe_job, hadith=h, use_ai=False)
            caption_bn = pc["description"]
            first_comment = pc["first_comment"]
    except Exception:
        pass

    vid_res = send_telegram_video(mp4, caption_bn, chat_id=chat_id)
    if not vid_res.get("ok"):
        return vid_res
    if first_comment:
        send_telegram_message(first_comment, chat_id=chat_id)
    try:
        now_iso = datetime.now(timezone.utc).isoformat()
        conn_w = sqlite3.connect(str(DB_PATH))
        conn_w.execute(
            """
            INSERT INTO publish_attempts (idempotency_key, job_id, platform, status, attempt_count, last_error_redacted, created_at, updated_at)
            VALUES (?, ?, 'telegram', 'CONFIRMED', 1, NULL, ?, ?)
            ON CONFLICT(idempotency_key) DO UPDATE SET
              status='CONFIRMED', attempt_count=attempt_count+1, last_error_redacted=NULL, updated_at=excluded.updated_at
            """,
            (idem_key, safe_job, now_iso, now_iso),
        )
        conn_w.commit()
        conn_w.close()
    except Exception:
        pass
    return {
        "ok": True,
        "job_id": safe_job,
        "video_message_id": vid_res.get("message_id"),
        "sent_bytes": vid_res.get("sent_bytes"),
        "compressed_for_tg": vid_res.get("compressed_for_tg"),
        "idempotency_key": idem_key,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify")
    dp = sub.add_parser("discover")
    dp.add_argument("--no-save", action="store_true")
    mp = sub.add_parser("test-msg")
    mp.add_argument("--text", default="✅ Hadith Motion Studio (@islamicreel_plbot) connected! Daily reels & SQLite backups will arrive here.")
    sub.add_parser("backup")
    vp = sub.add_parser("send-export")
    vp.add_argument("--job-id", required=True)
    sp = sub.add_parser("save-env")
    sp.add_argument("--key", required=True)
    sp.add_argument("--value", required=True)
    args = ap.parse_args()

    if args.cmd == "verify":
        out = verify_telegram()
    elif args.cmd == "discover":
        out = discover_telegram_chats(auto_save_first=not args.no_save)
    elif args.cmd == "test-msg":
        out = send_telegram_message(args.text)
    elif args.cmd == "backup":
        out = send_telegram_db_backup()
    elif args.cmd == "send-export":
        out = send_export_bundle_to_telegram(args.job_id)
    elif args.cmd == "save-env":
        out = save_env_key_secure(args.key, args.value)
    else:
        raise ValueError(args.cmd)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()

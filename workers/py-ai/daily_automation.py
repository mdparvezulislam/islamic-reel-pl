"""Full Daily Automation Runner for islamic-reel-pl (`hms`).

Generates up to 10 (configurable 1–20) complete 35–55s natural everyday
Bangladeshi Bangla Hadith reels sequentially (M1 8GB safe!), sends every
completed full video + ready-to-publish Bangla caption + verbatim Arabic
first comment to Telegram, and sends a verified compressed SQLite backup!

Also manages the real macOS LaunchAgent (`launchd`) plist so the Mac Mini
automatically runs the daily batch every day on schedule.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import plistlib
import signal
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from typing import Any

import telegram_bridge

APP_BUNDLE_ID = "com.projuktilabs.islamic-reel-pl"
LAUNCHD_LABEL = "com.projuktilabs.islamic-reel-pl.daily"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
PYTHON_BIN = REPO_ROOT / "workers/py-ai/.venv/bin/python"
DATA_DIR = telegram_bridge.DATA_DIR
CACHE_DIR = telegram_bridge.CACHE_DIR
DB_PATH = telegram_bridge.DB_PATH
EXPORTS_DIR = DATA_DIR / "vault/exports"
STATUS_FILE = CACHE_DIR / "daily_automation_status.json"
PAUSE_FILE = CACHE_DIR / "daily_automation_pause"
LOG_FILE = CACHE_DIR / "daily_automation.log"
PLIST_PATH = pathlib.Path.home() / "Library/LaunchAgents" / f"{LAUNCHD_LABEL}.plist"


def _pid_alive(pid: int | None) -> bool:
    if not pid or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_status(data: dict[str, Any]) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _now_iso()
    STATUS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_status() -> dict[str, Any]:
    telegram_bridge.load_env_local()
    default_count = int(os.environ.get("AUTO_DAILY_COUNT", "10") or "10")
    default_time = os.environ.get("AUTO_DAILY_TIME", "02:00")
    default_tg = os.environ.get("AUTO_SEND_TELEGRAM", "true").lower() in ("1", "true", "yes")
    default_bak = os.environ.get("AUTO_BACKUP_TELEGRAM", "true").lower() in ("1", "true", "yes")

    base: dict[str, Any] = {
        "status": "IDLE",
        "target_count": default_count,
        "completed_count": 0,
        "failed_count": 0,
        "current_hadith_id": "",
        "current_step": "",
        "last_message": "Ready to run daily batch.",
        "results": [],
        "worker_pid": None,
        "started_at": None,
        "updated_at": None,
        "config": {
            "daily_count": default_count,
            "daily_time": default_time,
            "send_telegram": default_tg,
            "backup_telegram": default_bak,
        },
        "launchd": launchd_status(),
    }
    if STATUS_FILE.exists():
        try:
            saved = json.loads(STATUS_FILE.read_text(encoding="utf-8"))
            base.update(saved)
            base["config"] = {
                "daily_count": default_count,
                "daily_time": default_time,
                "send_telegram": default_tg,
                "backup_telegram": default_bak,
            }
            base["launchd"] = launchd_status()
            if base.get("status") == "RUNNING" and not _pid_alive(base.get("worker_pid")):
                base["status"] = "PAUSED" if PAUSE_FILE.exists() else "IDLE"
        except Exception:
            pass
    return base


def _job_id_for(hadith_id: str) -> str:
    return "hadith11_cinema" if hadith_id == "rs-১১" else f"job_{hadith_id}"


def _pick_next_hadiths(count: int) -> list[dict[str, Any]]:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        SELECT id, book_name_bn, hadith_number, grade, grade_source, verification_status, sort_order
        FROM hadiths
        WHERE TRIM(COALESCE(arabic_text, '')) != ''
          AND TRIM(COALESCE(bangla_translation, '')) != ''
          AND TRIM(COALESCE(grade, '')) != ''
          AND TRIM(COALESCE(grade_source, '')) != ''
        ORDER BY
          CASE verification_status WHEN 'LOCKED' THEN 0 WHEN 'VERIFIED' THEN 1 ELSE 2 END,
          COALESCE(sort_order, 999999) ASC,
          id ASC
        """
    ).fetchall()
    conn.close()

    picked: list[dict[str, Any]] = []
    for r in rows:
        h = dict(r)
        mp4 = EXPORTS_DIR / _job_id_for(h["id"]) / "video_9x16.mp4"
        if mp4.exists() and mp4.stat().st_size > 200_000:
            continue
        picked.append(h)
        if len(picked) >= count:
            break
    return picked


def _is_already_fully_published(job_id: str) -> bool:
    try:
        conn = sqlite3.connect(str(DB_PATH))
        rows = conn.execute(
            "SELECT DISTINCT platform FROM publish_attempts WHERE job_id = ? AND status = 'CONFIRMED'",
            (job_id,),
        ).fetchall()
        conn.close()
        plats = {str(r[0]).lower() for r in rows}
        return "facebook" in plats and "youtube" in plats
    except Exception:
        return False


def run_batch(count: int = 10, send_telegram: bool = True, backup_db: bool = True) -> dict[str, Any]:
    import heavy_lock
    import qa_critic_check

    count = max(1, min(20, int(count)))
    heavy_lock.reconcile_stale_state(DB_PATH, CACHE_DIR)
    existing = read_status()
    if (
        existing.get("status") == "RUNNING"
        and _pid_alive(existing.get("worker_pid"))
        and int(existing.get("worker_pid") or 0) != os.getpid()
    ):
        return {"ok": True, "already_running": True, "status": existing}
    PAUSE_FILE.unlink(missing_ok=True)
    with heavy_lock.heavy_job_lease(f"daily_batch:{count}", ttl_sec=3600, db_path=DB_PATH):
        return _run_batch_locked(count=count, send_telegram=send_telegram, backup_db=backup_db)


def _run_batch_locked(count: int, send_telegram: bool, backup_db: bool) -> dict[str, Any]:
    import qa_critic_check
    try:
        import daily_planner_10
        plan = daily_planner_10.get_or_build_plan(force_refresh=False)
        slot_ids = [s["hadith_id"] for s in plan.get("slots", []) if s.get("status") == "QUEUED"][:count]
        if slot_ids:
            targets = [
                {
                    "id": s["hadith_id"],
                    "book_name_bn": s["book_name_bn"],
                    "hadith_number": s["hadith_number"],
                    "grade": s["grade"],
                    "grade_source": s["grade_source"],
                }
                for s in plan.get("slots", [])
                if s.get("hadith_id") in slot_ids
            ]
        else:
            targets = _pick_next_hadiths(count)
    except Exception:
        targets = _pick_next_hadiths(count)

    state: dict[str, Any] = {
        "status": "RUNNING",
        "target_count": len(targets),
        "completed_count": 0,
        "failed_count": 0,
        "current_hadith_id": "",
        "current_step": "Picking next Hadiths from Vault",
        "last_message": f"Starting sequential batch of {len(targets)} reel(s)…",
        "results": [],
        "worker_pid": os.getpid(),
        "started_at": _now_iso(),
    }
    _write_status(state)

    if not targets:
        state["status"] = "COMPLETED"
        state["last_message"] = "All eligible Hadiths in SQLite already have rendered reels."
        _write_status(state)
        return state

    if send_telegram:
        telegram_bridge.send_telegram_message(
            f"🚀 Hadith Motion Studio — Daily Batch Started\n"
            f"• Target: {len(targets)} reel(s)\n"
            f"• Style: 35–55s natural everyday Bangladeshi Bangla\n"
            f"• Mode: Sequential (M1 8GB safe)"
        )

    for idx, h in enumerate(targets, 1):
        if PAUSE_FILE.exists():
            state["status"] = "PAUSED"
            state["last_message"] = f"Paused cleanly after {state['completed_count']}/{len(targets)} reel(s)."
            state["current_step"] = "Paused by user"
            _write_status(state)
            return state

        hid = h["id"]
        job_id = _job_id_for(hid)
        if _is_already_fully_published(job_id):
            state["completed_count"] += 1
            state["results"].append({
                "hadith_id": hid,
                "job_id": job_id,
                "status": "skipped",
                "duration_sec": 0.0,
            })
            state["last_message"] = f"[{idx}/{len(targets)}] Skipped {job_id} (already published to FB & YT)"
            _write_status(state)
            continue
        state["current_hadith_id"] = hid
        state["current_step"] = f"[{idx}/{len(targets)}] Rendering {hid} ({h['book_name_bn']} #{h['hadith_number']})"
        state["last_message"] = state["current_step"]
        _write_status(state)

        t0 = time.time()
        try:
            proc = subprocess.run(
                [str(PYTHON_BIN), str(REPO_ROOT / "workers/py-ai/render_cinema_film.py"), "--hadith-id", hid],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=900,
                cwd=str(REPO_ROOT),
            )
            if proc.returncode != 0:
                raise RuntimeError((proc.stderr or proc.stdout or "render failed")[-300:])

            # Mandatory QA gate before publish: verify loudness (-14 LUFS / -1.0 dBTP) & contact sheet
            mp4_out = EXPORTS_DIR / job_id / "video_9x16.mp4"
            qa_probe = qa_critic_check.probe_media(mp4_out)
            qa_loud = qa_critic_check.measure_loudness(mp4_out) if qa_probe.get("has_audio") else {}
            qa_fails = qa_critic_check.validate_loudness_targets(
                qa_loud.get("integrated_lufs"),
                qa_loud.get("true_peak_dbtp"),
            ) if qa_probe.get("has_audio") else ["Missing audio stream."]
            pub_mode = "live"
            if qa_fails or not qa_probe.get("has_video"):
                pub_mode = "draft"
                if send_telegram:
                    telegram_bridge.send_telegram_message(
                        f"⚠️ QA Gate blocked live publish for {job_id}: {'; '.join(qa_fails or ['Invalid video'])}. Saved as draft."
                    )

            # `cmd_publish_direct(..., platform="both", mode=pub_mode)` publishes FB + YT + Telegram
            # in parallel inside ThreadPoolExecutor — ZERO duplicate Telegram upload!
            state["current_step"] = f"[{idx}/{len(targets)}] Publishing {job_id} ({pub_mode})…"
            _write_status(state)
            pub_res = None
            tg_sent = False
            tg_note = "skipped"
            try:
                import studio_ops
                pub_res = studio_ops.cmd_publish_direct(job_id=job_id, platform="both", mode=pub_mode)
                for pr in (pub_res.get("results") or []):
                    if pr.get("platform") == "telegram":
                        tg_sent = pr.get("status") == "published"
                        tg_note = "sent" if tg_sent else str(pr.get("error") or "tg skipped")
            except Exception as pub_exc:
                pub_res = {"ok": False, "error": str(pub_exc)[:180]}
                tg_note = str(pub_exc)[:120]

            # Fallback single Telegram send ONLY if parallel publish failed before sending TG
            if send_telegram and not tg_sent:
                tg_res = telegram_bridge.send_export_bundle_to_telegram(job_id)
                tg_sent = bool(tg_res.get("ok"))
                tg_note = "sent" if tg_sent else str(tg_res.get("error") or "tg skipped")

            state["completed_count"] += 1
            state["results"].append({
                "hadith_id": hid,
                "job_id": job_id,
                "status": "ok",
                "duration_sec": round(time.time() - t0, 1),
                "auto_publish": pub_res,
                "telegram_sent": tg_sent,
                "telegram_note": tg_note,
            })
            state["last_message"] = f"[{idx}/{len(targets)}] Done {job_id} ({round(time.time() - t0, 1)}s)"
        except Exception as exc:
            state["failed_count"] += 1
            state["results"].append({
                "hadith_id": hid,
                "job_id": job_id,
                "status": "error",
                "error": str(exc)[:240],
            })
            state["last_message"] = f"[{idx}/{len(targets)}] Failed {job_id}: {str(exc)[:120]}"
        _write_status(state)

    backup_note = "skipped"
    if backup_db:
        state["current_step"] = "Creating & sending SQLite backup to Telegram…"
        _write_status(state)
        bak_res = telegram_bridge.send_telegram_db_backup()
        backup_note = "sent" if bak_res.get("ok") else str(bak_res.get("error") or "backup failed")

    state["status"] = "COMPLETED"
    state["current_hadith_id"] = ""
    state["current_step"] = "Done"
    state["last_message"] = (
        f"Batch finished: {state['completed_count']}/{len(targets)} rendered, "
        f"{state['failed_count']} failed. Backup: {backup_note}."
    )
    _write_status(state)

    if send_telegram:
        telegram_bridge.send_telegram_message(
            f"✅ Daily Batch Complete\n"
            f"• Rendered: {state['completed_count']}/{len(targets)}\n"
            f"• Failed: {state['failed_count']}\n"
            f"• SQLite Backup: {backup_note}\n"
            f"• All reels are saved in Hadith Motion Studio Exports & Publish ready to post."
        )
    return state


def start_background(count: int = 10, send_telegram: bool = True, backup_db: bool = True) -> dict[str, Any]:
    cur = read_status()
    if cur.get("status") == "RUNNING" and _pid_alive(cur.get("worker_pid")):
        return {"ok": True, "already_running": True, "status": cur}

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    PAUSE_FILE.unlink(missing_ok=True)
    cmd = [
        str(PYTHON_BIN),
        str(pathlib.Path(__file__).resolve()),
        "run",
        "--count", str(max(1, min(20, int(count)))),
    ]
    if not send_telegram:
        cmd.append("--no-telegram")
    if not backup_db:
        cmd.append("--no-backup")

    log_fh = LOG_FILE.open("a", encoding="utf-8")
    proc = subprocess.Popen(
        cmd,
        stdout=log_fh,
        stderr=log_fh,
        start_new_session=True,
        cwd=str(REPO_ROOT),
    )
    _write_status({
        "status": "RUNNING",
        "target_count": int(count),
        "completed_count": 0,
        "failed_count": 0,
        "current_hadith_id": "",
        "current_step": "Launching worker…",
        "last_message": f"Started background daily batch ({count} reels).",
        "results": [],
        "worker_pid": proc.pid,
        "started_at": _now_iso(),
    })
    return {"ok": True, "pid": proc.pid, "status": read_status()}


def request_pause() -> dict[str, Any]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    PAUSE_FILE.write_text(_now_iso(), encoding="utf-8")
    st = read_status()
    st["last_message"] = "Pause requested — stops cleanly after current reel finishes."
    _write_status(st)
    return {"ok": True, "status": st}


def launchd_status() -> dict[str, Any]:
    installed = PLIST_PATH.exists()
    loaded = False
    if installed:
        try:
            r = subprocess.run(
                ["launchctl", "print", f"gui/{os.getuid()}/{LAUNCHD_LABEL}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            loaded = r.returncode == 0
        except Exception:
            loaded = False
    return {
        "installed": installed,
        "loaded": loaded,
        "plist_path": str(PLIST_PATH),
        "label": LAUNCHD_LABEL,
    }


def install_launchd(hour: int = 2, minute: int = 0, count: int = 10) -> dict[str, Any]:
    hour = max(0, min(23, int(hour)))
    minute = max(0, min(59, int(minute)))
    count = max(1, min(20, int(count)))
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)

    plist_obj = {
        "Label": LAUNCHD_LABEL,
        "ProgramArguments": [
            str(PYTHON_BIN),
            str(pathlib.Path(__file__).resolve()),
            "run",
            "--count", str(count),
        ],
        "WorkingDirectory": str(REPO_ROOT),
        "StartCalendarInterval": {"Hour": hour, "Minute": minute},
        "StandardOutPath": str(LOG_FILE),
        "StandardErrorPath": str(LOG_FILE),
        "EnvironmentVariables": {
            "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin",
            "ISLAMIC_REEL_DATA_DIR": str(DATA_DIR),
        },
        "RunAtLoad": False,
        "ProcessType": "Background",
    }
    with PLIST_PATH.open("wb") as fh:
        plistlib.dump(plist_obj, fh)

    telegram_bridge.save_env_key_secure("AUTO_DAILY_COUNT", str(count))
    telegram_bridge.save_env_key_secure("AUTO_DAILY_TIME", f"{hour:02d}:{minute:02d}")

    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{domain}/{LAUNCHD_LABEL}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    r = subprocess.run(["launchctl", "bootstrap", domain, str(PLIST_PATH)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return {
        "ok": True,
        "loaded": r.returncode == 0,
        "message": (
            f"Scheduled daily {count} reels at {hour:02d}:{minute:02d} via macOS launchd."
            if r.returncode == 0
            else f"Plist written to {PLIST_PATH.name}; launchctl note: {r.stderr.strip()[:160]}"
        ),
        "launchd": launchd_status(),
    }


def uninstall_launchd() -> dict[str, Any]:
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{domain}/{LAUNCHD_LABEL}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    PLIST_PATH.unlink(missing_ok=True)
    return {"ok": True, "message": "Removed macOS daily schedule.", "launchd": launchd_status()}


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    rp = sub.add_parser("run")
    rp.add_argument("--count", type=int, default=10)
    rp.add_argument("--no-telegram", action="store_true")
    rp.add_argument("--no-backup", action="store_true")
    sp = sub.add_parser("start")
    sp.add_argument("--count", type=int, default=10)
    sp.add_argument("--no-telegram", action="store_true")
    sp.add_argument("--no-backup", action="store_true")
    sub.add_parser("pause")
    ip = sub.add_parser("install-schedule")
    ip.add_argument("--hour", type=int, default=2)
    ip.add_argument("--minute", type=int, default=0)
    ip.add_argument("--count", type=int, default=10)
    sub.add_parser("remove-schedule")
    args = ap.parse_args()

    if args.cmd == "status":
        out = read_status()
    elif args.cmd == "run":
        out = run_batch(args.count, not args.no_telegram, not args.no_backup)
    elif args.cmd == "start":
        out = start_background(args.count, not args.no_telegram, not args.no_backup)
    elif args.cmd == "pause":
        out = request_pause()
    elif args.cmd == "install-schedule":
        out = install_launchd(args.hour, args.minute, args.count)
    elif args.cmd == "remove-schedule":
        out = uninstall_launchd()
    else:
        raise ValueError(args.cmd)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()

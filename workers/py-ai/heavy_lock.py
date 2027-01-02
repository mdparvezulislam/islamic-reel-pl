"""Cross-Process Single Heavy-Job Mutex & Stale Job Crash Recovery (`hms`).

Coordinates across Rust Tauri (`local_api.rs`), Vite dev API, `studio_ops.py`,
`render_cinema_film.py`, `book_indexer.py`, and `daily_automation.py` using:
  1. OS kernel file lock (`fcntl.flock(LOCK_EX | LOCK_NB)`) on `DATA_DIR/locks/heavy.lock`
  2. Durable SQLite `job_leases` row (`resource_key = 'm1_heavy_job'`) with PID + TTL
  3. Automatic dead-PID & expired-lease recovery + stale `pipeline_jobs` reconciliation
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import pathlib
import sqlite3
import time
from datetime import datetime, timezone
from typing import Any, Iterator

APP_BUNDLE_ID = "com.projuktilabs.islamic-reel-pl"
HEAVY_JOB_RESOURCE_KEY = "m1_heavy_job"
DEFAULT_TTL_SEC = 900


def get_data_dir() -> pathlib.Path:
    return pathlib.Path(
        os.environ.get(
            "ISLAMIC_REEL_DATA_DIR",
            str(pathlib.Path.home() / "Library/Application Support" / APP_BUNDLE_ID),
        )
    )


def get_cache_dir() -> pathlib.Path:
    return pathlib.Path.home() / "Library/Caches" / APP_BUNDLE_ID


class HeavyJobBusyError(RuntimeError):
    """Raised when another live process currently holds the M1 8GB heavy-job mutex."""

    def __init__(self, job_label: str, owner_pid: int | None = None) -> None:
        self.job_label = job_label
        self.owner_pid = owner_pid
        pid_note = f" (PID {owner_pid})" if owner_pid else ""
        super().__init__(f"Heavy job already running: {job_label}{pid_note}. Please wait until it finishes.")


def is_pid_alive(pid: int | None) -> bool:
    if not pid or pid <= 0:
        return False
    try:
        os.kill(int(pid), 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def reconcile_stale_state(db_path: pathlib.Path | None = None, cache_dir: pathlib.Path | None = None) -> dict[str, int]:
    """Recovers expired/dead-PID `job_leases`, stale `RUNNING` `pipeline_jobs`, and stuck `job_progress.json`."""
    data_dir = get_data_dir()
    db = db_path or (data_dir / "vault/hadith_studio.db")
    cdir = cache_dir or get_cache_dir()
    recovered_leases = 0
    recovered_jobs = 0
    now_epoch = int(time.time())
    now_iso = _now_iso()

    if db.exists():
        conn = sqlite3.connect(str(db), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA busy_timeout = 5000;")
            cur = conn.execute(
                "SELECT resource_key, owner_pid, expires_at_epoch_sec FROM job_leases"
            ).fetchall()
            active_owner_alive = False
            for r in cur:
                pid = int(r["owner_pid"] or 0)
                exp = int(r["expires_at_epoch_sec"] or 0)
                if exp <= now_epoch or (pid != os.getpid() and not is_pid_alive(pid)):
                    conn.execute("DELETE FROM job_leases WHERE resource_key = ?", (r["resource_key"],))
                    recovered_leases += 1
                else:
                    active_owner_alive = True

            if not active_owner_alive:
                upd = conn.execute(
                    """
                    UPDATE pipeline_jobs
                    SET status = 'FAILED',
                        error_message_redacted = COALESCE(error_message_redacted, 'Recovered stale RUNNING state after abnormal exit — safe to retry'),
                        updated_at = ?
                    WHERE status = 'RUNNING'
                    """,
                    (now_iso,),
                )
                recovered_jobs = upd.rowcount if upd.rowcount and upd.rowcount > 0 else 0
            conn.commit()
        except sqlite3.Error:
            pass
        finally:
            conn.close()

    # Reset stale active flag in job_progress.json if older than 180s with no active lease
    prog = cdir / "job_progress.json"
    if prog.exists():
        try:
            data = json.loads(prog.read_text(encoding="utf-8"))
            updated_at = float(data.get("updated_at") or 0.0)
            if data.get("active") and (time.time() - updated_at) > 180.0 and active_heavy_job(db) is None:
                data["active"] = False
                data["stage"] = "Recovered"
                data["detail"] = "Cleared stale progress state"
                prog.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    return {"recovered_leases": recovered_leases, "recovered_pipeline_jobs": recovered_jobs}


def active_heavy_job(db_path: pathlib.Path | None = None) -> dict[str, Any] | None:
    """Returns the currently active heavy job lease if held by a live process."""
    db = db_path or (get_data_dir() / "vault/hadith_studio.db")
    if not db.exists():
        return None
    now_epoch = int(time.time())
    conn = sqlite3.connect(str(db), timeout=5.0)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT resource_key, owner_pid, job_label, acquired_at, heartbeat_at, expires_at_epoch_sec "
            "FROM job_leases WHERE resource_key = ?",
            (HEAVY_JOB_RESOURCE_KEY,),
        ).fetchone()
        if not row:
            return None
        pid = int(row["owner_pid"] or 0)
        exp = int(row["expires_at_epoch_sec"] or 0)
        if exp <= now_epoch or not is_pid_alive(pid):
            return None
        return dict(row)
    except sqlite3.Error:
        return None
    finally:
        conn.close()


@contextlib.contextmanager
def heavy_job_lease(
    job_label: str,
    ttl_sec: int = DEFAULT_TTL_SEC,
    reentrant_ok: bool = True,
    db_path: pathlib.Path | None = None,
) -> Iterator[dict[str, Any]]:
    """Acquires cross-process flock + SQLite `job_leases` entry.

    Allows re-entrant acquisition within the SAME process (`os.getpid()`) or direct child
    when `HMS_PARENT_LEASE_PID` matches a live parent holder (e.g. `daily_automation` -> `render_cinema_film`).
    """
    data_dir = get_data_dir()
    db = db_path or (data_dir / "vault/hadith_studio.db")
    locks_dir = data_dir / "locks"
    locks_dir.mkdir(parents=True, exist_ok=True)
    lock_file = locks_dir / "heavy.lock"

    my_pid = os.getpid()
    inherited_pid_raw = os.environ.get("HMS_HEAVY_LEASE_OWNER_PID", "").strip()
    inherited_pid = int(inherited_pid_raw) if inherited_pid_raw.isdigit() else None

    reconcile_stale_state(db)
    cur = active_heavy_job(db)
    if cur is not None:
        owner = int(cur["owner_pid"])
        if reentrant_ok and (owner == my_pid or (inherited_pid and owner == inherited_pid and is_pid_alive(owner))):
            yield cur
            return
        raise HeavyJobBusyError(str(cur["job_label"]), owner)

    fh = open(lock_file, "a+", encoding="utf-8")
    acquired_flock = False
    try:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired_flock = True
        except BlockingIOError:
            fh.seek(0)
            meta_txt = fh.read().strip()
            holder_label = "another heavy task"
            holder_pid: int | None = None
            if meta_txt:
                try:
                    meta = json.loads(meta_txt)
                    holder_label = str(meta.get("job_label") or holder_label)
                    holder_pid = int(meta.get("owner_pid") or 0) or None
                except Exception:
                    pass
            if reentrant_ok and holder_pid and (holder_pid == my_pid or holder_pid == inherited_pid):
                yield {"owner_pid": holder_pid, "job_label": holder_label}
                return
            raise HeavyJobBusyError(holder_label, holder_pid) from None

        now_iso = _now_iso()
        now_epoch = int(time.time())
        exp_epoch = now_epoch + max(30, int(ttl_sec))
        lease_meta = {
            "resource_key": HEAVY_JOB_RESOURCE_KEY,
            "owner_pid": my_pid,
            "job_label": job_label,
            "acquired_at": now_iso,
            "expires_at_epoch_sec": exp_epoch,
        }
        fh.seek(0)
        fh.truncate()
        fh.write(json.dumps(lease_meta, ensure_ascii=False))
        fh.flush()

        if db.exists():
            conn = sqlite3.connect(str(db), timeout=10.0)
            try:
                conn.execute(
                    """
                    INSERT INTO job_leases (resource_key, owner_pid, job_label, acquired_at, heartbeat_at, expires_at_epoch_sec)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(resource_key) DO UPDATE SET
                      owner_pid = excluded.owner_pid,
                      job_label = excluded.job_label,
                      heartbeat_at = excluded.heartbeat_at,
                      expires_at_epoch_sec = excluded.expires_at_epoch_sec
                    """,
                    (HEAVY_JOB_RESOURCE_KEY, my_pid, job_label, now_iso, now_iso, exp_epoch),
                )
                conn.commit()
            finally:
                conn.close()

        prev_env = os.environ.get("HMS_HEAVY_LEASE_OWNER_PID")
        os.environ["HMS_HEAVY_LEASE_OWNER_PID"] = str(my_pid)
        try:
            yield lease_meta
        finally:
            if prev_env is None:
                os.environ.pop("HMS_HEAVY_LEASE_OWNER_PID", None)
            else:
                os.environ["HMS_HEAVY_LEASE_OWNER_PID"] = prev_env
            if db.exists():
                conn = sqlite3.connect(str(db), timeout=10.0)
                try:
                    conn.execute(
                        "DELETE FROM job_leases WHERE resource_key = ? AND owner_pid = ?",
                        (HEAVY_JOB_RESOURCE_KEY, my_pid),
                    )
                    conn.commit()
                except sqlite3.Error:
                    pass
                finally:
                    conn.close()
    finally:
        if acquired_flock:
            try:
                fh.seek(0)
                fh.truncate()
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        fh.close()

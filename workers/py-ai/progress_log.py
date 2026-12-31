"""Structured Live Job Telemetry Logger (`job_progress.json`).

Shared by `build_synced_audio.py`, `render_cinema_film.py`, and `studio_ops.py`
so the Desktop Studio UI always shows:
  - exact progress % & elapsed seconds
  - ordered step timeline (`steps[]`: ok / active / warn / error)
  - active voice model & key index
  - chosen photorealistic plates & live natural SVG layers
  - FULL unclipped `error_detail` if anything ever fails!
"""

from __future__ import annotations

import json
import pathlib
import time
from typing import Any

CACHE_DIR = pathlib.Path.home() / "Library/Caches/com.projuktilabs.islamic-reel-pl"
PROGRESS_FILE = CACHE_DIR / "job_progress.json"


def reset_progress(job_id: str, start_ts: float | None = None) -> None:
    payload = {
        "active": True,
        "job_id": job_id,
        "pct": 2,
        "stage": "Starting",
        "detail": f"Preparing job {job_id}",
        "voice_model": "",
        "scenes_selected": [],
        "live_svgs_selected": [],
        "error_detail": "",
        "steps": [
            {
                "pct": 2,
                "stage": "Starting",
                "detail": f"Initialized render pipeline for {job_id}",
                "status": "active",
                "elapsed_sec": 0.0,
            }
        ],
        "elapsed_sec": 0.0,
        "updated_at": time.time(),
    }
    try:
        PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = PROGRESS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp.replace(PROGRESS_FILE)
    except Exception:
        pass


def push_progress(
    *,
    active: bool,
    pct: int,
    stage: str,
    detail: str,
    start_ts: float,
    job_id: str,
    status: str = "active",
    voice_model: str | None = None,
    scenes_selected: list[str] | None = None,
    live_svgs_selected: list[str] | None = None,
    error_detail: str | None = None,
) -> None:
    now = time.time()
    elapsed = round(max(0.0, now - start_ts), 1)
    prev: dict[str, Any] = {}
    try:
        if PROGRESS_FILE.exists():
            cur = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
            if cur.get("job_id") == job_id:
                prev = cur
    except Exception:
        prev = {}

    steps: list[dict[str, Any]] = list(prev.get("steps") or [])
    # Mark prior active steps complete if we moved forward
    if status in ("active", "ok", "error"):
        for st in steps:
            if st.get("status") == "active" and st.get("stage") != stage:
                st["status"] = "ok"

    entry = {
        "pct": max(0, min(100, int(pct))),
        "stage": stage,
        "detail": detail,
        "status": status,
        "elapsed_sec": elapsed,
    }
    if steps and steps[-1].get("stage") == stage and status == "active":
        steps[-1] = entry
    else:
        steps.append(entry)
    steps = steps[-16:]

    payload: dict[str, Any] = {
        "active": active,
        "job_id": job_id,
        "pct": max(0, min(100, int(pct))),
        "stage": stage,
        "detail": detail,
        "voice_model": voice_model if voice_model is not None else prev.get("voice_model", ""),
        "scenes_selected": scenes_selected if scenes_selected is not None else prev.get("scenes_selected", []),
        "live_svgs_selected": live_svgs_selected if live_svgs_selected is not None else prev.get("live_svgs_selected", []),
        "error_detail": error_detail if error_detail is not None else prev.get("error_detail", ""),
        "steps": steps,
        "elapsed_sec": elapsed,
        "updated_at": now,
    }
    try:
        PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = PROGRESS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp.replace(PROGRESS_FILE)
    except Exception:
        pass

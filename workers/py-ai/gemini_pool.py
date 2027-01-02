"""Multi-Key Gemini API Pool with Automatic 429 Rotation & Zero Secret Leakage.

Stores keys strictly inside `.env.local` (`GEMINI_API_KEY` + `GEMINI_API_KEYS`).
NEVER returns raw keys to browser/UI/SQLite/logs — only masked hints & live status.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
from typing import Any, Callable, TypeVar

T = TypeVar("T")

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
ENV_PATH = REPO_ROOT / ".env.local"


def mask_key(k: str) -> str:
    clean = (k or "").strip()
    if not clean:
        return ""
    if len(clean) <= 10:
        return "••••••••"
    return f"{clean[:4]}...{clean[-4:]}"


def _read_env_dict() -> tuple[list[str], dict[str, str]]:
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    vals: dict[str, str] = {}
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        vals[k.strip()] = v.strip().strip('"').strip("'")
    return lines, vals


def _write_env_updates(updates: dict[str, str]) -> None:
    lines, _ = _read_env_dict()
    seen: set[str] = set()
    new_lines: list[str] = []
    for line in lines:
        s = line.strip()
        if "=" in s and not s.startswith("#"):
            k = s.split("=", 1)[0].strip()
            if k in updates:
                new_lines.append(f"{k}={updates[k]}")
                seen.add(k)
                continue
        new_lines.append(line)
    for k, v in updates.items():
        if k not in seen:
            new_lines.append(f"{k}={v}")
    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    try:
        os.chmod(ENV_PATH, 0o600)
    except OSError:
        pass
    for k, v in updates.items():
        os.environ[k] = v


def get_keys() -> list[str]:
    """Returns deduplicated ordered list of all configured Gemini API keys."""
    _, vals = _read_env_dict()
    raw_items: list[str] = []
    primary = vals.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY", "")
    if primary.strip():
        raw_items.append(primary.strip())
    pool = vals.get("GEMINI_API_KEYS") or os.environ.get("GEMINI_API_KEYS", "")
    for part in pool.replace("\n", ",").split(","):
        p = part.strip()
        if p:
            raw_items.append(p)
    seen: set[str] = set()
    out: list[str] = []
    for item in raw_items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def list_redacted() -> dict[str, Any]:
    keys = get_keys()
    return {
        "ok": True,
        "count": len(keys),
        "keys": [
            {"index": i, "hint": mask_key(k), "primary": i == 0}
            for i, k in enumerate(keys)
        ],
    }


def add_key(new_key: str) -> dict[str, Any]:
    clean = (new_key or "").strip()
    if len(clean) < 16:
        raise ValueError("Invalid Gemini API key (too short).")
    keys = get_keys()
    if clean not in keys:
        keys.append(clean)
    _write_env_updates({
        "GEMINI_API_KEY": keys[0],
        "GEMINI_API_KEYS": ",".join(keys),
    })
    return list_redacted()


def remove_key(index: int) -> dict[str, Any]:
    keys = get_keys()
    if index < 0 or index >= len(keys):
        raise IndexError(f"Key index {index} out of range (count={len(keys)})")
    keys.pop(index)
    _write_env_updates({
        "GEMINI_API_KEY": keys[0] if keys else "",
        "GEMINI_API_KEYS": ",".join(keys),
    })
    return list_redacted()


def test_keys() -> dict[str, Any]:
    """Tests each configured Gemini API key (text + TTS quota hint) with zero raw secret leakage."""
    from google import genai

    keys = get_keys()
    results = []
    for i, k in enumerate(keys):
        item: dict[str, Any] = {"index": i, "hint": mask_key(k), "primary": i == 0}
        try:
            client = genai.Client(api_key=k, http_options={"api_version": "v1beta"})
            # Quick free ping for TTS model availability
            client.models.generate_content(
                model="gemini-3.8-flash-lite-tts",
                contents="সালাম",
                config={
                    "response_modalities": ["AUDIO"],
                    "speech_config": {"voice_config": {"prebuilt_voice_config": {"voice_name": "Charon"}}},
                },
            )
            item["tts_status"] = "ready"
            item["status"] = "ok"
        except Exception as exc:
            msg = str(exc)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                item["tts_status"] = "quota_429"
                item["status"] = "quota_429"
            elif "400" in msg or "403" in msg or "API_KEY_INVALID" in msg:
                item["tts_status"] = "invalid_key"
                item["status"] = "invalid"
            else:
                item["tts_status"] = "error"
                item["status"] = "error"
            item["note"] = msg.replace(k, "[REDACTED]")[:140]
        results.append(item)
    return {"ok": True, "count": len(results), "results": results}


def run_with_rotation(fn: Callable[[str], T], label: str = "gemini") -> T:
    """Executes `fn(api_key)` rotating automatically across all keys on 429/503/quota errors."""
    keys = get_keys()
    if not keys:
        raise RuntimeError("No GEMINI_API_KEY configured in .env.local")
    last_exc: Exception | None = None
    for idx, key in enumerate(keys):
        try:
            return fn(key)
        except Exception as exc:
            last_exc = exc
            msg = str(exc)
            if any(x in msg for x in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "quota")):
                print(f"[gemini-pool] {label}: key #{idx+1} ({mask_key(key)}) hit quota/limit — rotating…", flush=True)
                continue
            raise
    assert last_exc is not None
    raise last_exc


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    ap_add = sub.add_parser("add")
    ap_add.add_argument("--key", required=True)
    ap_rm = sub.add_parser("remove")
    ap_rm.add_argument("--index", type=int, required=True)
    sub.add_parser("test")
    args = ap.parse_args()
    if args.cmd == "list":
        out = list_redacted()
    elif args.cmd == "add":
        out = add_key(args.key)
    elif args.cmd == "remove":
        out = remove_key(args.index)
    else:
        out = test_keys()
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()

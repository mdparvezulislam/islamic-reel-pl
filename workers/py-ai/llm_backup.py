#!/usr/bin/env python3
"""Optional Free Cloud LLM Backup Adapter: Groq -> OpenRouter (`:free`).

Zero extra dependencies (Python stdlib `urllib.request` only).
Reads keys strictly from `.env.local` (or process env):
  - `GROQ_API_KEY` (optional, default model list: `GROQ_MODEL` or `openai/gpt-oss-120b`, `qwen/qwen3.8-27b`)
  - `OPENROUTER_API_KEY` (optional, default model: `OPENROUTER_MODEL` or `openrouter/free`)

Guarantees:
  - 100% silent no-op when neither key is configured (never blocks or alters primary Gemini flow).
  - Automatic secret redaction in every log message & error string.
  - Strict timeout & graceful fallback (Groq 429/timeout/error -> OpenRouter -> returns None).
  - Never replaces SQLite-locked Hadith text (`arabic_text`, `hadith_number`, `grade`, `grade_source`).
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import urllib.error
import urllib.request
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
ENV_PATH = REPO_ROOT / ".env.local"

GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

DEFAULT_GROQ_MODELS = ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b")
DEFAULT_OPENROUTER_MODEL = "openrouter/free"


def mask_key(key: str) -> str:
    clean = (key or "").strip()
    if not clean:
        return ""
    if len(clean) <= 10:
        return "••••••••"
    return f"{clean[:4]}...{clean[-4:]}"


def _read_env_dict() -> dict[str, str]:
    vals: dict[str, str] = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def _get_setting(name: str, default: str = "") -> str:
    file_vals = _read_env_dict()
    val = os.environ.get(name) or file_vals.get(name) or default
    return val.strip()


def _redact(text: str, secret: str) -> str:
    if not secret or len(secret) < 6:
        return text
    return text.replace(secret, "[REDACTED]")


def strip_code_fence(text: str) -> str:
    t = (text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.IGNORECASE).strip()
    return t


def parse_json_payload(raw_text: str) -> Any:
    """Parses JSON strictly after removing optional markdown code fences or stray prose."""
    cleaned = strip_code_fence(raw_text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Extract outermost JSON array or object if the free model added a brief preamble
        first_obj = cleaned.find("{")
        first_arr = cleaned.find("[")
        if first_arr != -1 and (first_obj == -1 or first_arr < first_obj):
            last_arr = cleaned.rfind("]")
            if last_arr > first_arr:
                return json.loads(cleaned[first_arr : last_arr + 1])
        if first_obj != -1:
            last_obj = cleaned.rfind("}")
            if last_obj > first_obj:
                return json.loads(cleaned[first_obj : last_obj + 1])
        raise


def has_any_key() -> bool:
    return bool(_get_setting("GROQ_API_KEY") or _get_setting("OPENROUTER_API_KEY"))


def get_status() -> dict[str, Any]:
    groq_key = _get_setting("GROQ_API_KEY")
    or_key = _get_setting("OPENROUTER_API_KEY")
    groq_model = _get_setting("GROQ_MODEL", DEFAULT_GROQ_MODELS[0])
    or_model = _get_setting("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL)
    return {
        "ok": True,
        "groq": {
            "configured": bool(groq_key),
            "hint": mask_key(groq_key),
            "model": groq_model,
        },
        "openrouter": {
            "configured": bool(or_key),
            "hint": mask_key(or_key),
            "model": or_model,
        },
    }


def _post_chat_completion(
    endpoint: str,
    api_key: str,
    model: str,
    prompt: str,
    system_prompt: str,
    json_mode: bool = True,
    extra_headers: dict[str, str] | None = None,
    timeout_sec: float = 30.0,
) -> str:
    body: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "HadithMotionStudio/0.1 (local-backup)",
    }
    if extra_headers:
        headers.update(extra_headers)

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="ignore")[:240]
        except Exception:
            pass
        raise RuntimeError(f"HTTP {exc.code}: {_redact(err_body, api_key)}") from None
    except Exception as exc:
        raise RuntimeError(_redact(str(exc), api_key)) from None

    choices = payload.get("choices") or []
    if not choices:
        raise RuntimeError("Empty choices in backup LLM response")
    content = str((choices[0].get("message") or {}).get("content") or "").strip()
    if not content:
        raise RuntimeError("Empty message content in backup LLM response")
    return content


def _call_groq_json(prompt: str, label: str, timeout_sec: float) -> Any | None:
    api_key = _get_setting("GROQ_API_KEY")
    if not api_key:
        return None
    override = _get_setting("GROQ_MODEL")
    models = (override,) if override else DEFAULT_GROQ_MODELS
    system_prompt = (
        "You are a careful, dignified Bangladeshi Bangla Islamic editorial assistant. "
        "Return ONLY valid JSON matching the user's schema with zero fabricated facts or emojis. "
        'If the requested output is a JSON array and object mode is active, wrap it as {"beats": [...]}.'
    )
    for model in models:
        for use_json_mode in (True, False):
            try:
                raw = _post_chat_completion(
                    GROQ_ENDPOINT,
                    api_key,
                    model,
                    prompt,
                    system_prompt,
                    json_mode=use_json_mode,
                    timeout_sec=timeout_sec,
                )
                parsed = parse_json_payload(raw)
                print(f"[llm-backup] {label}: served by Groq ({model})", flush=True)
                return parsed
            except Exception as exc:
                msg = _redact(str(exc), api_key)
                # Retry without response_format only if model rejected json_object mode
                if use_json_mode and ("response_format" in msg or "json_validate_failed" in msg or "400" in msg):
                    continue
                print(f"[llm-backup] {label}: Groq ({model}) skipped — {msg[:140]}", flush=True)
                break
    return None


def _call_openrouter_json(prompt: str, label: str, timeout_sec: float) -> Any | None:
    api_key = _get_setting("OPENROUTER_API_KEY")
    if not api_key:
        return None
    model = _get_setting("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL)
    system_prompt = (
        "You are a careful, dignified Bangladeshi Bangla Islamic editorial assistant. "
        "Return ONLY valid JSON matching the user's schema with zero fabricated facts or emojis. "
        'If the requested output is a JSON array and object mode is active, wrap it as {"beats": [...]}.'
    )
    extra_headers = {
        "HTTP-Referer": "https://islamic-reel-pl.local",
        "X-Title": "Hadith Motion Studio",
    }
    for use_json_mode in (True, False):
        try:
            raw = _post_chat_completion(
                OPENROUTER_ENDPOINT,
                api_key,
                model,
                prompt,
                system_prompt,
                json_mode=use_json_mode,
                extra_headers=extra_headers,
                timeout_sec=timeout_sec,
            )
            parsed = parse_json_payload(raw)
            print(f"[llm-backup] {label}: served by OpenRouter ({model})", flush=True)
            return parsed
        except Exception as exc:
            msg = _redact(str(exc), api_key)
            if use_json_mode and ("response_format" in msg or "400" in msg or "not supported" in msg.lower()):
                continue
            print(f"[llm-backup] {label}: OpenRouter ({model}) skipped — {msg[:140]}", flush=True)
            break
    return None


def generate_json(prompt: str, label: str = "backup", timeout_sec: float = 30.0) -> Any | None:
    """Tries Groq first, then OpenRouter (`:free`). Returns parsed JSON or None silently."""
    if not has_any_key():
        return None
    res = _call_groq_json(prompt, label, timeout_sec)
    if res is not None:
        return res
    return _call_openrouter_json(prompt, label, timeout_sec)


def test_configured_providers() -> dict[str, Any]:
    """Quick connectivity check for configured Groq & OpenRouter keys (zero secret leakage)."""
    out: dict[str, Any] = {"ok": True, "providers": {}}
    ping_prompt = 'Return strictly valid JSON: {"status":"ok"}'

    groq_key = _get_setting("GROQ_API_KEY")
    if groq_key:
        res = _call_groq_json(ping_prompt, "ping", timeout_sec=15.0)
        out["providers"]["groq"] = {
            "configured": True,
            "hint": mask_key(groq_key),
            "status": "ok" if isinstance(res, dict) else "failed",
        }
    else:
        out["providers"]["groq"] = {"configured": False, "status": "not_configured"}

    or_key = _get_setting("OPENROUTER_API_KEY")
    if or_key:
        res = _call_openrouter_json(ping_prompt, "ping", timeout_sec=15.0)
        out["providers"]["openrouter"] = {
            "configured": True,
            "hint": mask_key(or_key),
            "status": "ok" if isinstance(res, dict) else "failed",
        }
    else:
        out["providers"]["openrouter"] = {"configured": False, "status": "not_configured"}

    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Groq + OpenRouter free backup LLM adapter")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("test")
    args = ap.parse_args()
    out = get_status() if args.cmd == "status" else test_configured_providers()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

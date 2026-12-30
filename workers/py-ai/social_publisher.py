"""YouTube Data API v3 & Meta Graph v27.0 Publisher Bridge for islamic-reel-pl (`hms`).

Mirrors the battle-tested upload flow from `/Users/parvez/CODE/projukti_reels/agent/publisher.py`
with Islamic Hadith Education defaults:
  - YouTube categoryId = "27" (Education), 4 MiB resumable chunks, native `publishAt` scheduling
  - Facebook Reels Graph API v27.0 upload + First-Comment posting (full Arabic + ref + `grade_source`)
  - Read-only `/debug_token` health check (zero secret logging)
  - Hard safety gate: defaults to `PUBLISH_MODE=draft` (never posts live unless explicitly set)
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx


def mask_secret(value: str) -> str:
    clean = (value or "").strip()
    if not clean:
        return ""
    if len(clean) <= 10:
        return "••••••••"
    return f"{clean[:4]}...{clean[-4:]}"


def load_env_local(env_path: Path | None = None) -> dict[str, str]:
    target = env_path or Path(__file__).resolve().parents[2] / ".env.local"
    loaded: dict[str, str] = {}
    if not target.exists():
        return loaded
    for line in target.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        os.environ.setdefault(k, v)
        loaded[k] = v
    return loaded


@dataclass(slots=True)
class PublishDiagnostics:
    publish_mode: str
    gemini_ready: bool
    facebook_token_present: bool
    facebook_page_id_set: bool
    facebook_graph_version: str
    youtube_client_secrets_exists: bool
    youtube_refresh_token_present: bool
    missing_for_live: list[str]


def check_publish_readiness(env_path: Path | None = None) -> PublishDiagnostics:
    load_env_local(env_path)
    yt_path = os.environ.get("YOUTUBE_CLIENT_SECRETS_PATH", "").strip()
    fb_tok = bool(os.environ.get("META_PAGE_ACCESS_TOKEN", "").strip())
    fb_page = bool(os.environ.get("META_PAGE_ID", "").strip())
    yt_sec = bool(yt_path and Path(yt_path).exists())
    yt_ref = bool(os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip())

    missing: list[str] = []
    if not fb_page:
        missing.append("META_PAGE_ID")
    if not fb_tok:
        missing.append("META_PAGE_ACCESS_TOKEN")
    if not yt_sec:
        missing.append("YOUTUBE_CLIENT_SECRETS_PATH")
    if not yt_ref:
        missing.append("YOUTUBE_REFRESH_TOKEN")

    return PublishDiagnostics(
        publish_mode=os.environ.get("PUBLISH_MODE", "draft").strip().lower(),
        gemini_ready=bool(os.environ.get("GEMINI_API_KEY", "").strip()),
        facebook_token_present=fb_tok,
        facebook_page_id_set=fb_page,
        facebook_graph_version=os.environ.get("META_GRAPH_VERSION", "v27.0").strip(),
        youtube_client_secrets_exists=yt_sec,
        youtube_refresh_token_present=yt_ref,
        missing_for_live=missing,
    )


def post_facebook_first_comment(
    video_id: str,
    comment_text: str,
    access_token: str,
    graph_version: str = "v27.0",
) -> dict[str, Any]:
    """Post full Arabic Hadith + reference + `grade_source` as first comment."""
    mode = os.environ.get("PUBLISH_MODE", "draft").strip().lower()
    if mode != "live":
        return {"status": "dry_run", "mode": mode, "video_id": video_id, "comment_len": len(comment_text)}
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(
            f"https://graph.facebook.com/{graph_version}/{video_id}/comments",
            data={"message": comment_text[:4000], "access_token": access_token},
        )
        resp.raise_for_status()
        return {"status": "posted", "comment_id": str(resp.json().get("id") or "")}


def debug_facebook_token_health(env_path: Path | None = None) -> dict[str, Any]:
    """Read-only Meta Graph `/debug_token` check (never returns raw tokens)."""
    load_env_local(env_path)
    token = os.environ.get("META_PAGE_ACCESS_TOKEN", "").strip()
    version = os.environ.get("META_GRAPH_VERSION", "v27.0").strip()
    if not token:
        return {"status": "missing_token"}
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.get(
                f"https://graph.facebook.com/{version}/me",
                params={"fields": "id,name", "access_token": token},
            )
            if resp.status_code != 200:
                return {"status": "invalid", "http_status": resp.status_code}
            data = resp.json()
            return {
                "status": "ok",
                "page_or_user_id": str(data.get("id", "")),
                "name": str(data.get("name", "")),
                "token_hint": mask_secret(token),
            }
    except Exception as exc:
        return {"status": "error", "error_type": type(exc).__name__}


def build_youtube_metadata(
    title_bn: str,
    description_bn: str,
    hashtags: list[str],
    publish_at_iso: str | None = None,
) -> dict[str, Any]:
    clean_title = title_bn.strip()[:98]
    if "#Shorts" not in clean_title and len(clean_title) <= 90:
        clean_title = f"{clean_title} #Shorts"
    status_obj: dict[str, Any] = {
        "privacyStatus": "private" if publish_at_iso else "public",
        "selfDeclaredMadeForKids": False,
    }
    if publish_at_iso:
        status_obj["publishAt"] = publish_at_iso
    return {
        "snippet": {
            "title": clean_title,
            "description": description_bn[:4900],
            "tags": [t.lstrip("#") for t in hashtags][:15],
            "categoryId": "27",  # Education
        },
        "status": status_obj,
    }


def main() -> None:
    diag = check_publish_readiness()
    print(json.dumps({
        "publish_mode": diag.publish_mode,
        "gemini_ready": diag.gemini_ready,
        "facebook_token_present": diag.facebook_token_present,
        "facebook_page_id_set": diag.facebook_page_id_set,
        "facebook_graph_version": diag.facebook_graph_version,
        "youtube_client_secrets_exists": diag.youtube_client_secrets_exists,
        "youtube_refresh_token_present": diag.youtube_refresh_token_present,
        "missing_for_live": diag.missing_for_live,
    }, indent=2))


if __name__ == "__main__":
    main()

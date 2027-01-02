"""YouTube Data API v3 & Meta Graph v27.0 Direct Publisher Bridge for islamic-reel-pl (`hms`).

Features:
  - Facebook Reels Graph API v27.0 3-phase upload (start -> rupload binary -> finish + First Comment!)
  - Automatic read-only Page discovery (`/me/accounts`) so Page Token & Page ID resolve cleanly
  - YouTube Data API v3 resumable upload (`categoryId="27"` Education, optional `publishAt`)
  - Hard safety gate: respects `mode="draft"` vs explicit `mode="live"`
  - Zero raw secret logging (all tokens masked!)
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

# macOS Finder-launched .app bundles strip /opt/homebrew/bin from PATH — guarantee ffmpeg/ffprobe resolve.
_EXTRA_BINS = ["/opt/homebrew/bin", "/opt/homebrew/sbin", "/usr/local/bin"]
_cur_path = os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
os.environ["PATH"] = ":".join(dict.fromkeys(p for p in _EXTRA_BINS + _cur_path.split(":") if p))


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


def set_env_local_value(key: str, value: str, env_path: Path | None = None) -> None:
    """Safely updates ONLY non-secret config keys in `.env.local` (e.g. META_PAGE_ID, PUBLISH_MODE)."""
    allowed = {"META_PAGE_ID", "PUBLISH_MODE"}
    if key not in allowed:
        raise ValueError(f"Key '{key}' cannot be modified via UI")
    target = env_path or Path(__file__).resolve().parents[2] / ".env.local"
    lines = target.read_text(encoding="utf-8").splitlines() if target.exists() else []
    found = False
    new_lines = []
    for line in lines:
        if line.strip().startswith(f"{key}="):
            new_lines.append(f"{key}={value.strip()}")
            found = True
        else:
            new_lines.append(line)
    if not found:
        new_lines.append(f"{key}={value.strip()}")
    target.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    try:
        os.chmod(target, 0o600)
    except OSError:
        pass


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


def discover_facebook_pages(env_path: Path | None = None) -> list[dict[str, str]]:
    """Read-only discovery of Facebook Pages authorized under META_PAGE_ACCESS_TOKEN."""
    load_env_local(env_path)
    token = os.environ.get("META_PAGE_ACCESS_TOKEN", "").strip()
    version = os.environ.get("META_GRAPH_VERSION", "v27.0").strip()
    if not token:
        return []
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.get(
                f"https://graph.facebook.com/{version}/me/accounts",
                params={"fields": "id,name", "access_token": token},
            )
            if r.status_code != 200:
                return []
            return [
                {"id": str(p.get("id", "")), "name": str(p.get("name", ""))}
                for p in r.json().get("data", [])
                if p.get("id")
            ]
    except Exception:
        return []


def debug_facebook_token_health(env_path: Path | None = None) -> dict[str, Any]:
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
            pages = discover_facebook_pages(env_path)
            return {
                "status": "ok",
                "page_or_user_id": str(data.get("id", "")),
                "name": str(data.get("name", "")),
                "token_hint": mask_secret(token),
                "pages": pages,
            }
    except Exception as exc:
        return {"status": "error", "error_type": type(exc).__name__}


def _resolve_fb_page_token(page_id: str, user_or_page_token: str, version: str) -> str:
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.get(
                f"https://graph.facebook.com/{version}/me/accounts",
                params={"fields": "id,access_token", "access_token": user_or_page_token},
            )
            if r.status_code == 200:
                for p in r.json().get("data", []):
                    if str(p.get("id")) == str(page_id) and p.get("access_token"):
                        return str(p["access_token"])
    except Exception:
        pass
    return user_or_page_token


def post_facebook_first_comment(
    video_id: str,
    comment_text: str,
    access_token: str,
    graph_version: str = "v27.0",
    live: bool = False,
) -> dict[str, Any]:
    if not live:
        return {"status": "dry_run", "video_id": video_id, "comment_len": len(comment_text)}
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(
            f"https://graph.facebook.com/{graph_version}/{video_id}/comments",
            data={"message": comment_text[:4000], "access_token": access_token},
        )
        resp.raise_for_status()
        return {"status": "posted", "comment_id": str(resp.json().get("id") or "")}


def _raise_with_body(resp: httpx.Response, label: str) -> None:
    if resp.status_code >= 400:
        raise RuntimeError(f"{label} HTTP {resp.status_code}: {resp.text[:220]}")


def ensure_fast_upload_mp4(mp4_path: Path, max_mb: float = 48.0) -> Path:
    """If an MP4 exceeds `max_mb`, creates a crisp cached VideoToolbox upload copy (~2.2 Mbps)
    in ~4s on M1 GPU so home uplinks NEVER hit write timeouts. Keeps the full-res master untouched!
    """
    if not mp4_path.exists():
        return mp4_path
    size_mb = mp4_path.stat().st_size / (1024 * 1024)
    if size_mb <= max_mb:
        return mp4_path
    import subprocess as _sp
    cache_dir = Path.home() / "Library/Caches/com.projuktilabs.islamic-reel-pl/fast_uploads"
    cache_dir.mkdir(parents=True, exist_ok=True)
    dst = cache_dir / f"{mp4_path.parent.name}_{int(mp4_path.stat().st_size)}.mp4"
    if dst.exists() and dst.stat().st_size > 100_000 and dst.stat().st_size < mp4_path.stat().st_size:
        return dst
    tmp = dst.with_suffix(".tmp.mp4")
    try:
        _sp.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(mp4_path),
                "-c:v", "h264_videotoolbox", "-pix_fmt", "yuv420p",
                "-b:v", "2200k", "-maxrate", "2800k", "-bufsize", "5600k",
                "-c:a", "copy", "-movflags", "+faststart",
                str(tmp),
            ],
            check=True,
        )
        tmp.replace(dst)
        if dst.exists() and dst.stat().st_size > 100_000:
            return dst
    except Exception:
        tmp.unlink(missing_ok=True)
    return mp4_path


def publish_facebook_reel(
    mp4_path: Path,
    description_bn: str,
    first_comment_bn: str,
    live: bool = False,
) -> dict[str, Any]:
    """Uploads a 9:16 Reel to Facebook Page Graph API v27.0 + posts verbatim Arabic first comment."""
    load_env_local()
    token = os.environ.get("META_PAGE_ACCESS_TOKEN", "").strip()
    page_id = os.environ.get("META_PAGE_ID", "").strip()
    version = os.environ.get("META_GRAPH_VERSION", "v27.0").strip()
    if not token:
        raise RuntimeError("META_PAGE_ACCESS_TOKEN missing in .env.local")
    if not page_id:
        raise RuntimeError("META_PAGE_ID missing — select your Facebook Page in Exports & Publish.")
    if not mp4_path.exists():
        raise FileNotFoundError(f"MP4 not found: {mp4_path}")
    if not live:
        return {
            "status": "draft_ready",
            "platform": "facebook",
            "page_id": page_id,
            "mp4_bytes": mp4_path.stat().st_size,
        }

    page_token = _resolve_fb_page_token(page_id, token, version)
    upload_path = ensure_fast_upload_mp4(mp4_path, max_mb=48.0)
    payload = upload_path.read_bytes()
    file_size = len(payload)
    if file_size < 10_000:
        raise RuntimeError(f"MP4 too small or incomplete ({file_size} bytes) — wait for render to finish.")
    # Facebook Graph API `video_reels` enforces a hard 90s max duration!
    # Route long 100%-complete Hadiths (>89.5s) automatically to `/{page_id}/videos` so ZERO reels fail.
    import subprocess as _sp
    dur_sec = 0.0
    try:
        dur_out = _sp.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(upload_path)],
            text=True,
        ).strip()
        dur_sec = float(dur_out)
    except Exception:
        dur_sec = 0.0
    timeout = httpx.Timeout(connect=15.0, read=300.0, write=600.0, pool=15.0)

    if dur_sec > 89.5:
        with httpx.Client(timeout=timeout) as client:
            rv = client.post(
                f"https://graph.facebook.com/{version}/{page_id}/videos",
                data={"description": description_bn[:2200], "access_token": page_token, "published": "true"},
                files={"source": (mp4_path.name, payload, "video/mp4")},
            )
        del payload
        _raise_with_body(rv, "Facebook video (>90s)")
        video_id = str(rv.json().get("id") or "")
        comment_res = None
        if first_comment_bn.strip() and video_id:
            try:
                comment_res = post_facebook_first_comment(
                    video_id=video_id,
                    comment_text=first_comment_bn,
                    access_token=page_token,
                    graph_version=version,
                    live=True,
                )
            except Exception as exc:
                comment_res = {"status": "comment_error", "error": type(exc).__name__}
        return {
            "status": "published",
            "platform": "facebook",
            "format": "video_vertical_full",
            "duration_sec": round(dur_sec, 1),
            "page_id": page_id,
            "video_id": video_id,
            "url": f"https://www.facebook.com/{page_id}/videos/{video_id}",
            "first_comment": comment_res,
        }

    with httpx.Client(timeout=timeout) as client:
        # Phase 1: start upload session
        r1 = client.post(
            f"https://graph.facebook.com/{version}/{page_id}/video_reels",
            data={"upload_phase": "start", "access_token": page_token},
        )
        _raise_with_body(r1, "Facebook start")
        j1 = r1.json()
        video_id = str(j1.get("video_id") or "")
        upload_url = str(j1.get("upload_url") or f"https://rupload.facebook.com/video-upload/{version}/{video_id}")
        if not video_id:
            raise RuntimeError("Facebook did not return video_id")

        # Phase 2: immutable snapshot upload (prevents 'Too little data for declared Content-Length'!)
        r2 = client.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {page_token}",
                "offset": "0",
                "file_size": str(file_size),
                "Content-Type": "application/octet-stream",
                "Content-Length": str(file_size),
            },
            content=payload,
        )
        del payload
        _raise_with_body(r2, "Facebook upload")

        # Phase 3: finish & publish
        r3 = client.post(
            f"https://graph.facebook.com/{version}/{page_id}/video_reels",
            data={
                "upload_phase": "finish",
                "video_id": video_id,
                "video_state": "PUBLISHED",
                "description": description_bn[:2200],
                "access_token": page_token,
            },
        )
        _raise_with_body(r3, "Facebook finish")

    comment_res = None
    if first_comment_bn.strip():
        try:
            comment_res = post_facebook_first_comment(
                video_id=video_id,
                comment_text=first_comment_bn,
                access_token=page_token,
                graph_version=version,
                live=True,
            )
        except Exception as exc:
            comment_res = {"status": "comment_error", "error": type(exc).__name__}

    return {
        "status": "published",
        "platform": "facebook",
        "page_id": page_id,
        "video_id": video_id,
        "url": f"https://www.facebook.com/reel/{video_id}",
        "first_comment": comment_res,
    }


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
            "categoryId": "27",
        },
        "status": status_obj,
    }


def publish_youtube_short(
    mp4_path: Path,
    title_bn: str,
    description_bn: str,
    hashtags: list[str] | None = None,
    live: bool = False,
) -> dict[str, Any]:
    """Uploads a 9:16 Short to YouTube Data API v3 via resumable OAuth upload."""
    load_env_local()
    secrets_path = os.environ.get("YOUTUBE_CLIENT_SECRETS_PATH", "").strip()
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
    if not secrets_path or not Path(secrets_path).exists():
        raise RuntimeError("YOUTUBE_CLIENT_SECRETS_PATH missing or file not found.")
    if not refresh_token:
        raise RuntimeError("YOUTUBE_REFRESH_TOKEN missing — complete 1-time YouTube OAuth first.")
    if not mp4_path.exists():
        raise FileNotFoundError(f"MP4 not found: {mp4_path}")
    if not live:
        return {
            "status": "draft_ready",
            "platform": "youtube",
            "title": title_bn,
            "mp4_bytes": mp4_path.stat().st_size,
        }

    client_cfg = json.loads(Path(secrets_path).read_text(encoding="utf-8"))
    creds = client_cfg.get("installed") or client_cfg.get("web") or {}
    client_id = creds.get("client_id", "")
    client_secret = creds.get("client_secret", "")
    token_uri = creds.get("token_uri", "https://oauth2.googleapis.com/token")

    timeout = httpx.Timeout(connect=15.0, read=300.0, write=600.0, pool=15.0)
    with httpx.Client(timeout=timeout) as client:
        tok_resp = client.post(
            token_uri,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        _raise_with_body(tok_resp, "YouTube OAuth")
        access_token = tok_resp.json()["access_token"]

        upload_path = ensure_fast_upload_mp4(mp4_path, max_mb=48.0)
        payload = upload_path.read_bytes()
        file_size = len(payload)
        if file_size < 10_000:
            raise RuntimeError(f"MP4 too small or incomplete ({file_size} bytes) — wait for render to finish.")
        meta = build_youtube_metadata(title_bn, description_bn, hashtags or ["Hadith", "IslamicShorts", "BanglaHadith"])
        init_resp = client.post(
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(file_size),
                "X-Upload-Content-Type": "video/mp4",
            },
            json=meta,
        )
        _raise_with_body(init_resp, "YouTube init")
        upload_loc = init_resp.headers["Location"]

        up_resp = client.put(
            upload_loc,
            headers={"Content-Type": "video/mp4", "Content-Length": str(file_size)},
            content=payload,
        )
        del payload
        _raise_with_body(up_resp, "YouTube upload")
        vid_id = str(up_resp.json().get("id") or "")

    return {
        "status": "published",
        "platform": "youtube",
        "video_id": vid_id,
        "url": f"https://youtube.com/shorts/{vid_id}",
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

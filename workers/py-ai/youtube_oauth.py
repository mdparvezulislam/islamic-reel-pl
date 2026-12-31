"""1-Click Local YouTube OAuth Refresh Helper for islamic-reel-pl (`hms`).

Uses the exact authorized redirect URI configured in client_secret.json
(`http://127.0.0.1:8000/api/auth/youtube/callback`), opens your browser for
1-time Google consent, verifies the YouTube channel, and saves the fresh
`YOUTUBE_REFRESH_TOKEN` directly into `.env.local` (never prints the token!).

Run:
    workers/py-ai/.venv/bin/python workers/py-ai/youtube_oauth.py
"""

from __future__ import annotations

import http.server
import json
import os
import pathlib
import secrets
import urllib.parse
import webbrowser

import httpx
import telegram_bridge

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def main() -> None:
    telegram_bridge.load_env_local()
    cs_path = pathlib.Path(
        os.environ.get(
            "YOUTUBE_CLIENT_SECRETS_PATH",
            "/Users/parvez/CODE/projukti_reels/client_secret.json",
        )
    )
    if not cs_path.exists():
        raise SystemExit(f"client_secret.json not found at {cs_path}")

    raw = json.loads(cs_path.read_text(encoding="utf-8"))
    cfg = raw.get("web") or raw.get("installed") or {}
    client_id = cfg["client_id"]
    client_secret = cfg["client_secret"]
    redirect_uri = (cfg.get("redirect_uris") or ["http://127.0.0.1:8000/api/auth/youtube/callback"])[0]
    parsed = urllib.parse.urlparse(redirect_uri)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 8000
    state = secrets.token_urlsafe(16)

    auth_url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
    )

    result: dict[str, str] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            u = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(u.query)
            if u.path != (parsed.path or "/api/auth/youtube/callback"):
                self.send_response(404)
                self.end_headers()
                return
            if qs.get("error"):
                result["error"] = qs["error"][0]
            elif qs.get("state", [""])[0] != state:
                result["error"] = "OAuth state mismatch"
            else:
                result["code"] = qs.get("code", [""])[0]

            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            body = (
                "<h2>YouTube connected! You can close this tab and return to Hadith Motion Studio.</h2>"
                if result.get("code")
                else f"<h2>OAuth failed: {result.get('error', 'unknown')}</h2>"
            )
            self.wfile.write(body.encode("utf-8"))

        def log_message(self, format: str, *args: object) -> None:  # silence stderr logs
            return

    print("Opening Google OAuth consent screen in your browser…")
    print(f"Waiting for callback on {redirect_uri}")
    webbrowser.open(auth_url)

    srv = http.server.HTTPServer((host, port), Handler)
    srv.handle_request()
    srv.server_close()

    if result.get("error") or not result.get("code"):
        raise SystemExit(f"OAuth failed: {result.get('error', 'no code received')}")

    with httpx.Client(timeout=20.0) as c:
        tok_r = c.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": result["code"],
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        tok_r.raise_for_status()
        tok = tok_r.json()
        refresh_tok = str(tok.get("refresh_token") or "").strip()
        if not refresh_tok:
            raise SystemExit("Google did not return a refresh_token — re-run and approve consent.")

        telegram_bridge.save_env_key_secure("YOUTUBE_CLIENT_SECRETS_PATH", str(cs_path))
        telegram_bridge.save_env_key_secure("YOUTUBE_REFRESH_TOKEN", refresh_tok)

        ch_r = c.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet", "mine": "true"},
            headers={"Authorization": f"Bearer {tok['access_token']}"},
        )
        title = ""
        if ch_r.status_code == 200:
            items = ch_r.json().get("items") or []
            if items:
                title = str((items[0].get("snippet") or {}).get("title") or "")
        print(json.dumps({"ok": True, "channel": title, "saved_to": ".env.local"}, ensure_ascii=False))


if __name__ == "__main__":
    main()

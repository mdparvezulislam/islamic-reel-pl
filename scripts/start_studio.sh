#!/usr/bin/env bash
# One-Click Start Launcher for Hadith Motion Studio (Web + Mac Desktop App + Ollama)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_INSTALLED="/Applications/Hadith Motion Studio.app"
APP_BUNDLE="$REPO_ROOT/apps/desktop/src-tauri/target/release/bundle/macos/Hadith Motion Studio.app"
WEB_LOG="/tmp/hms_web.log"
MAC_ONLY=0
if [[ "${1:-}" == "--mac-only" ]]; then
  MAC_ONLY=1
fi

echo "=== Starting Hadith Motion Studio ==="

# 1. Start Ollama daemon cleanly (0 MB idle until a model is called)
if command -v ollama >/dev/null 2>&1; then
  if ! pgrep -x ollama >/dev/null 2>&1; then
    nohup ollama serve >/tmp/ollama_hms.log 2>&1 &
    sleep 1
  fi
  echo "  [OK] Ollama ready (0 MB idle)"
fi

# 2. Clean stale Vite on port 1420 & start fresh Web Studio (skipped in --mac-only mode)
if [[ "$MAC_ONLY" -eq 0 ]]; then
  if lsof -nP -iTCP:1420 -sTCP:LISTEN >/dev/null 2>&1; then
    echo "  [OK] Web Studio already running on http://localhost:1420/"
  else
    cd "$REPO_ROOT"
    nohup pnpm dev >"$WEB_LOG" 2>&1 &
    for _ in $(seq 1 25); do
      if curl -sS -o /dev/null "http://localhost:1420/" 2>/dev/null; then
        break
      fi
      sleep 0.5
    done
    echo "  [OK] Web Studio started -> http://localhost:1420/ (log: $WEB_LOG)"
  fi
fi

# 3. Launch macOS Desktop App (prefer /Applications install)
if [[ -d "$APP_INSTALLED" ]]; then
  open "$APP_INSTALLED"
  echo "  [OK] Opened /Applications/Hadith Motion Studio.app"
elif [[ -d "$APP_BUNDLE" ]]; then
  open "$APP_BUNDLE"
  echo "  [OK] Opened release bundle Hadith Motion Studio.app"
else
  echo "  [WARN] Mac app bundle not found. Run: pnpm release:mac"
fi

# 4. Wait for Mac App embedded API (127.0.0.1:14210) — up to 20s for cold SQLite/tmutil init
READY=0
for _ in $(seq 1 40); do
  if curl -sS -o /dev/null "http://127.0.0.1:14210/api/vault/summary" 2>/dev/null; then
    echo "  [OK] Desktop Embedded API ready -> http://127.0.0.1:14210/"
    READY=1
    break
  fi
  sleep 0.5
done
if [[ "$READY" -eq 0 ]]; then
  echo "  [WARN] Desktop API :14210 did not respond within 20s — check app window."
fi

echo ""
echo "✅ Hadith Motion Studio is READY!"
if [[ "$MAC_ONLY" -eq 0 ]]; then
  echo "   • Web UI:      http://localhost:1420/"
fi
echo "   • Desktop App: Hadith Motion Studio.app (API :14210)"
echo "   • Stop all:    pnpm stop:all"

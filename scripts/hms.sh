#!/usr/bin/env bash
# ==============================================================================
# hms — Hadith Motion Studio Local CLI (doctor | bench | backup | exclude-cache)
# ==============================================================================
set -euo pipefail

APP_BUNDLE_ID="com.projuktilabs.islamic-reel-pl"
DATA_DIR="${ISLAMIC_REEL_DATA_DIR:-$HOME/Library/Application Support/$APP_BUNDLE_ID}"
CACHE_DIR="$HOME/Library/Caches/$APP_BUNDLE_ID"
DB_PATH="$DATA_DIR/vault/hadith_studio.db"

cmd="${1:-doctor}"

hms_doctor() {
  echo "=== hms doctor (Mac Mini M1 8GB Readiness Check) ==="
  echo "Arch: $(uname -m) | macOS: $(sw_vers -productVersion) | RAM: $(sysctl -n hw.memsize | awk '{printf "%.1f GB", $1/1073741824}')"
  echo "Data Dir : $DATA_DIR"
  echo "Cache Dir: $CACHE_DIR"
  echo ""

  for tool in brew rustc cargo node pnpm python3 uv ffmpeg ffprobe ollama tesseract ocrmypdf sqlite3 tmutil; do
    if command -v "$tool" >/dev/null 2>&1; then
      printf "  [OK]   %-12s %s\n" "$tool" "$(command -v "$tool")"
    else
      printf "  [MISS] %-12s (run scripts/setup-mac-m1.sh)\n" "$tool"
    fi
  done

  echo ""
  if ffmpeg -hide_banner -encoders 2>/dev/null | grep -q "h264_videotoolbox"; then
    echo "  [OK]   FFmpeg h264_videotoolbox encoder enabled"
  else
    echo "  [ERR]  FFmpeg h264_videotoolbox encoder missing"
  fi

  if tesseract --list-langs 2>/dev/null | grep -qx "ben" && tesseract --list-langs 2>/dev/null | grep -qx "ara"; then
    echo "  [OK]   Tesseract language packs: ben, ara"
  else
    echo "  [MISS] Tesseract ben/ara packs missing"
  fi

  if [[ -d "$CACHE_DIR" ]]; then
    if tmutil isexcluded "$CACHE_DIR" 2>/dev/null | grep -qi "Excluded"; then
      echo "  [OK]   Cache excluded from Time Machine"
    else
      echo "  [WARN] Cache not yet excluded from Time Machine (run: hms exclude-cache)"
    fi
  fi

  if [[ -f "$DB_PATH" ]]; then
    integrity="$(sqlite3 "$DB_PATH" "PRAGMA integrity_check;" 2>/dev/null || echo "error")"
    wal_mode="$(sqlite3 "$DB_PATH" "PRAGMA journal_mode;" 2>/dev/null || echo "unknown")"
    echo "  [OK]   SQLite Vault: journal_mode=${wal_mode}, integrity=${integrity}"
  else
    echo "  [INFO] SQLite Vault not initialized yet at $DB_PATH"
  fi

  REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  if [[ -f "$REPO_ROOT/workers/py-ai/uv.lock" ]]; then
    echo "  [OK]   Python uv.lock present"
  else
    echo "  [WARN] workers/py-ai/uv.lock missing (run: cd workers/py-ai && uv lock)"
  fi

  if [[ -x "$REPO_ROOT/workers/py-ai/.venv/bin/python" ]]; then
    "$REPO_ROOT/workers/py-ai/.venv/bin/python" -c "import google.genai, httpx, edge_tts, numpy, fitz; print('  [OK]   Python venv core imports OK (google-genai, httpx, edge-tts, numpy, pymupdf)')" 2>/dev/null || echo "  [WARN] Python venv missing one or more core packages"
  fi

  if [[ -f "$REPO_ROOT/.env.local" ]]; then
    perm="$(stat -f '%Lp' "$REPO_ROOT/.env.local" 2>/dev/null || echo 'unknown')"
    if [[ "$perm" == "600" ]]; then
      echo "  [OK]   .env.local permissions: 600"
    else
      echo "  [WARN] .env.local permissions are $perm (recommend: chmod 600 .env.local)"
    fi
  fi
}

hms_bench() {
  echo "=== hms bench (Mac Mini M1 Memory & Pressure Snapshot) ==="
  sysctl -n hw.memsize | awk '{printf "Total RAM: %.1f GB\n", $1/1073741824}'
  vm_stat | head -n 12
  echo ""
  echo "Go/No-Go Threshold (Spike 0D): Peak sequential heavy-job RSS <= 5.2 GB, zero swap thrashing."
  if command -v ollama >/dev/null 2>&1; then
    echo "--- Ollama running models (MUST be empty after keep_alive=0s) ---"
    ollama ps 2>/dev/null || echo "(Ollama daemon not running — 0 MB idle RAM)"
  fi
}

hms_backup() {
  mkdir -p "$DATA_DIR/vault/backups"
  local ts
  ts="$(date -u +%Y%m%dT%H%M%SZ)"
  local dest="$DATA_DIR/vault/backups/hadith_studio_${ts}.db"
  sqlite3 "$DB_PATH" "PRAGMA wal_checkpoint(TRUNCATE); VACUUM INTO '$dest';"
  local ok
  ok="$(sqlite3 "$dest" "PRAGMA integrity_check;")"
  echo "[OK] Online backup created: $dest (integrity_check=$ok)"
}

case "$cmd" in
  doctor) hms_doctor ;;
  bench) hms_bench ;;
  backup) hms_backup ;;
  exclude-cache)
    mkdir -p "$CACHE_DIR"
    tmutil addexclusion "$CACHE_DIR"
    tmutil isexcluded "$CACHE_DIR"
    ;;
  run-daily)
    shift
    COUNT=10
    while [[ $# -gt 0 ]]; do
      case "$1" in
        --count) COUNT="$2"; shift 2 ;;
        *) shift ;;
      esac
    done
    REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
    echo "=== hms run-daily (count=${COUNT}, Single Heavy-Job Mutex + Telegram Delivery) ==="
    exec "$REPO_ROOT/workers/py-ai/.venv/bin/python" "$REPO_ROOT/workers/py-ai/daily_automation.py" run --count "$COUNT"
    ;;
  *)
    echo "Usage: hms {doctor|bench|backup|exclude-cache|run-daily --count N}"
    exit 1
    ;;
esac

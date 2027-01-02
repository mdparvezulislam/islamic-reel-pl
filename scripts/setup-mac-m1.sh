#!/usr/bin/env bash
# ==============================================================================
# islamic-reel-pl (hms) — Idempotent Mac Mini M1 Setup Script
# ==============================================================================
# Uses macOS Application Support + Caches convention (excludes cache from
# Time Machine), installs missing deps, pulls qwen3:4b (NOT 10-15GB TTS/ASR).
# ==============================================================================
set -euo pipefail

APP_BUNDLE_ID="com.projuktilabs.islamic-reel-pl"
DATA_DIR="${ISLAMIC_REEL_DATA_DIR:-$HOME/Library/Application Support/$APP_BUNDLE_ID}"
CACHE_DIR="$HOME/Library/Caches/$APP_BUNDLE_ID"

echo "=== islamic-reel-pl (hms) Mac Mini M1 Setup ==="
echo "Data Dir : $DATA_DIR"
echo "Cache Dir: $CACHE_DIR (Time Machine excluded)"

mkdir -p \
  "$DATA_DIR/vault/books_pdf" \
  "$DATA_DIR/vault/projects" \
  "$DATA_DIR/vault/exports" \
  "$DATA_DIR/vault/outbox" \
  "$DATA_DIR/vault/approvals" \
  "$DATA_DIR/vault/backups" \
  "$DATA_DIR/artifacts" \
  "$DATA_DIR/library/models" \
  "$DATA_DIR/library/hdri" \
  "$DATA_DIR/library/glb" \
  "$DATA_DIR/library/ambience" \
  "$CACHE_DIR/previews" \
  "$CACHE_DIR/qa_sheets_full" \
  "$CACHE_DIR/voice_drafts" \
  "$CACHE_DIR/tmp_ocr"

if command -v tmutil >/dev/null 2>&1; then
  tmutil addexclusion "$CACHE_DIR" || true
  tmutil isexcluded "$CACHE_DIR" || true
fi

if ! command -v brew >/dev/null 2>&1; then
  echo "[ERR] Homebrew required. Install from https://brew.sh"
  exit 1
fi

for pair in "node:node" "pnpm:pnpm" "python@3.12:python3" "uv:uv" "ffmpeg:ffmpeg" "tesseract:tesseract" "tesseract-lang:tesseract" "ocrmypdf:ocrmypdf" "ollama:ollama"; do
  pkg="${pair%%:*}"
  bin="${pair##*:}"
  if ! command -v "$bin" >/dev/null 2>&1; then
    echo "[INFO] Installing $pkg..."
    brew install "$pkg"
  fi
done

if ! command -v cargo >/dev/null 2>&1; then
  if [[ -f "$HOME/.cargo/env" ]]; then
    # shellcheck disable=SC1090
    source "$HOME/.cargo/env"
  else
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain stable
    # shellcheck disable=SC1090
    source "$HOME/.cargo/env"
  fi
fi

# Sync JS & Python dependencies cleanly
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [[ -f "pnpm-lock.yaml" ]]; then
  echo "[INFO] Syncing Node workspace dependencies..."
  pnpm install --frozen-lockfile
fi

if [[ -d "workers/py-ai" ]]; then
  echo "[INFO] Syncing Python worker dependencies via uv..."
  (cd workers/py-ai && uv sync --frozen || uv sync)
fi

if [[ -f ".env.local" ]]; then
  chmod 600 .env.local
fi

pnpm codegen:types || true

# Run doctor check
bash "$(dirname "$0")/hms.sh" doctor

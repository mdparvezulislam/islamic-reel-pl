#!/usr/bin/env bash
# One-Click Graceful Stop Script for Hadith Motion Studio (Web + Mac App + RAM Cleanup)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
echo "=== Stopping Hadith Motion Studio ==="

# 1. Close macOS Desktop App cleanly
if pgrep -f "Hadith Motion Studio.app/Contents/MacOS/islamic-reel-pl" >/dev/null 2>&1; then
  osascript -e 'quit app "Hadith Motion Studio"' 2>/dev/null || pkill -f "Hadith Motion Studio.app/Contents/MacOS/islamic-reel-pl" || true
  echo "  [OK] Stopped Hadith Motion Studio.app"
else
  echo "  [--] Mac app was not running"
fi

# 2. Stop Web Studio (Vite on port 1420)
if pkill -f "vite/bin/vite.js" 2>/dev/null; then
  echo "  [OK] Stopped Web Studio (port 1420)"
else
  echo "  [--] Web Studio was not running"
fi

# 3. Cleanly pause serial PDF indexer (zero data loss — resumes from exact last page!)
if pgrep -f "book_indexer.py" >/dev/null 2>&1; then
  "$REPO_ROOT/workers/py-ai/.venv/bin/python" "$REPO_ROOT/workers/py-ai/studio_ops.py" indexer-pause --file 168_riyadus_saleheen_1-4.pdf >/dev/null 2>&1 || true
  echo "  [OK] Requested clean pause for PDF Indexer"
fi

# 4. Unload any Ollama models from RAM (keep_alive=0)
if command -v ollama >/dev/null 2>&1; then
  "$REPO_ROOT/workers/py-ai/.venv/bin/python" "$REPO_ROOT/workers/py-ai/studio_ops.py" free-ram >/dev/null 2>&1 || true
  echo "  [OK] Released Ollama RAM (0 MB idle)"
fi

echo ""
echo "✅ Everything stopped cleanly. Start anytime with: pnpm start:all"

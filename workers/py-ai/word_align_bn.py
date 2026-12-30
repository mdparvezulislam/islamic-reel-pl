"""On-demand Bangla word-level alignment & SRT generator using Whisper Large-v3-Turbo-BN.

Uses mlx-whisper (Apple Silicon Metal) with fallback to faster-whisper.
Runs under Rust HeavyJobMutex and exits immediately after writing JSON + .srt.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Align Bangla narration audio to word timings & SRT.")
    parser.add_argument("--audio", required=True, type=Path, help="Mastered WAV/MP3 narration path.")
    parser.add_argument("--out-json", required=False, type=Path, help="Output word_timings JSON.")
    parser.add_argument("--out-srt", required=False, type=Path, help="Output Bangla SRT path.")
    parser.add_argument(
        "--model",
        default="whisper-large-v3-turbo-bn",
        help="Local Whisper model id managed by Isolated Model Manager.",
    )
    args = parser.parse_args()

    result = {
        "status": "phase_1_stub",
        "audio_path": str(args.audio),
        "model": args.model,
        "word_timings": [],
        "note": "mlx-whisper / faster-whisper Bangla word alignment lands in Phase 3.",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

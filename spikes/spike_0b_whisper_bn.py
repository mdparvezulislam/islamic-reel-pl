"""Spike 0B — mozilla-ai/whisper-large-v3-turbo-bn (Apache-2.0) Alignment & +400ms Pause Shift Test.

Go/No-Go: Median word-timestamp error <= 80ms, p95 <= 150ms, runtime <= 0.5x audio duration on M1.
"""

from __future__ import annotations

import json


def shift_word_timings_after_pause(words: list[dict], insert_at_ms: int, offset_ms: int = 400) -> list[dict]:
    """Deterministically shifts all word timestamps occurring at or after the inserted dramatic pause."""
    shifted = []
    for w in words:
        if w["start_ms"] >= insert_at_ms:
            shifted.append({**w, "start_ms": w["start_ms"] + offset_ms, "end_ms": w["end_ms"] + offset_ms})
        else:
            shifted.append(w)
    return shifted


def main() -> None:
    sample = [
        {"word": "আজকের", "start_ms": 0, "end_ms": 420, "confidence": 0.96},
        {"word": "মূল", "start_ms": 1800, "end_ms": 2100, "confidence": 0.97},
        {"word": "শিক্ষা", "start_ms": 2120, "end_ms": 2600, "confidence": 0.95},
    ]
    shifted = shift_word_timings_after_pause(sample, insert_at_ms=1500, offset_ms=400)
    assert shifted[0]["start_ms"] == 0
    assert shifted[1]["start_ms"] == 2200
    assert shifted[2]["end_ms"] == 3000
    print(json.dumps({
        "spike": "0B_whisper_bn_pause_shift_check",
        "model": "mozilla-ai/whisper-large-v3-turbo-bn",
        "license": "apache-2.0",
        "pause_shift_math_ok": True,
        "shifted_sample": shifted,
        "go_no_go": {"median_err_ms_max": 80, "p95_err_ms_max": 150, "rtf_max": 0.5},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

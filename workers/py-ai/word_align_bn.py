"""On-demand Bangla word-level alignment & SRT generator using Whisper Large-v3-Turbo-BN.

Model: `mozilla-ai/whisper-large-v3-turbo-bn` (Apache-2.0 verified).
Backends:
  1. `mlx_whisper` (Apple Silicon Metal — preferred on M1 8GB)
  2. `transformers` (`openai/whisper` pipeline fallback)

Implements exact post-alignment dramatic pause shift (+400ms default) so Bangla/Arabic
subtitles NEVER drift after inserting pre-lesson silence, and emits schema-valid
`word_timings.schema.json` + clean `.srt` files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_WHISPER_MODEL = "mozilla-ai/whisper-large-v3-turbo-bn"
WHISPER_LICENSE = "apache-2.0"
DEFAULT_PAUSE_OFFSET_MS = 400


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def shift_word_timings_after_pause(
    words: list[dict[str, Any]],
    insert_at_ms: int,
    offset_ms: int = DEFAULT_PAUSE_OFFSET_MS,
) -> list[dict[str, Any]]:
    """Deterministically shift all word timestamps at or after `insert_at_ms` by `offset_ms`.

    Returns a new list without mutating the input records.
    """
    if insert_at_ms < 0:
        raise ValueError("insert_at_ms must be >= 0.")
    if offset_ms < 0:
        raise ValueError("offset_ms must be >= 0.")
    shifted: list[dict[str, Any]] = []
    for w in words:
        start_ms = int(w["start_ms"])
        end_ms = int(w["end_ms"])
        if start_ms >= insert_at_ms:
            shifted.append(
                {
                    **w,
                    "start_ms": start_ms + offset_ms,
                    "end_ms": end_ms + offset_ms,
                }
            )
        else:
            shifted.append(dict(w))
    return shifted


def _format_srt_timestamp(ms: int) -> str:
    clamped = max(0, int(ms))
    hours, rem = divmod(clamped, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def format_srt(
    words: list[dict[str, Any]],
    max_words_per_cue: int = 6,
    max_chars_per_cue: int = 42,
    max_duration_ms: int = 3500,
) -> str:
    """Group word-level timings into readable Bangla/Arabic `.srt` subtitle cues."""
    if not words:
        return ""

    cues: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    current_chars = 0

    for w in words:
        token = str(w["word"]).strip()
        if not token:
            continue
        added_chars = len(token) + (1 if current else 0)
        cue_duration = int(w["end_ms"]) - int(current[0]["start_ms"]) if current else 0

        if current and (
            len(current) >= max_words_per_cue
            or current_chars + added_chars > max_chars_per_cue
            or cue_duration > max_duration_ms
        ):
            cues.append(current)
            current = [w]
            current_chars = len(token)
        else:
            current.append(w)
            current_chars += added_chars

    if current:
        cues.append(current)

    blocks: list[str] = []
    for idx, cue in enumerate(cues, start=1):
        start_ts = _format_srt_timestamp(int(cue[0]["start_ms"]))
        end_ts = _format_srt_timestamp(int(cue[-1]["end_ms"]))
        text = " ".join(str(item["word"]).strip() for item in cue)
        blocks.append(f"{idx}\n{start_ts} --> {end_ts}\n{text}")
    return "\n\n".join(blocks) + "\n"


def build_word_timings_document(
    audio_sha256: str,
    words: list[dict[str, Any]],
    pause_shifts_applied: list[dict[str, Any]] | None = None,
    model_id: str = DEFAULT_WHISPER_MODEL,
) -> dict[str, Any]:
    """Assemble a manifest strictly matching `packages/shared-types/schemas/word_timings.schema.json`."""
    total_duration_ms = max((int(w["end_ms"]) for w in words), default=0)
    return {
        "schema_version": "1.0.0",
        "audio_sha256": audio_sha256,
        "whisper_model_id": model_id,
        "whisper_license": WHISPER_LICENSE,
        "language": "bn",
        "pause_shifts_applied": pause_shifts_applied or [],
        "words": words,
        "total_duration_ms": total_duration_ms,
    }


def _extract_words_from_mlx(audio_path: Path, model_id: str) -> list[dict[str, Any]]:
    import mlx_whisper  # type: ignore[import-not-found]

    result = mlx_whisper.transcribe(
        str(audio_path),
        path_or_hf_repo=model_id,
        language="bn",
        word_timestamps=True,
    )
    words: list[dict[str, Any]] = []
    for seg in result.get("segments", []):
        for w in seg.get("words", []):
            token = str(w.get("word", "")).strip()
            if not token:
                continue
            start_ms = max(0, int(round(float(w.get("start", 0.0)) * 1000)))
            end_ms = max(start_ms, int(round(float(w.get("end", 0.0)) * 1000)))
            conf = max(0.0, min(1.0, float(w.get("probability", 1.0))))
            words.append({"word": token, "start_ms": start_ms, "end_ms": end_ms, "confidence": round(conf, 4)})
    return words


def _extract_words_from_transformers(audio_path: Path, model_id: str) -> list[dict[str, Any]]:
    from transformers import pipeline  # type: ignore[import-not-found]

    asr = pipeline(
        "automatic-speech-recognition",
        model=model_id,
        return_timestamps="word",
        generate_kwargs={"language": "bn", "task": "transcribe"},
    )
    output = asr(str(audio_path))
    words: list[dict[str, Any]] = []
    for chunk in output.get("chunks", []):
        token = str(chunk.get("text", "")).strip()
        ts = chunk.get("timestamp") or (0.0, 0.0)
        start_s = float(ts[0] or 0.0)
        end_s = float(ts[1] if ts[1] is not None else start_s)
        if not token:
            continue
        start_ms = max(0, int(round(start_s * 1000)))
        end_ms = max(start_ms, int(round(end_s * 1000)))
        words.append({"word": token, "start_ms": start_ms, "end_ms": end_ms, "confidence": 1.0})
    return words


def align_audio(
    audio_path: Path,
    model_id: str = DEFAULT_WHISPER_MODEL,
    insert_pause_at_ms: int | None = None,
    pause_offset_ms: int = DEFAULT_PAUSE_OFFSET_MS,
    pause_reason: str = "pre_lesson_dramatic_pause",
) -> dict[str, Any]:
    """Run local Whisper-BN word alignment via MLX (preferred) or Transformers."""
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    errors: list[str] = []
    words: list[dict[str, Any]] | None = None
    backend = None

    for name, fn in (
        ("mlx_whisper", _extract_words_from_mlx),
        ("transformers", _extract_words_from_transformers),
    ):
        try:
            words = fn(audio_path, model_id)
            backend = name
            break
        except ImportError:
            errors.append(f"{name}: not installed")
        except Exception as exc:
            errors.append(f"{name}: {exc}")

    if words is None:
        raise RuntimeError(
            "No local Whisper alignment backend is available for "
            f"'{model_id}' ({WHISPER_LICENSE}). Tried: {'; '.join(errors)}. "
            "Install `mlx-whisper>=0.4.0` (Apple Silicon recommended) or `transformers` + `torch`."
        )

    shifts: list[dict[str, Any]] = []
    if insert_pause_at_ms is not None and pause_offset_ms > 0:
        words = shift_word_timings_after_pause(words, insert_at_ms=insert_pause_at_ms, offset_ms=pause_offset_ms)
        shifts.append(
            {
                "insert_at_ms": insert_pause_at_ms,
                "offset_ms": pause_offset_ms,
                "reason": pause_reason,
            }
        )

    doc = build_word_timings_document(
        audio_sha256=compute_sha256(audio_path),
        words=words,
        pause_shifts_applied=shifts,
        model_id=model_id,
    )
    return {"backend": backend, "word_timings": doc}


def main() -> int:
    parser = argparse.ArgumentParser(description="Align Bangla narration audio to word timings & SRT.")
    parser.add_argument("--audio", required=True, type=Path, help="Mastered WAV/MP3 narration path.")
    parser.add_argument("--out-json", required=False, type=Path, help="Output word_timings JSON.")
    parser.add_argument("--out-srt", required=False, type=Path, help="Output Bangla SRT path.")
    parser.add_argument(
        "--model",
        default=DEFAULT_WHISPER_MODEL,
        help="Local Whisper model id managed by Isolated Model Manager.",
    )
    parser.add_argument("--insert-pause-at-ms", type=int, default=None, help="Post-alignment pause insertion time.")
    parser.add_argument("--pause-offset-ms", type=int, default=DEFAULT_PAUSE_OFFSET_MS, help="Pause duration (ms).")
    parser.add_argument(
        "--pause-reason",
        default="pre_lesson_dramatic_pause",
        choices=["pre_lesson_dramatic_pause", "paragraph_break"],
    )
    args = parser.parse_args()

    try:
        res = align_audio(
            audio_path=args.audio,
            model_id=args.model,
            insert_pause_at_ms=args.insert_pause_at_ms,
            pause_offset_ms=args.pause_offset_ms,
            pause_reason=args.pause_reason,
        )
        doc = res["word_timings"]
    except RuntimeError as exc:
        err = {"status": "missing_dependency", "model": args.model, "error": str(exc)}
        print(json.dumps(err, ensure_ascii=False, indent=2))
        return 2
    except FileNotFoundError as exc:
        err = {"status": "not_found", "error": str(exc)}
        print(json.dumps(err, ensure_ascii=False, indent=2))
        return 1

    text_json = json.dumps(doc, ensure_ascii=False, indent=2)
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(text_json, encoding="utf-8")
    else:
        print(text_json)

    if args.out_srt:
        args.out_srt.parent.mkdir(parents=True, exist_ok=True)
        args.out_srt.write_text(format_srt(doc["words"]), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

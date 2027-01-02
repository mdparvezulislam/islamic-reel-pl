#!/usr/bin/env python3
"""Independent QA Probe, 16-Frame Contact Sheet & 10-Category Critique Validator (`hms`).

Zero extra RAM overhead (uses local `ffprobe` / `ffmpeg` only):
  1. Probes video/audio streams (resolution, codec, duration, fps).
  2. Measures integrated loudness (LUFS) and true peak (dBTP) via FFmpeg `ebur128`
     against target `-14.0 LUFS` (±1.0 LU) and `≤ -1.0 dBTP`.
  3. Generates a crisp 4×4 (16-frame) labeled contact sheet PNG for visual side-by-side
     review against `styles/ISLAMIC_3D_STYLE_BIBLE.md`.
  4. Validates an `independent_critique` JSON payload matching
     `packages/shared-types/schemas/qa_report.schema.json` (v1.1.0):
       - All 10 required categories present (`0..10`)
       - Mandatory non-empty `visual_evidence` per category
       - Forbids `10/10` without concrete `frame_refs` + substantive evidence
       - Blocks publish (non-zero exit) when any category scores `< 8.0`
"""

from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import re
import subprocess
import sys
from typing import Any

# macOS Finder-launched .app bundles strip /opt/homebrew/bin from PATH — guarantee ffmpeg/ffprobe resolve.
_EXTRA_BINS = ["/opt/homebrew/bin", "/opt/homebrew/sbin", "/usr/local/bin"]
_cur_path = os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
os.environ["PATH"] = ":".join(dict.fromkeys(p for p in _EXTRA_BINS + _cur_path.split(":") if p))

REQUIRED_CATEGORIES: tuple[str, ...] = (
    "visual_fidelity",
    "lighting_atmosphere",
    "bangla_arabic_typography",
    "camera_composition",
    "motion_timing",
    "vfx_particles",
    "pacing_retention",
    "hadith_clarity_grounding",
    "islamic_ethics_compliance",
    "reference_badge_grade_source",
)

ETHICS_CRITICAL_CATEGORIES: frozenset[str] = frozenset(
    {
        "hadith_clarity_grounding",
        "islamic_ethics_compliance",
        "reference_badge_grade_source",
    }
)


def probe_media(video_path: pathlib.Path) -> dict[str, Any]:
    """Extracts structured stream metadata via `ffprobe`."""
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    streams = data.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = data.get("format") or {}

    fps = 0.0
    if v_stream and v_stream.get("avg_frame_rate"):
        num, _, den = str(v_stream["avg_frame_rate"]).partition("/")
        try:
            fps = round(float(num) / float(den or 1), 3) if float(den or 1) else 0.0
        except (ValueError, ZeroDivisionError):
            fps = 0.0

    return {
        "duration_sec": round(float(fmt.get("duration") or 0.0), 3),
        "size_bytes": int(fmt.get("size") or 0),
        "has_video": v_stream is not None,
        "video_codec": v_stream.get("codec_name") if v_stream else None,
        "width": int(v_stream.get("width") or 0) if v_stream else 0,
        "height": int(v_stream.get("height") or 0) if v_stream else 0,
        "fps": fps,
        "has_audio": a_stream is not None,
        "audio_codec": a_stream.get("codec_name") if a_stream else None,
        "sample_rate": int(a_stream.get("sample_rate") or 0) if a_stream else 0,
    }


def parse_ebur128_summary(stderr_text: str) -> dict[str, float | None]:
    """Parses FFmpeg `ebur128=peak=true` summary lines for integrated LUFS & true peak."""
    lufs_match = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", stderr_text)
    tp_match = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", stderr_text)
    return {
        "integrated_lufs": float(lufs_match[-1]) if lufs_match else None,
        "true_peak_dbtp": float(tp_match[-1]) if tp_match else None,
    }


def measure_loudness(video_path: pathlib.Path) -> dict[str, float | None]:
    """Runs FFmpeg `ebur128=peak=true` over the media audio stream."""
    proc = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(video_path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    return parse_ebur128_summary(proc.stderr)


def build_contact_sheet(
    video_path: pathlib.Path,
    out_sheet: pathlib.Path,
    duration_sec: float,
    cols: int = 4,
    rows: int = 4,
    tile_width: int = 270,
) -> pathlib.Path:
    """Renders an evenly sampled `cols×rows` contact sheet PNG using pure FFmpeg."""
    total_frames = max(1, cols * rows)
    safe_dur = max(0.5, duration_sec)
    sample_fps = total_frames / safe_dur
    out_sheet.parent.mkdir(parents=True, exist_ok=True)
    vf = (
        f"fps={sample_fps:.6f},"
        f"scale={tile_width}:-2:flags=lanczos,"
        f"tile={cols}x{rows}:padding=6:margin=6:color=#0B0E14"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-vf",
            vf,
            str(out_sheet),
        ],
        check=True,
    )
    return out_sheet


def validate_loudness_targets(
    integrated_lufs: float | None,
    true_peak_dbtp: float | None,
    target_lufs: float = -14.0,
    lufs_tolerance: float = 1.0,
    max_true_peak_dbtp: float = -1.0,
) -> list[str]:
    """Returns human-readable failure messages if loudness falls outside spec."""
    failures: list[str] = []
    if integrated_lufs is None or not math.isfinite(integrated_lufs):
        failures.append("Missing integrated LUFS measurement from audio stream.")
    elif abs(integrated_lufs - target_lufs) > lufs_tolerance:
        failures.append(
            f"Loudness {integrated_lufs:.2f} LUFS outside {target_lufs:.1f} ± {lufs_tolerance:.1f} LU."
        )
    if true_peak_dbtp is None or not math.isfinite(true_peak_dbtp):
        failures.append("Missing true peak (dBTP) measurement from audio stream.")
    elif true_peak_dbtp > max_true_peak_dbtp:
        failures.append(
            f"True peak {true_peak_dbtp:.2f} dBTP exceeds max {max_true_peak_dbtp:.1f} dBTP."
        )
    return failures


def validate_independent_critique(
    critique: dict[str, Any],
    pass_threshold: float = 8.0,
) -> dict[str, Any]:
    """Validates a 10-category `independent_critique` object against schema & rules."""
    errors: list[str] = []
    blocking: list[str] = []

    if not isinstance(critique, dict):
        return {
            "valid": False,
            "passed": False,
            "verdict": "BLOCKED",
            "errors": ["Critique payload must be a JSON object."],
            "blocking_categories": list(REQUIRED_CATEGORIES),
            "min_category_score": 0.0,
            "average_score": 0.0,
        }

    for field in ("critic_agent_id", "contact_sheet_path", "style_bible_path", "reviewed_at"):
        if not str(critique.get(field) or "").strip():
            errors.append(f"Missing required field '{field}'.")

    scores_map = critique.get("scores")
    if not isinstance(scores_map, dict):
        errors.append("Missing 'scores' object with all 10 critique categories.")
        return {
            "valid": False,
            "passed": False,
            "verdict": "BLOCKED",
            "errors": errors,
            "blocking_categories": list(REQUIRED_CATEGORIES),
            "min_category_score": 0.0,
            "average_score": 0.0,
        }

    extra_keys = sorted(set(scores_map.keys()) - set(REQUIRED_CATEGORIES))
    if extra_keys:
        errors.append(f"Unexpected critique categories: {', '.join(extra_keys)}.")

    numeric_scores: list[float] = []
    for cat in REQUIRED_CATEGORIES:
        entry = scores_map.get(cat)
        if not isinstance(entry, dict):
            errors.append(f"Missing critique category '{cat}'.")
            blocking.append(cat)
            continue

        raw_score = entry.get("score")
        if not isinstance(raw_score, (int, float)) or isinstance(raw_score, bool):
            errors.append(f"Category '{cat}' score must be a number between 0 and 10.")
            blocking.append(cat)
            continue
        score = float(raw_score)
        if score < 0.0 or score > 10.0:
            errors.append(f"Category '{cat}' score {score} out of range [0, 10].")
            blocking.append(cat)
            continue

        evidence = str(entry.get("visual_evidence") or "").strip()
        if not evidence:
            errors.append(f"Category '{cat}' requires non-empty 'visual_evidence'.")
            blocking.append(cat)

        frame_refs = entry.get("frame_refs") or []
        if score >= 10.0 and (not isinstance(frame_refs, list) or len(frame_refs) == 0 or len(evidence) < 12):
            errors.append(
                f"Category '{cat}' cannot self-award 10/10 without frame_refs and concrete visual_evidence."
            )
            blocking.append(cat)

        if score < pass_threshold and cat not in blocking:
            blocking.append(cat)

        numeric_scores.append(score)

    min_score = round(min(numeric_scores), 2) if numeric_scores else 0.0
    avg_score = round(sum(numeric_scores) / len(numeric_scores), 2) if numeric_scores else 0.0

    if any(cat in ETHICS_CRITICAL_CATEGORIES for cat in blocking):
        verdict = "BLOCKED"
    elif blocking or errors:
        verdict = "NEEDS_FIX"
    else:
        verdict = "PASS"

    return {
        "valid": len(errors) == 0,
        "passed": verdict == "PASS",
        "verdict": verdict,
        "pass_threshold": pass_threshold,
        "min_category_score": min_score,
        "average_score": avg_score,
        "blocking_categories": blocking,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="hms QA probe, contact sheet & critique validator")
    parser.add_argument("--video", type=pathlib.Path, help="Rendered MP4 to probe & measure")
    parser.add_argument("--out-sheet", type=pathlib.Path, help="Output 4x4 contact sheet PNG path")
    parser.add_argument("--json-out", type=pathlib.Path, help="Optional JSON output report path")
    parser.add_argument("--target-lufs", type=float, default=-14.0)
    parser.add_argument("--lufs-tolerance", type=float, default=1.0)
    parser.add_argument("--max-true-peak", type=float, default=-1.0)
    parser.add_argument(
        "--validate-critique",
        type=pathlib.Path,
        help="Validate an independent_critique JSON file against the 10-category <8/10 block rule",
    )
    parser.add_argument("--pass-threshold", type=float, default=8.0)
    args = parser.parse_args(argv)

    if not args.video and not args.validate_critique:
        parser.error("Provide --video and/or --validate-critique.")

    report: dict[str, Any] = {}
    exit_code = 0

    if args.video:
        if not args.video.exists():
            print(f"[ERROR] Video not found: {args.video}", file=sys.stderr)
            return 2
        probe = probe_media(args.video)
        loudness = measure_loudness(args.video) if probe["has_audio"] else {
            "integrated_lufs": None,
            "true_peak_dbtp": None,
        }
        failures = []
        if not probe["has_video"]:
            failures.append("Missing video stream.")
        if probe["has_audio"]:
            failures.extend(
                validate_loudness_targets(
                    loudness["integrated_lufs"],
                    loudness["true_peak_dbtp"],
                    target_lufs=args.target_lufs,
                    lufs_tolerance=args.lufs_tolerance,
                    max_true_peak_dbtp=args.max_true_peak,
                )
            )
        else:
            failures.append("Missing audio stream.")

        sheet_path = None
        if args.out_sheet:
            sheet_path = str(build_contact_sheet(args.video, args.out_sheet, probe["duration_sec"]))

        report["media"] = probe
        report["loudness"] = loudness
        report["contact_sheet_path"] = sheet_path
        report["media_failures"] = failures
        if failures:
            exit_code = 1

    if args.validate_critique:
        critique_data = json.loads(args.validate_critique.read_text(encoding="utf-8"))
        # Accept either full QaReport JSON or standalone independent_critique object
        payload = critique_data.get("independent_critique", critique_data)
        result = validate_independent_critique(payload, pass_threshold=args.pass_threshold)
        report["critique_validation"] = result
        if not result["passed"]:
            exit_code = 1

    output_json = json.dumps(report, ensure_ascii=False, indent=2)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(output_json, encoding="utf-8")
    print(output_json)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

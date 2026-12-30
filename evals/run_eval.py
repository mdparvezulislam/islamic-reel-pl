"""20-Hadith Golden Set Evaluation Harness (`evals/run_eval.py`).

Measures concrete Go/No-Go metrics without vibes:
  - `ocr_cer` / `ocr_wer` (Go/No-Go: CER <= 0.03)
  - `script_grounding_pct` (Target: 100.0% — zero fabricated numbers/grades/facts)
  - `tts_whisper_roundtrip_wer` (Go/No-Go: <= 0.12)
  - `word_timestamp_median_ms` / `word_timestamp_p95_ms` (Go/No-Go: <= 80ms / <= 150ms)
  - `peak_ram_mb` (Go/No-Go: <= 5200 MB on M1 8 GB)
  - `render_determinism_matched` (2 runs, identical SHA-256)

Outputs both structured JSON and Markdown reports.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Allow importing script_writer.verify_script_grounding directly.
_PY_AI_DIR = Path(__file__).resolve().parents[1] / "workers" / "py-ai"
if str(_PY_AI_DIR) not in sys.path:
    sys.path.insert(0, str(_PY_AI_DIR))

from script_writer import verify_script_grounding  # noqa: E402

GO_NO_GO_THRESHOLDS: dict[str, float | bool] = {
    "ocr_cer_max": 0.03,
    "script_grounding_pct_min": 100.0,
    "tts_whisper_roundtrip_wer_max": 0.12,
    "word_timestamp_median_ms_max": 80.0,
    "word_timestamp_p95_ms_max": 150.0,
    "peak_ram_mb_max": 5200.0,
    "determinism_matched": True,
}

_SHA256_HEX_RE = re.compile(r"^[a-f0-9]{64}$")


def _levenshtein_distance(seq_a: list[Any] | str, seq_b: list[Any] | str) -> int:
    len_a, len_b = len(seq_a), len(seq_b)
    if len_a == 0:
        return len_b
    if len_b == 0:
        return len_a
    prev = list(range(len_b + 1))
    for i, a_item in enumerate(seq_a, start=1):
        curr = [i] + [0] * len_b
        for j, b_item in enumerate(seq_b, start=1):
            cost = 0 if a_item == b_item else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[len_b]


def _normalize_for_eval(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def compute_cer(reference: str, hypothesis: str) -> float:
    """Compute Character Error Rate (edit distance / len(reference))."""
    ref = _normalize_for_eval(reference)
    hyp = _normalize_for_eval(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    return round(_levenshtein_distance(ref, hyp) / len(ref), 6)


def compute_wer(reference: str, hypothesis: str) -> float:
    """Compute Word Error Rate (word edit distance / len(reference_words))."""
    ref_words = [w for w in _normalize_for_eval(reference).split(" ") if w]
    hyp_words = [w for w in _normalize_for_eval(hypothesis).split(" ") if w]
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    return round(_levenshtein_distance(ref_words, hyp_words) / len(ref_words), 6)


def _percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (pct / 100.0) * (len(sorted_values) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return sorted_values[lo]
    weight = rank - lo
    return sorted_values[lo] * (1.0 - weight) + sorted_values[hi] * weight


def compute_timestamp_errors_ms(
    reference_words: list[dict[str, Any]],
    predicted_words: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute median & p95 absolute word start/end boundary errors in milliseconds."""
    n = min(len(reference_words), len(predicted_words))
    errors_ms: list[float] = []
    for i in range(n):
        ref = reference_words[i]
        pred = predicted_words[i]
        start_err = abs(float(pred["start_ms"]) - float(ref["start_ms"]))
        end_err = abs(float(pred["end_ms"]) - float(ref["end_ms"]))
        errors_ms.append(round(max(start_err, end_err), 2))

    sorted_errs = sorted(errors_ms)
    return {
        "matched_count": n,
        "total_reference_count": len(reference_words),
        "total_predicted_count": len(predicted_words),
        "median_ms": round(_percentile(sorted_errs, 50.0), 2),
        "p95_ms": round(_percentile(sorted_errs, 95.0), 2),
        "mean_ms": round(sum(sorted_errs) / len(sorted_errs), 2) if sorted_errs else 0.0,
        "max_ms": round(max(sorted_errs), 2) if sorted_errs else 0.0,
        "errors_ms": errors_ms,
    }


def check_determinism_hash(hash_run_a: str, hash_run_b: str) -> dict[str, Any]:
    """Verify two render frame SHA-256 hashes are valid hex digests and byte-identical."""
    a = (hash_run_a or "").strip().lower()
    b = (hash_run_b or "").strip().lower()
    valid_a = bool(_SHA256_HEX_RE.match(a))
    valid_b = bool(_SHA256_HEX_RE.match(b))
    matched = valid_a and valid_b and (a == b)
    return {
        "hash_run_a": a,
        "hash_run_b": b,
        "valid_sha256": valid_a and valid_b,
        "matched": matched,
    }


def evaluate_dataset(dataset: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a Golden Set JSON payload and return structured metrics + Go/No-Go status."""
    items = dataset.get("items", [])
    item_reports: list[dict[str, Any]] = []

    ocr_cers: list[float] = []
    ocr_wers: list[float] = []
    grounding_scores: list[float] = []
    tts_wers: list[float] = []
    all_ts_errors: list[float] = []
    peak_rams: list[float] = []
    determinism_checks: list[bool] = []

    for item in items:
        item_id = item.get("id", "unknown")
        rep: dict[str, Any] = {"id": item_id, "source_mode": item.get("source_mode", "unknown")}

        if item.get("ocr_reference") and item.get("ocr_hypothesis") is not None:
            cer = compute_cer(item["ocr_reference"], item["ocr_hypothesis"])
            wer = compute_wer(item["ocr_reference"], item["ocr_hypothesis"])
            ocr_cers.append(cer)
            ocr_wers.append(wer)
            rep["ocr_cer"] = cer
            rep["ocr_wer"] = wer

        if item.get("hadith") and item.get("generated_script"):
            g = verify_script_grounding(item["hadith"], item["generated_script"])
            grounding_scores.append(g["grounding_pct"])
            rep["script_grounding"] = g

        if item.get("tts_reference") and item.get("whisper_transcript") is not None:
            w = compute_wer(item["tts_reference"], item["whisper_transcript"])
            tts_wers.append(w)
            rep["tts_whisper_roundtrip_wer"] = w

        if item.get("reference_words") and item.get("predicted_words"):
            ts = compute_timestamp_errors_ms(item["reference_words"], item["predicted_words"])
            all_ts_errors.extend(ts["errors_ms"])
            rep["timestamp_errors"] = ts

        if item.get("peak_ram_mb") is not None:
            ram = float(item["peak_ram_mb"])
            peak_rams.append(ram)
            rep["peak_ram_mb"] = ram

        if item.get("render_hash_run_a") and item.get("render_hash_run_b"):
            det = check_determinism_hash(item["render_hash_run_a"], item["render_hash_run_b"])
            determinism_checks.append(det["matched"])
            rep["determinism"] = det

        item_reports.append(rep)

    sorted_ts = sorted(all_ts_errors)
    summary: dict[str, Any] = {
        "ocr_cer_mean": round(sum(ocr_cers) / len(ocr_cers), 6) if ocr_cers else None,
        "ocr_wer_mean": round(sum(ocr_wers) / len(ocr_wers), 6) if ocr_wers else None,
        "script_grounding_pct_mean": round(sum(grounding_scores) / len(grounding_scores), 2)
        if grounding_scores
        else None,
        "tts_whisper_roundtrip_wer_mean": round(sum(tts_wers) / len(tts_wers), 6) if tts_wers else None,
        "word_timestamp_median_ms": round(_percentile(sorted_ts, 50.0), 2) if sorted_ts else None,
        "word_timestamp_p95_ms": round(_percentile(sorted_ts, 95.0), 2) if sorted_ts else None,
        "peak_ram_mb_max": round(max(peak_rams), 2) if peak_rams else None,
        "render_determinism_matched": all(determinism_checks) if determinism_checks else None,
    }

    checks: dict[str, bool | None] = {
        "ocr_cer": (summary["ocr_cer_mean"] <= GO_NO_GO_THRESHOLDS["ocr_cer_max"])
        if summary["ocr_cer_mean"] is not None
        else None,
        "script_grounding": (
            summary["script_grounding_pct_mean"] >= GO_NO_GO_THRESHOLDS["script_grounding_pct_min"]
        )
        if summary["script_grounding_pct_mean"] is not None
        else None,
        "tts_whisper_roundtrip_wer": (
            summary["tts_whisper_roundtrip_wer_mean"] <= GO_NO_GO_THRESHOLDS["tts_whisper_roundtrip_wer_max"]
        )
        if summary["tts_whisper_roundtrip_wer_mean"] is not None
        else None,
        "word_timestamp_median_ms": (
            summary["word_timestamp_median_ms"] <= GO_NO_GO_THRESHOLDS["word_timestamp_median_ms_max"]
        )
        if summary["word_timestamp_median_ms"] is not None
        else None,
        "word_timestamp_p95_ms": (
            summary["word_timestamp_p95_ms"] <= GO_NO_GO_THRESHOLDS["word_timestamp_p95_ms_max"]
        )
        if summary["word_timestamp_p95_ms"] is not None
        else None,
        "peak_ram_mb": (summary["peak_ram_mb_max"] <= GO_NO_GO_THRESHOLDS["peak_ram_mb_max"])
        if summary["peak_ram_mb_max"] is not None
        else None,
        "render_determinism": summary["render_determinism_matched"],
    }

    evaluated_checks = [v for v in checks.values() if v is not None]
    overall_status = (
        "INCOMPLETE" if not evaluated_checks else ("PASS" if all(evaluated_checks) else "FAIL")
    )

    return {
        "dataset_name": dataset.get("dataset_name", "golden_set"),
        "is_template": bool(dataset.get("is_template", False)),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "items_evaluated": len(items),
        "thresholds": GO_NO_GO_THRESHOLDS,
        "summary": summary,
        "checks": checks,
        "overall_status": overall_status,
        "items": item_reports,
    }


def render_markdown_report(report: dict[str, Any]) -> str:
    """Format an eval report dictionary as a crisp Markdown summary."""
    s = report["summary"]
    c = report["checks"]
    t = report["thresholds"]

    def _fmt(val: Any, suffix: str = "") -> str:
        return "N/A (not measured)" if val is None else f"{val}{suffix}"

    def _status(flag: bool | None) -> str:
        if flag is None:
            return "SKIP"
        return "PASS" if flag else "FAIL"

    banner = (
        "\n> **NOTE:** Input is a template fixture — replace with real 20-Hadith Golden Set measurements before Go/No-Go sign-off.\n"
        if report.get("is_template")
        else ""
    )
    lines = [
        f"# Evaluation Report — {report['dataset_name']}",
        banner,
        f"- **Generated At:** `{report['generated_at']}`",
        f"- **Items Evaluated:** `{report['items_evaluated']}`",
        f"- **Overall Status:** **`{report['overall_status']}`**",
        "",
        "| Metric | Measured | Threshold | Status |",
        "|---|---|---|---|",
        f"| OCR CER (mean) | {_fmt(s['ocr_cer_mean'])} | <= {t['ocr_cer_max']} | {_status(c['ocr_cer'])} |",
        f"| OCR WER (mean) | {_fmt(s['ocr_wer_mean'])} | informational | — |",
        f"| Script Grounding % | {_fmt(s['script_grounding_pct_mean'], '%')} | == {t['script_grounding_pct_min']}% | {_status(c['script_grounding'])} |",
        f"| TTS→Whisper WER | {_fmt(s['tts_whisper_roundtrip_wer_mean'])} | <= {t['tts_whisper_roundtrip_wer_max']} | {_status(c['tts_whisper_roundtrip_wer'])} |",
        f"| Timestamp Error Median | {_fmt(s['word_timestamp_median_ms'], ' ms')} | <= {t['word_timestamp_median_ms_max']} ms | {_status(c['word_timestamp_median_ms'])} |",
        f"| Timestamp Error p95 | {_fmt(s['word_timestamp_p95_ms'], ' ms')} | <= {t['word_timestamp_p95_ms_max']} ms | {_status(c['word_timestamp_p95_ms'])} |",
        f"| Peak RAM (max) | {_fmt(s['peak_ram_mb_max'], ' MB')} | <= {t['peak_ram_mb_max']} MB | {_status(c['peak_ram_mb'])} |",
        f"| Render Determinism SHA-256 | {_fmt(s['render_determinism_matched'])} | True | {_status(c['render_determinism'])} |",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 20-Hadith Golden Set evaluation harness.")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).with_name("sample_golden_template.json"),
        help="Path to Golden Set eval input JSON.",
    )
    parser.add_argument("--out-json", type=Path, required=False, help="Optional JSON report path.")
    parser.add_argument("--out-md", type=Path, required=False, help="Optional Markdown report path.")
    args = parser.parse_args()

    dataset = json.loads(args.input.read_text(encoding="utf-8"))
    report = evaluate_dataset(dataset)
    md = render_markdown_report(report)

    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(md, encoding="utf-8")
    if not args.out_json and not args.out_md:
        print(md)
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["overall_status"] in ("PASS", "INCOMPLETE") else 1


if __name__ == "__main__":
    sys.exit(main())

# 20-Hadith Golden Evaluation Set (`evals/golden_set/`)

> **Rule:** Never claim "quality looks good" without numbers measured against these 20 real Bangla-Arabic Hadiths.

## Composition (20 Real Hadiths)
- **8 Unicode Bangla+Arabic PDF pages** (clean digital text)
- **6 Scanned PDF pages** (requires `Tesseract ben+ara` + Gemini Vision verification)
- **6 Bijoy (SutonnyMJ) legacy encoded PDF pages** (tests Bijoy→Unicode conjunct preservation)

## Required Metrics per Eval Run
1. `ocr_cer` / `ocr_wer` (Go/No-Go: CER ≤ 3% clean scan)
2. `script_grounding_pct` (Target: **100%** — zero fabricated numbers/grades/facts)
3. `tts_whisper_roundtrip_wer` (Go/No-Go: ≤ 12%)
4. `word_timestamp_median_ms` / `word_timestamp_p95_ms` (Go/No-Go: ≤ 80ms / ≤ 150ms)
5. `peak_ram_mb` per stage on Mac Mini M1 8 GB (Go/No-Go: ≤ 5,200 MB)
6. `render_determinism_matched` (2 runs with identical `seed`, byte-identical frame SHA-256)

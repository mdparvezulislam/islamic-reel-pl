"""On-demand PDF & OCR Hadith Extractor entrypoint (Phase 2 implementation target).

Spawned by Tauri Rust core strictly inside HeavyJobMutex, emits JSON stdout,
cleans Tier-1 temporary OCR images immediately, and exits (0 MB idle RAM).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def detect_pdf_mode(pdf_path: Path) -> str:
    """Stub classifier: returns 'text_unicode' | 'scanned' | 'mixed_bijoy'."""
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    return "text_unicode"


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract authentic Hadith entries from PDF.")
    parser.add_argument("--pdf", required=True, type=Path, help="Path to source Hadith PDF in Vault.")
    parser.add_argument("--pages", default="1-5", help="Page range (1-indexed), e.g. 1-5.")
    parser.add_argument("--out", required=False, type=Path, help="Optional JSON output path.")
    args = parser.parse_args()

    payload = {
        "status": "phase_1_stub",
        "source_pdf_file": args.pdf.name,
        "pages": args.pages,
        "detected_mode": detect_pdf_mode(args.pdf),
        "records": [],
        "note": "Full PyMuPDF + OCRmyPDF/Tesseract(ben+ara) + Gemini Vision verification lands in Phase 2.",
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

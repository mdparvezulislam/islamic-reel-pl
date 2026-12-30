"""On-demand multi-page PDF & OCR Hadith Extractor.

Uses PyMuPDF (fitz) when installed (reports clear install guidance otherwise),
classifies each page as 'text_unicode' | 'scanned' | 'mixed_bijoy', hooks into
OCRmyPDF / Tesseract ('ben+ara') for scanned pages, converts legacy Bijoy text
to Unicode Bangla, enforces strict source_pdf_file + source_pdf_page traceability,
detects Hadith numbers (Bangla & Arabic-Indic digits), and deletes Tier-1 temp
OCR images immediately on completion (0 MB idle RAM).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

try:
    from .bijoy_to_unicode import bijoy_to_unicode, looks_like_bijoy
except ImportError:
    from bijoy_to_unicode import bijoy_to_unicode, looks_like_bijoy

PageMode = Literal["text_unicode", "scanned", "mixed_bijoy"]

BANGLA_TO_ASCII = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
ARABIC_INDIC_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# Regex detecting Hadith numbers in Bangla, Arabic-Indic, or ASCII digits.
HADITH_NUMBER_RE = re.compile(
    r"(?:হাদিস|হাদীস|হাদিস\s*নং|হাদীস\s*নং|হাদিস\s*নম্বর|হাদীস\s*নম্বর|নং|حديث|رقم|Hadith)\s*[:\-–—.]?\s*([০-৯٠-٩0-9]+(?:\s*[/\-]\s*[০-৯٠-٩0-9]+)?)",
    re.IGNORECASE,
)

# Standalone bracketed or leading Bangla/Arabic-Indic Hadith number pattern.
LEADING_NUM_RE = re.compile(r"(?:^|\n)\s*[\[\(]?([০-৯٠-٩0-9]{1,5})[\]\).।]\s+", re.MULTILINE)


@dataclass(slots=True)
class ExtractedHadithCandidate:
    source_pdf_file: str
    source_pdf_page: int
    page_mode: PageMode
    hadith_number: str | None
    hadith_number_ascii: str | None
    raw_text: str
    ocr_engine: str | None = None
    needs_human_verification: bool = True


def normalize_digits_ascii(value: str) -> str:
    """Convert Bangla (০-৯) and Arabic-Indic (٠-٩) digits to ASCII (0-9)."""
    return value.translate(BANGLA_TO_ASCII).translate(ARABIC_INDIC_TO_ASCII)


def extract_hadith_numbers(text: str) -> list[dict[str, str]]:
    """Detect Hadith numbers (Bangla, Arabic-Indic, or ASCII) from extracted page text."""
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    for match in HADITH_NUMBER_RE.finditer(text):
        raw_num = match.group(1).strip()
        ascii_num = normalize_digits_ascii(raw_num).replace(" ", "")
        if ascii_num and ascii_num not in seen:
            seen.add(ascii_num)
            found.append({"raw": raw_num, "ascii": ascii_num, "match": match.group(0).strip()})
    if not found:
        for match in LEADING_NUM_RE.finditer(text):
            raw_num = match.group(1).strip()
            ascii_num = normalize_digits_ascii(raw_num)
            if ascii_num not in seen:
                seen.add(ascii_num)
                found.append({"raw": raw_num, "ascii": ascii_num, "match": match.group(0).strip()})
    return found


def classify_page_mode(text: str, image_count: int = 0, font_names: list[str] | None = None) -> PageMode:
    """Classify a single PDF page as 'text_unicode', 'scanned', or 'mixed_bijoy'.

    Args:
        text: Extracted raw text layer from the page.
        image_count: Number of embedded raster images on the page.
        font_names: Optional list of font family names used on the page.
    """
    stripped = (text or "").strip()
    fonts_lower = " ".join(font_names or []).lower()
    has_bijoy_font = any(
        token in fonts_lower for token in ("sutonny", "bijoy", "sulekha", "kalpurush-bijoy", "tonnybangla")
    )

    # Scanned if virtually no text layer (especially with embedded page scan image).
    if len(stripped) < 25:
        return "scanned" if (image_count > 0 or len(stripped) == 0) else "text_unicode"

    # Legacy Bijoy detection via font name or SutonnyMJ visual character heuristic.
    if has_bijoy_font or looks_like_bijoy(stripped):
        return "mixed_bijoy"

    # Check Unicode Bangla/Arabic presence.
    unicode_chars = sum(1 for c in stripped if ("\u0980" <= c <= "\u09FF") or ("\u0600" <= c <= "\u06FF"))
    if unicode_chars == 0 and image_count > 0 and len(stripped) < 120:
        return "scanned"

    return "text_unicode"


def parse_page_range(spec: str, total_pages: int | None = None) -> list[int]:
    """Parse 1-indexed page ranges like '1-5', '1,3,7', or '2-4,6'."""
    pages: list[int] = []
    for part in spec.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            start_s, end_s = token.split("-", 1)
            start, end = int(start_s.strip()), int(end_s.strip())
            if start < 1 or end < start:
                raise ValueError(f"Invalid page range: '{token}'")
            if total_pages is not None:
                end = min(end, total_pages)
            pages.extend(range(start, end + 1))
        else:
            page_num = int(token)
            if page_num < 1:
                raise ValueError(f"Invalid page number: {page_num}")
            if total_pages is None or page_num <= total_pages:
                pages.append(page_num)
    return sorted(set(pages))


def run_tesseract_ocr(image_path: Path, lang: str = "ben+ara", timeout_sec: int = 120) -> str:
    """Invoke Tesseract CLI ('ben+ara') on a temporary Tier-1 page image."""
    tesseract_bin = shutil.which("tesseract")
    if not tesseract_bin:
        raise RuntimeError(
            "Tesseract binary not found. Install via `brew install tesseract tesseract-lang` "
            "to OCR scanned Bangla+Arabic Hadith pages."
        )
    proc = subprocess.run(
        [tesseract_bin, str(image_path), "stdout", "-l", lang, "--psm", "6"],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Tesseract OCR failed ({proc.returncode}): {proc.stderr.strip()}")
    return proc.stdout


def run_ocrmypdf(
    input_pdf: Path,
    output_pdf: Path,
    lang: str = "ben+ara",
    timeout_sec: int = 300,
) -> Path:
    """Invoke OCRmyPDF subprocess with Bangla+Arabic language pack."""
    ocrmypdf_bin = shutil.which("ocrmypdf")
    if not ocrmypdf_bin:
        raise RuntimeError(
            "OCRmyPDF binary not found. Install via `brew install ocrmypdf` or enable the OCR "
            "extra in workers/py-ai/pyproject.toml."
        )
    proc = subprocess.run(
        [ocrmypdf_bin, "--language", lang, "--skip-text", str(input_pdf), str(output_pdf)],
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"OCRmyPDF failed ({proc.returncode}): {proc.stderr.strip()}")
    return output_pdf


def _require_pymupdf():
    try:
        import fitz  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "PyMuPDF (`fitz`) is not installed in this Python environment. "
            "Install with `uv sync --directory workers/py-ai` or `pip install pymupdf>=1.25.0`."
        ) from exc
    return fitz


def detect_pdf_mode(pdf_path: Path, sample_pages: int = 5) -> PageMode:
    """Inspect up to `sample_pages` pages and return the dominant PageMode."""
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    fitz = _require_pymupdf()
    doc = fitz.open(str(pdf_path))
    try:
        modes: list[PageMode] = []
        for idx in range(min(sample_pages, len(doc))):
            page = doc[idx]
            text = page.get_text("text")
            images = page.get_images(full=False)
            fonts = [f[3] for f in page.get_fonts(full=False) if len(f) > 3]
            modes.append(classify_page_mode(text, image_count=len(images), font_names=fonts))
        if not modes:
            return "scanned"
        if "mixed_bijoy" in modes:
            return "mixed_bijoy"
        if modes.count("scanned") > len(modes) / 2:
            return "scanned"
        return "text_unicode"
    finally:
        doc.close()


def extract_pdf_pages(
    pdf_path: Path,
    page_spec: str = "1-5",
    ocr_lang: str = "ben+ara",
    dpi: int = 300,
    enable_ocr: bool = True,
) -> dict:
    """Extract text and Hadith candidates from selected PDF pages with Tier-1 cleanup."""
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    fitz = _require_pymupdf()
    doc = fitz.open(str(pdf_path))
    records: list[dict] = []
    page_summaries: list[dict] = []
    temp_images_deleted = 0

    try:
        pages = parse_page_range(page_spec, total_pages=len(doc))
        # Tier-1 ephemeral workspace: guaranteed deleted on exit.
        with tempfile.TemporaryDirectory(prefix="hms_tier1_ocr_") as tmpdir:
            tmp_root = Path(tmpdir)
            for page_num in pages:
                page = doc[page_num - 1]
                raw_text = page.get_text("text") or ""
                images = page.get_images(full=False)
                fonts = [f[3] for f in page.get_fonts(full=False) if len(f) > 3]
                mode = classify_page_mode(raw_text, image_count=len(images), font_names=fonts)
                ocr_engine: str | None = None
                warnings: list[str] = []

                if mode == "scanned" and enable_ocr:
                    pix = page.get_pixmap(dpi=dpi)
                    img_path = tmp_root / f"page_{page_num}.png"
                    pix.save(str(img_path))
                    try:
                        raw_text = run_tesseract_ocr(img_path, lang=ocr_lang)
                        ocr_engine = f"tesseract:{ocr_lang}"
                    except RuntimeError as exc:
                        warnings.append(str(exc))
                    finally:
                        if img_path.exists():
                            img_path.unlink()
                            temp_images_deleted += 1
                elif mode == "mixed_bijoy":
                    raw_text = bijoy_to_unicode(raw_text)
                    ocr_engine = "bijoy_to_unicode"

                numbers = extract_hadith_numbers(raw_text)
                if numbers:
                    for num in numbers:
                        records.append(
                            asdict(
                                ExtractedHadithCandidate(
                                    source_pdf_file=pdf_path.name,
                                    source_pdf_page=page_num,
                                    page_mode=mode,
                                    hadith_number=num["raw"],
                                    hadith_number_ascii=num["ascii"],
                                    raw_text=raw_text.strip(),
                                    ocr_engine=ocr_engine,
                                    needs_human_verification=True,
                                )
                            )
                        )
                else:
                    records.append(
                        asdict(
                            ExtractedHadithCandidate(
                                source_pdf_file=pdf_path.name,
                                source_pdf_page=page_num,
                                page_mode=mode,
                                hadith_number=None,
                                hadith_number_ascii=None,
                                raw_text=raw_text.strip(),
                                ocr_engine=ocr_engine,
                                needs_human_verification=True,
                            )
                        )
                    )

                page_summaries.append(
                    {
                        "source_pdf_file": pdf_path.name,
                        "source_pdf_page": page_num,
                        "page_mode": mode,
                        "ocr_engine": ocr_engine,
                        "hadith_numbers_detected": [n["ascii"] for n in numbers],
                        "char_count": len(raw_text.strip()),
                        "warnings": warnings,
                    }
                )
    finally:
        doc.close()

    return {
        "status": "ok",
        "source_pdf_file": pdf_path.name,
        "pages": page_spec,
        "page_count": len(page_summaries),
        "page_summaries": page_summaries,
        "records": records,
        "tier1_temp_images_deleted": temp_images_deleted,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract authentic Hadith entries from PDF.")
    parser.add_argument("--pdf", required=True, type=Path, help="Path to source Hadith PDF in Vault.")
    parser.add_argument("--pages", default="1-5", help="Page range (1-indexed), e.g. '1-5' or '1,3,5'.")
    parser.add_argument("--ocr-lang", default="ben+ara", help="Tesseract/OCRmyPDF language pack.")
    parser.add_argument("--dpi", type=int, default=300, help="Raster DPI for scanned page OCR.")
    parser.add_argument("--no-ocr", action="store_true", help="Disable Tesseract OCR hook.")
    parser.add_argument("--out", required=False, type=Path, help="Optional JSON output path.")
    args = parser.parse_args()

    try:
        payload = extract_pdf_pages(
            pdf_path=args.pdf,
            page_spec=args.pages,
            ocr_lang=args.ocr_lang,
            dpi=args.dpi,
            enable_ocr=not args.no_ocr,
        )
        exit_code = 0
    except RuntimeError as exc:
        payload = {
            "status": "missing_dependency",
            "source_pdf_file": args.pdf.name,
            "pages": args.pages,
            "error": str(exc),
            "records": [],
        }
        exit_code = 2
    except FileNotFoundError as exc:
        payload = {
            "status": "not_found",
            "source_pdf_file": args.pdf.name,
            "error": str(exc),
            "records": [],
        }
        exit_code = 1

    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())

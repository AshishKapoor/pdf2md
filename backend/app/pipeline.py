"""Two-stage PDF -> Markdown conversion pipeline.

Stage 1: ocrmypdf   PDF   -> PDF/A  (adds OCR text layer, archival format)
Stage 2: pypdf      PDF/A -> text   -> Markdown
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Optional

from pypdf import PdfReader

# Progress callback: (stage_label, fraction_complete_0_to_1)
ProgressCb = Callable[[str, float], None]

OCRMYPDF_BIN = shutil.which("ocrmypdf")


class PipelineError(RuntimeError):
    """Raised when a conversion stage fails."""


def _noop(stage: str, fraction: float) -> None:  # pragma: no cover
    pass


def to_pdfa(src: Path, dst: Path, progress: ProgressCb = _noop) -> Path:
    """Convert an arbitrary PDF into a PDF/A using ocrmypdf.

    Uses --skip-text so pages that already contain a text layer are not
    re-OCR'd (much faster and avoids duplicate text).
    """
    if OCRMYPDF_BIN is None:
        raise PipelineError(
            "ocrmypdf not found on PATH. Install it with: brew install ocrmypdf tesseract"
        )

    dst.parent.mkdir(parents=True, exist_ok=True)
    progress("Converting to PDF/A (OCR)", 0.1)

    cmd = [
        OCRMYPDF_BIN,
        "--skip-text",          # keep existing text, OCR only image-only pages
        "--output-type", "pdfa",
        "--optimize", "1",
        "--quiet",
        str(src),
        str(dst),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)

    # Exit code 6 = "some pages already had text and were skipped" -> still fine.
    if result.returncode not in (0, 6):
        raise PipelineError(
            f"ocrmypdf failed (exit {result.returncode}): "
            f"{result.stderr.strip() or result.stdout.strip()}"
        )
    if not dst.exists():
        raise PipelineError("ocrmypdf did not produce an output file.")

    progress("Converting to PDF/A (OCR)", 1.0)
    return dst


_WS_RE = re.compile(r"[ \t]+")
_MULTI_NL_RE = re.compile(r"\n{3,}")


def _clean_page_text(text: str) -> str:
    """Tidy raw extracted text into readable Markdown paragraphs."""
    if not text:
        return ""
    lines = [_WS_RE.sub(" ", ln).rstrip() for ln in text.splitlines()]
    cleaned = "\n".join(lines).strip()
    cleaned = _MULTI_NL_RE.sub("\n\n", cleaned)
    return cleaned


def pdfa_to_markdown(
    src: Path,
    dst: Path,
    title: Optional[str] = None,
    progress: ProgressCb = _noop,
) -> Path:
    """Extract text from a PDF/A with pypdf and write a Markdown file."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    progress("Extracting text", 0.0)

    reader = PdfReader(str(src))
    total = len(reader.pages) or 1
    parts: list[str] = []

    heading = title or src.stem
    parts.append(f"# {heading}\n")

    for i, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        cleaned = _clean_page_text(raw)
        parts.append(f"\n## Page {i}\n")
        parts.append(cleaned if cleaned else "_No extractable text on this page._")
        progress("Extracting text", i / total)

    markdown = "\n".join(parts).strip() + "\n"
    dst.write_text(markdown, encoding="utf-8")
    progress("Extracting text", 1.0)
    return dst


def convert(
    src_pdf: Path,
    work_dir: Path,
    out_dir: Path,
    stem: Optional[str] = None,
    progress: ProgressCb = _noop,
) -> dict:
    """Run the full pipeline for one PDF.

    Returns a dict with paths to the PDF/A and the Markdown output.
    """
    src_pdf = Path(src_pdf)
    stem = stem or src_pdf.stem
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    pdfa_path = work_dir / f"{stem}.pdfa.pdf"
    md_path = out_dir / f"{stem}.md"

    # Stage 1 spans 0-70% of overall progress, stage 2 spans 70-100%.
    def stage1(label: str, frac: float) -> None:
        progress(label, frac * 0.7)

    def stage2(label: str, frac: float) -> None:
        progress(label, 0.7 + frac * 0.3)

    to_pdfa(src_pdf, pdfa_path, progress=stage1)
    pdfa_to_markdown(pdfa_path, md_path, title=stem, progress=stage2)

    progress("Done", 1.0)
    return {"pdfa": str(pdfa_path), "markdown": str(md_path)}

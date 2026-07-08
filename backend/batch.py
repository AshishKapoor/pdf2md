#!/usr/bin/env python3
"""Batch-convert every PDF in a folder to Markdown, in parallel.

Usage:
    python batch.py                       # ../docs -> ../output
    python batch.py --input ../docs --output ../output --workers 8
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from app import pipeline

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = BASE_DIR / "docs"
DEFAULT_OUTPUT = BASE_DIR / "output"


def convert_one(pdf: Path, work_dir: Path, out_dir: Path) -> tuple[Path, bool, str]:
    try:
        result = pipeline.convert(pdf, work_dir=work_dir, out_dir=out_dir, stem=pdf.stem)
        return pdf, True, result["markdown"]
    except Exception as exc:  # noqa: BLE001
        return pdf, False, str(exc)


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch PDF -> Markdown converter.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    in_dir: Path = args.input
    out_dir: Path = args.output
    work_dir = out_dir / ".work"

    if not in_dir.exists():
        print(f"Input folder not found: {in_dir}", file=sys.stderr)
        return 1

    pdfs = sorted(in_dir.glob("*.pdf")) + sorted(in_dir.glob("*.PDF"))
    if not pdfs:
        print(f"No PDFs found in {in_dir}")
        return 0

    print(f"Converting {len(pdfs)} PDF(s) with {args.workers} worker(s)...\n")
    ok = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(convert_one, pdf, work_dir, out_dir): pdf for pdf in pdfs
        }
        for fut in as_completed(futures):
            pdf, success, info = fut.result()
            if success:
                ok += 1
                print(f"  [ok]   {pdf.name} -> {Path(info).name}")
            else:
                print(f"  [FAIL] {pdf.name}: {info}")

    print(f"\nDone. {ok}/{len(pdfs)} succeeded. Output in {out_dir}")
    return 0 if ok == len(pdfs) else 2


if __name__ == "__main__":
    raise SystemExit(main())

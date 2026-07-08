# pdf2md

Convert PDFs to Markdown through a two-stage pipeline:

1. **`ocrmypdf`** — PDF → PDF/A (adds an OCR text layer, normalizes to an archival format)
2. **`pypdf`** — PDF/A → extracted text → Markdown (`.md`)

Files are processed **in parallel**. Comes with a React UI (drag-and-drop uploader,
per-file progress, and rendered Markdown output) plus a CLI for batch-converting a folder.

## Project layout

```
pdf-handler/
├── backend/            FastAPI service + conversion pipeline
│   ├── app/
│   │   ├── main.py         API endpoints
│   │   ├── pipeline.py     ocrmypdf + pypdf conversion logic
│   │   └── jobs.py         in-memory job tracking
│   ├── batch.py            CLI: convert every PDF in ./docs in parallel
│   └── requirements.txt
├── frontend/           React + Vite UI
├── docs/               drop PDFs here for batch conversion
└── output/             generated .md (and intermediate PDF/A) files
```

## Prerequisites

- Python 3.10+
- Node 18+
- `ocrmypdf` and `tesseract` on your PATH (`brew install ocrmypdf tesseract`)

## Quick start (helper script)

```bash
./setup.sh setup    # install backend (venv + pip) and frontend (npm) deps
./setup.sh start    # run backend (:8000) + frontend (:5173) together; Ctrl+C stops both
./setup.sh clean    # remove generated output, uploads, and caches
./setup.sh clean --all   # also remove venv, node_modules, and dist
```

Or set up each side manually:

## Backend setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Frontend setup

```bash
cd frontend
npm install
npm run dev
```

Open the printed URL (default http://localhost:5173). The dev server proxies
`/api` to the backend on port 8000.

## Batch CLI (convert the docs/ folder)

```bash
cd backend
source .venv/bin/activate
python batch.py            # converts every PDF in ../docs in parallel
python batch.py --workers 8 --input ../docs --output ../output
```

## Pipeline notes

- `ocrmypdf` is run with `--skip-text` so pages that already contain text aren't
  re-OCR'd, and `--output-type pdfa` to guarantee PDF/A output.
- Markdown conversion keeps page boundaries as `## Page N` headers and preserves
  paragraph breaks.

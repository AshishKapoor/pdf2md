"""FastAPI service: upload PDFs, track parallel conversion, fetch Markdown."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse

from .jobs import JobManager

BASE_DIR = Path(__file__).resolve().parent.parent.parent
WORK_DIR = BASE_DIR / "output" / ".work"
OUT_DIR = BASE_DIR / "output"
UPLOAD_DIR = BASE_DIR / "output" / ".uploads"

for d in (WORK_DIR, OUT_DIR, UPLOAD_DIR):
    d.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="pdf2md", version="1.0.0")

# Allow the Vite dev server to talk to the API directly if not proxied.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

manager = JobManager(work_dir=WORK_DIR, out_dir=OUT_DIR, max_workers=4)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "ocrmypdf": shutil.which("ocrmypdf") is not None}


@app.post("/api/upload")
async def upload(files: list[UploadFile] = File(...)) -> dict:
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")

    jobs = []
    for f in files:
        if not (f.filename or "").lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400, detail=f"'{f.filename}' is not a PDF."
            )
        # Persist the upload to a stable location before the request closes.
        fd, tmp_path = tempfile.mkstemp(suffix=".pdf", dir=UPLOAD_DIR)
        with open(fd, "wb") as out:
            shutil.copyfileobj(f.file, out)
        job = manager.submit(Path(tmp_path), f.filename)
        jobs.append(job.to_dict())

    return {"jobs": jobs}


@app.get("/api/jobs")
def list_jobs() -> dict:
    return {"jobs": [j.to_dict() for j in manager.all()]}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    job = manager.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job.to_dict()


@app.get("/api/jobs/{job_id}/markdown", response_class=PlainTextResponse)
def get_markdown(job_id: str) -> str:
    job = manager.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.status != "done" or not job.markdown_path:
        raise HTTPException(status_code=409, detail="Markdown not ready.")
    return Path(job.markdown_path).read_text(encoding="utf-8")


@app.get("/api/jobs/{job_id}/download")
def download_markdown(job_id: str):
    job = manager.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.status != "done" or not job.markdown_path:
        raise HTTPException(status_code=409, detail="Markdown not ready.")
    path = Path(job.markdown_path)
    download_name = Path(job.filename).with_suffix(".md").name
    return FileResponse(path, media_type="text/markdown", filename=download_name)

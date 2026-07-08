"""In-memory job registry with a shared thread pool for parallel conversion."""
from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

from . import pipeline


@dataclass
class Job:
    id: str
    filename: str
    status: str = "queued"          # queued | running | done | error
    stage: str = "Queued"
    progress: float = 0.0            # 0.0 - 1.0
    error: Optional[str] = None
    markdown_path: Optional[str] = None
    pdfa_path: Optional[str] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        # Don't leak absolute filesystem paths to the client.
        d["has_markdown"] = self.markdown_path is not None
        d.pop("markdown_path", None)
        d.pop("pdfa_path", None)
        return d


class JobManager:
    def __init__(self, work_dir: Path, out_dir: Path, max_workers: int = 4):
        self.work_dir = Path(work_dir)
        self.out_dir = Path(out_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=max_workers)

    def submit(self, src_pdf: Path, filename: str) -> Job:
        job_id = uuid.uuid4().hex[:12]
        job = Job(id=job_id, filename=filename)
        with self._lock:
            self._jobs[job_id] = job
        self._pool.submit(self._run, job, Path(src_pdf))
        return job

    def _run(self, job: Job, src_pdf: Path) -> None:
        with self._lock:
            job.status = "running"
            job.stage = "Starting"

        def on_progress(stage: str, frac: float) -> None:
            with self._lock:
                job.stage = stage
                job.progress = round(min(max(frac, 0.0), 1.0), 3)

        try:
            result = pipeline.convert(
                src_pdf=src_pdf,
                work_dir=self.work_dir,
                out_dir=self.out_dir,
                stem=job.id + "_" + Path(job.filename).stem,
                progress=on_progress,
            )
            with self._lock:
                job.markdown_path = result["markdown"]
                job.pdfa_path = result["pdfa"]
                job.status = "done"
                job.stage = "Done"
                job.progress = 1.0
        except Exception as exc:  # noqa: BLE001 - surface any failure to the UI
            with self._lock:
                job.status = "error"
                job.stage = "Error"
                job.error = str(exc)

    def get(self, job_id: str) -> Optional[Job]:
        with self._lock:
            return self._jobs.get(job_id)

    def all(self) -> list[Job]:
        with self._lock:
            return list(self._jobs.values())

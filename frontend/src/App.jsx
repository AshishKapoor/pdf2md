import React, { useCallback, useEffect, useRef, useState } from "react";
import { marked } from "marked";
import { uploadFiles, getJob, getMarkdown, downloadUrl } from "./api";

const POLL_MS = 1000;

export default function App() {
  const [jobs, setJobs] = useState([]); // [{id, filename, status, stage, progress, ...}]
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [markdown, setMarkdown] = useState("");
  const fileInputRef = useRef(null);

  const activeIds = jobs
    .filter((j) => j.status === "queued" || j.status === "running")
    .map((j) => j.id);

  // Poll active jobs for progress updates.
  useEffect(() => {
    if (activeIds.length === 0) return;
    const timer = setInterval(async () => {
      try {
        const updated = await Promise.all(activeIds.map((id) => getJob(id)));
        setJobs((prev) =>
          prev.map((j) => updated.find((u) => u.id === j.id) || j)
        );
      } catch {
        /* transient network error; keep polling */
      }
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [activeIds.join(",")]);

  const handleFiles = useCallback(async (fileList) => {
    const pdfs = Array.from(fileList).filter((f) =>
      f.name.toLowerCase().endsWith(".pdf")
    );
    if (pdfs.length === 0) {
      setError("Please choose one or more PDF files.");
      return;
    }
    setError(null);
    try {
      const newJobs = await uploadFiles(pdfs);
      setJobs((prev) => [...newJobs, ...prev]);
    } catch (e) {
      setError(e.message);
    }
  }, []);

  const onDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    handleFiles(e.dataTransfer.files);
  };

  const viewOutput = async (job) => {
    setSelectedId(job.id);
    setMarkdown("");
    try {
      setMarkdown(await getMarkdown(job.id));
    } catch {
      setMarkdown("_Could not load Markdown._");
    }
  };

  const selectedJob = jobs.find((j) => j.id === selectedId);

  return (
    <div className="page">
      <header>
        <h1>pdf2md</h1>
        <p className="subtitle">
          PDF → PDF/A (ocrmypdf) → Markdown (pypdf). Files convert in parallel.
        </p>
      </header>

      <section
        className={`dropzone ${dragging ? "dragging" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          hidden
          onChange={(e) => handleFiles(e.target.files)}
        />
        <div className="dropzone-inner">
          <div className="cloud">⬆</div>
          <p>
            <strong>Drop PDFs here</strong> or click to browse
          </p>
          <span className="hint">Multiple files supported</span>
        </div>
      </section>

      {error && <div className="error-banner">{error}</div>}

      <div className="layout">
        <section className="jobs">
          <h2>Files</h2>
          {jobs.length === 0 && <p className="empty">No files yet.</p>}
          <ul>
            {jobs.map((job) => (
              <JobRow
                key={job.id}
                job={job}
                selected={job.id === selectedId}
                onView={() => viewOutput(job)}
              />
            ))}
          </ul>
        </section>

        <section className="output">
          <h2>Output</h2>
          {!selectedJob && <p className="empty">Select a completed file to preview its Markdown.</p>}
          {selectedJob && (
            <>
              <div className="output-header">
                <span className="filename">{selectedJob.filename}</span>
                {selectedJob.status === "done" && (
                  <a className="btn" href={downloadUrl(selectedJob.id)}>
                    Download .md
                  </a>
                )}
              </div>
              {selectedJob.status === "done" ? (
                <article
                  className="markdown"
                  dangerouslySetInnerHTML={{ __html: marked.parse(markdown || "") }}
                />
              ) : (
                <p className="empty">This file is not ready yet.</p>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  );
}

function JobRow({ job, selected, onView }) {
  const pct = Math.round((job.progress || 0) * 100);
  const statusClass = `status ${job.status}`;
  return (
    <li className={`job ${selected ? "selected" : ""}`}>
      <div className="job-top">
        <span className="job-name" title={job.filename}>
          {job.filename}
        </span>
        <span className={statusClass}>{job.status}</span>
      </div>

      <div className="progress-track">
        <div
          className={`progress-fill ${job.status === "error" ? "err" : ""}`}
          style={{ width: `${job.status === "error" ? 100 : pct}%` }}
        />
      </div>

      <div className="job-bottom">
        <span className="stage">
          {job.status === "error" ? job.error : `${job.stage} · ${pct}%`}
        </span>
        {job.status === "done" && (
          <button className="link" onClick={onView}>
            View output
          </button>
        )}
      </div>
    </li>
  );
}

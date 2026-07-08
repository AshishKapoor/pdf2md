// Thin API client for the pdf2md backend.

export async function uploadFiles(files) {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  const res = await fetch("/api/upload", { method: "POST", body: form });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail || `Upload failed (${res.status})`);
  }
  const data = await res.json();
  return data.jobs;
}

export async function getJob(id) {
  const res = await fetch(`/api/jobs/${id}`);
  if (!res.ok) throw new Error(`Failed to fetch job ${id}`);
  return res.json();
}

export async function getMarkdown(id) {
  const res = await fetch(`/api/jobs/${id}/markdown`);
  if (!res.ok) throw new Error("Markdown not ready");
  return res.text();
}

export function downloadUrl(id) {
  return `/api/jobs/${id}/download`;
}

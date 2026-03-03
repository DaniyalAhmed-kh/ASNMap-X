/* =============================================================
   ASNMap-X  |  api.js
   API client + job polling
   ============================================================= */

const API_BASE = "http://localhost:5000";

// ── Active state ─────────────────────────────────────────────
let activeJobId   = null;
let pollInterval  = null;
let currentResult = null;

// ─────────────────────────────────────────────────────────────
//  Start a new scan job
// ─────────────────────────────────────────────────────────────
async function startScanJob(orgName) {
  const res  = await fetch(`${API_BASE}/api/scan`, {
    method:  "POST",
    headers: { "Content-Type": "application/json" },
    body:    JSON.stringify({ org_name: orgName })
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();  // { job_id }
}

// ─────────────────────────────────────────────────────────────
//  Poll job status
// ─────────────────────────────────────────────────────────────
async function pollJobStatus(jobId) {
  const res = await fetch(`${API_BASE}/api/status/${jobId}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

// ─────────────────────────────────────────────────────────────
//  Fetch completed result
// ─────────────────────────────────────────────────────────────
async function fetchJobResult(jobId) {
  const res = await fetch(`${API_BASE}/api/result/${jobId}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return await res.json();
}

// ─────────────────────────────────────────────────────────────
//  Fetch job history
// ─────────────────────────────────────────────────────────────
async function fetchJobs() {
  try {
    const res = await fetch(`${API_BASE}/api/jobs`);
    return await res.json();
  } catch { return []; }
}

// ─────────────────────────────────────────────────────────────
//  Export data
// ─────────────────────────────────────────────────────────────
async function exportData(format) {
  if (!activeJobId) { showToast("No active scan to export", "error"); return; }
  window.open(`${API_BASE}/api/export/${activeJobId}?format=${format}`, "_blank");
}

// ─────────────────────────────────────────────────────────────
//  Start polling loop
// ─────────────────────────────────────────────────────────────
function startPolling(jobId, onProgress, onComplete, onError) {
  activeJobId = jobId;
  stopPolling();

  pollInterval = setInterval(async () => {
    try {
      const status = await pollJobStatus(jobId);
      onProgress(status);

      if (status.status === "complete") {
        stopPolling();
        const result = await fetchJobResult(jobId);
        currentResult = result;
        onComplete(result, status);
      } else if (status.status === "failed") {
        stopPolling();
        onError(status.error || "Job failed");
      }
    } catch (e) {
      stopPolling();
      onError(e.message);
    }
  }, 1000);
}

function stopPolling() {
  if (pollInterval) { clearInterval(pollInterval); pollInterval = null; }
}

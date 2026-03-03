/* =============================================================
   ASNMap-X  |  app.js
   Main application controller
   ============================================================= */

// ── Init ─────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  initGraph();
  loadHistory();
});

// ─────────────────────────────────────────────────────────────
//  Start a scan
// ─────────────────────────────────────────────────────────────
async function startScan() {
  const org = document.getElementById("org-input").value.trim();
  if (!org) { showToast("Please enter an organization name", "error"); return; }

  // UI: disable
  document.getElementById("btn-scan").disabled = true;
  document.getElementById("org-input").disabled = true;

  // Show progress bar
  document.getElementById("progress-panel").style.display = "block";
  document.getElementById("workspace").style.display = "flex";
  document.getElementById("workspace").classList.add("with-progress");
  document.getElementById("empty-state").style.display = "flex";

  setStatusBadge("running", "Scanning...");
  setProgress(0, "Queuing job...", "INIT");

  try {
    const { job_id } = await startScanJob(org);
    showToast(`Scan started for "${org}"`, "success");

    startPolling(
      job_id,
      (status) => {
        setProgress(
          status.progress,
          status.message,
          (status.phase === "enumeration") ? "ENUMERATING" : "PORT SCANNING"
        );
      },
      (result, status) => {
        onScanComplete(result, org);
      },
      (err) => {
        showToast(`Scan failed: ${err}`, "error");
        setStatusBadge("error", "Failed");
        resetUI();
      }
    );

  } catch (e) {
    showToast(`Error: ${e.message}`, "error");
    setStatusBadge("error", "Error");
    resetUI();
  }
}

// ─────────────────────────────────────────────────────────────
//  Handle scan completion
// ─────────────────────────────────────────────────────────────
function onScanComplete(result, orgName) {
  setProgress(100, "Complete!", "DONE");
  setStatusBadge("complete", "Done");
  showToast(`Surface mapped for "${orgName}"`, "success");

  // Render graph
  renderGraph(result);

  // Update stats
  updateStats(result);

  // Hide progress after a moment
  setTimeout(() => {
    document.getElementById("progress-panel").style.display = "none";
    document.getElementById("workspace").classList.remove("with-progress");
  }, 2000);

  // Re-enable scan button
  resetUI();

  // Refresh history
  loadHistory();
}

// ─────────────────────────────────────────────────────────────
//  Update stats sidebar
// ─────────────────────────────────────────────────────────────
function updateStats(data) {
  const summary = data.scan_summary || {};
  const asnCount = data.asns ? data.asns.length : 0;
  const prefixCount = data.asns
    ? data.asns.reduce((s, a) => s + (a.prefixes ? a.prefixes.length : 0), 0)
    : 0;

  setStatVal("stat-asns", asnCount);
  setStatVal("stat-prefixes", prefixCount);
  setStatVal("stat-hosts", summary.total_hosts || 0);
  setStatVal("stat-open", summary.open_port_count || 0);
  setStatVal("stat-up", summary.hosts_up || 0);

  // Count critical findings
  let critical = 0, high = 0, medium = 0, info = 0;
  for (const asn of (data.asns || [])) {
    for (const prefix of (asn.prefixes || [])) {
      for (const scan of (prefix.scan_results || [])) {
        for (const port of (scan.open_ports || [])) {
          if (port.risk === "critical") critical++;
          else if (port.risk === "high") high++;
          else if (port.risk === "medium") medium++;
          else if (port.risk === "info") info++;
        }
      }
    }
  }

  setStatVal("stat-critical", critical);

  // Risk breakdown section
  if (critical + high + medium + info > 0) {
    const breakdownEl = document.getElementById("risk-breakdown");
    breakdownEl.innerHTML = `
      ${riskRow("critical", "Critical", critical)}
      ${riskRow("high",     "High",     high)}
      ${riskRow("medium",   "Medium",   medium)}
      ${riskRow("info",     "Info",     info)}
    `;
    document.getElementById("risk-breakdown-section").style.display = "block";
  }
}

function riskRow(risk, label, count) {
  const colors = {
    critical: "#ff3d3d", high: "#ff8c00",
    medium: "#ffcc00", info: "#00d4ff"
  };
  return `
    <div class="risk-row">
      <span class="risk-row-label">
        <span class="risk-dot ${risk}"></span> ${label}
      </span>
      <span class="risk-row-count" style="color:${colors[risk]}">${count}</span>
    </div>`;
}

// ─────────────────────────────────────────────────────────────
//  History
// ─────────────────────────────────────────────────────────────
async function loadHistory() {
  const jobs = await fetchJobs();
  const list = document.getElementById("history-list");
  if (!jobs.length) {
    list.innerHTML = '<div style="color:#3d5468;padding:20px;text-align:center;">No scans yet</div>';
    return;
  }

  list.innerHTML = jobs.map(j => `
    <div class="history-item" onclick="loadJobResult('${j.job_id}')">
      <div class="history-item-org">${j.org_name}</div>
      <div class="history-item-meta">${new Date(j.created * 1000).toLocaleString()}</div>
      <span class="history-item-status ${j.status}">${j.status}</span>
      ${j.status === "running"
        ? `<div style="margin-top:4px"><div class="progress-track" style="height:2px"><div class="progress-fill" style="width:${j.progress}%"></div></div></div>`
        : ""}
    </div>`
  ).join("");
}

async function loadJobResult(jobId) {
  try {
    const result = await fetchJobResult(jobId);
    activeJobId = jobId;
    currentResult = result;
    renderGraph(result);
    updateStats(result);
    document.getElementById("workspace").style.display = "flex";
    document.getElementById("empty-state").style.display = "none";
    toggleHistory();
    showToast(`Loaded: ${result.org_name}`, "success");
  } catch (e) {
    showToast(`Could not load: ${e.message}`, "error");
  }
}

function toggleHistory() {
  const drawer = document.getElementById("history-drawer");
  const visible = drawer.style.display !== "none";
  drawer.style.display = visible ? "none" : "block";
  if (!visible) loadHistory();
}

// ─────────────────────────────────────────────────────────────
//  UI helpers
// ─────────────────────────────────────────────────────────────
function setProgress(pct, msg, phase) {
  document.getElementById("progress-fill").style.width = `${pct}%`;
  document.getElementById("progress-pct").textContent  = `${pct}%`;
  document.getElementById("progress-msg").textContent  = msg;
  if (phase) document.getElementById("progress-phase").textContent = phase;
}

function setStatVal(id, val) {
  const el = document.getElementById(id);
  if (el) el.querySelector(".stat-val").textContent = val;
}

function setStatusBadge(type, text) {
  const badge = document.getElementById("status-badge");
  badge.className = `topbar-badge ${type}`;
  badge.textContent = text;
}

function resetUI() {
  document.getElementById("btn-scan").disabled = false;
  document.getElementById("org-input").disabled = false;
}

function showToast(msg, type = "") {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.className = `toast ${type}`;
  t.style.display = "block";
  setTimeout(() => { t.style.display = "none"; }, 3500);
}

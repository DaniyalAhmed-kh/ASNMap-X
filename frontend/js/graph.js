/* =============================================================
   ASNMap-X  |  graph.js
   Cytoscape.js graph builder and interaction handler
   ============================================================= */

let cy = null;

// ── Color palettes ────────────────────────────────────────────
const RISK_COLORS = {
  critical: "#ff3d3d",
  high:     "#ff8c00",
  medium:   "#ffcc00",
  low:      "#00ff88",
  info:     "#00d4ff",
  none:     "#2a3f55"
};

const NODE_COLORS = {
  org:         { bg: "#f5d020", border: "#d4ae00", text: "#000" },
  asn:         { bg: "#0d1117", border: "#00d4ff", text: "#00d4ff" },
  prefix:      { bg: "#0d1117", border: "#00ff88", text: "#00ff88" },
  host_up:     { bg: "#0d1117", border: "#ff8c00", text: "#ff8c00" },
  host_down:   { bg: "#0d1117", border: "#2a3f55", text: "#3d5468" },
  host_clean:  { bg: "#0d1117", border: "#00ff88", text: "#00ff88" }
};

// ─────────────────────────────────────────────────────────────
//  Initialise Cytoscape
// ─────────────────────────────────────────────────────────────
function initGraph() {
  cy = cytoscape({
    container: document.getElementById("cy"),
    style: buildStylesheet(),
    elements: [],
    minZoom: 0.05,
    maxZoom: 5,
    wheelSensitivity: 0.3,
    layout: { name: "preset" }
  });

  // Click on node → show detail panel
  cy.on("tap", "node", function(evt) {
    const node = evt.target;
    showNodeDetail(node.data());
  });

  // Click on background → close detail
  cy.on("tap", function(evt) {
    if (evt.target === cy) closeDetail();
  });

  // Hover highlight
  cy.on("mouseover", "node", function(evt) {
    evt.target.addClass("highlighted");
    // Highlight connected edges
    evt.target.connectedEdges().addClass("edge-highlighted");
  });
  cy.on("mouseout", "node", function(evt) {
    evt.target.removeClass("highlighted");
    evt.target.connectedEdges().removeClass("edge-highlighted");
  });
}

// ─────────────────────────────────────────────────────────────
//  Build Cytoscape stylesheet
// ─────────────────────────────────────────────────────────────
function buildStylesheet() {
  return [
    // ── Default node ─────────────────────────────────────
    {
      selector: "node",
      style: {
        "background-color": "data(bg)",
        "border-color": "data(borderColor)",
        "border-width": 2,
        "label": "data(label)",
        "color": "data(textColor)",
        "font-size": "data(fontSize)",
        "font-family": "'Cascadia Code', 'Fira Code', monospace",
        "text-valign": "center",
        "text-halign": "center",
        "text-wrap": "wrap",
        "text-max-width": "120px",
        "width": "data(size)",
        "height": "data(size)",
        "shape": "data(shape)",
        "text-outline-width": 0,
        "transition-property": "border-width, border-color, opacity",
        "transition-duration": "0.15s"
      }
    },
    // ── Org node ─────────────────────────────────────────
    {
      selector: "node[nodeType='org']",
      style: {
        "border-width": 3,
        "font-weight": "bold",
        "font-size": "13px",
        "text-valign": "bottom",
        "text-margin-y": 6,
        "background-opacity": 1,
      }
    },
    // ── ASN node ─────────────────────────────────────────
    {
      selector: "node[nodeType='asn']",
      style: {
        "border-width": 2,
        "font-size": "10px",
        "text-valign": "bottom",
        "text-margin-y": 5,
      }
    },
    // ── Prefix node ──────────────────────────────────────
    {
      selector: "node[nodeType='prefix']",
      style: {
        "font-size": "9px",
        "border-style": "dashed",
        "text-valign": "bottom",
        "text-margin-y": 4,
      }
    },
    // ── Host node ────────────────────────────────────────
    {
      selector: "node[nodeType='host']",
      style: {
        "font-size": "8px",
        "text-valign": "bottom",
        "text-margin-y": 3,
      }
    },
    // ── Highlighted ──────────────────────────────────────
    {
      selector: "node.highlighted",
      style: {
        "border-width": 4,
        "border-color": "#ffffff",
        "z-index": 999
      }
    },
    // ── Hidden ───────────────────────────────────────────
    {
      selector: "node.hidden",
      style: { "display": "none" }
    },
    // ── Dimmed (search) ──────────────────────────────────
    {
      selector: "node.dimmed",
      style: { "opacity": 0.15 }
    },
    // ── Default edge ─────────────────────────────────────
    {
      selector: "edge",
      style: {
        "width": 1,
        "line-color": "#1e2d3d",
        "curve-style": "bezier",
        "opacity": 0.7,
        "target-arrow-color": "#1e2d3d",
        "target-arrow-shape": "none",
      }
    },
    {
      selector: "edge[edgeType='org-asn']",
      style: { "line-color": "#004d5e", "width": 2 }
    },
    {
      selector: "edge[edgeType='asn-prefix']",
      style: { "line-color": "#002a1e", "width": 1.5 }
    },
    {
      selector: "edge[edgeType='prefix-host']",
      style: { "line-color": "#1a1a0a", "width": 1, "line-style": "dotted" }
    },
    {
      selector: "edge.edge-highlighted",
      style: { "line-color": "data(highlightColor)", "opacity": 1, "width": 2 }
    },
    {
      selector: "edge.hidden",
      style: { "display": "none" }
    }
  ];
}

// ─────────────────────────────────────────────────────────────
//  Build graph elements from scan result
// ─────────────────────────────────────────────────────────────
function buildGraphElements(data) {
  const elements = [];
  const orgId = "org__" + data.org_name.replace(/\s+/g, "_");

  // ── Org root node ─────────────────────────────────────
  elements.push({
    group: "nodes",
    data: {
      id:          orgId,
      label:       data.org_name,
      nodeType:    "org",
      orgName:     data.org_name,
      bg:          NODE_COLORS.org.bg,
      borderColor: NODE_COLORS.org.border,
      textColor:   NODE_COLORS.org.text,
      size:        60,
      fontSize:    "13px",
      shape:       "hexagon",
      // extra for detail panel
      asn_count:    data.asns.length,
      prefix_count: data.asns.reduce((s,a)=>s+a.prefixes.length, 0)
    }
  });

  // ── ASN nodes ─────────────────────────────────────────
  for (const asn of data.asns) {
    const asnId = `asn__${asn.asn}`;

    elements.push({
      group: "nodes",
      data: {
        id:          asnId,
        label:       `AS${asn.asn}\n${truncate(asn.name,12)}`,
        nodeType:    "asn",
        asn:         asn.asn,
        asnName:     asn.name,
        description: asn.description,
        country:     asn.country,
        prefixCount: asn.prefixes.length,
        bg:          NODE_COLORS.asn.bg,
        borderColor: NODE_COLORS.asn.border,
        textColor:   NODE_COLORS.asn.text,
        size:        44,
        fontSize:    "10px",
        shape:       "ellipse",
        highlightColor: "#00d4ff"
      }
    });

    elements.push({
      group: "edges",
      data: {
        id:             `e_org_asn_${asn.asn}`,
        source:         orgId,
        target:         asnId,
        edgeType:       "org-asn",
        highlightColor: "#00d4ff"
      }
    });

    // ── Prefix nodes ───────────────────────────────────
    for (const prefix of asn.prefixes) {
      const prefId = `prefix__${prefix.prefix.replace(/[.\/]/g, "_")}`;
      const hostCount = (prefix.scan_results || []).length;
      const upCount   = (prefix.scan_results || []).filter(h=>h.state==="up").length;

      elements.push({
        group: "nodes",
        data: {
          id:          prefId,
          label:       prefix.prefix,
          nodeType:    "prefix",
          prefix:      prefix.prefix,
          prefixName:  prefix.name,
          description: prefix.description,
          country:     prefix.country,
          parent_asn:  asn.asn,
          host_count:  hostCount,
          hosts_up:    upCount,
          bg:          NODE_COLORS.prefix.bg,
          borderColor: NODE_COLORS.prefix.border,
          textColor:   NODE_COLORS.prefix.text,
          size:        32,
          fontSize:    "9px",
          shape:       "roundrectangle",
          highlightColor: "#00ff88"
        }
      });

      elements.push({
        group: "edges",
        data: {
          id:             `e_asn_pfx_${asn.asn}_${prefId}`,
          source:         asnId,
          target:         prefId,
          edgeType:       "asn-prefix",
          highlightColor: "#00ff88"
        }
      });

      // ── Host nodes ──────────────────────────────────
      for (const scan of (prefix.scan_results || [])) {
        const hostId  = `host__${scan.ip.replace(/\./g,"_")}`;
        const hasOpen = scan.open_ports && scan.open_ports.length > 0;
        const maxRisk = getMaxRisk(scan.open_ports || []);
        const nodeColor = hasOpen
          ? (NODE_COLORS[`host_${maxRisk}`] || NODE_COLORS.host_up)
          : (scan.state === "up" ? NODE_COLORS.host_clean : NODE_COLORS.host_down);

        const borderColor = hasOpen
          ? RISK_COLORS[maxRisk] || RISK_COLORS.low
          : (scan.state === "up" ? RISK_COLORS.info : "#2a3f55");

        elements.push({
          group: "nodes",
          data: {
            id:          hostId,
            label:       scan.ip,
            nodeType:    "host",
            ip:          scan.ip,
            state:       scan.state,
            open_ports:  scan.open_ports || [],
            port_count:  scan.port_count || 0,
            risk_score:  scan.risk_score || 0,
            max_risk:    maxRisk,
            parent_prefix: prefix.prefix,
            parent_asn:    asn.asn,
            has_open:    hasOpen,
            bg:          nodeColor.bg,
            borderColor: borderColor,
            textColor:   nodeColor.text || borderColor,
            size:        hasOpen ? 20 + Math.min(scan.port_count * 2, 14) : 14,
            fontSize:    "8px",
            shape:       "ellipse",
            highlightColor: borderColor
          }
        });

        elements.push({
          group: "edges",
          data: {
            id:             `e_pfx_host_${prefId}_${hostId}`,
            source:         prefId,
            target:         hostId,
            edgeType:       "prefix-host",
            highlightColor: borderColor
          }
        });
      }
    }
  }

  return elements;
}

// ─────────────────────────────────────────────────────────────
//  Render graph from data
// ─────────────────────────────────────────────────────────────
function renderGraph(data, layoutName = "dagre") {
  if (!cy) initGraph();
  cy.elements().remove();

  const elements = buildGraphElements(data);
  cy.add(elements);

  document.getElementById("empty-state").style.display = "none";
  runLayout(layoutName);
}

// ─────────────────────────────────────────────────────────────
//  Run a named layout
// ─────────────────────────────────────────────────────────────
function runLayout(name) {
  const configs = {
    dagre: {
      name:           "dagre",
      rankDir:        "TB",
      nodeSep:        30,
      rankSep:        60,
      padding:        40,
      animate:        true,
      animationDuration: 600
    },
    cose: {
      name:           "cose",
      idealEdgeLength: 80,
      nodeOverlap:    10,
      refresh:        20,
      fit:            true,
      padding:        30,
      animate:        true,
      animationDuration: 800,
      randomize:      false
    },
    circle: {
      name:    "circle",
      fit:     true,
      padding: 40,
      animate: true,
      animationDuration: 500
    },
    grid: {
      name:    "grid",
      fit:     true,
      padding: 40,
      animate: true,
      animationDuration: 400
    }
  };

  const layoutCfg = configs[name] || configs.dagre;
  cy.layout(layoutCfg).run();
}

// ─────────────────────────────────────────────────────────────
//  Set layout (called from UI)
// ─────────────────────────────────────────────────────────────
function setLayout(name) {
  document.querySelectorAll(".btn-layout").forEach(b => b.classList.remove("active"));
  document.querySelector(`.btn-layout[data-layout="${name}"]`).classList.add("active");
  runLayout(name);
}

// ─────────────────────────────────────────────────────────────
//  Filter graph
// ─────────────────────────────────────────────────────────────
function applyFilters() {
  if (!cy) return;

  const showOrg    = document.getElementById("filter-org").checked;
  const showAsn    = document.getElementById("filter-asn").checked;
  const showPrefix = document.getElementById("filter-prefix").checked;
  const showHost   = document.getElementById("filter-host").checked;
  const hostsUpOnly = document.getElementById("filter-hosts-up-only").checked;

  const risks = {
    critical: document.getElementById("filter-critical").checked,
    high:     document.getElementById("filter-high").checked,
    medium:   document.getElementById("filter-medium").checked,
    info:     document.getElementById("filter-info").checked
  };

  cy.nodes().forEach(node => {
    const t = node.data("nodeType");
    let hide = false;

    if (t === "org"    && !showOrg)    hide = true;
    if (t === "asn"    && !showAsn)    hide = true;
    if (t === "prefix" && !showPrefix) hide = true;
    if (t === "host") {
      if (!showHost) { hide = true; }
      else {
        if (hostsUpOnly && node.data("port_count") === 0) hide = true;
        const mr = node.data("max_risk");
        if (mr && risks[mr] === false) hide = true;
      }
    }

    hide ? node.addClass("hidden") : node.removeClass("hidden");
  });

  cy.edges().forEach(edge => {
    const src = edge.source().hasClass("hidden");
    const tgt = edge.target().hasClass("hidden");
    src || tgt ? edge.addClass("hidden") : edge.removeClass("hidden");
  });
}

// ─────────────────────────────────────────────────────────────
//  Search / highlight
// ─────────────────────────────────────────────────────────────
function searchGraph(query) {
  if (!cy) return;
  const q = query.trim().toLowerCase();

  if (!q) {
    cy.nodes().removeClass("dimmed");
    cy.edges().removeClass("dimmed");
    return;
  }

  cy.nodes().forEach(node => {
    const d = node.data();
    const match = (
      (d.ip     && d.ip.includes(q))    ||
      (d.prefix && d.prefix.includes(q))||
      (d.asn    && String(d.asn).includes(q)) ||
      (d.asnName && d.asnName.toLowerCase().includes(q)) ||
      (d.label  && d.label.toLowerCase().includes(q))
    );
    match ? node.removeClass("dimmed") : node.addClass("dimmed");
  });
}

// ─────────────────────────────────────────────────────────────
//  Export PNG
// ─────────────────────────────────────────────────────────────
function exportPNG() {
  if (!cy) { showToast("No graph to export", "error"); return; }
  const png = cy.png({ full: true, scale: 2, bg: "#080c10" });
  const a   = document.createElement("a");
  a.href     = png;
  a.download = "asnmap-x-surface.png";
  a.click();
}

// ─────────────────────────────────────────────────────────────
//  Show node detail panel
// ─────────────────────────────────────────────────────────────
function showNodeDetail(data) {
  const panel = document.getElementById("detail-panel");
  const title = document.getElementById("detail-title");
  const body  = document.getElementById("detail-body");

  let html = "";

  if (data.nodeType === "org") {
    title.textContent = `🏢 ${data.orgName}`;
    html = `
      <div class="detail-section">
        <div class="detail-section-title">Organization Info</div>
        <div class="detail-kv">
          ${kv("Name", data.orgName)}
          ${kv("ASNs Found", data.asn_count)}
          ${kv("CIDR Blocks", data.prefix_count)}
        </div>
      </div>`;
  }
  else if (data.nodeType === "asn") {
    title.textContent = `◉ AS${data.asn}`;
    html = `
      <div class="detail-section">
        <div class="detail-section-title">ASN Details</div>
        <div class="detail-kv">
          ${kv("ASN", `AS${data.asn}`)}
          ${kv("Name", data.asnName)}
          ${kv("Description", data.description || "—")}
          ${kv("Country", data.country || "—")}
          ${kv("Prefix Blocks", data.prefixCount)}
        </div>
      </div>`;
  }
  else if (data.nodeType === "prefix") {
    title.textContent = `⬡ ${data.prefix}`;
    html = `
      <div class="detail-section">
        <div class="detail-section-title">CIDR Block</div>
        <div class="detail-kv">
          ${kv("Prefix", data.prefix)}
          ${kv("Name", data.prefixName || "—")}
          ${kv("Description", data.description || "—")}
          ${kv("Country", data.country || "—")}
          ${kv("Parent ASN", `AS${data.parent_asn}`)}
          ${kv("Hosts Sampled", data.host_count)}
          ${kv("Hosts Up", data.hosts_up)}
        </div>
      </div>`;
  }
  else if (data.nodeType === "host") {
    title.textContent = `⬤ ${data.ip}`;
    const stateColor = data.state === "up" ? "#00ff88" : "#3d5468";
    html = `
      <div class="detail-section">
        <div class="detail-section-title">Host Details</div>
        <div class="detail-kv">
          ${kv("IP Address", data.ip)}
          ${kv("State", `<span style="color:${stateColor}">${data.state.toUpperCase()}</span>`)}
          ${kv("Parent Prefix", data.parent_prefix)}
          ${kv("Parent ASN", `AS${data.parent_asn}`)}
          ${kv("Open Ports", data.port_count)}
          ${kv("Risk Score", data.risk_score)}
        </div>
      </div>`;

    if (data.open_ports && data.open_ports.length > 0) {
      html += `<div class="detail-section">
        <div class="detail-section-title">Open Ports (${data.open_ports.length})</div>
        <div class="port-list">`;
      for (const p of data.open_ports) {
        html += `
          <div class="port-item ${p.risk}">
            <div>
              <div style="display:flex;align-items:center;gap:8px">
                <span class="port-num">${p.port}</span>
                <span class="port-svc">${p.service}</span>
              </div>
              ${p.banner ? `<div class="port-banner">${escHtml(p.banner.substring(0,100))}</div>` : ""}
            </div>
            <span class="port-risk ${p.risk}">${p.risk}</span>
          </div>`;
      }
      html += `</div></div>`;
    }
  }

  body.innerHTML = html;
}

function closeDetail() {
  document.getElementById("detail-body").innerHTML =
    '<div class="detail-hint">Click any node in the graph to inspect it.</div>';
  document.getElementById("detail-title").textContent = "Select a Node";
}

// ─────────────────────────────────────────────────────────────
//  Helpers
// ─────────────────────────────────────────────────────────────
function kv(key, val) {
  return `<div class="detail-row">
    <span class="detail-key">${key}</span>
    <span class="detail-val">${val}</span>
  </div>`;
}

function escHtml(s) {
  return String(s)
    .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
    .replace(/"/g,"&quot;");
}

function truncate(str, len) {
  if (!str) return "";
  return str.length > len ? str.substring(0, len) + "…" : str;
}

function getMaxRisk(ports) {
  const order = ["critical","high","medium","low","info"];
  for (const r of order) {
    if (ports.some(p => p.risk === r)) return r;
  }
  return "none";
}

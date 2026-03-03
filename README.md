# ⬡ ASNMap-X — Visual Attack Surface Mapper

> **⚠ ETHICAL USE ONLY:** Only use this tool on systems/organizations you own or have **explicit written permission** to test. Unauthorized scanning is illegal in most jurisdictions.

---

## 🔍 What It Does

ASNMap-X takes an **organization name**, automatically discovers all their **ASN numbers**, enumerates every **IP range (CIDR block)** they own, performs lightweight **TCP port fingerprinting** on sampled hosts, and renders everything as an **interactive visual graph** of the organization's external attack surface.

### Feature Matrix

| Feature | Details |
|---|---|
| **ASN Discovery** | Queries BGPView API by org name → finds all associated ASNs |
| **IP Enumeration** | Fetches all IPv4 prefix blocks per ASN |
| **Smart Sampling** | Samples hosts per /CIDR — configurable max per block |
| **Port Scanning** | TCP connect scan on 25+ common attack-surface ports |
| **Banner Grabbing** | Reads HTTP headers, SSH banners, service fingerprints |
| **Risk Rating** | 5-tier risk system: Critical / High / Medium / Low / Info |
| **Interactive Graph** | Cytoscape.js — zoom, pan, click, search, highlight |
| **4 Layouts** | Hierarchy (Dagre), Force-directed (CoSE), Circle, Grid |
| **Filters** | By node type, risk level, hosts-with-open-ports-only |
| **Detail Panel** | Click any node for full info — ports, banners, metadata |
| **Export** | JSON, CSV (spreadsheet-ready), PNG screenshot |
| **Job History** | All past scans stored and reloadable in-session |
| **Real-time Progress** | Live progress bar with phase indicator |

### Port Coverage (25 ports)

```
21  FTP        22  SSH        23  Telnet      25  SMTP
53  DNS        80  HTTP       110 POP3        143 IMAP
443 HTTPS      445 SMB        587 SMTP-TLS    993 IMAPS
995 POP3S      1433 MSSQL     1521 Oracle     2375 Docker
3000 Grafana   3306 MySQL     3389 RDP        5432 PostgreSQL
5900 VNC       6379 Redis     8080 HTTP-Alt   8443 HTTPS-Alt
8888 Jupyter   9200 Elasticsearch             27017 MongoDB
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.9+
- Internet connection (for BGPView API)

### Installation

```bash
cd ASNMap-X

# Install Python deps
pip install -r backend/requirements.txt

# Run the server
python backend/app.py
```

Open your browser: **http://localhost:5000**

### One-line start (Linux/Mac)
```bash
pip install -r backend/requirements.txt && python backend/app.py
```

### Windows
```cmd
pip install -r backend\requirements.txt
python backend\app.py
```

---

## ⚙ Configuration

Edit `backend/config.py` to tune behaviour:

```python
SCAN_TIMEOUT       = 1.5   # seconds per port probe
MAX_SCAN_THREADS   = 80    # parallel workers
MAX_HOSTS_PER_CIDR = 10    # IPs sampled per block (None = all)
MAX_CIDR_BLOCKS    = 30    # max CIDRs processed per job
TARGET_PORTS       = [...]  # ports to scan
```

**For faster scans:** Lower `MAX_HOSTS_PER_CIDR` and `MAX_CIDR_BLOCKS`  
**For deeper coverage:** Increase `MAX_HOSTS_PER_CIDR`, lower `SCAN_TIMEOUT`

---

## 🗂 Project Structure

```
ASNMap-X/
├── backend/
│   ├── app.py          ← Flask REST API, job management
│   ├── asnlookup.py    ← ASN discovery + IP enumeration
│   ├── scanner.py      ← TCP port scanning + banner grab
│   ├── config.py       ← All tunable settings
│   └── requirements.txt
├── frontend/
│   ├── index.html      ← Main UI
│   ├── css/
│   │   └── style.css   ← Dark cybersecurity theme
│   └── js/
│       ├── app.js      ← App controller, stats, history
│       ├── graph.js    ← Cytoscape graph builder
│       └── api.js      ← API client + job polling
└── README.md
```

---

## 🌐 API Reference

| Endpoint | Method | Description |
|---|---|---|
| `POST /api/scan` | `{org_name: "Google"}` | Start a new scan job |
| `GET /api/status/<job_id>` | — | Poll job progress |
| `GET /api/result/<job_id>` | — | Get full results |
| `GET /api/export/<job_id>?format=json` | — | Download JSON |
| `GET /api/export/<job_id>?format=csv` | — | Download CSV |
| `GET /api/jobs` | — | List all jobs |

---

## 🔐 Legal & Ethical Use

This tool is designed for:
- **Security professionals** conducting authorized penetration tests
- **Red team operators** with written scope authorization
- **Bug bounty hunters** operating within defined program scope
- **Students** learning network security on their own lab infrastructure

**Never scan** organizations without explicit written authorization.  
Port scanning without permission may violate the **Computer Fraud and Abuse Act (CFAA)**, **Computer Misuse Act**, and equivalent laws in your jurisdiction.

---

## 🛠 Built With

- **Flask** — REST API backend
- **BGPView API** — ASN / prefix data
- **Cytoscape.js** — Interactive graph visualization
- **Python sockets** — TCP connect scanning
- CSS custom properties — Dark terminal theme

---

*ASNMap-X — Week 5 Cybersecurity Portfolio Project*

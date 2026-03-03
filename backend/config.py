# ============================================================
#  ASNMap-X  |  config.py
#  Global configuration — tune these before running
# ============================================================

# ── Scanning ────────────────────────────────────────────────
SCAN_TIMEOUT        = 1.5       # seconds per TCP connect attempt
MAX_SCAN_THREADS    = 80        # parallel port-scan workers
MAX_HOSTS_PER_CIDR  = 10        # max host IPs sampled per /24 (set None for full)
MAX_CIDR_BLOCKS     = 30        # max CIDR blocks processed per job

# Ports to fingerprint (common attack surface ports)
TARGET_PORTS = [
    21, 22, 23, 25, 53, 80, 110, 143,
    443, 445, 587, 993, 995,
    1433, 1521, 2375, 3000, 3306, 3389,
    5432, 5900, 6379, 8080, 8443, 8888,
    9200, 9300, 27017
]

# Service labels by port
PORT_SERVICE_MAP = {
    21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP",
    53: "DNS", 80: "HTTP", 110: "POP3", 143: "IMAP",
    443: "HTTPS", 445: "SMB", 587: "SMTP-TLS",
    993: "IMAPS", 995: "POP3S",
    1433: "MSSQL", 1521: "Oracle", 2375: "Docker",
    3000: "NodeJS/Grafana", 3306: "MySQL",
    3389: "RDP", 5432: "PostgreSQL",
    5900: "VNC", 6379: "Redis",
    8080: "HTTP-Alt", 8443: "HTTPS-Alt",
    8888: "Jupyter/Alt",
    9200: "Elasticsearch", 9300: "Elasticsearch",
    27017: "MongoDB"
}

# Risk ratings per service
HIGH_RISK_PORTS  = {23, 3389, 5900, 6379, 27017, 9200, 2375, 445}
MED_RISK_PORTS   = {21, 3306, 5432, 1433, 1521, 3000, 8888}
LOW_RISK_PORTS   = {80, 8080}
SECURE_PORTS     = {22, 443, 587, 993, 995, 8443}

# ── API ─────────────────────────────────────────────────────
# Data sources (BGPView removed — unreliable/blocked in many regions)
RIPE_STAT_BASE  = "https://stat.ripe.net/data"   # Primary — RIPE NCC
ARIN_RDAP_BASE  = "https://rdap.arin.net/registry" # Fallback — ARIN
HE_BGP_BASE     = "https://bgp.he.net"            # Last resort — Hurricane Electric
REQUEST_TIMEOUT = 10
REQUEST_HEADERS = {"User-Agent": "ASNMap-X/1.0 (Security Research Tool)"}

# ── Flask ────────────────────────────────────────────────────
FLASK_HOST   = "0.0.0.0"
FLASK_PORT   = 5000
FLASK_DEBUG  = False

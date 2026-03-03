# ============================================================
#  ASNMap-X  |  scanner.py
#  TCP connect port fingerprinting + banner grabbing
# ============================================================

import socket
import ssl
import concurrent.futures
import threading
import logging
import time
from typing import List, Dict, Any, Optional

from config import (
    SCAN_TIMEOUT, MAX_SCAN_THREADS, TARGET_PORTS,
    PORT_SERVICE_MAP, HIGH_RISK_PORTS, MED_RISK_PORTS,
    LOW_RISK_PORTS, SECURE_PORTS
)

log = logging.getLogger("scanner")
_scan_lock = threading.Lock()


# ─────────────────────────────────────────────────────────────
#  Risk rating helper
# ─────────────────────────────────────────────────────────────
def rate_port(port: int) -> str:
    if port in HIGH_RISK_PORTS:  return "critical"
    if port in MED_RISK_PORTS:   return "high"
    if port in LOW_RISK_PORTS:   return "medium"
    if port in SECURE_PORTS:     return "info"
    return "low"


# ─────────────────────────────────────────────────────────────
#  Banner grabbing
# ─────────────────────────────────────────────────────────────
def _grab_banner(ip: str, port: int) -> str:
    """Attempt to read a banner / HTTP header from open port."""
    banner = ""
    try:
        ctx = ssl.create_default_context() if port in (443, 8443, 993, 995, 465) else None
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(SCAN_TIMEOUT)

        if ctx:
            s = ctx.wrap_socket(s, server_hostname=ip)

        s.connect((ip, port))

        # For HTTP-like ports, send a HEAD request
        if port in (80, 8080, 8888, 3000):
            s.send(b"HEAD / HTTP/1.0\r\nHost: " + ip.encode() + b"\r\n\r\n")
        elif port in (443, 8443):
            s.send(b"HEAD / HTTP/1.0\r\nHost: " + ip.encode() + b"\r\n\r\n")
        else:
            # Generic: just listen for banner
            pass

        data = s.recv(512)
        banner = data.decode("utf-8", errors="replace").strip()[:200]
        s.close()
    except Exception:
        pass
    return banner


# ─────────────────────────────────────────────────────────────
#  Single port scan
# ─────────────────────────────────────────────────────────────
def scan_port(ip: str, port: int) -> Optional[Dict]:
    """
    TCP connect scan one (ip, port).
    Returns dict if open, None if closed/filtered.
    """
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(SCAN_TIMEOUT)
        result = s.connect_ex((ip, port))
        s.close()

        if result == 0:
            service = PORT_SERVICE_MAP.get(port, f"port-{port}")
            risk    = rate_port(port)
            banner  = _grab_banner(ip, port)
            return {
                "port":    port,
                "service": service,
                "risk":    risk,
                "banner":  banner,
                "state":   "open"
            }
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────────────────────
#  Scan one host across all target ports
# ─────────────────────────────────────────────────────────────
def scan_host(ip: str, ports: List[int] = None) -> Dict:
    """
    Scans all target ports on one IP.
    Returns: {ip, open_ports: [...], risk_score: int, state}
    """
    if ports is None:
        ports = TARGET_PORTS

    open_ports = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
        futures = {ex.submit(scan_port, ip, p): p for p in ports}
        for f in concurrent.futures.as_completed(futures):
            r = f.result()
            if r:
                open_ports.append(r)

    # Compute a simple risk score (higher = more exposed)
    risk_weights = {"critical": 10, "high": 6, "medium": 3, "low": 1, "info": 0}
    risk_score = sum(risk_weights.get(p["risk"], 0) for p in open_ports)

    return {
        "ip":         ip,
        "open_ports": sorted(open_ports, key=lambda x: x["port"]),
        "port_count": len(open_ports),
        "risk_score": risk_score,
        "state":      "up" if open_ports else "filtered"
    }


# ─────────────────────────────────────────────────────────────
#  Batch scan of the entire enumerated surface
# ─────────────────────────────────────────────────────────────
def scan_attack_surface(enumeration: Dict, progress_cb=None) -> Dict:
    """
    Takes the result from asnlookup.enumerate_attack_surface()
    and adds scan results for all sampled hosts.

    Mutates and returns the same dict with scan_results added.
    """
    def _prog(pct, msg):
        if progress_cb:
            progress_cb(pct, msg)

    all_hosts = []
    for asn in enumeration.get("asns", []):
        for prefix in asn.get("prefixes", []):
            for host in prefix.get("hosts", []):
                all_hosts.append({
                    "ip":     host,
                    "asn":    asn["asn"],
                    "prefix": prefix["prefix"]
                })

    total = len(all_hosts)
    if total == 0:
        _prog(100, "No hosts to scan.")
        enumeration["scan_summary"] = {"total_hosts": 0, "hosts_up": 0, "open_port_count": 0}
        return enumeration

    _prog(5, f"Starting port scan on {total} hosts...")
    scanned = []
    completed = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_SCAN_THREADS) as ex:
        future_map = {ex.submit(scan_host, h["ip"]): h for h in all_hosts}

        for future in concurrent.futures.as_completed(future_map):
            meta    = future_map[future]
            result  = future.result()
            result["asn"]    = meta["asn"]
            result["prefix"] = meta["prefix"]
            scanned.append(result)

            completed += 1
            pct = 5 + int((completed / total) * 90)
            if completed % max(1, total // 20) == 0:
                _prog(pct, f"Scanned {completed}/{total} hosts...")

    # Attach results back to the enumeration structure
    scan_index = {r["ip"]: r for r in scanned}
    for asn in enumeration["asns"]:
        for prefix in asn["prefixes"]:
            enriched = []
            for ip in prefix.get("hosts", []):
                scan = scan_index.get(ip, {"ip": ip, "open_ports": [], "port_count": 0,
                                           "risk_score": 0, "state": "unknown"})
                enriched.append(scan)
            prefix["scan_results"] = enriched

    hosts_up      = sum(1 for r in scanned if r["state"] == "up")
    open_ports_ct = sum(r["port_count"] for r in scanned)
    max_risk      = max((r["risk_score"] for r in scanned), default=0)

    enumeration["scan_summary"] = {
        "total_hosts":     total,
        "hosts_up":        hosts_up,
        "open_port_count": open_ports_ct,
        "max_risk_score":  max_risk,
        "scanned_at":      time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    }

    _prog(100, f"Scan complete. {hosts_up}/{total} hosts responded. {open_ports_ct} open ports found.")
    return enumeration

# ============================================================
#  ASNMap-X  |  asnlookup.py
#  ASN discovery and IP range enumeration
#
#  Data sources (in priority order, with fallbacks):
#    1. RIPE NCC Stat API  — stat.ripe.net  (global, reliable)
#    2. ARIN RDAP          — rdap.arin.net   (Americas fallback)
#    3. Hurricane Electric — bgp.he.net      (scrape fallback)
# ============================================================

import requests
import ipaddress
import time
import re
import logging
from typing import List, Dict, Any, Optional
from config import (REQUEST_TIMEOUT, REQUEST_HEADERS,
                    MAX_CIDR_BLOCKS, MAX_HOSTS_PER_CIDR)

log = logging.getLogger("asnlookup")

# ── API base URLs ────────────────────────────────────────────
RIPE_STAT_BASE  = "https://stat.ripe.net/data"
ARIN_RDAP_BASE  = "https://rdap.arin.net/registry"
HE_BGP_BASE     = "https://bgp.he.net"

SESSION = requests.Session()
SESSION.headers.update(REQUEST_HEADERS)


# ─────────────────────────────────────────────────────────────
#  Helper: safe GET with timeout
# ─────────────────────────────────────────────────────────────
def _get(url: str, params: dict = None, timeout: int = None) -> Optional[dict]:
    try:
        r = SESSION.get(url, params=params, timeout=timeout or REQUEST_TIMEOUT)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        log.debug(f"[HTTP] GET {url} failed: {e}")
        return None


# ─────────────────────────────────────────────────────────────
#  SOURCE 1 — RIPE Stat: search org name → ASN list
#  Endpoint: /searchcomplete/data.json?term=<name>
# ─────────────────────────────────────────────────────────────
def _ripe_search_asns(org_name: str) -> List[Dict]:
    log.info(f"[RIPE] Searching for '{org_name}'")
    data = _get(f"{RIPE_STAT_BASE}/searchcomplete/data.json",
                params={"term": org_name, "limit": 20})
    if not data:
        return []

    results = []
    seen = set()

    for category in data.get("data", {}).get("categories", []):
        for suggestion in category.get("suggestions", []):
            # RIPE returns type "asn" entries like "AS13335 - CLOUDFLARENET"
            value = suggestion.get("value", "")
            label = suggestion.get("label", "")
            if not value.upper().startswith("AS"):
                continue
            try:
                asn_num = int(re.sub(r"[^0-9]", "", value.split()[0]))
            except (ValueError, IndexError):
                continue
            if asn_num in seen:
                continue
            seen.add(asn_num)
            # Parse name from label "AS13335 - CLOUDFLARENET"
            name = label.split(" - ", 1)[1].strip() if " - " in label else label
            results.append({
                "asn":         asn_num,
                "name":        name,
                "description": name,
                "country":     "",
                "source":      "RIPE-search"
            })

    log.info(f"[RIPE] Found {len(results)} ASNs for '{org_name}'")
    return results


# ─────────────────────────────────────────────────────────────
#  SOURCE 2 — ARIN RDAP: search org name → ASN list
#  Endpoint: /entities?fn=<name>&type=organization
# ─────────────────────────────────────────────────────────────
def _arin_search_asns(org_name: str) -> List[Dict]:
    log.info(f"[ARIN] Searching entities for '{org_name}'")
    data = _get(f"{ARIN_RDAP_BASE}/entities",
                params={"fn": org_name, "type": "organization"})
    if not data:
        return []

    results = []
    seen = set()
    handles = []

    for entity in data.get("entitySearchResults", [])[:5]:
        handle = entity.get("handle", "")
        if handle:
            handles.append((handle, entity))

    for handle, entity in handles:
        # Fetch the org's autnum registrations
        asn_data = _get(f"{ARIN_RDAP_BASE}/entity/{handle}")
        if not asn_data:
            continue
        for link in asn_data.get("links", []):
            href = link.get("href", "")
            m = re.search(r"/autnum/(\d+)", href)
            if m:
                asn_num = int(m.group(1))
                if asn_num not in seen:
                    seen.add(asn_num)
                    name = ""
                    for vcard in entity.get("vcardArray", [[], []])[1]:
                        if vcard[0] == "fn":
                            name = vcard[3]
                    results.append({
                        "asn":         asn_num,
                        "name":        name or handle,
                        "description": name or handle,
                        "country":     "",
                        "source":      "ARIN-RDAP"
                    })
        time.sleep(0.2)

    log.info(f"[ARIN] Found {len(results)} ASNs for '{org_name}'")
    return results


# ─────────────────────────────────────────────────────────────
#  SOURCE 3 — Hurricane Electric scrape (last resort)
#  bgp.he.net/search?search[search]=<name>&commit=Search
# ─────────────────────────────────────────────────────────────
def _he_search_asns(org_name: str) -> List[Dict]:
    log.info(f"[HE] Scraping bgp.he.net for '{org_name}'")
    try:
        r = SESSION.get(
            f"{HE_BGP_BASE}/search",
            params={"search[search]": org_name, "commit": "Search"},
            timeout=REQUEST_TIMEOUT
        )
        r.raise_for_status()
        html = r.text
    except Exception as e:
        log.debug(f"[HE] Scrape failed: {e}")
        return []

    # Parse rows like: /AS13335  CLOUDFLARENET  US  ...
    pattern = re.compile(r'/AS(\d+)"[^>]*>\s*AS\d+\s*</a>\s*</td>\s*<td[^>]*>([^<]+)</td>')
    results = []
    seen = set()
    for m in pattern.finditer(html):
        asn_num = int(m.group(1))
        name    = m.group(2).strip()
        if asn_num not in seen:
            seen.add(asn_num)
            results.append({
                "asn":         asn_num,
                "name":        name,
                "description": name,
                "country":     "",
                "source":      "HE-BGP"
            })

    log.info(f"[HE] Found {len(results)} ASNs for '{org_name}'")
    return results[:15]


# ─────────────────────────────────────────────────────────────
#  Master ASN search — tries all sources
# ─────────────────────────────────────────────────────────────
def search_asns_by_org(org_name: str) -> List[Dict]:
    """
    Tries RIPE Stat → ARIN RDAP → HE scrape in order.
    Returns the first non-empty result set.
    """
    for fn, label in [
        (_ripe_search_asns, "RIPE Stat"),
        (_arin_search_asns, "ARIN RDAP"),
        (_he_search_asns,   "Hurricane Electric"),
    ]:
        results = fn(org_name)
        if results:
            log.info(f"[ASN] Using results from {label}")
            return results
        log.warning(f"[ASN] {label} returned no results, trying next source...")

    log.error(f"[ASN] All sources exhausted for '{org_name}'")
    return []


# ─────────────────────────────────────────────────────────────
#  Get IPv4 prefixes for one ASN
#  Primary:  RIPE Stat announced-prefixes
#  Fallback: ARIN RDAP autnum
# ─────────────────────────────────────────────────────────────
def _ripe_get_prefixes(asn_num: int) -> List[Dict]:
    data = _get(f"{RIPE_STAT_BASE}/announced-prefixes/data.json",
                params={"resource": f"AS{asn_num}"})
    if not data:
        return []
    prefixes = []
    for p in data.get("data", {}).get("prefixes", [])[:MAX_CIDR_BLOCKS]:
        prefix_str = p.get("prefix", "")
        # Only IPv4
        if ":" in prefix_str:   # skip IPv6
            continue
        prefixes.append({
            "prefix":      prefix_str,
            "name":        "",
            "description": f"AS{asn_num} announced prefix",
            "country":     "",
            "parent":      "",
        })
    return prefixes


def _arin_get_prefixes(asn_num: int) -> List[Dict]:
    data = _get(f"{ARIN_RDAP_BASE}/autnum/{asn_num}")
    if not data:
        return []
    prefixes = []
    for net_link in data.get("links", []):
        href = net_link.get("href", "")
        if "/ip/" not in href:
            continue
        net_data = _get(href)
        if not net_data:
            continue
        cidr = net_data.get("cidr0_cidrs", [{}])[0]
        if cidr:
            v4 = cidr.get("v4prefix", "")
            length = cidr.get("length", "")
            if v4 and length:
                prefixes.append({
                    "prefix":      f"{v4}/{length}",
                    "name":        net_data.get("name", ""),
                    "description": net_data.get("name", ""),
                    "country":     "",
                    "parent":      "",
                })
        if len(prefixes) >= MAX_CIDR_BLOCKS:
            break
    return prefixes


def get_asn_prefixes(asn_num: int) -> List[Dict]:
    log.info(f"[PREFIX] Fetching for AS{asn_num}")
    prefixes = _ripe_get_prefixes(asn_num)
    if not prefixes:
        log.warning(f"[PREFIX] RIPE empty for AS{asn_num}, trying ARIN...")
        prefixes = _arin_get_prefixes(asn_num)
    log.info(f"[PREFIX] AS{asn_num}: {len(prefixes)} prefixes found")
    return prefixes


# ─────────────────────────────────────────────────────────────
#  Sample host IPs from a CIDR block
# ─────────────────────────────────────────────────────────────
def sample_hosts_from_cidr(cidr: str,
                            max_hosts: Optional[int] = MAX_HOSTS_PER_CIDR) -> List[str]:
    try:
        net = ipaddress.ip_network(cidr, strict=False)
    except ValueError as e:
        log.warning(f"[CIDR] Invalid CIDR {cidr}: {e}")
        return []

    hosts = list(net.hosts())
    if not hosts:
        return []

    if max_hosts and len(hosts) > max_hosts:
        step = max(1, len(hosts) // max_hosts)
        hosts = [hosts[i] for i in range(0, len(hosts), step)][:max_hosts]

    return [str(h) for h in hosts]


# ─────────────────────────────────────────────────────────────
#  Full enumeration pipeline
# ─────────────────────────────────────────────────────────────
def enumerate_attack_surface(org_name: str, progress_cb=None) -> Dict[str, Any]:
    def _prog(pct, msg):
        if progress_cb:
            progress_cb(pct, msg)
        log.info(f"[{pct}%] {msg}")

    _prog(5, f"Searching ASNs for '{org_name}' via RIPE/ARIN/HE...")
    asns = search_asns_by_org(org_name)

    if not asns:
        msg = (f"No ASNs found for '{org_name}'. "
               "Try a variation: e.g. 'Cloudflare' → 'CLOUDFLARENET', "
               "'Google' → 'GOOGLE', 'Amazon' → 'AMAZON'.")
        _prog(100, msg)
        return {"org_name": org_name, "asns": [], "error": msg}

    total_asns = len(asns)
    _prog(10, f"Found {total_asns} ASN(s). Enumerating prefixes...")

    for i, asn_obj in enumerate(asns):
        pct = 10 + int((i / total_asns) * 60)
        _prog(pct, f"Prefixes for AS{asn_obj['asn']} ({asn_obj['name']})...")

        prefixes = get_asn_prefixes(asn_obj["asn"])
        time.sleep(0.25)   # be polite

        for p in prefixes:
            hosts = sample_hosts_from_cidr(p["prefix"])
            p["hosts"]      = hosts
            p["host_count"] = len(hosts)

        asn_obj["prefixes"]     = prefixes
        asn_obj["prefix_count"] = len(prefixes)

    total_prefixes = sum(a["prefix_count"] for a in asns)
    _prog(75, f"Enumeration done. {total_asns} ASN(s), {total_prefixes} CIDR block(s).")
    return {"org_name": org_name, "asns": asns}

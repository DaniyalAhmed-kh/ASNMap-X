# ============================================================
#  ASNMap-X  |  test_connectivity.py
#  Run this FIRST to check which data sources are reachable
#  Usage:  python backend/test_connectivity.py
# ============================================================

import requests, sys, time

SOURCES = [
    ("RIPE Stat (primary)",       "https://stat.ripe.net/data/searchcomplete/data.json",
     {"term": "Cloudflare", "limit": 3}),
    ("RIPE announced-prefixes",   "https://stat.ripe.net/data/announced-prefixes/data.json",
     {"resource": "AS13335"}),
    ("ARIN RDAP (fallback)",      "https://rdap.arin.net/registry/entities",
     {"fn": "Cloudflare", "type": "organization"}),
    ("Hurricane Electric (last)", "https://bgp.he.net/search",
     {"search[search]": "Cloudflare", "commit": "Search"}),
]

HEADERS = {"User-Agent": "ASNMap-X/1.0 (connectivity test)"}

print("\n⬡  ASNMap-X — Connectivity Diagnostic")
print("=" * 52)

all_ok = False
for label, url, params in SOURCES:
    try:
        t0 = time.time()
        r  = requests.get(url, params=params, headers=HEADERS, timeout=8)
        ms = int((time.time() - t0) * 1000)
        status = "✅  OK" if r.status_code < 400 else f"⚠  HTTP {r.status_code}"
        if r.status_code < 400:
            all_ok = True
        print(f"{status}  {label:35s}  {ms}ms")
    except requests.exceptions.ConnectionError:
        print(f"❌  BLOCKED/DOWN  {label}")
    except requests.exceptions.Timeout:
        print(f"⏱  TIMEOUT       {label}")
    except Exception as e:
        print(f"❌  ERROR         {label}  →  {e}")

print("=" * 52)
if all_ok:
    print("✅  At least one source reachable — ASNMap-X should work.")
else:
    print("❌  ALL sources unreachable.")
    print("   → Try connecting via VPN or a different network.")
    print("   → Or run the backend on a cloud VPS (DigitalOcean, Vultr, etc.)")

# ── Quick real lookup test ───────────────────────────────────
print("\n⬡  Quick ASN lookup test (Cloudflare → AS13335)...")
try:
    r = requests.get(
        "https://stat.ripe.net/data/searchcomplete/data.json",
        params={"term": "Cloudflare", "limit": 5},
        headers=HEADERS, timeout=8
    )
    data = r.json()
    found = []
    for cat in data.get("data", {}).get("categories", []):
        for s in cat.get("suggestions", []):
            v = s.get("value", "")
            if v.upper().startswith("AS"):
                found.append(v)
    if found:
        print(f"   Found: {', '.join(found[:5])}")
        print("   ✅  RIPE search is working correctly!\n")
    else:
        print("   ⚠  RIPE reachable but no ASNs found — unexpected.\n")
except Exception as e:
    print(f"   ❌  RIPE test failed: {e}\n")

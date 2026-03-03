# ============================================================
#  ASNMap-X  |  app.py
#  Flask REST API — job management + serving frontend
# ============================================================

import os, sys, uuid, json, logging, threading, time
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from asnlookup import enumerate_attack_surface
from scanner    import scan_attack_surface
from config     import FLASK_HOST, FLASK_PORT, FLASK_DEBUG

# ── Logging ─────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(name)-12s  %(levelname)-8s  %(message)s"
)
log = logging.getLogger("app")

# ── Flask app ────────────────────────────────────────────────
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
app = Flask(__name__, static_folder=FRONTEND_DIR)
CORS(app)

# ── In-memory job store ──────────────────────────────────────
# job_id -> {status, phase, progress, message, result, error}
jobs: dict = {}


# ─────────────────────────────────────────────────────────────
#  Static frontend
# ─────────────────────────────────────────────────────────────
@app.route("/")
def root():
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.route("/<path:path>")
def static_files(path):
    return send_from_directory(FRONTEND_DIR, path)


# ─────────────────────────────────────────────────────────────
#  POST /api/scan  →  start a new job
# ─────────────────────────────────────────────────────────────
@app.route("/api/scan", methods=["POST"])
def start_scan():
    body = request.get_json(force=True) or {}
    org  = (body.get("org_name") or "").strip()

    if not org:
        return jsonify({"error": "org_name is required"}), 400

    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "job_id":   job_id,
        "org_name": org,
        "status":   "queued",
        "phase":    "init",
        "progress": 0,
        "message":  "Job queued",
        "result":   None,
        "error":    None,
        "created":  time.time()
    }

    t = threading.Thread(target=_run_job, args=(job_id, org), daemon=True)
    t.start()

    return jsonify({"job_id": job_id, "status": "queued"}), 202


# ─────────────────────────────────────────────────────────────
#  GET /api/status/<job_id>
# ─────────────────────────────────────────────────────────────
@app.route("/api/status/<job_id>")
def job_status(job_id):
    if job_id not in jobs:
        return jsonify({"error": "Job not found"}), 404
    j = jobs[job_id]
    # Don't return full result here — only metadata
    return jsonify({
        "job_id":   j["job_id"],
        "org_name": j["org_name"],
        "status":   j["status"],
        "phase":    j["phase"],
        "progress": j["progress"],
        "message":  j["message"],
        "error":    j["error"],
        "created":  j["created"]
    })


# ─────────────────────────────────────────────────────────────
#  GET /api/result/<job_id>
# ─────────────────────────────────────────────────────────────
@app.route("/api/result/<job_id>")
def job_result(job_id):
    if job_id not in jobs:
        return jsonify({"error": "Job not found"}), 404
    j = jobs[job_id]
    if j["status"] != "complete":
        return jsonify({"error": "Job not yet complete", "status": j["status"]}), 409
    return jsonify(j["result"])


# ─────────────────────────────────────────────────────────────
#  GET /api/export/<job_id>?format=json|csv
# ─────────────────────────────────────────────────────────────
@app.route("/api/export/<job_id>")
def export_result(job_id):
    if job_id not in jobs:
        return jsonify({"error": "Job not found"}), 404
    j = jobs[job_id]
    if j["status"] != "complete":
        return jsonify({"error": "Job not complete"}), 409

    fmt = request.args.get("format", "json").lower()

    if fmt == "json":
        from flask import Response
        return Response(
            json.dumps(j["result"], indent=2),
            mimetype="application/json",
            headers={"Content-Disposition": f'attachment; filename="asnmap_{j["org_name"]}.json"'}
        )

    elif fmt == "csv":
        from flask import Response
        import io, csv
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["org", "asn", "asn_name", "prefix", "ip", "port", "service", "risk", "banner"])
        for asn in j["result"].get("asns", []):
            for prefix in asn.get("prefixes", []):
                for scan in prefix.get("scan_results", []):
                    for p in scan.get("open_ports", []):
                        writer.writerow([
                            j["org_name"], asn["asn"], asn["name"],
                            prefix["prefix"], scan["ip"],
                            p["port"], p["service"], p["risk"],
                            p.get("banner", "")[:80]
                        ])
        csv_data = out.getvalue()
        return Response(
            csv_data, mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="asnmap_{j["org_name"]}.csv"'}
        )

    return jsonify({"error": "Unknown format"}), 400


# ─────────────────────────────────────────────────────────────
#  GET /api/jobs  →  list all jobs (summary)
# ─────────────────────────────────────────────────────────────
@app.route("/api/jobs")
def list_jobs():
    summary = []
    for j in sorted(jobs.values(), key=lambda x: -x["created"]):
        summary.append({
            "job_id":   j["job_id"],
            "org_name": j["org_name"],
            "status":   j["status"],
            "progress": j["progress"],
            "created":  j["created"]
        })
    return jsonify(summary)


# ─────────────────────────────────────────────────────────────
#  Background job worker
# ─────────────────────────────────────────────────────────────
def _run_job(job_id: str, org_name: str):
    j = jobs[job_id]

    def set_progress(pct, msg):
        j["progress"] = pct
        j["message"]  = msg

    try:
        j["status"] = "running"
        j["phase"]  = "enumeration"
        set_progress(2, "Starting ASN enumeration...")

        # Phase 1: enumerate
        def enum_prog(pct, msg):
            # Map enumeration progress 0-100 → job progress 0-50
            set_progress(int(pct * 0.5), msg)

        surface = enumerate_attack_surface(org_name, progress_cb=enum_prog)

        if surface.get("error"):
            j["status"] = "failed"
            j["error"]  = surface["error"]
            set_progress(100, surface["error"])
            return

        # Phase 2: scan
        j["phase"] = "scanning"
        set_progress(50, "Enumeration complete. Starting port scan...")

        def scan_prog(pct, msg):
            # Map scan progress 0-100 → job progress 50-98
            set_progress(50 + int(pct * 0.48), msg)

        surface = scan_attack_surface(surface, progress_cb=scan_prog)

        j["result"] = surface
        j["status"] = "complete"
        j["phase"]  = "done"
        set_progress(100, f"Complete. {surface['scan_summary']['hosts_up']} hosts up, "
                          f"{surface['scan_summary']['open_port_count']} open ports.")

    except Exception as e:
        log.exception(f"Job {job_id} crashed: {e}")
        j["status"] = "failed"
        j["error"]  = str(e)
        set_progress(100, f"Error: {e}")


# ─────────────────────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("""
  █████╗ ███████╗███╗   ██╗███╗   ███╗ █████╗ ██████╗      ██╗  ██╗
 ██╔══██╗██╔════╝████╗  ██║████╗ ████║██╔══██╗██╔══██╗     ╚██╗██╔╝
 ███████║███████╗██╔██╗ ██║██╔████╔██║███████║██████╔╝      ╚███╔╝ 
 ██╔══██║╚════██║██║╚██╗██║██║╚██╔╝██║██╔══██║██╔═══╝       ██╔██╗ 
 ██║  ██║███████║██║ ╚████║██║ ╚═╝ ██║██║  ██║██║          ██╔╝ ██╗
 ╚═╝  ╚═╝╚══════╝╚═╝  ╚═══╝╚═╝     ╚═╝╚═╝  ╚═╝╚═╝          ╚═╝  ╚═╝
                Visual Attack Surface Mapper — v1.0
     ⚠  Use only on systems you own or have written permission to test.
    """)
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=FLASK_DEBUG, threaded=True)

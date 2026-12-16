# SECTION: Health and backup
# VERSION: 1.0
# OWNS: Health checks, system health, database backup download.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Health and backup'
VERSION = '1.0'

import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    audit,
    db,
    get_all_cfg,
    now_ist,
    num,
    out_iso,
    require)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'batches': ['fetch_batches'],
}

@app.route("/api/health")
def health():
    try:
        with db() as conn:
            name = conn.execute("SELECT current_database() AS d").fetchone()["d"]
        return jsonify({"status": "connected", "database": name})
    except Exception:
        app.logger.exception("Database connection failed")
        return jsonify({"status": "error", "message": "Database connection failed. Check local settings."}), 500

_STARTED = time.time()

@app.route("/api/system-health")
def system_health():
    require({"admin", "supervisor", "qc_supervisor"})
    t0 = time.time()
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT current_database() AS d, now() AS n")
        r = cur.fetchone()
        db_ms = round((time.time() - t0) * 1000, 1)
        cur.execute("SELECT max(at) AS m FROM audit_log WHERE action NOT IN ('LOGIN','LOGOUT','LOGIN FAILED')")
        last_write = cur.fetchone()["m"]
        cur.execute("SELECT max(at) AS m FROM audit_log WHERE action='BACKUP'")
        last_backup = cur.fetchone()["m"]
        cur.execute("SELECT count(*) AS n FROM alerts WHERE status='Open'")
        open_alerts = cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM samples WHERE status='Pending Approval'")
        pend_qc = cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM handovers WHERE status='Pending'")
        pend_ho = cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM batches WHERE status='Completed'")
        pend_ver = cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM batches WHERE status='Verified'")
        pend_rel = cur.fetchone()["n"]
    return jsonify({"server": "ok", "database": r["d"], "dbOk": True, "dbMs": db_ms, "serverNow": out_iso(r["n"]),
                    "uptimeMin": round((time.time() - _STARTED) / 60, 1), "lastWrite": out_iso(last_write),
                    "lastBackup": out_iso(last_backup), "openAlerts": open_alerts, "pendingQc": pend_qc,
                    "pendingHandovers": pend_ho, "pendingVerify": pend_ver, "pendingRelease": pend_rel,
                    "user": g.user["id"], "role": g.user["role"]})

@app.route("/api/backup")
def backup():
    require({"admin"})
    with db() as conn:
        cur = conn.cursor()
        data = {"exportedAt": now_ist().isoformat(), "cfg": get_all_cfg(cur), "batches": fetch_batches(cur)}
        for t in ("samples", "sample_history", "handovers", "alerts", "batch_consumption", "batch_sources", "qc_results",
                  "material_transactions", "col_equipment", "col_readings", "flaker_grades", "flaker_entries", "audit_log"):
            cur.execute("SELECT * FROM " + t + " ORDER BY 1")
            data[t] = [{k: (num(x) if isinstance(x, Decimal) else (x.isoformat() if isinstance(x, datetime) else x))
                        for k, x in r.items()} for r in cur.fetchall()]
        audit(cur, "BACKUP", "JSON export downloaded")
    resp = jsonify(data)
    resp.headers["Content-Disposition"] = "attachment; filename=mangalam_export_%s.json" % now_ist().strftime("%Y-%m-%d")
    return resp

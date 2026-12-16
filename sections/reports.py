# SECTION: Reports
# VERSION: 1.0
# OWNS: Traceability reports (R-501 -> R-601 trace and links).
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Reports'
VERSION = '1.0'

from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ApiError,
    _page_args,
    db,
    num,
    out_iso,
    require)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'batches': ['get_batch'],
}

@app.route("/api/trace")
def trace():
    """Backward trace of an R-601 batch (which R-501 batches fed it) or forward trace of an R-501 batch (where its material went)."""
    require()
    no = request.args.get("no", "").strip()
    with db() as conn:
        cur = conn.cursor()
        b = get_batch(cur, no, lock=False)
        if b["process"] == "Dehydrogenation":
            cur.execute("SELECT s.src_batch, s.kg, x.reactor, x.status, x.yield_pct, x.release_decision FROM batch_sources s "
                        "JOIN batches x ON x.batch_no = s.src_batch WHERE s.batch_no=%s ORDER BY s.id", (no,))
            rows = [{"batch": r["src_batch"], "reactor": r["reactor"], "kg": num(r["kg"]), "status": r["status"], "yield": num(r["yield_pct"])}
                    for r in cur.fetchall()]
            return jsonify({"no": no, "process": b["process"], "direction": "backward", "rows": rows})
        if b["process"] == "Saponification":
            cur.execute("SELECT s.batch_no, s.kg, x.reactor, x.status, x.yield_pct FROM batch_sources s "
                        "JOIN batches x ON x.batch_no = s.batch_no WHERE s.src_batch=%s ORDER BY s.id", (no,))
            rows = [{"batch": r["batch_no"], "reactor": r["reactor"], "kg": num(r["kg"]), "status": r["status"], "yield": num(r["yield_pct"])}
                    for r in cur.fetchall()]
            return jsonify({"no": no, "process": b["process"], "direction": "forward", "rows": rows})
    raise ApiError("Trace is available for Saponification (R-501) and Dehydrogenation (R-601) batches.")

@app.route("/api/trace-links")
def trace_links():
    require()
    q, off, lim = _page_args()
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT s.src_batch, s.batch_no, s.kg, s.at, a.reactor AS src_reactor, a.status AS src_status, "
                    "d.reactor AS dst_reactor, d.status AS dst_status, d.yield_pct FROM batch_sources s "
                    "JOIN batches a ON a.batch_no = s.src_batch JOIN batches d ON d.batch_no = s.batch_no "
                    "WHERE (s.src_batch || ' ' || s.batch_no) ILIKE %s ORDER BY s.id DESC OFFSET %s LIMIT %s", (q, off, lim + 1))
        rows = cur.fetchall()
    return jsonify({"rows": [{"src": r["src_batch"], "srcReactor": r["src_reactor"], "srcStatus": r["src_status"], "dst": r["batch_no"],
                              "dstReactor": r["dst_reactor"], "dstStatus": r["dst_status"], "kg": num(r["kg"]),
                              "yield": num(r["yield_pct"]), "at": out_iso(r["at"])} for r in rows[:lim]], "hasMore": len(rows) > lim})

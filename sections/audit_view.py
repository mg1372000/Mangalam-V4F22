# SECTION: Audit view
# VERSION: 1.0
# OWNS: Audit trail listing (read only).
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Audit view'
VERSION = '1.0'

from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    _page_args,
    db,
    out_iso,
    require)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
}

@app.route("/api/audit", methods=["GET"])
def list_audit():
    require({"admin", "supervisor", "qc_supervisor"})
    q, off, lim = _page_args()
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM audit_log WHERE (COALESCE(user_id,'') || ' ' || action || ' ' || COALESCE(detail,'')) ILIKE %s "
                    "ORDER BY id DESC OFFSET %s LIMIT %s", (q, off, lim + 1))
        rows = cur.fetchall()
    return jsonify({"rows": [{"at": out_iso(r["at"]), "user": r["user_id"], "role": r["role"], "action": r["action"],
                              "detail": r["detail"] or ""} for r in rows[:lim]], "hasMore": len(rows) > lim})

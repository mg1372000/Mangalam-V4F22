# SECTION: Shift roster and QC list
# VERSION: 1.0
# OWNS: Operators on duty for the running shift (ticked by Shift Supervisor, Manager or Admin) and the permanent QC list (set by QC Manager or Admin).
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Shift roster and QC list'
VERSION = '1.1'

from flask import jsonify, request
from core import app, ApiError, audit, db, require, roster_key, roster_ids, shift_of, now_ist, PROC_NAMES

SECTIONS = list(PROC_NAMES) + ["Column", "Flaker", "DCS"]   # every section keeps its own list of operators on duty

NEEDS_FROM = {}

def roster_by_section(cur):
    out = {x: [] for x in SECTIONS}
    cur.execute("SELECT r.kind, r.user_id FROM duty_roster r JOIN app_users a ON a.id=r.user_id AND a.active WHERE r.kind LIKE 'prod:%%' AND r.shift_key=%s ORDER BY r.user_id", (roster_key(),))
    for r in cur.fetchall():
        sec = r["kind"][5:]
        if sec in out:
            out[sec].append(r["user_id"])
    return out

def roster_state(cur):
    return {"shiftKey": roster_key(), "shift": shift_of(now_ist()), "prod": roster_ids(cur, "prod"), "qc": roster_ids(cur, "qc"),
            "sections": SECTIONS, "bySection": roster_by_section(cur)}

@app.route("/api/roster")
def roster_get():
    require()
    with db() as conn:
        cur = conn.cursor()
        st = roster_state(cur)
        cur.execute("SELECT id, emp_name FROM app_users WHERE active AND role='operator' ORDER BY id")
        st["operators"] = [{"id": r["id"], "name": r["emp_name"] or r["id"]} for r in cur.fetchall()]
        cur.execute("SELECT id, emp_name FROM app_users WHERE active AND role='qc' ORDER BY id")
        st["qcUsers"] = [{"id": r["id"], "name": r["emp_name"] or r["id"]} for r in cur.fetchall()]
    return jsonify(st)

def _set(kind, who_roles, role_needed):
    u = require(who_roles)
    ids = request.get_json(silent=True) or {}
    ids = ids.get("users")
    if not isinstance(ids, list):
        raise ApiError("Send the list of users.")
    ids = sorted({str(x) for x in ids})[:60]
    with db() as conn:
        cur = conn.cursor()
        if ids:
            cur.execute("SELECT id FROM app_users WHERE active AND role=%s AND id = ANY(%s)", (role_needed, ids))
            ok = {r["id"] for r in cur.fetchall()}
            bad = [x for x in ids if x not in ok]
            if bad:
                raise ApiError("Not an active %s: %s." % (role_needed, ", ".join(bad)))
        key = roster_key() if kind == "prod" else "all"
        cur.execute("DELETE FROM duty_roster WHERE kind=%s AND shift_key=%s", (kind, key))
        for x in ids:
            cur.execute("INSERT INTO duty_roster (kind, shift_key, user_id, set_by) VALUES (%s,%s,%s,%s)", (kind, key, x, u["id"]))
        audit(cur, "ROSTER SET" if kind == "prod" else "QC LIST SET", "%s: %s" % (key, ", ".join(ids) or "(empty - everyone allowed)"))
        return jsonify({"ok": True, **roster_state(cur)})

@app.route("/api/roster/prod", methods=["POST"])
def roster_prod():
    """Body {"sections": {"Isomerisation": ["op1","op2"], ...}} replaces the lists of the sections sent (other sections stay).
    Old form {"users": [...]} (all sections) is still accepted."""
    u = require({"supervisor", "manager", "admin"})
    b = request.get_json(silent=True) or {}
    secs = b.get("sections")
    if secs is None:
        if not isinstance(b.get("users"), list):
            raise ApiError("Send the operators for each section.")
        secs = {x: b["users"] for x in SECTIONS}
    if not isinstance(secs, dict):
        raise ApiError("Send the operators for each section.")
    for k, v in secs.items():
        if k not in SECTIONS:
            raise ApiError("Unknown section: %s." % k)
        if not isinstance(v, list):
            raise ApiError("Send the operators of %s as a list." % k)
    allids = sorted({str(x) for v in secs.values() for x in v})
    with db() as conn:
        cur = conn.cursor()
        if allids:
            cur.execute("SELECT id FROM app_users WHERE active AND role='operator' AND id = ANY(%s)", (allids,))
            ok = {r["id"] for r in cur.fetchall()}
            bad = [x for x in allids if x not in ok]
            if bad:
                raise ApiError("Not an active operator: %s." % ", ".join(bad))
        key = roster_key()
        cur.execute("DELETE FROM duty_roster WHERE kind='prod' AND shift_key=%s", (key,))      # old whole-plant list is replaced
        notes = []
        for sec, v in secs.items():
            ids = sorted({str(x) for x in v})[:30]
            cur.execute("DELETE FROM duty_roster WHERE kind=%s AND shift_key=%s", ("prod:" + sec, key))
            for x in ids:
                cur.execute("INSERT INTO duty_roster (kind, shift_key, user_id, set_by) VALUES (%s,%s,%s,%s)", ("prod:" + sec, key, x, u["id"]))
            notes.append("%s=%s" % (sec, ",".join(ids) or "(everyone)"))
        audit(cur, "ROSTER SET", "%s: %s" % (key, "; ".join(notes)))
        return jsonify({"ok": True, **roster_state(cur)})

@app.route("/api/roster/qc", methods=["POST"])
def roster_qc():
    return _set("qc", {"qc_supervisor", "admin"}, "qc")

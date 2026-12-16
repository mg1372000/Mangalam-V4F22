# SECTION: Suggestions
# VERSION: 1.0
# OWNS: Suggestion submit, my suggestions, approved list, review queue, decisions, attachments.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Suggestions'
VERSION = '1.0'

import base64
import re
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ApiError,
    _limit,
    audit,
    db,
    now_ist,
    out_iso,
    require)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'users': ['_txt', 'assigned_to', 'hist_add', 'hist_get', 'may_review', 'my_profile', 'org_names', 'scope_depts'],
    'auth': ['profile_out'],
}

SUGGESTION_CATEGORIES = ["Safety", "Quality Improvement", "Production Improvement", "Cost Reduction", "Energy Saving",
                         "Maintenance", "Housekeeping / 5S", "Process Improvement", "Environmental Improvement",
                         "Employee Welfare", "Other"]

ATT_TYPES = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
             "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
             "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}

ATT_MAX = 5 * 1024 * 1024

def _decode_att(a):
    if not a:
        return None
    name = _txt(a.get("name"), "Attachment name", 120, True)
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ATT_TYPES:
        raise ApiError("Attachment type not allowed. Allowed: pdf, png, jpg, xlsx, docx.")
    try:
        data = base64.b64decode(str(a.get("data") or ""), validate=True)
    except Exception:
        raise ApiError("Attachment could not be read.")
    if not data:
        raise ApiError("Attachment is empty.")
    if len(data) > ATT_MAX:
        raise ApiError("Attachment is larger than 5 MB.")
    magic = {"pdf": b"%PDF", "png": b"\x89PNG", "jpg": b"\xff\xd8", "jpeg": b"\xff\xd8", "xlsx": b"PK", "docx": b"PK"}[ext]
    if not data.startswith(magic):
        raise ApiError("The file content does not match its type (%s)." % ext)
    return name.replace("/", "_").replace("\\", "_"), data

def sug_out(r, full=False):
    d = {"id": r["id"], "title": r["title"], "category": r["category"], "plant": r["plant"], "department": r["department"],
         "location": r["location"], "status": r["status"], "managerRemarks": r["manager_remarks"],
         "createdAt": out_iso(r["created_at"]), "decidedAt": out_iso(r["decided_at"]), "decidedBy": r["decided_by"] or "",
         "empName": r["emp_name"], "empNo": r["emp_no"], "loginId": r["login_id"], "hasAtt": bool(r["att_name"]), "attName": r["att_name"] or "",
         "details": r["details"], "benefit": r["benefit"]}
    return d

SUG_COLS = "id,user_id,emp_name,emp_no,login_id,route_dept,plant,department,category,location,title,details,benefit,status,decided_by,decided_at,manager_remarks,att_name,created_at"

@app.route("/api/suggestions/meta")
def sug_meta():
    require()
    with db() as conn:
        cur = conn.cursor()
        pr = profile_out(cur, g.user["id"])
        return jsonify({"categories": SUGGESTION_CATEGORIES, "plants": org_names(cur, "plant"), "departments": org_names(cur, "department"),
                        "profile": pr, "serverNow": out_iso(now_ist()), "assignedTo": assigned_to(cur, pr["department"])})

@app.route("/api/suggestions", methods=["POST"])
def sug_submit():
    u = require()
    b = request.get_json() or {}
    with db() as conn:
        cur = conn.cursor()
        pr = my_profile(cur)
        cat = b.get("category")
        if cat not in SUGGESTION_CATEGORIES:
            raise ApiError("Choose a suggestion category.")
        plant = _txt(b.get("plant"), "Plant", 80, True)
        dept = _txt(b.get("department"), "Department", 80, True)
        if plant not in org_names(cur, "plant"):
            raise ApiError("Plant is not in the Admin list.")
        if dept not in org_names(cur, "department"):
            raise ApiError("Department is not in the Admin list.")
        title = _txt(b.get("title"), "Suggestion title", 150, True)
        details = _txt(b.get("details"), "Suggestion details", 4000, True)
        benefit = _txt(b.get("benefit"), "Expected benefit", 2000)
        loc = _txt(b.get("location"), "Location", 120)
        att = _decode_att(b.get("att"))
        cur.execute("INSERT INTO suggestions (user_id, emp_name, emp_no, login_id, route_dept, plant, department, category, location, title, details, benefit, att_name, att_size, att_data) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                    (u["id"], pr["name"], pr["empNo"], u["id"], pr["department"], plant, dept, cat, loc, title, details, benefit,
                     att[0] if att else None, len(att[1]) if att else None, att[1] if att else None))
        sid = cur.fetchone()["id"]
        hist_add(cur, "suggestion", sid, "Submitted")
        audit(cur, "SUGGESTION SUBMITTED", "#%d %s" % (sid, title[:80]))
        to = assigned_to(cur, pr["department"])
    return jsonify({"ok": True, "id": sid, "assignedTo": to})

def _page():
    try:
        off = max(0, int(request.args.get("offset", 0)))
    except ValueError:
        off = 0
    return off, _limit()

@app.route("/api/suggestions/mine")
def sug_mine():
    u = require()
    off, lim = _page()
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT " + SUG_COLS + " FROM suggestions WHERE user_id=%s ORDER BY id DESC OFFSET %s LIMIT %s", (u["id"], off, lim + 1))
        rows = cur.fetchall()
    return jsonify({"rows": [sug_out(r) for r in rows[:lim]], "hasMore": len(rows) > lim})

@app.route("/api/suggestions/approved")
def sug_approved():
    require()
    off, lim = _page()
    q = "%" + (request.args.get("q", "").strip().replace("%", "").replace("_", "")) + "%"
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT " + SUG_COLS + " FROM suggestions WHERE status='Approved' AND (title ILIKE %s OR details ILIKE %s OR category ILIKE %s OR emp_name ILIKE %s) "
                    "ORDER BY decided_at DESC, id DESC OFFSET %s LIMIT %s", (q, q, q, q, off, lim + 1))
        rows = cur.fetchall()
    return jsonify({"rows": [sug_out(r) for r in rows[:lim]], "hasMore": len(rows) > lim})

@app.route("/api/suggestions/queue")
def sug_queue():
    u = require({"manager", "admin"})
    off, lim = _page()
    status = request.args.get("status", "Pending Approval")
    with db() as conn:
        cur = conn.cursor()
        sc = scope_depts(cur, u)
        cond, par = [], []
        if status != "all":
            cond.append("status=%s"); par.append(status)
        if sc is not None:
            cond.append("route_dept = ANY(%s) AND user_id <> %s"); par += [sorted(sc), u["id"]]
        cur.execute("SELECT " + SUG_COLS + " FROM suggestions" + (" WHERE " + " AND ".join(cond) if cond else "") +
                    " ORDER BY id DESC OFFSET %s LIMIT %s", par + [off, lim + 1])
        rows = cur.fetchall()
    return jsonify({"rows": [sug_out(r) for r in rows[:lim]], "hasMore": len(rows) > lim})

def _sug_get(cur, sid, lock=False):
    cur.execute("SELECT " + SUG_COLS + " FROM suggestions WHERE id=%s" + (" FOR UPDATE" if lock else ""), (sid,))
    r = cur.fetchone()
    if not r:
        raise ApiError("Suggestion not found.", 404)
    return r

def _sug_can_view(cur, u, r):
    if r["user_id"] == u["id"] or u["role"] == "admin" or r["status"] == "Approved":
        return True
    return may_review(cur, u, r["route_dept"], r["user_id"])

@app.route("/api/suggestions/<int:sid>")
def sug_detail(sid):
    u = require()
    with db() as conn:
        cur = conn.cursor()
        r = _sug_get(cur, sid)
        if not _sug_can_view(cur, u, r):
            raise ApiError("Not permitted.", 403)
        d = sug_out(r)
        d["history"] = hist_get(cur, "suggestion", sid)
        d["assignedTo"] = assigned_to(cur, r["route_dept"])
    return jsonify(d)

@app.route("/api/suggestions/<int:sid>/attachment")
def sug_attachment(sid):
    u = require()
    with db() as conn:
        cur = conn.cursor()
        r = _sug_get(cur, sid)
        if not _sug_can_view(cur, u, r):
            raise ApiError("Not permitted.", 403)
        cur.execute("SELECT att_name, att_data FROM suggestions WHERE id=%s", (sid,))
        a = cur.fetchone()
    if not a["att_name"]:
        raise ApiError("No attachment.", 404)
    ext = a["att_name"].rsplit(".", 1)[-1].lower()
    resp = Response(bytes(a["att_data"]), mimetype=ATT_TYPES.get(ext, "application/octet-stream"))
    resp.headers["Content-Disposition"] = 'attachment; filename="%s"' % re.sub(r'[^A-Za-z0-9._ -]', '_', a["att_name"])
    return resp

@app.route("/api/suggestions/<int:sid>/decision", methods=["POST"])
def sug_decision(sid):
    u = require({"manager", "admin"})
    b = request.get_json() or {}
    dec = b.get("decision")
    if dec not in ("approve", "reject"):
        raise ApiError("Choose approve or reject.")
    remarks = _txt(b.get("remarks"), "Remarks", 1000)
    if dec == "reject" and not remarks:
        raise ApiError("Please write a remark when rejecting.")
    with db() as conn:
        cur = conn.cursor()
        r = _sug_get(cur, sid, True)
        if not may_review(cur, u, r["route_dept"], r["user_id"]):
            raise ApiError("This suggestion belongs to a department you do not manage, or it is your own.", 403)
        if r["status"] != "Pending Approval":
            raise ApiError("This suggestion was already %s." % r["status"].lower(), 409)
        st = "Approved" if dec == "approve" else "Rejected"
        cur.execute("UPDATE suggestions SET status=%s, decided_by=%s, decided_at=now(), manager_remarks=%s WHERE id=%s", (st, u["id"], remarks, sid))
        hist_add(cur, "suggestion", sid, st, remarks)
        audit(cur, "SUGGESTION " + st.upper(), "#%d %s" % (sid, r["title"][:80]))
    return jsonify({"ok": True, "status": st})

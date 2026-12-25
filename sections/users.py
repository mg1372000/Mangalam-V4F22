# SECTION: Users
# VERSION: 1.0
# OWNS: User management (create, role, reset password, enable/disable, delete, process access), profiles, departments and Admin-managed organisation lists.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Users'
VERSION = '1.0'

import re
from flask import Flask, jsonify, request, send_from_directory, g, Response
from werkzeug.security import generate_password_hash, check_password_hash

from core import app
from core import (
    ALL_ACCESS,
    ApiError,
    ROLES,
    _USERS,
    audit,
    db,
    out_iso,
    pw_ok,
    require,
    revoke_user_sessions)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'auth': ['profile_out'],
}

def users_list(cur):
    cur.execute("SELECT user_id, department FROM manager_depts ORDER BY department")
    md = {}
    for r in cur.fetchall():
        md.setdefault(r["user_id"], []).append(r["department"])
    cur.execute("SELECT id, role, active, must_change, last_login, processes, view_only, emp_name, emp_no, designation, plant, department, email, (mpin_hash IS NOT NULL) AS mpin_set "
                "FROM app_users ORDER BY id")
    return [{"id": r["id"], "role": r["role"], "active": r["active"], "mustChange": r["must_change"],
             "lastLogin": out_iso(r["last_login"]), "procs": [x for x in (r["processes"] or "").split(",") if x in ALL_ACCESS],
             "viewOnly": [x for x in (r["view_only"] or "").split(",") if x in ALL_ACCESS],
             "name": r["emp_name"] or "", "empNo": r["emp_no"] or "", "designation": r["designation"] or "",
             "plant": r["plant"] or "", "department": r["department"] or "", "email": r["email"] or "",
             "departments": md.get(r["id"], []), "mpinSet": r["mpin_set"]} for r in cur.fetchall()]

@app.route("/api/users", methods=["GET"])
def users_get():
    require({"admin"})
    with db() as conn:
        return jsonify({"users": users_list(conn.cursor())})

def admin_count(cur, active_only=True):
    cur.execute("SELECT count(*) AS n FROM app_users WHERE role='admin'" + (" AND active" if active_only else ""))
    return cur.fetchone()["n"]

@app.route("/api/users", methods=["POST"])
def add_user():
    require({"admin"})
    b = request.get_json() or {}
    uid, pw, role = str(b.get("id", "")).strip(), b.get("password", ""), b.get("role")
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,30}", uid):
        raise ApiError("User ID: 3–30 letters, digits . _ -")
    if not pw_ok(pw):
        raise ApiError("Password must be 8+ characters with letters and digits.")
    if role not in ROLES:
        raise ApiError("Invalid role.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM app_users WHERE id=%s", (uid,))
        if cur.fetchone():
            raise ApiError("User ID already exists. Use Reset password.")
        procs = [p for p in (b.get("processes") or []) if p in ALL_ACCESS]
        prof = clean_profile(cur, b)
        cur.execute("INSERT INTO app_users (id, role, pw_hash, must_change, processes, emp_name, emp_no, designation, plant, department, email) "
                    "VALUES (%s,%s,%s,TRUE,%s,%s,%s,%s,%s,%s,%s)",
                    (uid, role, generate_password_hash(pw), ",".join(procs), prof["name"], prof["empNo"],
                     prof["designation"], prof["plant"], prof["department"], prof["email"]))
        audit(cur, "USER ADDED", "%s (%s)%s" % (uid, role, (" processes: " + ",".join(procs)) if procs else ""))
    return jsonify({"ok": True})

@app.route("/api/users/<uid>/reset-password", methods=["POST"])
def reset_pw(uid):
    require({"admin"})
    pw = (request.get_json() or {}).get("password", "")
    if not pw_ok(pw):
        raise ApiError("Password too weak (8+ characters, letters and digits).")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE app_users SET pw_hash=%s, must_change=TRUE, fails=0, lock_until=NULL WHERE id=%s",
                    (generate_password_hash(pw), uid))
        if cur.rowcount == 0:
            raise ApiError("User not found.", 404)
        revoke_user_sessions(cur, uid)
        audit(cur, "PASSWORD RESET", uid)
    return jsonify({"ok": True})

@app.route("/api/users/<uid>/processes", methods=["POST"])
def set_user_processes(uid):
    """Admin: which processes an operator may work on (empty = all)."""
    require({"admin"})
    body = request.get_json() or {}
    raw = body.get("processes") or []
    vo = body.get("viewOnly") or []
    if not isinstance(raw, list) or any(p not in ALL_ACCESS for p in raw) or not isinstance(vo, list) or any(p not in ALL_ACCESS for p in vo):
        raise ApiError("Invalid process list.")
    if raw:                                   # a view-only process must also be on the access list
        raw = raw + [p for p in vo if p not in raw]
    with db() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE app_users SET processes=%s, view_only=%s WHERE id=%s", (",".join(raw), ",".join(vo), uid))
        if cur.rowcount == 0:
            raise ApiError("User not found.", 404)
        _USERS.pop(uid, None)
        audit(cur, "USER PROCESSES", "%s: %s%s" % (uid, ", ".join(raw) or "all processes", ("; VIEW ONLY: " + ", ".join(vo)) if vo else ""))
    return jsonify({"ok": True})

@app.route("/api/users/<uid>/role", methods=["POST"])
def change_role(uid):
    require({"admin"})
    role = (request.get_json() or {}).get("role")
    if role not in ROLES:
        raise ApiError("Invalid role.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT role, active FROM app_users WHERE id=%s", (uid,))
        t = cur.fetchone()
        if not t:
            raise ApiError("User not found.", 404)
        if t["role"] == "admin" and t["active"] and role != "admin" and admin_count(cur) < 2:
            raise ApiError("At least one active Admin is required.")
        cur.execute("UPDATE app_users SET role=%s WHERE id=%s", (role, uid))
        revoke_user_sessions(cur, uid)
        if role != "manager":
            cur.execute("DELETE FROM manager_depts WHERE user_id=%s", (uid,))
        audit(cur, "ROLE CHANGED", "%s: %s → %s" % (uid, t["role"], role))
    return jsonify({"ok": True})

@app.route("/api/users/<uid>/toggle", methods=["POST"])
def toggle_user(uid):
    me_ = require({"admin"})
    if uid == me_["id"]:
        raise ApiError("You cannot disable your own account.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT role, active FROM app_users WHERE id=%s", (uid,))
        t = cur.fetchone()
        if not t:
            raise ApiError("User not found.", 404)
        if t["active"] and t["role"] == "admin" and admin_count(cur) < 2:
            raise ApiError("At least one active Admin is required.")
        cur.execute("UPDATE app_users SET active=NOT active WHERE id=%s", (uid,))
        revoke_user_sessions(cur, uid)
        audit(cur, "USER DISABLED" if t["active"] else "USER ENABLED", uid)
    return jsonify({"ok": True})

@app.route("/api/users/<uid>", methods=["DELETE"])
def delete_user(uid):
    me_ = require({"admin"})
    if uid == me_["id"]:
        raise ApiError("You cannot delete your own account.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT role FROM app_users WHERE id=%s", (uid,))
        t = cur.fetchone()
        if not t:
            raise ApiError("User not found.", 404)
        if t["role"] == "admin" and admin_count(cur, active_only=False) < 2:
            raise ApiError("Cannot delete the last Admin.")
        cur.execute("SELECT 1 FROM hr_employees WHERE user_id=%s", (uid,))
        if cur.fetchone():
            raise ApiError("This login is linked to an HR employee record. Mark the employee Former and disable the account instead of deleting it.")
        revoke_user_sessions(cur, uid)
        cur.execute("DELETE FROM app_users WHERE id=%s", (uid,))
        audit(cur, "USER DELETED", uid)
    return jsonify({"ok": True})

ORG_KINDS = ("plant", "department", "designation")

def _txt(v, label, n=200, required=False):
    v = " ".join(str(v or "").split()) if n <= 200 else str(v or "").strip()
    if required and not v:
        raise ApiError("%s is required." % label)
    if len(v) > n:
        raise ApiError("%s is too long (max %d characters)." % (label, n))
    return v

def org_names(cur, kind):
    cur.execute("SELECT name FROM org_lists WHERE kind=%s ORDER BY name", (kind,))
    return [r["name"] for r in cur.fetchall()]

def clean_profile(cur, b):
    """Validate profile fields. Plant, department and designation must come from the Admin-managed lists."""
    out = {"name": _txt(b.get("name"), "Employee name", 80), "empNo": _txt(b.get("empNo"), "Employee ID", 30),
           "email": _txt(b.get("email"), "Email", 120)}
    if out["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", out["email"]):
        raise ApiError("Email address is not valid.")
    for key, kind in (("designation", "designation"), ("plant", "plant"), ("department", "department")):
        v = _txt(b.get(key), kind.capitalize(), 80)
        if v and v not in org_names(cur, kind):
            raise ApiError("%s '%s' is not in the Admin list. Add it under User Management first." % (kind.capitalize(), v))
        out[key] = v
    return out

def mgr_depts(cur, uid):
    cur.execute("SELECT department FROM manager_depts WHERE user_id=%s", (uid,))
    return {r["department"] for r in cur.fetchall()}

def scope_depts(cur, u):
    """None = all departments (Admin); otherwise the set of departments this Manager looks after."""
    if u["role"] == "admin":
        return None
    if u["role"] == "manager":
        return mgr_depts(cur, u["id"])
    return set()

def may_review(cur, u, route_dept, submitter):
    if u["role"] == "admin":
        return True
    return u["role"] == "manager" and submitter != u["id"] and route_dept in mgr_depts(cur, u["id"])

def hist_add(cur, kind, ref, action, remarks=""):
    u = g.user
    cur.execute("INSERT INTO approval_history (kind, ref_id, action, by_user, role, remarks) VALUES (%s,%s,%s,%s,%s,%s)",
                (kind, ref, action, u["id"], u["role"], remarks))

def hist_get(cur, kind, ref):
    cur.execute("SELECT * FROM approval_history WHERE kind=%s AND ref_id=%s ORDER BY id", (kind, ref))
    return [{"action": r["action"], "by": r["by_user"], "role": r["role"], "remarks": r["remarks"], "at": out_iso(r["at"])}
            for r in cur.fetchall()]

def assigned_to(cur, dept):
    if not dept:
        return "Admin"
    cur.execute("SELECT m.user_id FROM manager_depts m JOIN app_users a ON a.id=m.user_id AND a.active WHERE m.department=%s ORDER BY 1", (dept,))
    names = [r["user_id"] for r in cur.fetchall()]
    return ", ".join(names) if names else "Admin"

@app.route("/api/org")
def org_get():
    require()
    with db() as conn:
        cur = conn.cursor()
        return jsonify({k: org_names(cur, k) for k in ORG_KINDS})

@app.route("/api/org", methods=["POST"])
def org_add():
    require({"admin"})
    b = request.get_json() or {}
    kind = b.get("kind")
    if kind not in ORG_KINDS:
        raise ApiError("Unknown list.")
    name = _txt(b.get("name"), "Name", 80, True)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM org_lists WHERE kind=%s AND lower(name)=lower(%s)", (kind, name))
        if cur.fetchone():
            raise ApiError("%s already exists." % name)
        cur.execute("INSERT INTO org_lists (kind, name) VALUES (%s,%s)", (kind, name))
        audit(cur, "LIST ADDED", "%s: %s" % (kind, name))
    return jsonify({"ok": True})

@app.route("/api/org", methods=["DELETE"])
def org_delete():
    require({"admin"})
    b = request.get_json() or {}
    kind, name = b.get("kind"), str(b.get("name") or "")
    if kind not in ORG_KINDS:
        raise ApiError("Unknown list.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT count(*) AS n FROM app_users WHERE " + kind + "=%s", (name,))
        used = cur.fetchone()["n"]
        if kind == "department":
            cur.execute("SELECT count(*) AS n FROM manager_depts WHERE department=%s", (name,))
            used += cur.fetchone()["n"]
        if used:
            raise ApiError("%s is still used by %d user record(s). Change those first." % (name, used))
        cur.execute("DELETE FROM org_lists WHERE kind=%s AND name=%s", (kind, name))
        audit(cur, "LIST REMOVED", "%s: %s" % (kind, name))
    return jsonify({"ok": True})

@app.route("/api/users/<uid>/profile", methods=["POST"])
def user_profile_set(uid):
    require({"admin"})
    b = request.get_json() or {}
    with db() as conn:
        cur = conn.cursor()
        prof = clean_profile(cur, b)
        cur.execute("SELECT employee_no FROM hr_employees WHERE user_id=%s",(uid,))
        hr_emp=cur.fetchone()
        if hr_emp:
            if prof["empNo"] and prof["empNo"]!=hr_emp["employee_no"]:
                raise ApiError("Employee ID is generated and managed by the HR company sequence; it cannot be edited here.")
            prof["empNo"]=hr_emp["employee_no"]
        cur.execute("UPDATE app_users SET emp_name=%s, emp_no=%s, designation=%s, plant=%s, department=%s, email=%s WHERE id=%s",
                    (prof["name"], prof["empNo"], prof["designation"], prof["plant"], prof["department"], prof["email"], uid))
        if cur.rowcount == 0:
            raise ApiError("User not found.", 404)
        if hr_emp:
            cur.execute("UPDATE hr_employees SET full_name=%s,designation=%s,department=%s,plant=%s,email=%s,department_id=NULL,designation_id=NULL,updated_at=now() WHERE user_id=%s",
                        (prof["name"],prof["designation"],prof["department"],prof["plant"],prof["email"],uid))
        _USERS.pop(uid, None)
        audit(cur, "USER PROFILE", "%s: %s / %s / %s / %s" % (uid, prof["name"], prof["empNo"], prof["department"], prof["designation"]))
    return jsonify({"ok": True})

@app.route("/api/users/<uid>/departments", methods=["POST"])
def user_departments_set(uid):
    """Admin: the departments a Manager looks after (one Manager may have many)."""
    require({"admin"})
    raw = (request.get_json() or {}).get("departments") or []
    if not isinstance(raw, list):
        raise ApiError("Invalid department list.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT role FROM app_users WHERE id=%s", (uid,))
        t = cur.fetchone()
        if not t:
            raise ApiError("User not found.", 404)
        if t["role"] != "manager":
            raise ApiError("Departments can only be assigned to a Manager.")
        names = set(org_names(cur, "department"))
        for d in raw:
            if d not in names:
                raise ApiError("Department '%s' is not in the Admin list." % d)
        cur.execute("DELETE FROM manager_depts WHERE user_id=%s", (uid,))
        for d in sorted(set(raw)):
            cur.execute("INSERT INTO manager_depts (user_id, department) VALUES (%s,%s)", (uid, d))
        revoke_user_sessions(cur, uid)
        audit(cur, "MANAGER DEPARTMENTS", "%s: %s" % (uid, ", ".join(sorted(set(raw))) or "none"))
    return jsonify({"ok": True})

def my_profile(cur, need_dept=False, what="This form"):
    pr = profile_out(cur, g.user["id"])
    if not pr["name"]:
        raise ApiError("Your profile has no employee name. Ask Admin to complete it in User Management.")
    if need_dept and not pr["department"]:
        raise ApiError("Your profile has no department. Ask Admin to set it in User Management.")
    return pr

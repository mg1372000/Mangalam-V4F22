# SECTION: Auth
# VERSION: 1.0
# OWNS: Login, logout, current user (/api/me), change own password. Ready for the MPIN extension.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Auth'
VERSION = '1.0'

import secrets
from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify, request, send_from_directory, g, Response
from werkzeug.security import generate_password_hash, check_password_hash

from core import app
from core import (
    ApiError,
    _SESS,
    _drop_token,
    audit,
    db,
    out_iso,
    pw_ok,
    require,
    revoke_user_sessions)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
}

def profile_out(cur, uid):
    cur.execute("SELECT id, role, emp_name, emp_no, designation, plant, department, email, last_login, prev_login, must_change, (mpin_hash IS NOT NULL) AS mpin_set "
                "FROM app_users WHERE id=%s", (uid,))
    r = cur.fetchone()
    if not r:
        return None
    depts = []
    if r["role"] == "manager":
        cur.execute("SELECT department FROM manager_depts WHERE user_id=%s ORDER BY department", (uid,))
        depts = [x["department"] for x in cur.fetchall()]
    return {"id": r["id"], "role": r["role"], "name": r["emp_name"] or "", "empNo": r["emp_no"] or "",
            "designation": r["designation"] or "", "plant": r["plant"] or "", "department": r["department"] or "",
            "email": r["email"] or "", "mustChange": r["must_change"], "mpinSet": r["mpin_set"], "departments": depts,
            "lastLogin": out_iso(r["prev_login"] or r["last_login"]), "thisLogin": out_iso(r["last_login"])}

@app.route("/api/me")
def me():
    if not g.user:
        return jsonify({"user": None})
    if g.user.get("mustChange"):
        return jsonify({"user": {"id": g.user["id"], "role": g.user["role"], "mustChange": True}})
    with db() as conn:
        pr = profile_out(conn.cursor(), g.user["id"])
    out = dict(g.user)
    out.update({k: pr[k] for k in ("mpinSet", "name", "empNo", "designation", "plant", "department", "email", "departments", "lastLogin")})
    return jsonify({"user": out})

@app.route("/api/login", methods=["POST"])
def login():
    b = request.get_json(silent=True) or {}
    uid, pw = str(b.get("id", "")).strip(), b.get("password", "")
    generic = ApiError("Invalid user ID or password.", 401)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM app_users WHERE id=%s", (uid,))
        u = cur.fetchone()
        if not u:
            audit(cur, "LOGIN FAILED", "Unknown user: " + uid[:60], user=uid[:60], role="-")
            conn.commit()
            raise generic
        if not u["active"]:
            raise ApiError("Account disabled. Contact Admin.", 403)
        if u["lock_until"] and u["lock_until"] > datetime.now(timezone.utc):
            mins = int((u["lock_until"] - datetime.now(timezone.utc)).total_seconds() // 60) + 1
            raise ApiError("Account locked. Try again in %d min." % mins, 423)
        if not check_password_hash(u["pw_hash"], str(pw)):
            fails = u["fails"] + 1
            lock = None
            if fails >= 5:
                lock, fails = datetime.now(timezone.utc) + timedelta(minutes=5), 0
                audit(cur, "ACCOUNT LOCKED", uid, user=uid, role=u["role"])
            cur.execute("UPDATE app_users SET fails=%s, lock_until=%s WHERE id=%s", (fails, lock, uid))
            audit(cur, "LOGIN FAILED", "Wrong password: " + uid, user=uid, role=u["role"])
            conn.commit()
            raise generic
        cur.execute("UPDATE app_users SET fails=0, lock_until=NULL, prev_login=last_login, last_login=now() WHERE id=%s", (uid,))
        token = secrets.token_urlsafe(32)
        cur.execute("INSERT INTO app_sessions (token, uid) VALUES (%s,%s)", (token, uid))
        cur.execute("DELETE FROM app_sessions WHERE last_seen < now() - interval '2 days'")
        audit(cur, "LOGIN", "Signed in", user=uid, role=u["role"])
        pr = profile_out(cur, uid)
    _SESS[token] = [uid, datetime.now(timezone.utc).timestamp(), datetime.now(timezone.utc).timestamp()]
    if u["must_change"]:
        user_out = {"id": uid, "role": u["role"], "mustChange": True}
    else:
        user_out = {"id": uid, "role": u["role"], "mustChange": False,
                    "name": pr["name"], "empNo": pr["empNo"], "designation": pr["designation"], "plant": pr["plant"],
                    "department": pr["department"], "email": pr["email"], "departments": pr["departments"],
                    "lastLogin": pr["lastLogin"], "mpinSet": pr["mpinSet"]}
    return jsonify({"token": token, "user": user_out})

@app.route("/api/logout", methods=["POST"])
def logout():
    """Signs out THIS tab only (its own token); other tabs / users stay signed in."""
    if g.user and g.get("token"):
        with db() as conn:
            audit(conn.cursor(), "LOGOUT", "")
        _drop_token(g.token)
    return jsonify({"ok": True})

@app.route("/api/change-password", methods=["POST"])
def change_password():
    u = require()
    b = request.get_json() or {}
    old, new = b.get("old", ""), b.get("new", "")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT pw_hash FROM app_users WHERE id=%s", (u["id"],))
        if not check_password_hash(cur.fetchone()["pw_hash"], str(old)):
            raise ApiError("Current password is wrong.")
        if not pw_ok(new):
            raise ApiError("New password must be 8+ characters with letters and digits.")
        if new == old:
            raise ApiError("Choose a different password.")
        cur.execute("UPDATE app_users SET pw_hash=%s, must_change=FALSE WHERE id=%s",
                    (generate_password_hash(new), u["id"]))
        audit(cur, "PASSWORD CHANGED", u["id"])
        # Option A: invalidate every session, including the token used by this request.
        revoke_user_sessions(cur, u["id"])
    return jsonify({"ok": True})
    return jsonify({"user": out})

@app.route("/api/login", methods=["POST"])
def login():
    b = request.get_json(silent=True) or {}
    uid, pw = str(b.get("id", "")).strip(), b.get("password", "")
    generic = ApiError("Invalid user ID or password.", 401)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM app_users WHERE id=%s", (uid,))
        u = cur.fetchone()
        if not u:
            audit(cur, "LOGIN FAILED", "Unknown user: " + uid[:60], user=uid[:60], role="-")
            conn.commit()
            raise generic
        if not u["active"]:
            raise ApiError("Account disabled. Contact Admin.", 403)
        if u["lock_until"] and u["lock_until"] > datetime.now(timezone.utc):
            mins = int((u["lock_until"] - datetime.now(timezone.utc)).total_seconds() // 60) + 1
            raise ApiError("Account locked. Try again in %d min." % mins, 423)
        if not check_password_hash(u["pw_hash"], str(pw)):
            fails = u["fails"] + 1
            lock = None
            if fails >= 5:
                lock, fails = datetime.now(timezone.utc) + timedelta(minutes=5), 0
                audit(cur, "ACCOUNT LOCKED", uid, user=uid, role=u["role"])
            cur.execute("UPDATE app_users SET fails=%s, lock_until=%s WHERE id=%s", (fails, lock, uid))
            audit(cur, "LOGIN FAILED", "Wrong password: " + uid, user=uid, role=u["role"])
            conn.commit()
            raise generic
        cur.execute("UPDATE app_users SET fails=0, lock_until=NULL, prev_login=last_login, last_login=now() WHERE id=%s", (uid,))
        token = secrets.token_urlsafe(32)
        cur.execute("INSERT INTO app_sessions (token, uid) VALUES (%s,%s)", (token, uid))
        cur.execute("DELETE FROM app_sessions WHERE last_seen < now() - interval '2 days'")
        audit(cur, "LOGIN", "Signed in", user=uid, role=u["role"])
        pr = profile_out(cur, uid)
    _SESS[token] = [uid, datetime.now(timezone.utc).timestamp(), datetime.now(timezone.utc).timestamp()]
    if u["must_change"]:
        user_out = {"id": uid, "role": u["role"], "mustChange": True}
    else:
        user_out = {"id": uid, "role": u["role"], "mustChange": False,
                    "name": pr["name"], "empNo": pr["empNo"], "designation": pr["designation"], "plant": pr["plant"],
                    "department": pr["department"], "email": pr["email"], "departments": pr["departments"],
                    "lastLogin": pr["lastLogin"], "mpinSet": pr["mpinSet"]}
    return jsonify({"token": token, "user": user_out})

@app.route("/api/logout", methods=["POST"])
def logout():
    """Signs out THIS tab only (its own token); other tabs / users stay signed in."""
    if g.user and g.get("token"):
        with db() as conn:
            audit(conn.cursor(), "LOGOUT", "")
        _drop_token(g.token)
    return jsonify({"ok": True})

@app.route("/api/change-password", methods=["POST"])
def change_password():
    u = require()
    b = request.get_json() or {}
    old, new = b.get("old", ""), b.get("new", "")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT pw_hash FROM app_users WHERE id=%s", (u["id"],))
        if not check_password_hash(cur.fetchone()["pw_hash"], str(old)):
            raise ApiError("Current password is wrong.")
        if not pw_ok(new):
            raise ApiError("New password must be 8+ characters with letters and digits.")
        if new == old:
            raise ApiError("Choose a different password.")
        cur.execute("UPDATE app_users SET pw_hash=%s, must_change=FALSE WHERE id=%s",
                    (generate_password_hash(new), u["id"]))
        audit(cur, "PASSWORD CHANGED", u["id"])
        # Option A: invalidate every session, including the token used by this request.
        revoke_user_sessions(cur, u["id"])
    return jsonify({"ok": True})

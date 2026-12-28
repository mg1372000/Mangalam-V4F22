# SECTION: MPIN e-signature and quick switch
# VERSION: 1.0
# OWNS: Setting / changing the six-digit MPIN, Admin reset of an MPIN, quick switch of the signed-in user (MPIN based).
# The signature check itself (verify_mpin, sign) lives in core.py so every section uses the same rule.
SECTION = 'MPIN e-signature'
VERSION = '1.0'

import secrets
import re
from datetime import datetime, timezone
from flask import jsonify, request, g
from werkzeug.security import check_password_hash, generate_password_hash

from core import app
from core import (
    ApiError, audit, db, require, verify_mpin, out_iso,
    mpin_signer_allowed, mpin_signer_ids_for_device, current_mpin_device_hash,
)

NEEDS_FROM = {
    'auth': ['_SESS', 'profile_out'],
}

WEAK = {"000000", "111111", "222222", "333333", "444444", "555555", "666666", "777777", "888888", "999999", "123456", "654321", "012345", "543210", "234567", "765432", "123123", "121212", "112233", "258025"}

def _valid_new(m, emp_no=""):
    m = str(m or "")
    if not re.fullmatch(r"\d{6}", m):
        raise ApiError("MPIN must be exactly 6 digits.")
    ascending = all(ord(m[i + 1]) == ord(m[i]) + 1 for i in range(5))
    descending = all(ord(m[i + 1]) == ord(m[i]) - 1 for i in range(5))
    repeated = bool(re.fullmatch(r"(\d)\1{5}", m))
    if m in WEAK or repeated or ascending or descending:
        raise ApiError("This MPIN is too easy to guess. Avoid repeated or sequential digits.")
    digits = "".join(ch for ch in str(emp_no or "") if ch.isdigit())
    if len(digits) >= 4 and (digits in m or (len(digits) >= 6 and m == digits[-6:])):
        raise ApiError("MPIN must not contain or match your employee number.")
    if re.search(r"(?:19|20)\d{2}", m):
        raise ApiError("Do not use a birth-year pattern as your MPIN.")
    return m

@app.route("/api/mpin/set", methods=["POST"])
def mpin_set():
    """First use or change: the user proves identity with the account password (first use) or the old MPIN (change)."""
    u = require()
    b = request.get_json() or {}
    with db() as conn:
        emp = conn.execute("SELECT emp_no FROM app_users WHERE id=%s", (u["id"],)).fetchone()
    new = _valid_new(b.get("mpin"), emp["emp_no"] if emp else "")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT pw_hash, mpin_hash, mpin_version FROM app_users WHERE id=%s", (u["id"],))
        r = cur.fetchone()
        if r["mpin_hash"]:
            verify_mpin(cur, u["id"], b.get("oldMpin"), attempted_by=u["id"], allow_legacy_upgrade=True)
        elif not check_password_hash(r["pw_hash"], str(b.get("password") or "")):
            raise ApiError("Enter your account password to set the MPIN for the first time.", 403)
        cur.execute("UPDATE app_users SET mpin_hash=%s, mpin_set_at=now(), mpin_fails=0, mpin_lock_until=NULL, mpin_version=6 WHERE id=%s",
                    (generate_password_hash(new), u["id"]))
        audit(cur, "MPIN SET" if not r["mpin_hash"] else "MPIN CHANGED", u["id"])
    return jsonify({"ok": True})

@app.route("/api/users/<uid>/mpin-reset", methods=["POST"])
def mpin_reset(uid):
    u = require({"admin"})
    b = request.get_json() or {}
    with db() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE app_users SET mpin_hash=NULL, mpin_set_at=NULL, mpin_fails=0, mpin_lock_until=NULL, mpin_lock_level=0, mpin_version=4 WHERE id=%s RETURNING id", (uid,))
        if not cur.fetchone():
            raise ApiError("User not found.", 404)
        cur.execute("DELETE FROM mpin_device_grants WHERE user_id=%s", (uid,))
        audit(cur, "MPIN RESET", "%s (user sets a new MPIN at next signing)%s" % (uid, (" | " + str(b.get("reason"))) if b.get("reason") else ""))
    return jsonify({"ok": True})

@app.route("/api/quick-switch", methods=["POST"])
def quick_switch():
    """Switch THIS tab to another user with that user's MPIN (fast change of operator at a shared PC). The old user's session in other tabs is unaffected."""
    u = require()
    b = request.get_json() or {}
    uid = str(b.get("userId") or "").strip()
    if not uid or uid == u["id"]:
        raise ApiError("Enter the user ID of the person to switch to.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, role FROM app_users WHERE id=%s AND active", (uid,))
        candidate = cur.fetchone()
        if not candidate or not mpin_signer_allowed(cur, candidate):
            raise ApiError("This person is not on the current shift signing roster.", 403)
        t = verify_mpin(cur, uid, b.get("mpin"), attempted_by=u["id"])
        cur.execute("SELECT must_change FROM app_users WHERE id=%s", (uid,))
        if cur.fetchone()["must_change"]:
            raise ApiError("This user must first sign in normally and set a new password.", 403)
        token = secrets.token_urlsafe(32)
        cur.execute("INSERT INTO app_sessions (token, uid, device_hash) VALUES (%s,%s,%s)", (token, uid, current_mpin_device_hash()))
        cur.execute("UPDATE app_users SET prev_login=last_login, last_login=now() WHERE id=%s", (uid,))
        audit(cur, "QUICK SWITCH", "%s → %s (MPIN)" % (u["id"], uid), user=uid, role=t["role"])
        pr = profile_out(cur, uid)
    now = datetime.now(timezone.utc).timestamp()
    _SESS[token] = [uid, now, now]
    return jsonify({"token": token, "user": {"id": uid, "role": pr["role"], "mustChange": False, "name": pr["name"], "empNo": pr["empNo"],
                    "designation": pr["designation"], "plant": pr["plant"], "department": pr["department"], "email": pr["email"],
                    "departments": pr["departments"], "lastLogin": pr["lastLogin"], "mpinSet": True}})

@app.route("/api/signers")
def signers_list():
    """Names for the 'Signing as' and 'Switch user' drop-downs (ID, name, role only). The MPIN is still required for every signature."""
    require()
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, emp_name, role FROM app_users WHERE active ORDER BY role, id")
        rows = cur.fetchall()
        from core import roster_ids
        from sections.roster import roster_by_section
        out = []
        quick_switch = []
        allowed = mpin_signer_ids_for_device(cur, (g.get("user") or {}).get("id"))
        for r in rows:
            item = {"id": r["id"], "name": r["emp_name"] or r["id"], "role": r["role"]}
            if r["id"] in allowed:
                out.append(item)
            if mpin_signer_allowed(cur, r):
                quick_switch.append(item)
        return jsonify({"users": out, "quickSwitchUsers": quick_switch, "bySection": roster_by_section(cur)})

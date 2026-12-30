import os, sys, json
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "ct1"), SECRET_KEY="x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app as A       # NOTE: no mpin_patch here - this suite tests the MPIN rules themselves
from datetime import timedelta
N = [0]; F = [0]
def cl(uid, pw, change_required=True):
    c = A.app.test_client()
    r = c.post("/api/login", json={"id": uid, "password": pw})
    assert r.status_code == 200, r.json

    if r.json["user"]["mustChange"] and change_required:
        new_pw = pw + ("A9x" if len(pw) < 6 else "9x")
        changed = c.post(
            "/api/change-password",
            json={"old": pw, "new": new_pw},
        )
        assert changed.status_code == 200, changed.json

        r = c.post("/api/login", json={"id": uid, "password": new_pw})
        assert r.status_code == 200, r.json
        assert not r.json["user"]["mustChange"], r.json

    return c
def P(c, u, j=None, m="post"): r = getattr(c, m)(u, json=j if j is not None else {}); return r.status_code, r.json
def change_and_relogin(c, uid, old_pw, new_pw):
    status, body = P(c, "/api/change-password", {"old": old_pw, "new": new_pw})
    assert status == 200, body
    login = c.post("/api/login", json={"id": uid, "password": new_pw})
    assert login.status_code == 200, login.json
    assert not login.json["user"]["mustChange"], login.json
    return c
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
ad, op, sv, qc = cl("admin","admin123"), cl("operator","operator123"), cl("supervisor","super123"), cl("qc","qc123")
# Signature tests use the same active production and QC rosters as the live app.
s, roster = P(ad, "/api/roster/prod", {"users": ["operator"]})
assert s == 200 and "operator" in roster.get("prod", []), ("production roster fixture", s, roster)
s, roster = P(ad, "/api/roster/qc", {"users": ["qc"]})
assert s == 200 and "qc" in roster.get("qc", []), ("QC roster fixture", s, roster)
now = A.now_ist(); T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
# ---- first use
s, j = G(op, "/api/me"); ok("new user has no MPIN yet (mpinSet false)", s == 200 and j["user"].get("mpinSet") is False, j)
s, j = P(op, "/api/mpin/set", {"password": "wrong", "mpin": "628419"}); ok("first MPIN needs the account password", s == 403, j)
for bad in ("1234", "1111", "12", "abcd", "6284191"):
    s, j = P(op, "/api/mpin/set", {"password": "operator1239x", "mpin": bad}); ok("weak/invalid MPIN refused: " + bad, s == 400, j)
s, j = P(op, "/api/mpin/set", {"password": "operator1239x", "mpin": "628419"}); ok("operator sets MPIN", s == 200, j)
ok("mpinSet true after setting", G(op, "/api/me")[1]["user"].get("mpinSet") is True)
s, j = P(op, "/api/mpin/set", {"oldMpin": "000000", "mpin": "593817"}); ok("change needs the old MPIN", s == 403, j)
s, j = P(op, "/api/mpin/set", {"oldMpin": "628419", "mpin": "593817"}); ok("change with old MPIN works", s == 200, j)
P(op, "/api/mpin/set", {"oldMpin": "593817", "mpin": "628419"})
# ---- batch to sign on
iso_b = {"reactor":"R-301F","operator":"operator","shift":"A","startAt":T0,"checklistDone":True,"inp":{"alphaPinene":11000,"slurryAP":100,"tio2FreshCharge":12,"tio2SpentCharge":18,"feedPct":95}}
s, j = P(op, "/api/drafts", {"payload": iso_b, "process": "Isomerisation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); b = j["batch"]["no"]
r = G(op, "/api/bmr/batch/" + b)[1]; key = r["master"]["data"]["bom"][0]["key"]
bom_signs = r["master"]["data"].get("bomSigns") or []
ok("approved Isomerisation master has no BOM signature slots", bom_signs == [], bom_signs)
SG = "/api/bmr/batch/%s/sign" % b; EN = "/api/bmr/batch/%s/entry" % b
s, j = P(op, SG, {"target": "step:0:op", "secret": "628419"}); ok("MPIN signature works", s == 200 and j["extra"]["steps"]["0"]["op"]["by"] == "operator", j)
s, j = P(op, SG, {"target": "step:0:op", "secret": "operator123"}); ok("account password no longer signs", s == 403, j)
s, j = P(op, SG, {"target": "step:0:op", "secret": "12"}); ok("MPIN must be six digits", s == 403, j)
# ---- sign for another person
s, j = P(sv, SG, {"target": "step:0:sup", "secret": "999999", "signerId": "supervisor"}); ok("supervisor with no MPIN: MPIN_NOT_SET", s == 403 and "MPIN_NOT_SET" in j["error"], j)
P(sv, "/api/mpin/set", {"password": "super1239x", "mpin": "725184"})
# Supervisor authenticates on the Operator's browser, then logs out into the grace window.
P(op, "/api/logout", {})
r = op.post("/api/login", json={"id": "supervisor", "password": "super1239x"})
ok("Supervisor can log in on the Operator browser", r.status_code == 200, r.json)
P(op, "/api/logout", {})
r = op.post("/api/login", json={"id": "operator", "password": "operator1239x"})
ok("Operator can log back in on the same browser", r.status_code == 200, r.json)
s, j = P(op, SG, {"target": "step:0:sup", "secret": "725184", "signerId": "supervisor"})
ok("operator's PC, supervisor's MPIN: slot records the SUPERVISOR as signer", s == 200 and j["extra"]["steps"]["0"]["sup"]["by"] == "supervisor" and j["extra"]["steps"]["0"]["sup"]["role"] == "supervisor", j)
with A.db() as c_:
    cu = c_.cursor(); cu.execute("SELECT count(*) n FROM audit_log WHERE action='SIGNED ON BEHALF'"); ok("SIGNED ON BEHALF audited", cu.fetchone()["n"] >= 1)
s, j = P(op, SG, {"target": "final:mgr", "secret": "725184", "signerId": "supervisor"}); ok("signer's role still enforced (supervisor cannot sign the manager slot)", s == 403, j)
# ---- lockout
P(qc, "/api/mpin/set", {"password": "qc123A9x", "mpin": "384619"})
# QC authenticates on the Operator browser so the delegated MPIN test uses the same device.
P(op, "/api/logout", {})
r = op.post("/api/login", json={"id": "qc", "password": "qc123A9x"})
ok("QC can log in on the Operator browser", r.status_code == 200, r.json)
P(op, "/api/logout", {})
r = op.post("/api/login", json={"id": "operator", "password": "operator1239x"})
ok("Operator can resume after QC logout on the same browser", r.status_code == 200, r.json)
for i in range(4):
    s, j = P(op, SG, {"target": "step:2:op", "secret": "000007", "signerId": "qc"})
ok("4 wrong tries: still 'wrong MPIN'", s == 403 and "wrong MPIN" in j["error"], j)
s, j = P(op, SG, {"target": "step:2:op", "secret": "000007", "signerId": "qc"}); ok("5th wrong try accepted as wrong", s == 403, j)
s, j = P(op, SG, {"target": "step:2:op", "secret": "628419"}); ok("after 5 wrong delegated entries the actor is locked (423), even with the right MPIN", s == 423 and "locked" in j["error"], j)
with A.db() as c_:
    c_.cursor().execute("UPDATE app_users SET mpin_lock_until=now()-interval '1 minute' WHERE id='operator'")
s, j = P(op, "/api/mpin/set", {"oldMpin": "628419", "mpin": "628419"}); ok("actor lock expires after the lock time; right MPIN accepted again", s == 200, j)
with A.db() as c_:
    cu = c_.cursor(); cu.execute("SELECT count(*) n FROM audit_log WHERE action='MPIN LOCKED'"); n1 = cu.fetchone()["n"]
ok("MPIN LOCKED written to audit log", n1 >= 1, n1)
# ---- admin reset
s, j = P(op, "/api/users/qc/mpin-reset", {}); ok("operator cannot reset an MPIN", s == 403)
s, j = P(ad, "/api/users/qc/mpin-reset", {"reason": "forgot"}); ok("admin resets MPIN", s == 200, j)
s, j = P(qc, SG, {"target": "step:2:op", "secret": "384619", "signerId": "qc"}); ok("after reset the user must set a new MPIN", s == 403 and "MPIN_NOT_SET" in j["error"], j)
s, j = P(ad, "/api/users/nobody/mpin-reset", {}); ok("reset of unknown user is 404", s == 404)
ok("users list shows mpinSet", any(u["id"] == "qc" and u["mpinSet"] is False for u in G(ad, "/api/users")[1]["users"]), G(ad, "/api/users")[1])
P(qc, "/api/mpin/set", {"password": "qc123A9x", "mpin": "384619"})
# ---- BOM signature policy: the approved F6 master intentionally has no BOM sign-off slots
s, j = P(op, SG, {"target": "bom:%s:weighed" % key, "secret": "628419"})
ok("BOM signing is rejected when the approved master has no BOM signature slots", s == 400 and "Signature slot not found" in j.get("error", ""), j)
# ---- quick switch
sv = change_and_relogin(sv, "supervisor", "super1239x", "super1239xA")
s, j = P(op, "/api/quick-switch", {"userId": "supervisor", "mpin": "000000"}); ok("quick switch wrong MPIN refused", s == 403, j)
s, j = P(op, "/api/quick-switch", {"userId": "operator", "mpin": "628419"}); ok("cannot switch to yourself", s == 400)
s, j = P(op, "/api/quick-switch", {"userId": "supervisor", "mpin": "725184"}); ok("quick switch with MPIN gives a session for that user", s == 200 and j["user"]["id"] == "supervisor" and j["token"], j)
c2 = A.app.test_client(); r = c2.get("/api/me", headers={"X-Session": j["token"]}); ok("new token is really the supervisor", r.status_code == 200 and r.json["user"]["id"] == "supervisor", r.json)
ok("old tab session untouched", G(op, "/api/me")[1]["user"]["id"] == "operator")
with A.db() as c_:
    cu = c_.cursor(); cu.execute("SELECT count(*) n FROM audit_log WHERE action='QUICK SWITCH'"); ok("QUICK SWITCH audited", cu.fetchone()["n"] == 1)
# ---- QA role + final sign-offs
s, j = P(ad, "/api/users", {"id": "qa1", "password": "Passw0rd1", "role": "qa", "name": "QA One", "empNo": "Q1"}); ok("Admin creates a QA user", s == 200, j)
s, j = P(ad, "/api/users", {"id": "mgr1", "password": "Passw0rd1", "role": "manager", "name": "Mgr One", "empNo": "M1"}); ok("Admin creates a manager", s == 200, j)
qa = cl("qa1", "Passw0rd1", change_required=False)
qa = change_and_relogin(qa, "qa1", "Passw0rd1", "Passw0rd19x")
mg = cl("mgr1", "Passw0rd1", change_required=False)
mg = change_and_relogin(mg, "mgr1", "Passw0rd1", "Passw0rd19x")
P(qa, "/api/mpin/set", {"password": "Passw0rd19x", "mpin": "640291"}); P(mg, "/api/mpin/set", {"password": "Passw0rd19x", "mpin": "815927"})
# The manager and QA now log out, then another account logs in on each same browser.
P(mg, "/api/logout", {})
r = mg.post("/api/login", json={"id": "operator", "password": "operator1239x"})
ok("same browser can sign in as the next user after Manager logout", r.status_code == 200 and G(mg, "/api/me")[1]["user"]["id"] == "operator", r.json)
P(qa, "/api/logout", {})
r = qa.post("/api/login", json={"id": "operator", "password": "operator1239x"})
ok("same browser can sign in as the next user after QA logout", r.status_code == 200 and G(qa, "/api/me")[1]["user"]["id"] == "operator", r.json)
ok("Manager remains an eligible signer on the same browser", any(x["id"] == "mgr1" for x in G(mg, "/api/signers")[1]["users"]))
ok("QA remains an eligible signer on the same browser", any(x["id"] == "qa1" for x in G(qa, "/api/signers")[1]["users"]))
ok("final slots are Production Manager, then QA", [x["role"] for x in r_["master"]["data"]["signatures"]] == ["manager", "qa"] if (r_ := G(op, "/api/bmr/batch/" + b)[1]) else False, r_)
s, j = P(mg, SG, {"target": "final:qa", "secret": "815927", "signerId": "mgr1"}); ok("Manager cannot sign the QA slot", s == 403, j)
s, j = P(qa, SG, {"target": "final:qa", "secret": "640291", "signerId": "qa1"}); ok("QA cannot sign before the Production Manager", s == 409, j)
s, j = P(mg, SG, {"target": "final:mgr", "secret": "815927", "signerId": "mgr1"}); ok("Production Manager signs first after logout on the same browser", s == 200, j)
s, j = P(qa, SG, {"target": "final:qa", "secret": "640291", "signerId": "qa1"}); ok("QA signs QA final slot after logout on the same browser", s == 200 and j["extra"]["final"]["qa"]["role"] == "qa", j)
s, j = P(sv, SG, {"target": "final:prod", "secret": "725184"}); ok("no Checked By (Production) final slot any more", s in (400, 403, 404), j)
s, j = G(op, "/api/bmr/batch/" + b); ok("Production Manager final sign-off", s == 200 and j["extra"]["final"]["mgr"]["by"] == "mgr1", j)
# A different browser has no Manager grant, even when the same Operator account logs in.
other = A.app.test_client()
other_login = other.post("/api/login", json={"id": "operator", "password": "operator1239x"})
ok("different browser login succeeds", other_login.status_code == 200, other_login.json)
s, j = P(other, SG, {"target": "final:mgr", "secret": "815927", "signerId": "mgr1"})
ok("Manager MPIN grant does not cross to another browser", s == 403 and "browser" in j["error"].lower(), j)
# Expiry is enforced by the server, not by a client-side timer.
with A.db() as c_:
    c_.execute("UPDATE mpin_device_grants SET expires_at=now()-interval '1 second' WHERE user_id='mgr1'")
ok("expired Manager grant disappears from signer list", not any(x["id"] == "mgr1" for x in G(mg, "/api/signers")[1]["users"]))
s, j = P(mg, SG, {"target": "final:mgr", "secret": "815927", "signerId": "mgr1"})
ok("expired Manager grant is rejected", s == 403 and "expired" in j["error"].lower(), j)
# Admin controls the plant-wide grace period; only Admin can change it.
s, j = G(ad, "/api/mpin-signing-settings"); ok("default MPIN grace period is 10 minutes", s == 200 and j["graceMinutes"] == 10, j)
s, j = P(op, "/api/mpin-signing-settings", {"graceMinutes": 15, "reason": "test"}, "put"); ok("non-Admin cannot change MPIN grace period", s == 403, j)
s, j = P(ad, "/api/mpin-signing-settings", {"graceMinutes": 61, "reason": "test"}, "put"); ok("Admin grace period is range-validated", s == 400, j)
s, j = P(ad, "/api/mpin-signing-settings", {"graceMinutes": 10, "reason": "restore default after test"}, "put"); ok("Admin can save the configured grace period", s == 200 and j["graceMinutes"] == 10, j)
P(qa, "/api/logout", {})
r = qa.post("/api/login", json={"id": "qa1", "password": "Passw0rd19x"})
ok("QA can sign back into the same browser for the role-permission check", r.status_code == 200, r.json)
s, j = P(qa, "/api/drafts", {"payload": iso_b, "process": "Isomerisation"}); ok("QA cannot start batches", s == 403, j)
# ---- numbered corrections
s, j = P(op, SG.replace("sign", "entry"), {"op": "bomAr", "key": key, "ar": "INP/2612/001"}); ok("A.R. entered first time (no correction)", s == 200 and not j["extra"].get("corrections"), j)
s, j = P(op, EN, {"op": "bomAr", "key": key, "ar": "INP/2612/002"}); ok("changing an entered A.R. needs a reason + MPIN", s == 400, j)
s, j = P(op, EN, {"op": "bomAr", "key": key, "ar": "INP/2612/002", "reason": "typo", "secret": "bad1"}); ok("A.R. change with wrong MPIN refused", s == 403, j)
s, j = P(op, EN, {"op": "bomAr", "key": key, "ar": "INP/2612/002", "reason": "typo", "secret": "628419"}); ok("A.R. change recorded as correction ①", s == 200 and j["extra"]["corrections"][0]["no"] == 1 and j["extra"]["corrections"][0]["mark"] == "①" and j["extra"]["corrections"][0]["by"] == "operator", j)
s, j = P(op, EN, {"op": "logAdd", "table": "t3", "values": ["03/12/2026", "10:00", "1.2", "2", "4", "50", "INP/2612/001"]})
s, j = P(op, EN, {"op": "logStrike", "table": "t3", "index": 0, "reason": "wrong qty", "secret": "628419"}); ok("strike-through is correction ②", s == 200 and j["extra"]["corrections"][-1]["no"] == 2 and j["extra"]["corrections"][-1]["mark"] == "②", j)
ok("struck row is kept and carries the mark", j["extra"]["logs"]["t3"][0]["struck"] and j["extra"]["logs"]["t3"][0]["values"][0], j)
print("\nTOTAL %d  FAILED %d" % (N[0], F[0]))
sys.exit(1 if F[0] else 0)

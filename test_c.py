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
now = A.now_ist(); T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
# ---- first use
s, j = G(op, "/api/me"); ok("new user has no MPIN yet (mpinSet false)", s == 200 and j["user"].get("mpinSet") is False, j)
s, j = P(op, "/api/mpin/set", {"password": "wrong", "mpin": "4827"}); ok("first MPIN needs the account password", s == 403, j)
for bad in ("1234", "1111", "12", "abcd", "48271"):
    s, j = P(op, "/api/mpin/set", {"password": "operator1239x", "mpin": bad}); ok("weak/invalid MPIN refused: " + bad, s == 400, j)
s, j = P(op, "/api/mpin/set", {"password": "operator1239x", "mpin": "4827"}); ok("operator sets MPIN", s == 200, j)
ok("mpinSet true after setting", G(op, "/api/me")[1]["user"].get("mpinSet") is True)
s, j = P(op, "/api/mpin/set", {"oldMpin": "0000", "mpin": "5938"}); ok("change needs the old MPIN", s == 403, j)
s, j = P(op, "/api/mpin/set", {"oldMpin": "4827", "mpin": "5938"}); ok("change with old MPIN works", s == 200, j)
P(op, "/api/mpin/set", {"oldMpin": "5938", "mpin": "4827"})
# ---- batch to sign on
iso_b = {"reactor":"R-301F","operator":"operator","shift":"A","startAt":T0,"checklistDone":True,"inp":{"alphaPinene":11000,"slurryAP":100,"tio2FreshCharge":12,"tio2SpentCharge":18,"feedPct":95}}
s, j = P(op, "/api/drafts", {"payload": iso_b, "process": "Isomerisation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); b = j["batch"]["no"]
r = G(op, "/api/bmr/batch/" + b)[1]; key = r["master"]["data"]["bom"][0]["key"]
bom_signs = r["master"]["data"].get("bomSigns") or []
bom_op = next(x["key"] for x in bom_signs if x["role"] == "operator")
bom_sup = next(x["key"] for x in bom_signs if x["role"] == "supervisor")
SG = "/api/bmr/batch/%s/sign" % b; EN = "/api/bmr/batch/%s/entry" % b
s, j = P(op, SG, {"target": "step:0:op", "secret": "4827"}); ok("MPIN signature works", s == 200 and j["extra"]["steps"]["0"]["op"]["by"] == "operator", j)
s, j = P(op, SG, {"target": "step:0:op", "secret": "operator123"}); ok("account password no longer signs", s == 403, j)
s, j = P(op, SG, {"target": "step:0:op", "secret": "12"}); ok("MPIN must be 4 digits", s == 403, j)
# ---- sign for another person
s, j = P(sv, SG, {"target": "step:0:sup", "secret": "9999", "signerId": "supervisor"}); ok("supervisor with no MPIN: MPIN_NOT_SET", s == 403 and "MPIN_NOT_SET" in j["error"], j)
P(sv, "/api/mpin/set", {"password": "super1239x", "mpin": "7251"})
s, j = P(op, SG, {"target": "step:0:sup", "secret": "7251", "signerId": "supervisor"})
ok("operator's PC, supervisor's MPIN: slot records the SUPERVISOR as signer", s == 200 and j["extra"]["steps"]["0"]["sup"]["by"] == "supervisor" and j["extra"]["steps"]["0"]["sup"]["role"] == "supervisor", j)
with A.db() as c_:
    cu = c_.cursor(); cu.execute("SELECT count(*) n FROM audit_log WHERE action='SIGNED ON BEHALF'"); ok("SIGNED ON BEHALF audited", cu.fetchone()["n"] >= 1)
s, j = P(op, SG, {"target": "final:mgr", "secret": "7251", "signerId": "supervisor"}); ok("signer's role still enforced (supervisor cannot sign the manager slot)", s == 403, j)
# ---- lockout
P(qc, "/api/mpin/set", {"password": "qc123A9x", "mpin": "3846"})
for i in range(4):
    s, j = P(op, SG, {"target": "step:2:op", "secret": "0007", "signerId": "qc"})
ok("4 wrong tries: still 'wrong MPIN'", s == 403 and "wrong MPIN" in j["error"], j)
s, j = P(op, SG, {"target": "step:2:op", "secret": "0007", "signerId": "qc"}); ok("5th wrong try accepted as wrong", s == 403, j)
s, j = P(qc, "/api/bmr/batch/%s/sign" % b, {"target": "step:2:qc", "secret": "3846"}); ok("after 5 wrong tries the account is locked (423) even for the right MPIN", s == 423 and "locked" in j["error"], j)
with A.db() as c_:
    c_.cursor().execute("UPDATE app_users SET mpin_lock_until=now()-interval '1 minute' WHERE id='qc'")
s, j = P(qc, "/api/mpin/set", {"oldMpin": "3846", "mpin": "3846"}); ok("lock expires after the lock time; right MPIN accepted again", s == 200, j)
with A.db() as c_:
    cu = c_.cursor(); cu.execute("SELECT count(*) n FROM audit_log WHERE action='MPIN LOCKED'"); n1 = cu.fetchone()["n"]
ok("MPIN LOCKED written to audit log", n1 >= 1, n1)
# ---- admin reset
s, j = P(op, "/api/users/qc/mpin-reset", {}); ok("operator cannot reset an MPIN", s == 403)
s, j = P(ad, "/api/users/qc/mpin-reset", {"reason": "forgot"}); ok("admin resets MPIN", s == 200, j)
s, j = P(qc, "/api/bmr/batch/%s/sign" % b, {"target": "step:2:qc", "secret": "3846"}); ok("after reset the user must set a new MPIN", s == 403 and "MPIN_NOT_SET" in j["error"], j)
s, j = P(ad, "/api/users/nobody/mpin-reset", {}); ok("reset of unknown user is 404", s == 404)
ok("users list shows mpinSet", any(u["id"] == "qc" and u["mpinSet"] is False for u in G(ad, "/api/users")[1]["users"]), G(ad, "/api/users")[1])
P(qc, "/api/mpin/set", {"password": "qc123A9x", "mpin": "3846"})
# ---- BOM signature role coverage (Weighed By = operator; Checked By = supervisor)
s, j = P(qc, SG, {"target": "bom:%s:%s" % (key, bom_op), "secret": "3846"}); ok("QC cannot sign the operator Weighed By slot", s == 403, j)
s, j = P(op, SG, {"target": "bom:%s:%s" % (key, bom_op), "secret": "4827"}); ok("operator signs the Weighed By slot", s == 200 and j["extra"]["bom"][key][bom_op]["by"] == "operator", j)
s, j = P(op, SG, {"target": "bom:%s:%s" % (key, bom_sup), "secret": "4827"}); ok("operator cannot sign the supervisor Checked By slot", s == 403, j)
s, j = P(sv, SG, {"target": "bom:%s:%s" % (key, bom_sup), "secret": "7251"}); ok("supervisor signs the Checked By slot", s == 200 and j["extra"]["bom"][key][bom_sup]["by"] == "supervisor", j)
# ---- quick switch
sv = change_and_relogin(sv, "supervisor", "super1239x", "super1239xA")
s, j = P(op, "/api/quick-switch", {"userId": "supervisor", "mpin": "0000"}); ok("quick switch wrong MPIN refused", s == 403, j)
s, j = P(op, "/api/quick-switch", {"userId": "operator", "mpin": "4827"}); ok("cannot switch to yourself", s == 400)
s, j = P(op, "/api/quick-switch", {"userId": "supervisor", "mpin": "7251"}); ok("quick switch with MPIN gives a session for that user", s == 200 and j["user"]["id"] == "supervisor" and j["token"], j)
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
P(qa, "/api/mpin/set", {"password": "Passw0rd19x", "mpin": "6402"}); P(mg, "/api/mpin/set", {"password": "Passw0rd19x", "mpin": "8159"})
ok("final slots are Production Manager, then QA", [x["role"] for x in r_["master"]["data"]["signatures"]] == ["manager", "qa"] if (r_ := G(op, "/api/bmr/batch/" + b)[1]) else False, r_)
s, j = P(mg, SG, {"target": "final:qa", "secret": "8159"}); ok("manager cannot sign the QA slot", s == 403, j)
s, j = P(qa, SG, {"target": "final:qa", "secret": "6402"}); ok("QA cannot sign before the Production Manager", s == 409, j)
s, j = P(mg, SG, {"target": "final:mgr", "secret": "8159"}); ok("Production Manager signs first", s == 200, j)
s, j = P(qa, SG, {"target": "final:qa", "secret": "6402"}); ok("QA signs QA final slot", s == 200 and j["extra"]["final"]["qa"]["role"] == "qa", j)
s, j = P(sv, SG, {"target": "final:prod", "secret": "7251"}); ok("no Checked By (Production) final slot any more", s in (400, 403, 404), j)
s, j = G(op, "/api/bmr/batch/" + b); ok("Production Manager final sign-off", s == 200 and j["extra"]["final"]["mgr"]["by"] == "mgr1", j)
s, j = P(qa, "/api/drafts", {"payload": iso_b, "process": "Isomerisation"}); ok("QA cannot start batches", s == 403, j)
# ---- numbered corrections
s, j = P(op, SG.replace("sign", "entry"), {"op": "bomAr", "key": key, "ar": "INP/2612/001"}); ok("A.R. entered first time (no correction)", s == 200 and not j["extra"].get("corrections"), j)
s, j = P(op, EN, {"op": "bomAr", "key": key, "ar": "INP/2612/002"}); ok("changing an entered A.R. needs a reason + MPIN", s == 400, j)
s, j = P(op, EN, {"op": "bomAr", "key": key, "ar": "INP/2612/002", "reason": "typo", "secret": "bad1"}); ok("A.R. change with wrong MPIN refused", s == 403, j)
s, j = P(op, EN, {"op": "bomAr", "key": key, "ar": "INP/2612/002", "reason": "typo", "secret": "4827"}); ok("A.R. change recorded as correction ①", s == 200 and j["extra"]["corrections"][0]["no"] == 1 and j["extra"]["corrections"][0]["mark"] == "①" and j["extra"]["corrections"][0]["by"] == "operator", j)
s, j = P(op, EN, {"op": "logAdd", "table": "t3", "values": ["03/12/2026", "10:00", "1.2", "2", "4", "50", "INP/2612/001"]})
s, j = P(op, EN, {"op": "logStrike", "table": "t3", "index": 0, "reason": "wrong qty", "secret": "4827"}); ok("strike-through is correction ②", s == 200 and j["extra"]["corrections"][-1]["no"] == 2 and j["extra"]["corrections"][-1]["mark"] == "②", j)
ok("struck row is kept and carries the mark", j["extra"]["logs"]["t3"][0]["struck"] and j["extra"]["logs"]["t3"][0]["values"][0], j)
print("\nTOTAL %d  FAILED %d" % (N[0], F[0]))
sys.exit(1 if F[0] else 0)

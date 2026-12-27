"""API regression tests: audited correction of recorded cycle times from the Batches page (server side).
Path used by the page: POST /api/bmr/batch/<no>/patch {fields, reason, secret, rid}; POST /api/batches must keep refusing direct overwrites.
Run with a fresh database:  TDB=<dbname> python3 test_corr_batches.py"""
import os, sys, json
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "corrb"), SECRET_KEY="x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
from datetime import timedelta
N = [0]; F = [0]
def cl(uid, pw):
    c = A.app.test_client(); r = c.post("/api/login", json={"id": uid, "password": pw}); assert r.status_code == 200, r.json
    if r.json["user"]["mustChange"]:
        new = pw + "A9x"
        while len(new) < 8: new += "A"
        assert c.post("/api/change-password", json={"old": pw, "new": new}).status_code == 200
        r = c.post("/api/login", json={"id": uid, "password": new}); assert r.status_code == 200, r.json
    return c
def P(c, u, j=None): r = c.post(u, json=j if j is not None else {}); return r.status_code, r.json
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
def q(sql, *a):
    with A.db() as conn:
        cur = conn.cursor(); cur.execute(sql, a)
        return cur.fetchall() if cur.description else None
ad, op, sv, qc = cl("admin", "admin123"), cl("operator", "operator123"), cl("supervisor", "super123"), cl("qc", "qc123")
for uid, role in (("mgrx", "manager"), ("qcsx", "qc_supervisor")):
    P(ad, "/api/users", {"id": uid, "password": "Passw0rd1", "role": role, "name": uid, "empNo": uid.upper()})
mg, qs = cl("mgrx", "Passw0rd1"), cl("qcsx", "Passw0rd1")
PW = {id(op): "operator123A9x", id(ad): "admin123A9x", id(sv): "super123A9x", id(qc): "qc123A9x", id(mg): "Passw0rd1A9x", id(qs): "Passw0rd1A9x"}
now = A.now_ist(); T0 = (now - timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M")
body = lambda r: {"reactor": r, "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True,
                  "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}
def start(r):
    s, j = P(op, "/api/drafts", {"payload": body(r), "process": "Isomerisation"}); assert s == 200, j
    s, j = P(op, "/api/drafts/%d/start" % j["id"]); assert s == 200, j
    return j["batch"]["no"]
rec = lambda no: next(b for b in G(ad, "/api/state")[1]["batches"] if b["no"] == no)
corrs = lambda no: G(op, "/api/bmr/batch/" + no)[1]["extra"].get("corrections", [])
def firstentry(no, **kw):                      # the Batches-page form saving a time that was empty
    b = rec(no); b.update(kw); return P(op, "/api/batches", b)
def corr(c, no, rid=None, reason="typing mistake", sec="DEFAULT", **fields):
    b = {"fields": fields, "reason": reason, "secret": PW[id(c)] if sec == "DEFAULT" else sec}
    if reason is None: b.pop("reason")
    if rid: b["rid"] = rid
    return P(c, "/api/bmr/batch/%s/patch" % no, b)
tt = lambda h: (now - timedelta(hours=5) + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M")
R, R2, R3, R4, R5 = tt(1), tt(1.5), tt(2), tt(3), tt(3.5)
a1, a2, a3, a4, a5 = start("R-301F"), start("R-301G"), start("R-301H"), start("R-301I"), start("R-301J")

print("--- unrecorded times stay freely editable")
s, j = firstentry(a1, reactionStart=R); ok("empty time saved from the Batches page without reason or MPIN", s == 200 and rec(a1)["reactionStart"] == R, j)
s, j = firstentry(a1, reactionEnd=R4); ok("another empty time saved the same way", s == 200 and rec(a1)["reactionEnd"] == R4, j)
b = rec(a1); b["reactionStart"] = R3; s, j = P(op, "/api/batches", b)
ok("POST /api/batches still refuses to overwrite a recorded time (409)", s == 409 and rec(a1)["reactionStart"] == R, (s, j))

print("--- validation: nothing changes when a requirement is missing")
n0, a0 = len(corrs(a1)), q("SELECT count(*) AS n FROM audit_log WHERE action='BMR CORRECTION'")[0]["n"]
s, j = corr(op, a1, reason=None, reactionStart=R3); ok("missing reason rejected", s == 400 and rec(a1)["reactionStart"] == R, (s, j))
s, j = corr(op, a1, reason="  ", reactionStart=R3); ok("blank reason rejected", s == 400 and rec(a1)["reactionStart"] == R, (s, j))
s, j = corr(op, a1, sec="", reactionStart=R3); ok("missing MPIN rejected", s == 403 and rec(a1)["reactionStart"] == R, (s, j))
s, j = corr(op, a1, sec="111333", reactionStart=R3); ok("wrong MPIN rejected (403)", s == 403 and rec(a1)["reactionStart"] == R, (s, j))
ok("error text does not echo the MPIN", "111333" not in json.dumps(j), j)
ok("wrong MPIN is audited (MPIN FAILED)", q("SELECT count(*) AS n FROM audit_log WHERE action='MPIN FAILED' AND user_id='operator'")[0]["n"] >= 1)
ok("no correction and no audit row after the failures", len(corrs(a1)) == n0 and q("SELECT count(*) AS n FROM audit_log WHERE action='BMR CORRECTION'")[0]["n"] == a0)

print("--- permitted roles")
s, j = corr(op, a1, rid="rid-op-1", reason="entered wrong hour", reactionStart=R3)
c = corrs(a1)[-1] if s == 200 else {}
ok("operator: correction with reason + MPIN accepted", s == 200 and rec(a1)["reactionStart"] == R3, (s, j))
ok("original value preserved in the numbered correction", c.get("old") == R and c.get("new") == R3 and c.get("key") == "reactionStart", c)
ok("correction carries reason, signer, timestamp, mark", c.get("reason") == "entered wrong hour" and c.get("by") == "operator" and c.get("at") and c.get("mark") and c.get("no") == len(corrs(a1)), c)
au = q("SELECT user_id, role, detail, at FROM audit_log WHERE action='BMR CORRECTION' ORDER BY id DESC LIMIT 1")[0]
ok("audit row: identity, role, batch, old -> new, timestamp", au["user_id"] == "operator" and au["role"] == "operator" and a1 in au["detail"] and R in au["detail"] and R3 in au["detail"] and au["at"], au)
ok("BMR page data lists the same correction", any(x.get("key") == "reactionStart" and x.get("new") == R3 for x in G(op, "/api/bmr/batch/" + a1)[1]["extra"]["corrections"]))
ok("Batches page data shows the corrected time", G(op, "/api/state")[1]["batches"] and rec(a1)["reactionStart"] == R3)
s, j = firstentry(a2, reactionStart=R); s, j = corr(sv, a2, reactionStart=R2); ok("supervisor: allowed", s == 200 and rec(a2)["reactionStart"] == R2, (s, j))
s, j = firstentry(a3, reactionStart=R); s, j = corr(ad, a3, reactionStart=R2); ok("admin: allowed", s == 200 and rec(a3)["reactionStart"] == R2, (s, j))
ok("admin correction audited under admin", q("SELECT user_id FROM audit_log WHERE action='BMR CORRECTION' ORDER BY id DESC LIMIT 1")[0]["user_id"] == "admin")

print("--- forbidden roles (valid MPIN, still refused; nothing changes)")
for nm, c_ in (("qc", qc), ("qc_supervisor", qs), ("manager", mg)):
    n0 = len(corrs(a3)); s, j = corr(c_, a3, reactionStart=R3)
    ok(nm + " cannot correct through this path (403)", s == 403 and rec(a3)["reactionStart"] == R2 and len(corrs(a3)) == n0, (s, j))
s, j = P(op, "/api/bmr/batch/%s/patch" % a3, {"fields": {"reactionStart": R3}, "reason": "x", "secret": "482715", "signerId": "qc"})
ok("a QC user cannot countersign for an operator (signerId)", s == 403 and rec(a3)["reactionStart"] == R2, (s, j))

print("--- locked / completed / cancelled batches")
firstentry(a4, reactionStart=R); q("UPDATE batches SET status='Completed' WHERE batch_no=%s", a4)
s, j = corr(op, a4, reactionStart=R2); ok("completed batch: operator refused", s == 403 and rec(a4)["reactionStart"] == R, (s, j))
s, j = corr(sv, a4, reactionStart=R2); ok("completed batch: supervisor refused", s == 403 and rec(a4)["reactionStart"] == R, (s, j))
s, j = corr(ad, a4, reactionStart=R3); ok("completed batch: admin allowed", s == 200 and rec(a4)["reactionStart"] == R3, (s, j))
firstentry(a5, reactionStart=R); q("UPDATE batches SET status='Cancelled' WHERE batch_no=%s", a5)
s, j = corr(ad, a5, reactionStart=R2); ok("cancelled batch: refused even for admin", s == 409 and rec(a5)["reactionStart"] == R, (s, j))

print("--- idempotency")
n0 = len(corrs(a1)); s, j = corr(op, a1, rid="rid-op-1", reason="entered wrong hour", reactionStart=R3)
ok("same request repeated after a lost reply: no second correction", s == 200 and len(corrs(a1)) == n0, (s, j))
n1 = q("SELECT count(*) AS n FROM audit_log WHERE action='BMR CORRECTION'")[0]["n"]
s, j = corr(op, a1, reason="same again", reactionStart=R3); ok("same target value again (no rid): nothing to correct, no new correction", s == 200 and len(corrs(a1)) == n0, (s, j))
ok("no extra audit row for the repeats", q("SELECT count(*) AS n FROM audit_log WHERE action='BMR CORRECTION'")[0]["n"] == n1)
s, j = corr(op, a2, rid="rid-op-1", reactionStart=R3); ok("a request id already used for another batch is refused", s == 409 and rec(a2)["reactionStart"] == R2, (s, j))

s, j = corr(op, a1, rid="rid-op-1", reason="entered wrong hour", reactionStart=R4)
ok("same request id replayed after someone else changed the value: still no second correction (duplicate flag)", s == 200 and j.get("duplicate") is True and len(corrs(a1)) == n0 and rec(a1)["reactionStart"] == R3, (s, j))
print("--- mixed edit and partial failure")
b = rec(a1); v = b["version"]
s, j = corr(op, a1, rid="rid-mix-1", reason="mixed", reactionEnd=R5); nv = j["batchRec"]["version"]
ok("correction reply carries the new batch version for the follow-up save", s == 200 and nv > v, j.get("batchRec"))
b = rec(a1); b["version"] = nv; b["remarks"] = "other change"; s, j = P(op, "/api/batches", b)
ok("other fields saved afterwards with that version", s == 200 and rec(a1)["remarks"] == "other change" and rec(a1)["reactionEnd"] == R5, (s, j))
n0 = len(corrs(a1)); b = rec(a1); b["version"] = nv; b["remarks"] = "stale"; s, j = P(op, "/api/batches", b)
ok("follow-up save with a stale version fails (409) but the correction stays recorded", s == 409 and rec(a1)["remarks"] == "other change" and len(corrs(a1)) == n0 and rec(a1)["reactionEnd"] == R5, (s, j))

print("--- existing BMR corrections still work")
s, j = P(op, "/api/bmr/batch/%s/patch" % a1, {"fields": {"remarks": "plain remark"}}); ok("non-time patch needs no MPIN", s == 200 and rec(a1)["remarks"] == "plain remark", (s, j))
print("\n%d checks, %d failed" % (N[0], F[0])); sys.exit(1 if F[0] else 0)

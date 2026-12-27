"""Regression tests (server side) for the 23 Dec 2026 audit items: B2/B4 stale overwrite, B3 time-format bypass, B7 renamed reactor
group, MPIN lockout abuse through signerId.   Run with a fresh database:  TDB=<dbname> python3 test_urgent.py"""
import os, sys, json
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "urg"), SECRET_KEY="x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app as A
from datetime import timedelta
N = [0]; F = [0]
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
def P(c, u, j=None): r = c.post(u, json=j if j is not None else {}); return r.status_code, r.json
def q(sql, *a):
    with A.db() as conn:
        cur = conn.cursor(); cur.execute(sql, a)
        return cur.fetchall() if cur.description else None
def cl(uid, pw, mpin):
    c = A.app.test_client(); s, j = P(c, "/api/login", {"id": uid, "password": pw}); assert s == 200, j
    if j["user"]["mustChange"]:
        s, x = P(c, "/api/change-password", {"old": pw, "new": pw + "9x"}); assert s == 200, x; pw += "9x"
        c = A.app.test_client(); s, x = P(c, "/api/login", {"id": uid, "password": pw}); assert s == 200, x
    s, x = P(c, "/api/mpin/set", {"password": pw, "mpin": mpin}); assert s == 200, x
    return c
ad, op, sv = cl("admin", "admin123", "591736"), cl("operator", "operator123", "628405"), cl("supervisor", "super123", "740619")
T0 = (A.now_ist() - timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M"); D = T0[:10]
def start(r):
    s, j = P(op, "/api/drafts", {"payload": {"reactor": r, "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True,
             "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}, "process": "Isomerisation"}); assert s == 200, j
    s, j = P(op, "/api/drafts/%d/start" % j["id"]); assert s == 200, j
    return j["batch"]["no"]
view = lambda no: op.get("/api/bmr/batch/" + no).json
rec = lambda no: next(b for b in ad.get("/api/state").json["batches"] if b["no"] == no)
patch = lambda c, no, **body: P(c, "/api/bmr/batch/%s/patch" % no, body)
entry = lambda c, no, **body: P(c, "/api/bmr/batch/%s/entry" % no, body)

print("--- B2 / B4: a save based on an old value is refused")
a = start("R-301F")
s, j = patch(sv, a, fields={"remarks": "NEWER"}, base={"remarks": [""]}); ok("first remark with matching base saves", s == 200, j)
s, j = patch(op, a, fields={"remarks": "MINE"}, base={"remarks": [""]}); ok("B2: other user's remark is not overwritten (409 conflict)", s == 409 and j.get("conflict") and rec(a)["remarks"] == "NEWER", (s, j, rec(a)["remarks"]))
s, j = patch(op, a, fields={"remarks": "OLD draft"}, retry=1); ok("B4: retry of a draft that has no base cannot overwrite", s == 409 and rec(a)["remarks"] == "NEWER", (s, rec(a)["remarks"]))
s, j = patch(op, a, fields={"remarks": "NEWER"}, base={"remarks": [""]}); ok("retry of an already stored value is accepted", s == 200, j)
s, j = patch(op, a, fields={"remarks": "NEWER 2"}, base={"remarks": ["NEWER"]}); ok("edit on top of the current value saves", s == 200 and rec(a)["remarks"] == "NEWER 2", j)
s, j = patch(op, a, fields={"finalLevel": 40}, base={"finalLevel": [""]}); ok("number: first value saves", s == 200, j)
s, j = patch(op, a, fields={"finalLevel": 30}, base={"finalLevel": [""]}); ok("B4: number from a stale draft refused", s == 409 and float(rec(a)["finalLevel"]) == 40, (s, j))
s, j = patch(op, a, fields={"finalLevel": 41}, base={"finalLevel": ["40"]}); ok("number: text base '40' matches stored 40", s == 200, j)
def target(no):
    md = view(no)["master"]["data"]
    i, f = next((i, f) for i, s_ in enumerate(md["steps"]) for f in s_.get("fields", []) if f["type"] != "select")
    k = next(r["key"] for r in md["bom"])
    ti = next(i for i, s_ in enumerate(md["steps"]) if not s_.get("ins"))
    return md, i, f, k, ti
md, si, sf, bk, ti = target(a)
v1, v2 = ("5", "6") if sf["type"] == "number" else ("five", "six")
s, j = entry(sv, a, op="stepVal", index=si, key=sf["key"], value=v1, base=[""]); ok("step value saves", s == 200, j)
s, j = entry(op, a, op="stepVal", index=si, key=sf["key"], value=v2, base=[""]); ok("B4: stale step value refused", s == 409, (s, j))
s, j = entry(sv, a, op="bomAr", key=bk, ar="AR-NEW", base=[""]); ok("A.R. number saves", s == 200, j)
s, j = entry(op, a, op="bomAr", key=bk, ar="AR-OLD", base=[""], secret="628405", reason="x"); ok("B4: stale A.R. number refused", s == 409, (s, j))
r1 = {"type": md["breakdown"][0], "start": D + "T01:00", "end": D + "T02:00", "remark": "one"}
s, j = entry(sv, a, op="breakdowns", rows=[r1], base=[[]]); ok("breakdown saves", s == 200, j)
s, j = entry(op, a, op="breakdowns", rows=[dict(r1, remark="stale")], base=[[]]); ok("B4: stale breakdown list cannot replace newer lines", s == 409 and view(a)["extra"]["breakdowns"][0]["remark"] == "one", (s, j))
cur_rows = view(a)["extra"]["breakdowns"]
s, j = entry(op, a, op="breakdowns", rows=cur_rows + [dict(r1, remark="two")], base=[cur_rows]); ok("adding a line on top of the current list saves", s == 200 and len(view(a)["extra"]["breakdowns"]) == 2, j)

print("--- B3: recorded times cannot be moved by changing the written form")
b = start("R-301G")
s, j = patch(sv, b, fields={"reactionStart": D + "T02:00"}); ok("time records", s == 200, j)
n0 = len(view(b)["extra"].get("corrections", []))
for label, v in (("+10:00 suffix", D + "T02:00+10:00"), ("+05:30 suffix", D + "T02:00+05:30"), ("Z suffix", D + "T02:00Z"), ("trailing text", D + "T02:00xyz"), ("non-zero seconds", D + "T02:00:59"), ("impossible hour", D + "T27:00")):
    s, j = patch(sv, b, fields={"reactionStart": v})
    ok("patch refuses " + label, s == 400 and rec(b)["reactionStart"] == D + "T02:00", (s, j if s != 200 else rec(b)["reactionStart"]))
s, j = patch(sv, b, fields={"reactionStart": D + " 02:00:00"}); ok("same time with space and :00 is accepted as unchanged", s == 200 and rec(b)["reactionStart"] == D + "T02:00" and len(view(b)["extra"].get("corrections", [])) == n0, (s, j))
s, j = patch(sv, b, fields={"reactionStart": D + "T03:00"}); ok("a real change still needs reason + MPIN", s != 200, (s, j))
tkey = "from"
tv = {"date": D, "time": "02:00"}.get(md["steps"][ti].get("timing"), D + "T02:00")
s, j = entry(sv, b, op="stepTime", index=ti, key=tkey, value=tv); ok("step time records", s == 200, j)
for v in (tv + "+10:00", tv + "Z", tv + "junk"):
    s, j = entry(sv, b, op="stepTime", index=ti, key=tkey, value=v)
    ok("step time refuses %r" % v[len(tv):], s == 400 and view(b)["extra"]["steps"][str(ti)][tkey] == tv, (s, j if s != 200 else view(b)["extra"]["steps"][str(ti)][tkey]))

print("--- B7: a renamed reactor group still takes the batch's reactor")
c = start("R-301H"); view(c)
mid = q("SELECT master_id FROM batch_bmr WHERE batch_no=%s", c)[0]["master_id"]
orig = q("SELECT data FROM bmr_masters WHERE id=%s", mid)[0]["data"]; orig = json.loads(orig) if isinstance(orig, str) else orig
ren = json.loads(json.dumps(orig)); rg = next(g for g in ren["equipment"] if "reactor" in g["name"].lower()); rg["name"] = "Isomerisation Reactor"
q("UPDATE bmr_masters SET data=%s WHERE id=%s", json.dumps(ren), mid)
q("UPDATE batch_bmr SET data = data - 'equipment' WHERE batch_no=%s", c)
s, j = entry(op, c, op="equipment", selected={"Isomerisation Reactor": ["R-301H"]}); ok("B7: renamed reactor group accepts the batch reactor", s == 200, (s, j))
s, j = entry(op, c, op="equipment", selected={"Isomerisation Reactor": ["R-301F"]}); ok("B7: a different reactor is still refused", s == 409, (s, j))
q("UPDATE bmr_masters SET data=%s WHERE id=%s", json.dumps(orig), mid)

print("--- wrong MPINs typed for someone else")
d = start("R-301I")
sign = lambda c, secret, signer=None: P(c, "/api/bmr/batch/%s/sign" % d, {"target": "step:%d:%s" % (ti, md["stepSigns"][0]["key"]), "secret": secret, "signerId": signer})
codes = [sign(op, "000111", "admin")[0] for _ in range(8)]
ok("guesses for another user are refused, then the guessing session is blocked", codes[0] == 403 and codes[-1] == 423, codes)
s, j = sign(op, "591736", "admin"); ok("blocked session cannot sign for others even with the right MPIN", s == 423, (s, j))
s, j = P(ad, "/api/mpin/set", {"oldMpin": "591736", "mpin": "591736"}); ok("B9: the named user is NOT locked in their own session", s == 200, (s, j))
rows = q("SELECT user_id, detail FROM audit_log WHERE action LIKE 'MPIN%%FAILED%%' OR action='MPIN LOCKED'")
ok("audit: every failure names the session that typed it, not the victim", rows and all(r["user_id"] == "operator" for r in rows) and any("sign as admin" in r["detail"] for r in rows), [dict(r) for r in rows][:3])
s, j = P(op, "/api/quick-switch", {"userId": "supervisor", "mpin": "000111"}); ok("quick switch is covered by the same block", s == 423, (s, j))
s, j = sign(op, "628405"); ok("the lock covers the typing account's own signing too", s == 423, (s, j))
for _ in range(5): sign(sv, "000111", "admin")
t = sign(sv, "000111", "admin")[0]
ok("a second login is blocked after its own 5 wrong tries", t == 423, t)
s, j = P(ad, "/api/mpin/set", {"oldMpin": "591736", "mpin": "591736"}); ok("guesses from several sessions still do not lock the victim's own session", s == 200, (s, j))
for _ in range(5): P(sv, "/api/mpin/set", {"oldMpin": "000111", "mpin": "740619"})
s, j = P(sv, "/api/mpin/set", {"oldMpin": "740619", "mpin": "740619"}); ok("own-MPIN lockout after 5 wrong tries is unchanged", s == 423, (s, j))

print("--- R-501 source lines: a stale list cannot replace newer lines")
q("UPDATE batches SET status='Completed' WHERE batch_no<>''")
s, j = P(op, "/api/drafts", {"payload": {"reactor": "R-601K", "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True, "sources": [], "inp": {"cuoFresh": 60, "freshXylene": 500}}, "process": "Dehydrogenation"}); assert s == 200, j
s, j = P(op, "/api/drafts/%d/start" % j["id"]); assert s == 200, j
h = j["batch"]["no"]
q("INSERT INTO batch_sources (batch_no, src_batch, kg, by_user) VALUES (%s,%s,%s,%s)", h, a, 100, "supervisor")   # written meanwhile by someone else
s, j = patch(op, h, sources=[], base={"sources": [[]]}); ok("stale source list refused", s == 409 and len(q("SELECT * FROM batch_sources WHERE batch_no=%s", h)) == 1, (s, j))
s, j = patch(op, h, sources=[], retry=1); ok("retry without base cannot replace source lines", s == 409 and len(q("SELECT * FROM batch_sources WHERE batch_no=%s", h)) == 1, (s, j))

print("\n%d checks, %d failed" % (N[0], F[0])); sys.exit(1 if F[0] else 0)

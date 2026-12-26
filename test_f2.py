import os, sys, json
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "smt1"), SECRET_KEY="x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
from datetime import timedelta
N = [0]; F = [0]
def cl(uid, pw):
    c = A.app.test_client(); r = c.post("/api/login", json={"id": uid, "password": pw}); assert r.status_code == 200, r.json
    if r.json["user"]["mustChange"]:   # a password change ends every session: sign in again
        new_pw = pw + ("A9x" if len(pw) < 6 else "9x")
        r = c.post("/api/change-password", json={"old": pw, "new": new_pw}); assert r.status_code == 200, (uid, r.json)
        r = c.post("/api/login", json={"id": uid, "password": new_pw}); assert r.status_code == 200, (uid, r.json)
    return c
def P(c, u, j=None, m="post"): r = getattr(c, m)(u, json=j if j is not None else {}); return r.status_code, r.json
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
ad, op, sv, qc = cl("admin","admin123"), cl("operator","operator123"), cl("supervisor","super123"), cl("qc","qc123")
now = A.now_ist(); T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
ms = G(ad, "/api/bmr/masters")[1]["masters"]
OPW = "operator1239x"
for p, n in (("Esterification", 12), ("Isomerisation", 11), ("Saponification", 33), ("Dehydrogenation", 16)):
    ok(p + ": master asks for steps in order", ms[p]["data"].get("strictOrder") is True)
ok("Isomerisation: catalyst log sits under step 5 and the loading matrix under step 8", {t["id"]: t.get("afterStep") for t in ms["Isomerisation"]["data"]["tables"] if t.get("afterStep") is not None} == {"t2": 7, "t3": 4, "readings": 6, "samples": 7}, ms["Isomerisation"]["data"]["tables"])
ok("Saponification: tables A-D sit under steps 14, 22, 28, 36", [t.get("afterStep") for t in ms["Saponification"]["data"]["tables"] if t.get("afterStep") is not None] == [13, 21, 27, 35])
ok("Dehydrogenation: steps 9-11 are conditional", [i for i, x in enumerate(ms["Dehydrogenation"]["data"]["steps"]) if x.get("cond")] == [8, 9, 10])
# start with reactor and time only
RX = lambda p: [i for g in ms[p]["data"]["equipment"] if "reactor" in g["name"].lower() for i in g["items"]][0]
for proc, rx in (("Isomerisation", "R-301F"), ("Esterification", RX("Esterification")), ("Saponification", "R-501H")):
    cfg = ms[proc]["data"]["cfg"]
    r0 = ms[proc]["data"]["equipment"]
    b_ = {"reactor": rx, "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True}
    s, j = P(op, "/api/drafts", {"payload": b_, "process": proc}); s2, j2 = P(op, "/api/drafts/%d/start" % j["id"])
    ok(proc + ": batch starts with reactor and time only", s2 == 200 and j2.get("batch", {}).get("no"), (s2, j2))
    if s2 == 200:
        ok(proc + ": batch size is zero until quantities are entered", not j2["batch"].get("batchSize"), j2["batch"].get("batchSize"))
        s3, j3 = P(op, "/api/batches/%s/action" % j2["batch"]["no"].replace("/", "%2F"), {"action": "complete"}) if False else (0, 0)
s, j = P(op, "/api/drafts", {"payload": {"reactor": "R-601G", "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True}, "process": "Dehydrogenation"}); s2, j2 = P(op, "/api/drafts/%d/start" % j["id"])
ok("Dehydrogenation: batch starts with no source batch yet", s2 == 200, (s2, j2))
# strict order
st = G(op, "/api/bmr/batches" ) if False else None
bno = None
b_ = {"reactor": "R-301G", "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True}
s, j = P(op, "/api/drafts", {"payload": b_, "process": "Isomerisation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); bno = j["batch"]["no"]; BU = "/api/bmr/batch/%s/" % bno
s, j = P(op, BU + "sign", {"target": "step:3:op", "secret": OPW}); ok("step 4 cannot be signed before steps 1-3", s == 409 and "Step 1" in str(j), (s, j))
keys = [x["key"] for x in ms["Isomerisation"]["data"]["stepSigns"]]; ok1 = keys[0]
s, j = P(op, BU + "sign", {"target": "step:0:" + ok1, "secret": OPW}); ok("step 1 signs", s == 200, (s, j))
s, j = P(op, BU + "sign", {"target": "step:1:" + ok1, "secret": OPW}); ok("step 2 signs after step 1", s == 200, (s, j))
s, j = P(op, BU + "sign", {"target": "step:2:" + ok1, "secret": OPW}); ok("step 3 refused without the A.R. number", s == 409 and "A.R." in str(j), (s, j))
bomkey = [f["link"] for f in ms["Isomerisation"]["data"]["steps"][2]["fields"] if f.get("link")][0]
s, j = P(op, BU + "entry", {"op": "bomAr", "key": bomkey, "ar": "INP/1226/001"}); ok("A.R. typed", s == 200, (s, j))
s, j = P(op, BU + "sign", {"target": "step:2:" + ok1, "secret": OPW}); ok("step 3 signs once the A.R. is there", s == 200, (s, j))
s, j = P(op, BU + "sign", {"target": "step:3:" + ok1, "secret": OPW, "na": True}); ok("N/A refused on a normal step", s == 400 or s == 409, (s, j))
s, j = P(sv, BU + "sign", {"target": "step:1:" + keys[1], "secret": "super1239x"}); ok("supervisor sign is not held back by the order rule", s == 200, (s, j))
# N/A on a conditional step (Dehydrogenation steps are rule-checked directly through a batch)
s, j = P(op, "/api/drafts", {"payload": {"reactor": "R-601H", "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True}, "process": "Dehydrogenation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); dn = j["batch"]["no"]; DU = "/api/bmr/batch/%s/" % dn
k0 = ms["Dehydrogenation"]["data"]["stepSigns"][0]["key"]
s, j = P(op, DU + "sign", {"target": "step:8:" + k0, "secret": OPW, "na": True}); ok("N/A on a conditional step is still held by the order rule", s == 409, (s, j))
s, j = P(op, DU + "sign", {"target": "step:3:" + k0, "secret": OPW}); ok("step 4 needs the Xylene A.R. first", s == 409 and "Xylene" in j["error"], (s, j))
P(op, DU + "entry", {"op": "dehSet", "key": "xyAr", "value": "XY/1226/001"})
for i in range(7):
    s, j = P(op, DU + "sign", {"target": "step:%d:%s" % (i, k0), "secret": OPW})
    if s != 200: ok("dehydro step %d signs in order" % (i + 1), False, (s, j)); break
s, j = P(op, DU + "sign", {"target": "step:8:" + k0, "secret": OPW, "na": True}); ok("conditional step 9 signed N/A", s == 200 and j["extra"]["steps"]["8"][k0].get("na") is True, (s, j))
print("TOTAL", N[0], "FAIL", F[0])

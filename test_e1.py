import os, sys, json
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "c2t1"), SECRET_KEY="x")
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
# ---- Admin display options
s, j = G(op, "/api/ui-settings"); ok("everyone can read display options", s == 200 and "steps" in j["reactorView"], j)
s, j = P(op, "/api/ui-settings", {"notifVol": 30}); ok("operator cannot change display options", s == 403, j)
s, j = P(ad, "/api/ui-settings", {"reactorView": ["summary", "steps", "junk"], "notifSound": False, "notifVol": 35}); ok("admin sets reactor window parts, sound and volume", s == 200 and j["reactorView"] == ["summary", "steps"] and j["notifSound"] is False and j["notifVol"] == 35, j)
s, j = P(ad, "/api/ui-settings", {"notifVol": 150}); ok("volume above 100 refused", s == 400, j)
s, j = P(ad, "/api/ui-settings", {"viewGroups": [{"name": "T+C", "parts": ["Tricyclene / Camphene"]}]}); ok("view group needs two parts", s == 400, j)
s, j = P(ad, "/api/ui-settings", {"viewGroups": [{"name": "T+C", "parts": ["Tricyclene", "Camphene"]}], "highlight": ["T+C"]}); ok("view group and highlight saved", s == 200 and j["viewGroups"][0]["name"] == "T+C" and j["highlight"] == ["T+C"], j)
st = G(op, "/api/state")[1]; ok("state carries ui and extra tests", "ui" in st and "tests" in st, list(st)[:5])
P(ad, "/api/ui-settings", {"reactorView": ["summary", "steps", "samples", "bmr", "vacant"], "notifSound": True, "notifVol": 60})
# ---- extra QC test (SAT %)
s, j = P(ad, "/api/masterlists/test", {"name": "SAT %", "unit": "%", "lo": 0, "hi": 0.02, "area": "Saponification"}); ok("admin defines extra test with limits", s == 200, j)
# ---- batch, samples with purpose, spec info
b_ = {"reactor": "R-301F", "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True, "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}
s, j = P(op, "/api/drafts", {"payload": b_, "process": "Isomerisation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); no = j["batch"]["no"]
URL = "/api/bmr/batch/" + no
s, j = P(op, "/api/batches/%s/samples" % no, {"sentAt": T0, "purpose": "inprocess"}); sid1 = j.get("id"); ok("operator sends in-process sample (Create Sample)", s == 200, j)
s, j = P(op, "/api/batches/%s/samples" % no, {"sentAt": T0, "purpose": "final"}); sid2 = j.get("id"); ok("operator sends final sample", s == 200, j)
sm = {x["id"]: x for x in G(qc, "/api/state")[1]["samples"]}
ok("in-process sample is info only", sm[sid1]["specInfo"] is True and sm[sid1]["purpose"] == "inprocess", sm.get(sid1))
ok("final sample is checked", sm[sid2]["specInfo"] is False, sm.get(sid2))
_c = G(ad, "/api/state")[1]["cfgs"]["Isomerisation"]; _n = [x for x in _c["qcComps"].split(",") if x]; _sk = _c["specComp"]
bad = {n: 0 for n in _n}; bad[_sk] = 5; bad[[n for n in _n if n != _sk][0]] = 95
for sid in (sid1, sid2):
    P(qc, "/api/samples/%d/receive" % sid, {"ar": "INP/1226/%d" % sid})
    s, j = P(qc, "/api/samples/%d/result" % sid, {"comps": bad}); ok("result entered for sample %d" % sid, s == 200, j)
sm = {x["id"]: x for x in G(qc, "/api/state")[1]["samples"]}
ok("in-process result is not out of spec (guide only)", sm[sid1]["meets"] is None, sm[sid1])
ok("final result bad composition is out of spec", sm[sid2]["meets"] is False, sm[sid2])
# ---- operator of another section cannot send, can read
s, j = P(ad, "/api/users", {"id": "opsap", "password": "Passw0rd1", "role": "operator", "name": "Sap Op", "empNo": "S9", "processes": ["Saponification"]})
if s == 200:
    o2 = cl("opsap", "Passw0rd1")
    s, j = P(o2, "/api/batches/%s/samples" % no, {"sentAt": T0}); ok("operator of another section cannot send a sample", s == 403, j)
    s, j = G(o2, URL); ok("operator of another section can read the BMR log sheet", s == 200, j)
    s, j = P(o2, URL + "/patch", {"fields": {"remarks": "x"}}); ok("but cannot edit it", s in (400, 403), j)
else:
    ok("section operator created", False, j)
# ---- sign-all
sv_pw = "super1239x"
s, j = P(sv, URL + "/sign-all", {"secret": sv_pw}); ok("supervisor signs everything waiting in one go (or nothing waiting)", s in (200, 400), j)
s, j = P(sv, URL + "/sign-all", {"secret": "wrong"}); ok("wrong MPIN refused for sign-all", s in (400, 401, 403), j)
# ---- reactor report
s, j = G(sv, "/api/reactor-report?size=3"); ok("reactor report pages", s == 200 and j["pages"] >= 1 and len(j["rows"]) <= 3, j)
s, j = G(sv, "/api/reactor-report?process=Isomerisation"); ok("filter by process", s == 200 and all(r["process"] == "Isomerisation" for r in j["rows"]), j)
s, j = G(sv, "/api/reactor-report?from=2026-12-02T10:00&to=2026-12-01T10:00"); ok("from after to refused", s == 400, j)
s, j = G(sv, "/api/reactor-report?process=Nope"); ok("unknown process refused", s == 400, j)
# ---- overlaps options
s, j = P(ad, "/api/ui-settings", {"overlapGap": 30, "overlapCancelled": True}); ok("admin sets overlap rules", s == 200 and j["overlapGap"] == 30, j)
s, j = G(sv, "/api/overlaps?process=Isomerisation"); ok("overlap list honours settings", s == 200 and j["gapMin"] == 30 and j["withCancelled"] is True, j)
print("TOTAL", N[0], "FAIL", F[0])

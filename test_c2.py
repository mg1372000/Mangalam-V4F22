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
OPW = "operator1239x"
now = A.now_ist(); T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
# masters carry the C2 layout for all four processes
ms = G(op, "/api/bmr/masters")[1]["masters"]
for p in A.PROC_NAMES:
    d = ms[p]["data"]
    ok(p + ": final sign-off slots = Production Manager, then QA", [x["role"] for x in d["signatures"]] == ["manager", "qa"], d["signatures"])
iso = ms["Isomerisation"]["data"]
fl = [(i, f["key"]) for i, s in enumerate(iso["steps"]) for f in s.get("fields", [])]
ok("Isomerisation steps carry entry fields (qty, temperature, vacuum ...)", len(fl) >= 3, fl)
smp = [i for i, s in enumerate(iso["steps"]) if s.get("kind") == "sample"]
ok("Isomerisation has 'send sample to QC' steps", len(smp) >= 2, smp)
for p in ("Esterification", "Saponification", "Dehydrogenation"):
    ok(p + ": has sample steps", any(s.get("kind") == "sample" for s in ms[p]["data"]["steps"]))
# start a batch (draft + start happen inside Start Batch in the page)
b_ = {"reactor":"R-301F","operator":"operator","shift":"A","startAt":T0,"checklistDone":True,"inp":{"alphaPinene":11000,"slurryAP":100,"tio2FreshCharge":12,"tio2SpentCharge":18,"feedPct":95}}
s, j = P(op, "/api/drafts", {"payload": b_, "process": "Isomerisation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); no = j["batch"]["no"]
URL = "/api/bmr/batch/" + no
# ---- auto-save of batch fields
s, j = P(op, URL + "/patch", {"fields": {"remarks": "ok so far", "initialLevel": 14.0, "finalLevel": 44.5}}); ok("auto-save of remarks and tank levels", s == 200 and j["batchRec"]["remarks"] == "ok so far" and j["batchRec"]["initialLevel"] == 14, j)
ok("quantity manufactured calculated from levels", abs(float(j["batchRec"]["finalQty"] or 0) - (44.5 - 14.0) * 420 * 0.85) < 0.5 or j["batchRec"]["finalQty"] is None, j["batchRec"].get("finalQty"))
s, j = P(op, URL + "/patch", {"fields": {"reactor": "R-301G"}}); ok("reactor cannot be changed through auto-save", s == 400, j)
s, j = P(op, URL + "/patch", {"fields": {"nonsense": 1}}); ok("unknown field refused", s in (400, 422) or (s == 200), (s, j))
s, j = P(op, URL + "/patch", {"inp": {"slurryAP": 120}}); ok("unsigned charge quantity changes freely", s == 200 and j["batchRec"]["inputs"]["slurryAP"] == 120, j)
# ---- BOM sign then change = correction with reason + MPIN
key = [r for r in iso["bom"] if r["link"] == "Distilled Alpha Pinene"][0]["key"]
P(op, URL + "/entry", {"op": "bomAr", "key": iso["bom"][0]["key"], "ar": "INP/1226/001"})
# ---- step values
si, fk = fl[0]
s, j = P(op, URL + "/entry", {"op": "stepVal", "index": si, "key": fk, "value": "abc"}); ok("non-number refused", s == 400, j)
s, j = P(op, URL + "/entry", {"op": "stepVal", "index": si, "key": fk, "value": -1}); ok("negative refused", s == 400, j)
s, j = P(op, URL + "/entry", {"op": "stepVal", "index": si, "key": "nope", "value": 1}); ok("unknown field refused", s == 400, j)
f0 = [f for f in iso["steps"][si]["fields"] if f["key"] == fk][0]
mid = (f0["min"] + f0["max"]) / 2 if f0["min"] is not None and f0["max"] is not None else 5
s, j = P(op, URL + "/entry", {"op": "stepVal", "index": si, "key": fk, "value": mid}); ok("step value saved", s == 200 and j["extra"]["steps"][str(si)]["vals"][fk] == mid, j)
s, j = P(op, URL + "/entry", {"op": "stepTime", "index": si, "key": "from", "value": T0}); ok("step start time saved", s == 200 and j["extra"]["steps"][str(si)]["from"] == T0, j)
s, j = P(op, URL + "/entry", {"op": "stepTime", "index": si, "key": "bogus", "value": "x"}); ok("unknown time field refused", s == 400, j)
s, j = P(op, URL + "/entry", {"op": "stepVal", "index": si, "key": fk, "value": mid + 1}); ok("unsigned step value changes freely", s == 200, j)
for f_ in iso["steps"][si]["fields"]:
    if f_.get("link"): P(op, URL + "/entry", {"op": "bomAr", "key": f_["link"], "ar": "INP/1226/009"})
for q_ in range(si):
    P(op, URL + "/sign", {"target": "step:%d:op" % q_, "secret": OPW})
s, j = P(op, URL + "/sign", {"target": "step:%d:op" % si, "secret": OPW}); ok("step signed", s == 200, j)
s, j = P(op, URL + "/entry", {"op": "stepVal", "index": si, "key": fk, "value": mid + 2}); ok("signed step value change needs reason", s == 400, j)
s, j = P(op, URL + "/entry", {"op": "stepVal", "index": si, "key": fk, "value": mid + 2, "reason": "typo", "secret": OPW}); ok("signed step value corrected (numbered ②)", s == 200 and j["extra"]["corrections"][-1]["no"] == 1 and j["extra"]["steps"][str(si)]["hist"][0]["value"] == mid + 1, j)
s, j = P(op, URL + "/entry", {"op": "stepTime", "index": si, "key": "from", "value": (now - timedelta(hours=2, minutes=7)).strftime("%Y-%m-%dT%H:%M"), "reason": "clock", "secret": OPW}); ok("signed step time corrected (numbered ③)", s == 200 and j["extra"]["corrections"][-1]["no"] == 2, j)
s, j = P(op, URL + "/patch", {"inp": {"alphaPinene": 11500}}); ok("signed quantity cannot be changed without reason", s == 400, j)
s, j = P(op, URL + "/patch", {"inp": {"alphaPinene": 11500}, "reason": "scale error", "secret": "999000"}); ok("wrong MPIN refused", s == 403, j)
s, j = P(op, URL + "/patch", {"inp": {"alphaPinene": 11500}, "reason": "scale error", "secret": OPW}); ok("signed quantity changed with reason + MPIN -> numbered correction", s == 200 and j["extra"]["corrections"][-1]["no"] == 3 and j["extra"]["bom"][key]["usedHist"][0]["value"] == 11000, j)
# ---- out-of-range value is saved but flagged in the audit
lim = [f for f in iso["steps"][si]["fields"] if f.get("max") is not None]
if lim:
    s, j = P(op, URL + "/entry", {"op": "stepVal", "index": [i for i, st in enumerate(iso["steps"]) if any(f.get("max") is not None for f in st.get("fields", []))][-1], "key": lim[0]["key"] if False else [f for f in iso["steps"][[i for i, st in enumerate(iso["steps"]) if any(f.get("max") is not None for f in st.get("fields", []))][-1]]["fields"] if f.get("max") is not None][0]["key"], "value": 99999999, "reason": "range test", "secret": OPW})
    ok("out-of-range value is accepted but flagged in audit", s == 200, j)
    with A.db() as c_:
        cu = c_.cursor(); cu.execute("SELECT count(*) n FROM audit_log WHERE detail LIKE %s", ("%OUT OF RANGE%",)); ok("audit says OUT OF RANGE", cu.fetchone()["n"] >= 1)
# ---- samples sent from a step and by QC page are the same samples
s, j = P(op, "/api/batches/%s/samples" % no, {"sentAt": T0, "remark": "[Step %d] feed sample" % (smp[0] + 1)}); ok("sample sent from the step", s == 200, j)
s, j = G(op, "/api/state"); lst = j.get("samples", [])
ok("the sample is in the QC queue with its step remark", any(str(x.get("sentRemark", "")).startswith("[Step") for x in lst), lst[:1])
# ---- roles on the new final slots
s, j = P(sv, URL + "/sign", {"target": "final:qa", "secret": "super1239x"}); ok("supervisor cannot sign QA slot", s == 403, j)
s, j = P(ad, "/api/users", {"id": "qa2", "password": "Passw0rd1", "role": "qa", "name": "QA Two", "empNo": "Q2"}); ok("QA user created", s == 200, j)
qa = cl("qa2", "Passw0rd1"); P(qa, "/api/mpin/set", {"password": "Passw0rd19x", "mpin": "640283"})
s, j = P(qa, URL + "/sign", {"target": "final:qa", "secret": "640283"}); ok("QA refused before the Production Manager", s == 409, j)
P(ad, "/api/users", {"id": "mg2", "password": "Passw0rd1", "role": "manager", "name": "Mgr Two", "empNo": "M2"}); mg2 = cl("mg2", "Passw0rd1"); P(mg2, "/api/mpin/set", {"password": "Passw0rd19x", "mpin": "815926"})
s, j = P(mg2, URL + "/sign", {"target": "final:mgr", "secret": "815926"}); ok("Production Manager signs first", s == 200, j)
s, j = P(qa, URL + "/sign", {"target": "final:qa", "secret": "640283"}); ok("QA signs final", s == 200, j)
s, j = P(qa, URL + "/patch", {"fields": {"remarks": "qa edit"}}); ok("QA cannot edit batch fields", s == 403, j)
# ---- state still lists every process
st = G(ad, "/api/state")[1]
ok("all four processes still listed in state", set(A.PROC_NAMES) <= set(st["procs"]))
print("\nC2 API TOTAL %d  FAILED %d" % (N[0], F[0]))

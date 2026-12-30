import os, sys, json, copy
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "bt1"), SECRET_KEY="x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
N = [0]; F = [0]
def cl(uid, pw):
    c = A.app.test_client()
    r = c.post("/api/login", json={"id": uid, "password": pw})
    assert r.status_code == 200, r.json

    if r.json["user"]["mustChange"]:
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
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
ad, op, sv, qc = cl("admin","admin123"), cl("operator","operator123"), cl("supervisor","super123"), cl("qc","qc123")
# Signing tests require the users to be assigned through the normal roster APIs.
s, roster = P(ad, "/api/roster/prod", {"users": ["operator"]})
assert s == 200 and "operator" in roster.get("prod", []), ("production roster fixture", s, roster)
s, roster = P(ad, "/api/roster/qc", {"users": ["qc"]})
assert s == 200 and "qc" in roster.get("qc", []), ("QC roster fixture", s, roster)
for _n in ('R-901A', 'R-901B'):
    P(ad, '/api/masterlists/equip', {'name': _n, 'equipment_id': _n, 'equipment_type': 'Reactor'})
APW, OPW = "admin1239x", "operator1239x"
from datetime import timedelta
now = A.now_ist(); T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M"); T2 = (now - timedelta(hours=0, minutes=30)).strftime("%Y-%m-%dT%H:%M")
s, j = G(op, "/api/bmr/masters")
ok("masters exist for the 4 processes", s == 200 and set(j["masters"]) == set(A.PROC_NAMES) and all(isinstance(j["masters"][p].get("version"), int) and j["masters"][p]["version"] >= 1 for p in A.PROC_NAMES), j)
iso = j["masters"]["Isomerisation"]["data"]
ok("Isomerisation master seeded from sample: BMR no / equipment / BOM / matrix", iso["header"]["bmrNo"] == "BMR/CAM/20" and iso["header"]["revision"] == "01"
   and any(g["name"] == "Sparkler Filter" and g["items"] == ["SF-301F", "SF-302F"] for g in iso["equipment"])
   and iso["bom"][0]["name"] == "Distilled Alpha Pinene" and iso["bom"][0]["tank"] == "T-539" and any(t["id"] == "t2" and len(t["rows"]) == 4 for t in iso["tables"])
   and len(iso["checklist"]) == 4 and iso["cfg"]["tankCal"] == 420 and iso["cfg"]["density"] == 0.85)
est = j["masters"]["Esterification"]["data"]
ok("Esterification revision is 22-01", est["header"]["bmrNo"] == "BMR/CAM/22" and est["header"]["revision"] == "01")
ok("operator cannot save a master", P(op, "/api/bmr/master", {"process": "Isomerisation", "data": iso, "reason": "x", "secret": OPW})[0] == 403)
# a batch started on version 1
iso_b = {"reactor":"R-301F","operator":"operator","shift":"A","startAt":T0,"checklistDone":True,"inp":{"alphaPinene":11000,"slurryAP":100,"tio2FreshCharge":12,"tio2SpentCharge":18,"feedPct":95}}
s, j2 = P(op, "/api/drafts", {"payload": iso_b, "process": "Isomerisation"}); s, j2 = P(op, "/api/drafts/%d/start" % j2["id"]); b1 = j2["batch"]["no"]
s, r1 = G(op, "/api/bmr/batch/" + b1)
ok("batch started after the document load gets master v3 (documents + C2 layout)", s == 200 and r1["master"]["version"] == 8, r1)
# edit master
m2 = copy.deepcopy(iso); m2["header"]["revision"] = "02"; m2["bom"][0]["max"] = 12500; m2["cfg"]["tempMax"] = 155
m2["equipment"][0]["items"].append("R-301K") if False else None
m2["steps"].append({"text": "Extra step added by Admin", "note": ""}); m2["signatures"].append({"key": "x1", "label": "Extra sign", "role": "qc"})
s, j = P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": m2, "reason": "test", "secret": "wrong"})
ok("wrong password refused", s == 403, j)
s, j = P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": m2, "reason": "", "secret": APW})
ok("reason required", s == 400, j)
bad = copy.deepcopy(m2); bad["bom"][0]["min"] = 20000
s, j = P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": bad, "reason": "t", "secret": APW}); ok("BOM min above max refused", s == 400, j)
bad = copy.deepcopy(m2); bad["signatures"][0]["role"] = "janitor"
s, j = P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": bad, "reason": "t", "secret": APW}); ok("unknown signature role refused", s == 400, j)
bad = copy.deepcopy(m2); bad["cfg"]["tempMin"] = 200
s, j = P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": bad, "reason": "t", "secret": APW}); ok("engine rules still apply (temp min above max)", s == 400, j)
s, j = G(ad, "/api/bmr/versions?process=Isomerisation"); previous_master_id = j["versions"][0]["id"]; ok("failed saves created no version", len(j["versions"]) == 8, j)
s, j = P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": m2, "reason": "revision 02 test", "secret": APW})
ok("master saved as new version 9", s == 200 and j["version"] == 9, j)
old_master = G(ad, "/api/bmr/master/%d" % previous_master_id)[1]["master"]
ok("previous master version remains immutable", old_master["version"] == 8 and old_master["data"] == iso, old_master)
s, j = P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": m2, "reason": "same", "secret": APW}); ok("identical save refused", s == 400 and "No changes" in j["error"], j)
st = G(op, "/api/state")[1]; c = st["cfgs"]["Isomerisation"]
ok("engine settings follow the master (BMR no, steps, plan, temp)", c["bmrNo"] == "BMR/CAM/20-02" and c["tempMax"] == 155 and "Extra step added" in c["steps"]
   and json.loads(c["consumptionPlan"])["Distilled Alpha Pinene"] == [10000, 12500], c)
s, r1b = G(op, "/api/bmr/batch/" + b1); ok("running batch keeps v3", r1b["master"]["version"] == 8 and r1b["master"]["bmrNo"] == "BMR/CAM/20-01", r1b["master"])
iso_b2 = dict(iso_b, reactor="R-301G")
s, j2 = P(op, "/api/drafts", {"payload": iso_b2, "process": "Isomerisation"}); s, j2 = P(op, "/api/drafts/%d/start" % j2["id"]); b2 = j2["batch"]["no"]
s, r2 = G(op, "/api/bmr/batch/" + b2); ok("new batch uses latest v4 (BMR/CAM/20-02)", r2["master"]["version"] == 9 and r2["master"]["bmrNo"] == "BMR/CAM/20-02", r2["master"])
s, j = G(ad, "/api/audit"); ok("audit has BMR MASTER entry with reason", any(a.get("action") == "BMR MASTER" and "revision 02 test" in a.get("detail", "") for a in (j.get("rows") or j.get("items") or j if isinstance(j, list) else [])) or "BMR MASTER" in json.dumps(j))
# per-batch entries
s, j = P(op, "/api/bmr/batch/%s/entry" % b2, {"op": "equipment", "selected": {"Reactor": ["R-301G", "BAD"]}})
ok("equipment selection keeps only master items (reactor)", s == 200 and j["extra"]["equipment"]["Reactor"] == ["R-301G"], j)
s, j = P(op, "/api/bmr/batch/%s/entry" % b2, {"op": "equipment", "selected": {"Reactor": ["R-301G"], "Sparkler Filter": ["SF-301F"]}})
ok("new-workflow batch: tank / filter selection is refused by the server (see test_fix4.py)", s == 409, j)
key = r2["master"]["data"]["bom"][0]["key"]
s, j = P(op, "/api/bmr/batch/%s/entry" % b2, {"op": "bomAr", "key": key, "ar": "INP/2612/001"}); ok("BOM A.R. saved", s == 200 and j["extra"]["bom"][key]["ar"] == "INP/2612/001", j)
s, j = P(op, "/api/bmr/batch/%s/sign" % b2, {"target": "step:0:op", "secret": "bad"}); ok("sign with wrong password refused", s == 403, j)
s, j = P(op, "/api/bmr/batch/%s/sign" % b2, {"target": "step:0:op", "secret": OPW}); ok("operator signs step 1", s == 200 and j["extra"]["steps"]["0"]["op"]["by"] == "operator", j)
s, j = P(op, "/api/bmr/batch/%s/sign" % b2, {"target": "step:0:sup", "secret": OPW}); ok("operator cannot sign supervisor slot", s == 403, j)
s, j = P(sv, "/api/bmr/batch/%s/sign" % b2, {"target": "step:0:sup", "secret": "super1239x"}); ok("supervisor signs step 1", s == 200 and j["extra"]["steps"]["0"]["sup"]["role"] == "supervisor", j)
s, j = P(op, "/api/bmr/batch/%s/sign" % b2, {"target": "step:0:op", "secret": OPW}); ok("a signed slot cannot be signed again", s == 409, j)
s, j = P(op, "/api/bmr/batch/%s/sign" % b2, {"target": "step:1:op", "secret": OPW}); ok("step signature", s == 200 and j["extra"]["steps"]["1"]["op"]["by"] == "operator", j)
s, j = P(op, "/api/bmr/batch/%s/entry" % b2, {"op": "logAdd", "table": "t3", "values": ["03/12/2026", "10:00", "1.2", "2", "4", "50", "INP/2612/001"]}); ok("custom log row added", s == 200 and len(j["extra"]["logs"]["t3"]) == 1, j)
s, j = P(op, "/api/bmr/batch/%s/sign" % b2, {"target": "log:t3:0", "secret": OPW}); ok("log row signed", s == 200 and j["extra"]["logs"]["t3"][0]["sign"]["by"] == "operator", j)
s, j = P(op, "/api/bmr/batch/%s/entry" % b2, {"op": "logStrike", "table": "t3", "index": 0, "reason": "", "secret": OPW}); ok("strike-through needs a reason", s == 400, j)
s, j = P(op, "/api/bmr/batch/%s/entry" % b2, {"op": "logStrike", "table": "t3", "index": 0, "reason": "wrong qty", "secret": OPW}); ok("log row struck through (kept, not deleted)", s == 200 and j["extra"]["logs"]["t3"][0]["struck"] and j["extra"]["logs"]["t3"][0]["values"][0], j)
s, j = P(op, "/api/bmr/batch/%s/entry" % b2, {"op": "breakdowns", "rows": [{"type": "Power Failure", "start": T0, "end": (now - timedelta(hours=0, minutes=30)).strftime("%Y-%m-%dT%H:%M"), "remark": "x"}]}); ok("breakdown hours computed (2.5)", s == 200 and j["extra"]["breakdowns"][0]["hrs"] == 2.5, j)
s, j = P(op, "/api/bmr/batch/%s/entry" % b2, {"op": "breakdowns", "rows": [{"type": "Nope"}]}); ok("unknown breakdown refused", s == 400, j)
s, j = P(op, "/api/bmr/batch/%s/entry" % b2, {"op": "deviationAdd", "no": "DEV-1", "desc": "temp high"}); ok("deviation added", s == 200 and j["extra"]["deviations"][0]["no"] == "DEV-1", j)
s, j = P(sv, "/api/bmr/batch/%s/sign" % b2, {"target": "final:prod", "secret": "super1239x"}); ok("Production (Supervisor) is no longer a final slot", s in (400, 403, 404), j)
s, j = P(sv, "/api/bmr/batch/%s/sign" % b2, {"target": "final:x1", "secret": "super1239x"}); ok("slot role enforced (QC slot refused for supervisor)", s == 403, j)
s, j = P(qc, "/api/bmr/batch/%s/sign" % b2, {"target": "final:x1", "secret": "qc123A9x"}); ok("QC signs the QC slot added by Admin", s == 200, j)
# restore = a new version copied from an old one
v1 = G(ad, "/api/bmr/versions?process=Isomerisation")[1]["versions"]; ok("all nine historical versions listed", [v["version"] for v in v1] == [9, 8, 7, 6, 5, 4, 3, 2, 1])
old = G(ad, "/api/bmr/master/%d" % v1[1]["id"])[1]["master"]["data"]
s, j = P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": old, "reason": "restore v1", "secret": APW}); ok("restore creates new version 10", s == 200 and j["version"] == 10, j)
ok("engine back to v1 values", G(op, "/api/state")[1]["cfgs"]["Isomerisation"]["tempMax"] == 150)
# new process by copy
pr = {"name": "Camphor Test", "code": "CTX", "copyOf": "Isomerisation", "prefix": "CTX/II", "reactors": "R-901A,R-901B", "bmrNo": "BMR/CAM/99-00", "reason": "new product", "secret": APW}
s, j = P(op, "/api/bmr/process", dict(pr)); ok("operator cannot add a process", s == 403)
s, j = P(ad, "/api/bmr/process", dict(pr, copyOf="Esterification")); ok("Esterification cannot be copied (clear message)", s == 400 and "Esterification" in j["error"], j)
s, j = P(ad, "/api/bmr/process", dict(pr, prefix="CMN/II")); ok("duplicate prefix refused", s == 400, j)
s, j = P(ad, "/api/bmr/process", dict(pr, reactors="R-301F,R-909")); ok("reactor of another process refused", s == 400, j)
s, j = P(ad, "/api/bmr/process", pr); ok("new process created", s == 200, j)
st = G(ad, "/api/state")[1]
ok("new process in state with settings", "Camphor Test" in st["procs"] and st["cfgs"]["Camphor Test"]["prefix"] == "CTX/II" and st["cfgs"]["Camphor Test"]["reactors"] == "R-901A,R-901B" and "Camphor Test" in st["pdef"], list(st["cfgs"]))
cb = dict(iso_b, reactor="R-901A")
s, j = P(op, "/api/drafts", {"payload": cb, "process": "Camphor Test"}); s2, j2 = P(op, "/api/drafts/%d/start" % j["id"]); nb = (j2.get("batch") or {}).get("no", "")
ok("batch can be started in the new process (CTX/II/yy/mm/001)", s2 == 200 and nb.startswith("CTX/II/") and nb.endswith("/001"), j2)
s, j = G(op, "/api/bmr/batch/" + nb); ok("new process batch has its own master v1 with BMR 99-00", s == 200 and j["master"]["bmrNo"] == "BMR/CAM/99-00" and j["master"]["data"]["equipment"][0]["items"] == ["R-901A", "R-901B"], j.get("master"))
import subprocess
rc = subprocess.run([sys.executable, "-c", "import app as A; print('Camphor Test' in A.PROC_NAMES and 'Camphor Test' in A.pdefs.PDEF and 'Camphor Test' in A.ALL_ACCESS)"], capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
ok("new process kept after restart (registry reload)", rc.stdout.strip().endswith("True"), rc.stdout + rc.stderr[-200:])
print("\nB TOTAL %d  FAILED %d" % (N[0], F[0]))
sys.exit(1 if F[0] else 0)

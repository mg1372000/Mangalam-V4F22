import os, sys
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "t6"))
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A, json
N = [0]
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
    N[0] += 1; print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)) if (info and not c) else ""))
    if not c: sys.exit(1)
ad, op, sv, qc, qs = cl("admin","admin123"), cl("operator","operator123"), cl("supervisor","super123"), cl("qc","qc123"), cl("qcsupervisor","qcsuper123")
now = A.now_ist(); YY, MM = now.strftime("%y"), now.strftime("%m"); T0 = (now - __import__("datetime").timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M")
st = G(op, "/api/state")[1]
ok("four processes in state", st["procs"] == A.PROC_NAMES and set(st["cfgs"]) == set(A.PROC_NAMES) and "pdef" in st)
ok("process prefixes", [st["cfgs"][p]["prefix"] for p in A.PROC_NAMES] == ["IBA/II", "CMN/II", "IBO/II", "CCM/II"])
ok("reactor lists", st["cfgs"]["Isomerisation"]["reactors"].startswith("R-301F") and st["cfgs"]["Dehydrogenation"]["mReactor"] == "R-601L")
# ---- Esterification unchanged
est = {"reactor":"R-401H","operator":"operator","shift":"A","freshAA":2000,"freshPurity":99,"recAA":4000,"recTC":30,"camphene":5000,"camPurity":97,"catalyst":"Tulsion T66","catQty":100,"checklistDone":True,"startAt":T0}
s, j = P(op, "/api/drafts", {"payload": est}); s, j = P(op, "/api/drafts/%d/start" % j["id"])
ok("Esterification starts IBA/II/%s/%s/001" % (YY, MM), s == 200 and j["batch"]["no"] == "IBA/II/%s/%s/001" % (YY, MM) and j["batch"]["batchSize"] == 11000, j)
ok("Esterification reading ignores second parameter", P(op, "/api/batches/%s/readings" % j["batch"]["no"], {"temp": 45})[0] == 200)
# ---- Isomerisation
iso = {"reactor":"R-301F","operator":"operator","shift":"A","startAt":T0,"checklistDone":True,
       "inp":{"alphaPinene":11000,"slurryAP":100,"tio2FreshCharge":12,"tio2SpentCharge":18,"feedPct":95}}
s, j = P(op, "/api/drafts", {"payload": iso, "process": "Isomerisation"}); did = j["id"]
s, j = P(op, "/api/drafts/%d/start" % did); ino = j["batch"]["no"]
ok("Isomerisation starts CMN/II/%s/%s/001" % (YY, MM), s == 200 and ino == "CMN/II/%s/%s/001" % (YY, MM) and j["batch"]["process"] == "Isomerisation", j)
ok("Isomerisation batch size = alpha pinene", j["batch"]["batchSize"] == 11000 and j["batch"]["inputs"]["feedPct"] == 95)
s, j = P(op, "/api/drafts", {"payload": dict(iso, reactor="R-301F"), "process": "Isomerisation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"])
ok("one active batch per reactor (Isomerisation)", s == 409, j)
s, j = P(op, "/api/drafts", {"payload": dict(iso, reactor="R-301G", inp=dict(iso["inp"], alphaPinene=5000)), "process": "Isomerisation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"])
ok("Isomerisation size limit 10000-12000", s == 400 and "10000" in j["error"], j)
s, j = P(op, "/api/batches/%s/readings" % ino, {"temp": 140}); ok("vacuum is mandatory", s == 400 and "Vacuum" in j["error"], j)
s, j = P(op, "/api/batches/%s/readings" % ino, {"temp": 140, "p2": 540}); ok("in-range reading", s == 200 and j["outOfRange"] is False, j)
s, j = P(op, "/api/batches/%s/readings" % ino, {"temp": 141, "p2": 400}); ok("vacuum out of range flagged", s == 200 and j["outOfRange"] is True, j)
a = [x for x in G(sv, "/api/state")[1]["alerts"] if x["kind"] == "param" and x["batch"] == ino]
ok("vacuum alert for supervisor", len(a) == 1 and "vacuum" in a[0]["message"] and a[0]["process"] == "Isomerisation", a)
s, j = P(sv, "/api/alerts/%d/close" % a[0]["id"], {"note": "checked"}); ok("supervisor closes alert", s == 200)
s, j = P(op, "/api/batches/%s/readings" % ino, {"temp": 160, "p2": 540}); ok("temperature out of range flagged", j["outOfRange"] is True)
b = G(op, "/api/batch-detail?no=" + ino)[1]["batch"]; ok("readings keep vacuum", [r["p2"] for r in b["readings"]][:2] == [540, 400], b["readings"])
# stale edit
s, j = P(op, "/api/batches", dict(iso, no=ino, reactionStart=T0, version=b["version"] + 5)); ok("stale save refused (409)", s == 409 and "someone else" in j["error"], j)
s, j = P(op, "/api/batches", dict(iso, no=ino, reactionStart=T0, finalQty=9000, tank="T-310F", version=b["version"])); ok("save with right version", s == 200 and j["batch"]["version"] == b["version"] + 1, j)
s, j = P(op, "/api/batches/%s/samples" % ino, {}); sid = j["id"]
s, j = P(qc, "/api/samples/%d/receive" % sid, {"ar": "INP/%s%s/001" % (MM, YY)}); ok("receive", s == 200)
comps = {"Low Boilers": 1, "Alpha Pinene": 0.5, "Tricyclene": 20, "Camphene": 60, "Beta Pinene": 3, "Carene": 3, "Dipentene": 3, "Terpinene": 3, "Terpinolene": 3, "Others": 3.5}
s, j = P(qc, "/api/samples/%d/result" % sid, {"comps": comps}); ok("Isomerisation result within NMT 1.0 alpha pinene", s == 200 and j["meets"] is True, j)
b = G(op, "/api/batch-detail?no=" + ino)[1]["batch"]; exp = round((9000 * 80 / 100) / (11000 * 83.5 / 100) * 100, 2)
ok("Isomerisation yield = F/C*100 (provisional)", b["yield"] == exp and b["yieldApproved"] is False, (b["yield"], exp))
s, j = P(op, "/api/batches/%s/samples" % ino, {}); sid_b = j["id"]; P(qc, "/api/samples/%d/receive" % sid_b, {"ar": "INP/%s%s/002" % (MM, YY)})
s, j = P(qc, "/api/samples/%d/result" % sid_b, {"comps": dict(comps, **{"Alpha Pinene": 2.5, "Others": 1.5})}); ok("alpha pinene 2.5 is OUT of spec", s == 200 and j["meets"] is False, j)
oos = [x for x in G(qs, "/api/state")[1]["alerts"] if x["kind"] == "qc_oos"]; ok("QC supervisor gets OOS alert naming alpha pinene", len(oos) == 1 and "Alpha Pinene" in oos[0]["message"], oos)
s, j = P(qs, "/api/samples/%d/decision" % sid_b, {"decision": "Rejected", "comment": "retest", "password": "qcsuper1239x"}); ok("reject", s == 200)
s, j = P(qs, "/api/samples/%d/decision" % sid, {"decision": "Approved", "password": "qcsuper1239x"}); ok("approve first", s == 200)
b = G(op, "/api/batch-detail?no=" + ino)[1]["batch"]; ok("yield approved", b["yieldApproved"] is True)
# ---- F12: custom yield formula built from the worksheet parts gives the same number as the standard formula
import copy
mm = G(ad, "/api/bmr/masters")[1]["masters"]["Isomerisation"]["data"]; m2 = copy.deepcopy(mm)
m2["yieldCfg"] = {"method": "custom", "auto": True, "precision": 2, "num": "prod", "den": "feed", "mult": 100, "bComps": ["Alpha Pinene", "Beta Pinene", "Tricyclene", "Camphene"], "eComps": ["Tricyclene", "Camphene"]}
s, j = P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": m2, "reason": "custom yield", "secret": "admin1239x"}); ok("custom yield master saved", s == 200, j)
with A.db() as conn:
    cu = conn.cursor(); cu.execute("UPDATE batch_bmr SET master_snapshot=NULL, master_id=(SELECT max(id) FROM bmr_masters WHERE process='Isomerisation') WHERE batch_no=%s", (ino,))
s, j = P(op, "/api/batches/%s/yield" % ino); ok("custom formula (D x E/100) / (A x B/100) x 100 equals the standard yield", s == 200 and j["yield"] == exp, (j, exp))
m3 = copy.deepcopy(m2); m3["yieldCfg"].update({"den": "batch", "num": "actual", "mult": 100, "precision": 1})
s, j = P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": m3, "reason": "custom yield 2", "secret": "admin1239x"})
with A.db() as conn:
    cu = conn.cursor(); cu.execute("UPDATE batch_bmr SET master_snapshot=NULL, master_id=(SELECT max(id) FROM bmr_masters WHERE process='Isomerisation') WHERE batch_no=%s", (ino,))
s, j = P(op, "/api/batches/%s/yield" % ino); ok("custom D / A x 100 with 1 decimal", s == 200 and j["yield"] == round(9000 / 11000 * 100, 1), j)
s, j = P(op, "/api/batches/%s/samples" % ino, {}); sid_c = j["id"]; P(qc, "/api/samples/%d/receive" % sid_c, {"ar": "INP/%s%s/003" % (MM, YY)})
s, j = P(qc, "/api/samples/%d/result" % sid_c, {"comps": comps}); P(qs, "/api/samples/%d/decision" % sid_c, {"decision": "Approved", "password": "qcsuper1239x"})
P(op, "/api/batches/%s/action" % ino, {"action": "complete"}); s, j = P(sv, "/api/batches/%s/action" % ino, {"action": "verify", "password": "super1239x"}); ok("verify", s == 200, j)
s, j = P(sv, "/api/batches/%s/release" % ino, {"password": "super1239x"}); ok("Isomerisation release", s == 200 and j["batch"]["status"] == "Released", j)
# ---- Saponification x2 (R-501H, R-501I)
def sap(reactor, fin, ar):
    body = {"reactor": reactor, "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True,
            "inp": {"iba": 7000, "lye": 3150, "freshXylene": 3300, "iboML": 1000, "purWater": 3000, "procWater": 4000, "feedPct": 98}}
    s, j = P(op, "/api/drafts", {"payload": body, "process": "Saponification"}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); assert s == 200, j
    no = j["batch"]["no"]
    s, jj = P(op, "/api/batches", dict(body, no=no, reactionStart=T0, finalQty=fin)); assert s == 200, jj
    P(op, "/api/batches/%s/readings" % no, {"temp": 160, "p2": 3.8})
    s, j = P(op, "/api/batches/%s/samples" % no, {}); sid = j["id"]; P(qc, "/api/samples/%d/receive" % sid, {"ar": ar})
    s, j = P(qc, "/api/samples/%d/result" % sid, {"comps": {"Xylene": 40, "Tricyclene / Camphene": 1, "Low Boilers": 1, "IFA": 1, "IBA": 0.6, "IFA-OL": 1, "IBO": 54, "Camphor": 0.4, "High Boilers": 1}})
    assert s == 200 and j["meets"] is True, j
    return no, sid
sno1, ssid1 = sap("R-501H", 10000, "INP/%s%s/010" % (MM, YY))
ok("Saponification prefix + size = IBA + xylene + IBO ML", sno1 == "IBO/II/%s/%s/001" % (YY, MM) and G(op, "/api/batch-detail?no=" + sno1)[1]["batch"]["batchSize"] == 11300)
b1 = G(op, "/api/batch-detail?no=" + sno1)[1]["batch"]; exp = round(10000 * 54 / (7000 * 98) * 100, 2)
ok("Saponification yield = A*B/(C*D)*100", b1["yield"] == exp, (b1["yield"], exp))
s, j = P(op, "/api/batches/%s/readings" % sno1, {"temp": 160, "p2": 5}); ok("pressure out of range flagged", j["outOfRange"] is True)
sno2, ssid2 = sap("R-501I", 10000, "INP/%s%s/011" % (MM, YY))
ok("Saponification serial increments", sno2.endswith("/002"))
ok("running R-501 batches are not in the transfer pool", G(op, "/api/state")[1]["pool"] == [])
s, j = P(op, "/api/batches/%s/action" % sno1, {"action": "complete"}); ok("complete sap1 (no tank needed)", s == 200, j)
P(op, "/api/batches/%s/action" % sno2, {"action": "complete"})
pool = G(op, "/api/state")[1]["pool"]; ok("completed R-501 batches await transfer", sorted(p["no"] for p in pool) == [sno1, sno2] and pool[0]["left"] == 10000, pool)
# ---- Dehydrogenation
for sid_, ar_ in ((ssid1, None), (ssid2, None)): P(qs, "/api/samples/%d/decision" % sid_, {"decision": "Approved", "password": "qcsuper1239x"})
def deh(reactor, srcs, expect=200, no_start=False):
    body = {"reactor": reactor, "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True, "sources": srcs, "inp": {"cuoFresh": 60, "freshXylene": 500}}
    s, j = P(op, "/api/drafts", {"payload": body, "process": "Dehydrogenation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"])
    return s, j, body
s, j, _ = deh("R-601G", [{"src": ino, "kg": 9000}]); ok("source must be a Saponification batch", s == 400 and "not a Saponification" in j["error"], j)
s, j, _ = deh("R-601K", []); ok("a Dehydrogenation batch may start with no sources (they are entered in step 2)", s == 200, j)
s, j, _ = deh("R-601G", [{"src": sno1, "kg": 4000}]); ok("R-601 size below 8000 refused", s == 400 and "8000" in j["error"], j)
s, j, _ = deh("R-601L", [{"src": sno1, "kg": 9500}]); ok("R-601L size above 9000 refused", s == 400 and "9000" in j["error"], j)
s, j, body1 = deh("R-601G", [{"src": sno1, "kg": 6000}, {"src": sno2, "kg": 3000}]); dno1 = j["batch"]["no"]
ok("Dehydrogenation CCM/II prefix, size = sum of kg taken", s == 200 and dno1 == "CCM/II/%s/%s/002" % (YY, MM) and j["batch"]["batchSize"] == 9000 and len(j["batch"]["sources"]) == 2, j)
s, j, _ = deh("R-601H", [{"src": sno1, "kg": 4001}, {"src": sno2, "kg": 5000}]); ok("cannot take more than what is left of an R-501 batch", s == 400 and "left to transfer" in j["error"], j)
s, j, _ = deh("R-601H", [{"src": sno1, "kg": 4000}, {"src": sno2, "kg": 5000}]); dno2 = j["batch"]["no"]; ok("split: one R-501 batch feeds two R-601 batches", s == 200, j)
pool = G(op, "/api/state")[1]["pool"]; ok("pool shows only what is left", [(p["no"], p["left"]) for p in pool] == [(sno2, 2000.0)], pool)
s, j, _ = deh("R-601I", [{"src": sno2, "kg": 2500}]); ok("over-allocation refused", s == 400, j)
s, j = G(op, "/api/trace?no=" + dno1); ok("backward trace", s == 200 and j["direction"] == "backward" and sorted(r["kg"] for r in j["rows"]) == [3000, 6000], j)
s, j = G(op, "/api/trace?no=" + sno1); ok("forward trace", s == 200 and j["direction"] == "forward" and sorted(r["batch"] for r in j["rows"]) == sorted([dno1, dno2]) and sum(r["kg"] for r in j["rows"]) == 10000, j)
s, j = G(op, "/api/trace-links"); ok("trace link list", s == 200 and len(j["rows"]) == 4, j)
s, j = P(op, "/api/batches/%s/readings" % dno1, {"temp": 192, "p2": 0.3}); ok("Dehydrogenation reading in range", s == 200 and j["outOfRange"] is False, j)
s, j = P(op, "/api/batches/%s/readings" % dno1, {"temp": 200, "p2": 0.3}); ok("Dehydrogenation temp 200 out of 190-195", j["outOfRange"] is True)
s, j = P(op, "/api/batches", dict(body1, no=dno1, reactionStart=T0, finalQty=8500, tank="T-602F")); ok("edit batch, sources kept", s == 200 and len(j["batch"]["sources"]) == 2, j)
s, j = P(op, "/api/batches/%s/samples" % dno1, {}); dsid = j["id"]; P(qc, "/api/samples/%d/receive" % dsid, {"ar": "INP/%s%s/020" % (MM, YY)})
dc = {"Xylene": 30, "Tricyclene / Camphene": 1, "Low Boilers": 1, "IF-ol / IF-One": 1, "Camphor": 60, "IBO": 1.5, "BO": 1, "Others": 2.5, "High Boilers": 2}
s, j = P(qc, "/api/samples/%d/result" % dsid, {"comps": dc}); ok("Dehydrogenation IBO 1.5 within NMT 5", s == 200 and j["meets"] is True, j)
A_feed = ((54 + 0.4) / (100 - 40) * 100); B_fin = 60 / (100 - 30) * 100
b = G(op, "/api/batch-detail?no=" + dno1)[1]["batch"]; exp = round(B_fin / A_feed * 100, 2)
ok("Dehydrogenation yield from source results", b["yield"] == exp, (b["yield"], exp))
s, j = P(qs, "/api/samples/%d/result" % dsid, {"comps": dict(dc, IBO=5.5, Camphor=56)}); ok("IBO 5.5 out of spec (NMT 5)", j["meets"] is False)
s, j = P(op, "/api/batches/%s/action" % sno1, {"action": "cancel", "reason": "x", "password": "operator1239x"}); ok("operator cannot cancel", s == 403)
# ---- trace refuses for other processes
ok("trace only for R-501 / R-601", G(op, "/api/trace?no=" + ino)[0] == 400)
# ---- per-process operator access
P(ad, "/api/users", {"id": "opiso", "password": "pass1234", "role": "operator", "processes": ["Isomerisation"]})
oi = cl("opiso", "pass1234")
st = G(oi, "/api/state")[1]; ok("restricted operator sees only Isomerisation", st["procs"] == ["Isomerisation"] and all(b["process"] == "Isomerisation" for b in st["batches"]) and all(r["process"] == "Isomerisation" for r in st["reactors"]) and set(st["cfgs"]) == {"Isomerisation"})
s, j = P(oi, "/api/drafts", {"payload": dict(iso), "process": "Esterification"}); ok("cannot save a draft for another process", s == 403, j)
s, j = P(oi, "/api/batches/%s/readings" % sno2, {"temp": 160, "p2": 3.8}); ok("cannot add readings to another process", s == 403, j)
s, j = G(oi, "/api/batch-detail?no=" + sno2); ok("cannot open another process batch", s == 403)
s, j = G(oi, "/api/batches?process=Saponification"); ok("cannot list another process", s == 403)
s, j = P(oi, "/api/handovers", {"incoming": "operator", "process": "Saponification"}); ok("cannot hand over another process", s == 403)
s, j = P(ad, "/api/users/opiso/processes", {"processes": []}); ok("admin clears restriction", s == 200 and G(oi, "/api/state")[1]["procs"] == A.PROC_NAMES)
s, j = P(oi, "/api/users/opiso/processes", {"processes": []}); ok("only admin sets access", s == 403)
# ---- handover per process
P(ad, "/api/users", {"id": "op2", "password": "pass1234", "role": "operator"})
s, j = P(op, "/api/handovers", {"incoming": "op2", "process": "Isomerisation"}); ok("Isomerisation handover", s == 200, j)
s, j = P(op, "/api/handovers", {"incoming": "op2", "process": "Isomerisation"}); ok("second Isomerisation handover refused while pending", s == 409)
s, j = P(op, "/api/handovers", {"incoming": "op2", "process": "Saponification"}); ok("Saponification handover independent", s == 200, j)
hs = G(sv, "/api/state")[1]["handovers"]; iso_h = [h for h in hs if h["process"] == "Isomerisation"][0]; sap_h = [h for h in hs if h["process"] == "Saponification"][0]
ok("handover lists all that process's reactors incl. vacant", len(iso_h["snapshot"]["reactors"]) == 5 and len(sap_h["snapshot"]["reactors"]) == 6 and iso_h["snapshot"]["pLabel"] == "Vacuum", iso_h["snapshot"])
# ---- config per process
s, j = P(ad, "/api/config", {"process": "Isomerisation", "cfg": {"tempMin": 135, "tempMax": 148}, "reason": "test"}, "put"); ok("Admin edits Isomerisation limits", s == 200, j)
st = G(ad, "/api/state")[1]; ok("Isomerisation limits changed, Esterification untouched", st["cfgs"]["Isomerisation"]["tempMin"] == 135 and st["cfgs"]["Esterification"]["tempMin"] == 35 and st["cfgs"]["Saponification"]["tempMin"] == 150)
with A.db() as c: ok("stored as ISO.tempMin", c.execute("SELECT value FROM app_settings WHERE key='ISO.tempMin'").fetchone()["value"] == "135")
s, j = P(ad, "/api/config", {"process": "Saponification", "cfg": {"prefix": "CMN/II"}, "reason": "t"}, "put"); ok("duplicate prefix refused", s == 400, j)
s, j = P(ad, "/api/config", {"process": "Saponification", "cfg": {"reactors": "R-501H,R-301F"}, "reason": "t"}, "put"); ok("reactor of another process refused", s == 400, j)
s, j = P(ad, "/api/config", {"process": "Dehydrogenation", "cfg": {"qcComps": "Xylene,Camphor"}, "reason": "t"}, "put"); ok("QC list must keep required components", s == 400, j)
s, j = P(ad, "/api/config", {"process": "Dehydrogenation", "cfg": {"consumptionPlan": json.dumps({"Fresh Acetic Acid": [1, 2]})}, "reason": "t"}, "put"); ok("consumption plan limited to the process's materials", s == 400, j)
s, j = P(op, "/api/config", {"process": "Isomerisation", "cfg": {"tempMin": 1}, "reason": "t"}, "put"); ok("operator cannot change config", s == 403)
# ---- health / search
s, j = G(sv, "/api/system-health"); ok("system health for supervisor", s == 200 and j["dbOk"] and j["dbMs"] >= 0 and j["pendingQc"] >= 0, j)
ok("operator cannot open system health", G(op, "/api/system-health")[0] == 403)
s, j = G(op, "/api/search?q=CMN"); ok("search by batch prefix", s == 200 and any(r["no"] == ino for r in j["rows"]), j)
s, j = G(op, "/api/search?q=INP/%s%s/020" % (MM, YY)); ok("search by A.R. number", s == 200 and j["rows"] and j["rows"][0]["no"] == dno1, j)
s, j = G(op, "/api/search?q=R-601"); ok("search by reactor", s == 200 and len(j["rows"]) >= 2, j)
s, j = G(op, "/api/batches?process=Dehydrogenation"); ok("batch list per process", s == 200 and all(r["process"] == "Dehydrogenation" for r in j["rows"]) and len(j["rows"]) == 3, j)
s, j = G(op, "/api/state"); ok("recent 6 per process incl. all four", {b["process"] for b in j["batches"]} == set(A.PROC_NAMES))
s, j = G(ad, "/api/backup"); ok("backup includes sources", s == 200 and len(j["batch_sources"]) == 4, list(j))
# vacant after verify, sap batch verified keeps in pool
s, j = P(sv, "/api/batches/%s/action" % sno2, {"action": "verify", "password": "super1239x"}); ok("verify R-501 batch", s == 200, j)
ok("verified R-501 batch still awaits transfer", [p["no"] for p in G(op, "/api/state")[1]["pool"]] == [sno2])
print("ALL PASS", N[0])

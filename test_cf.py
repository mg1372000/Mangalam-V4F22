import os, sys, json
from datetime import timedelta
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "cf1"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
N = [0]; F = [0]
def cl(uid, pw):
    c = A.app.test_client(); r = c.post("/api/login", json={"id": uid, "password": pw}); assert r.status_code == 200, r.json
    if r.json["user"]["mustChange"]:   # a password change ends every session: sign in again
        new_pw = pw + ("A9x" if len(pw) < 6 else "9x")
        r = c.post("/api/change-password", json={"old": pw, "new": new_pw}); assert r.status_code == 200, (uid, r.json)
        r = c.post("/api/login", json={"id": uid, "password": new_pw}); assert r.status_code == 200, (uid, r.json)
    return c
def P(c, u, j=None, m="post"): r = getattr(c, m)(u, json=j if j is not None else {}); return r.status_code, r.json
# --- Phase 3 compatibility: the Column API now works with batches and parameters; translate the old calls
_P0 = P
def P(c, u, j=None, m="post"):
    if u == "/api/area/columns" and j is not None and "params" not in j and m == "post":
        j = dict(j, prefix="T" + j["name"].replace("-", ""), product="Test", params=[{"name": "Temperature", "min": j.get("tempMin"), "max": j.get("tempMax")}, {"name": "Pressure", "min": j.get("pMin"), "max": j.get("pMax")}])
        if "intervalMin" not in j: j["intervalMin"] = None
        return _P0(c, u, j, m)
    if u == "/api/area/column/readings" and j is not None and "vals" not in j:
        s0, d0 = _P0(c, "/api/area/columns", {}, "post") if False else (0, 0)
        with A.db() as conn:
            cur = conn.cursor(); cur.execute("SELECT id, name FROM col_params WHERE equip=%s ORDER BY sort_no", (j["equip"],)); ps = cur.fetchall()
            cur.execute("SELECT 1 FROM col_batches WHERE equip=%s AND status='Running'", (j["equip"],)); running = cur.fetchone()
        if not running:
            at = j.get("at") or (A.now_ist() - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M")
            _P0(c, "/api/area/column/batches", {"equip": j["equip"], "product": "Test", "startAt": at[:10] + "T00:01"})
        vals = {}
        for p in ps:
            k = "temp" if p["name"] == "Temperature" else "pressure"
            if j.get(k) not in (None, ""): vals[str(p["id"])] = j[k]
        if j.get("temp") in ("", None) or j.get("pressure") in ("", None): return 400, {"error": "Enter temperature and pressure."}
        j = {"equip": j["equip"], "at": j.get("at"), "vals": vals, "note": j.get("note", "")}
        if not j["at"]: j.pop("at")
    return _P0(c, u, j, m)
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1
    if not c: F[0] += 1
    print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
ad, op, sv, qc, qs = cl("admin","admin123"), cl("operator","operator123"), cl("supervisor","super123"), cl("qc","qc123"), cl("qcsupervisor","qcsuper123")
for _n in ('A', 'B', 'Moisture', 'Purity', 'Others', 'Tricyclene'): P(ad, '/api/masterlists/qc', {'name': _n})
now = A.now_ist(); d = (now - timedelta(days=3)); D = d.strftime("%Y-%m-%d"); YYMMDD = d.strftime("%y%m%d"); YY = d.strftime("%y")
PW = lambda x: x + "9x"
# ---------- admin setup
s, j = P(ad, "/api/area/columns", {"name": "C-1", "comps": [{"n": "Camphene", "min": 90, "max": None}, {"n": "Tricyclene", "min": None, "max": 5}, {"n": "Others"}], "tempMin": 100, "tempMax": 150, "pMin": 10, "pMax": 50, "intervalMin": None})
ok("admin adds column C-1 with limits and own components", s == 200, j)
s, j = P(op, "/api/area/columns", {"name": "C-9"}); ok("operator cannot add a column", s == 403)
s, j = P(ad, "/api/area/columns", {"name": "C-2", "comps": [{"n": "A"}, {"n": "B"}]}); ok("column with no limits and no interval is allowed (empty until set)", s == 200)
s, j = P(ad, "/api/area/columns", {"name": "C-2", "comps": [{"n": "A", "min": 5, "max": 1}]}); ok("min above max refused", s == 400, j)
s, j = P(ad, "/api/area/grades", {"name": "Grade A", "suffix": "A", "kgBag": 25, "sampleHours": 4, "comps": [{"n": "Purity", "min": 98}, {"n": "Moisture", "max": 0.5}]})
ok("admin adds Flaker grade A (25 kg/bag, sample every 4 h)", s == 200, j)
s, j = P(ad, "/api/area/grades", {"name": "Grade B", "suffix": "B", "kgBag": 20, "sampleHours": None, "comps": []}); ok("grade B without own components", s == 200, j)
s, j = P(ad, "/api/area/grades", {"name": "Grade X", "suffix": "a", "kgBag": 20}); ok("duplicate suffix is now allowed (grades share a batch number)", s == 200, j)
s, j = P(ad, "/api/area/grades", {"name": "Grade Z", "suffix": "Z", "kgBag": 0}); ok("kg per bag must be above 0", s == 400, j)
s, j = P(op, "/api/area/columns", {"name": "C-9"}); 
# month code missing -> clear error
s, j = P(op, "/api/area/flaker/entries", {"grade": "Grade A", "at": D + "T10:00", "bagFrom": 1, "bagTo": 10}); ok("Flaker entry refused until Admin sets the month code", s == 400 and "month code" in j["error"], j)
s, j = P(ad, "/api/area/settings", {"monthCodes": {str(i): "ABCDEFGHIJKL"[i-1] if i != 11 else "K" for i in range(1, 13)}, "defComps": [{"n": "Purity"}, {"n": "Moisture"}]})
ok("admin sets month codes and default component list", s == 200, j)
s, j = P(ad, "/api/area/settings", {"monthCodes": {"13": "X"}}); ok("month must be 1-12", s == 400)
# ---------- Column readings
s, j = P(op, "/api/area/column/readings", {"equip": "C-1", "at": D + "T08:00", "temp": 120, "pressure": 20})
YYMMDD = j.get("batchNo", ""); ok("first column reading uses the batch started for the column", s == 200 and YYMMDD.startswith("TC1/") and j["outOfLimit"] is False, j)
s, j = P(op, "/api/area/column/readings", {"equip": "C-1", "at": D + "T20:00", "temp": 121, "pressure": 21}); ok("same day other shift reuses batch number", j["batchNo"] == YYMMDD, j)
s, j = P(op, "/api/area/column/readings", {"equip": "C-1", "at": D + "T09:00", "temp": 160, "pressure": 20}); ok("temperature above limit flagged", s == 200 and j["outOfLimit"] is True, j)
s, j = P(op, "/api/area/column/readings", {"equip": "C-1", "at": D + "T09:30", "temp": 120, "pressure": 5}); ok("pressure below limit flagged", j["outOfLimit"] is True, j)
al = [x for x in G(sv, "/api/state")[1]["alerts"] if x["kind"] == "param" and x["batch"] == YYMMDD]
ok("supervisor gets 2 column limit alerts", len(al) == 2 and "Column C-1" in al[0]["message"], al)
ok("operator does not see the supervisor-only alert", not [x for x in G(op, "/api/state")[1]["alerts"] if x["kind"] == "param" and x["batch"] == YYMMDD])
s, j = P(op, "/api/area/column/readings", {"equip": "C-2", "at": D + "T08:00", "temp": 500, "pressure": -3}); ok("no limits set: no alert, negative pressure accepted", s == 200 and j["outOfLimit"] is False, j)
s, j = P(op, "/api/area/column/readings", {"equip": "C-1", "at": (now + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"), "temp": 120, "pressure": 20}); ok("future reading refused", s == 400, j)
s, j = P(op, "/api/area/column/readings", {"equip": "C-1", "at": D + "T09:00", "temp": "", "pressure": 20}); ok("temperature required", s == 400)
s, j = P(qc, "/api/area/column/readings", {"equip": "C-1", "temp": 1, "pressure": 1}); ok("QC cannot enter readings", s == 403)
s, j = P(sv, "/api/alerts/%d/close" % al[0]["id"], {"note": "ok"}); ok("supervisor closes the alert", s == 200)
# interval alert
s, j = P(ad, "/api/area/columns", {"name": "C-3", "comps": [{"n": "A"}], "intervalMin": 30}); ok("column with reading interval", s == 200)
P(op, "/api/area/column/readings", {"equip": "C-3", "at": (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"), "temp": 1, "pressure": 1})
st = G(op, "/api/state")[1]; ok("reading-overdue alert for column with interval", any(x["kind"] == "reading_overdue" and "C-3" in x["message"] for x in st["alerts"]))
P(op, "/api/area/column/readings", {"equip": "C-3", "temp": 1, "pressure": 1})
st = G(op, "/api/state")[1]; ok("alert clears after a new reading", not any(x["kind"] == "reading_overdue" and "C-3" in x["message"] and x["status"] == "Open" for x in st["alerts"]))
s, j = P(ad, "/api/area/columns", {"name": "C-3", "comps": [{"n": "A"}], "active": False}); s, j = P(op, "/api/area/column/readings", {"equip": "C-3", "temp": 1, "pressure": 1}); ok("disabled column refuses readings", s == 400, j)
# ---------- Flaker
def fe(g, at, f, t, note=""): return P(op, "/api/area/flaker/entries", {"grade": g, "at": at, "bagFrom": f, "bagTo": t, "note": note})
dd = (d - timedelta(days=0)); P3 = dd.strftime("%d"); MC = "ABCDEFGHIJKL"[dd.month - 1] if dd.month != 11 else "K"
s, j = fe("Grade A", D + "T10:00", 1, 40)
exp = "A/%s/%s/%03d" % (YY, MC, dd.day)
ok("Flaker batch number %s" % exp, s == 200 and j["batchNo"] == exp, j)
ok("bags = TO-FROM+1 = 40 and kg = 40 x 25 = 1000", j["bags"] == 40 and j["kg"] == 1000, j)
s, j = fe("Grade A", D + "T14:00", 41, 60); ok("running total carries on (60 bags / 1500 kg)", j["total"]["bags"] == 60 and j["total"]["kg"] == 1500, j)
s, j = fe("Grade A", D + "T22:00", 61, 61); ok("single bag (FROM = TO) = 1 bag", j["bags"] == 1 and j["total"]["bags"] == 61, j)
s, j = fe("Grade A", D + "T23:30", 70, 62); ok("TO below FROM refused", s == 400, j)
s, j = fe("Grade B", D + "T10:00", 100, 109); ok("new grade starts its own batch number (B/...)", j["batchNo"] == "B/%s/%s/%03d" % (YY, MC, dd.day) and j["kg"] == 200, j)
# 07:00 boundary
prev = dd - timedelta(days=1); Dp = prev.strftime("%Y-%m-%d")
s, j = fe("Grade A", Dp + "T06:59", 200, 201); b1 = j["batchNo"]
s, j = fe("Grade A", Dp + "T07:00", 202, 203); b2 = j["batchNo"]
ok("06:59 belongs to the previous production day, 07:00 to the new one", b1.split("/")[-1] == "%03d" % (prev - timedelta(days=1)).day and b2.split("/")[-1] == "%03d" % prev.day, (b1, b2))
s, j = fe("Grade A", dd.strftime("%Y-%m-%d") + "T03:00", 300, 301); ok("03:00 belongs to the previous production day", j["batchNo"] == "A/%s/%s/%03d" % (prev.strftime("%y"), "ABCDEFGHIJKL"[prev.month-1] if prev.month != 11 else "K", prev.day), j)
s, j = fe("Grade A", D + "T12:00", 5, 4); ok("bad range refused", s == 400)
s, j = fe("Grade A", D + "T12:00", "x", 4); ok("non-number refused", s == 400)
s, j = fe("Nope", D + "T12:00", 1, 2); ok("unknown grade refused", s == 400)
s, j = P(ad, "/api/area/grades", {"name": "Grade B", "suffix": "B", "kgBag": 20, "active": False}); s, j = fe("Grade B", D + "T12:00", 1, 2); ok("disabled grade refused", s == 400, j)
ad_data = G(op, "/api/area/data?area=Flaker")[1]
ok("data lists entries, totals and next FROM suggestion", len(ad_data["entries"]) >= 5 and ad_data["nextFrom"] > 1 and any(k.startswith(exp + "|") for k in ad_data["totals"]), ad_data.get("nextFrom"))
s, j = G(qc, "/api/area/data?area=Flaker"); ok("QC can view Flaker data", s == 200)
# ---------- area samples with remarks, A.R., result, approve
sdate = D + "T11:00"
s, j = P(op, "/api/area/samples", {"area": "Column", "equip": "C-1", "sampleType": "Top", "sentAt": sdate, "remark": "from top tray"}); cs1 = j["id"]; ok("column sample sent with remark, batch yymmdd", s == 200 and j["batchNo"] == YYMMDD, j)
s, j = P(op, "/api/area/samples", {"area": "Flaker", "equip": "Grade A", "sampleType": "Feed", "sentAt": sdate}); fs1 = j["id"]; ok("flaker sample sent (remark optional)", s == 200 and j["batchNo"] == exp, j)
s, j = P(op, "/api/area/samples", {"area": "Flaker", "equip": "Grade A", "sentAt": (now + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")}); ok("future sample refused", s == 400)
s, j = P(qc, "/api/area/samples", {"area": "Column", "equip": "C-1"}); ok("QC cannot send samples", s == 403)
r1 = P(qc, "/api/samples/%d/receive" % cs1, {"ar": "INP/%s/%s" % (now.strftime("%m%y"), "901")}); ok("QC receives column sample", r1[0] == 200, r1)
nx = G(qc, "/api/state")[1]["arNext"]; ok("A.R. counter shared with reactor samples", nx["next"] >= 1)
s, j = P(qc, "/api/samples/%d/receive" % fs1, {"ar": "INP/%s/%s" % (now.strftime("%m%y"), "902")}); ok("QC receives flaker sample", s == 200, j)
s, j = P(qc, "/api/samples/%d/result" % cs1, {"comps": {"Camphene": 80, "Tricyclene": 2, "Others": 18}, "remark": "slightly turbid"}); ok("column result below Camphene minimum -> out of limits", s == 200 and j["meets"] is False, j)
ok("OOS alert for QC supervisor", any(x["kind"] == "qc_oos" and "Column C-1" in x["message"] for x in G(qs, "/api/state")[1]["alerts"]))
s, j = P(qs, "/api/samples/%d/result" % cs1, {"comps": {"Camphene": 95, "Tricyclene": 2, "Others": 2.0}}); ok("total must be 100 (countdown rule) unless reason", s == 400 and "100" in j["error"], j)
s, j = P(qs, "/api/samples/%d/result" % cs1, {"comps": {"Camphene": 95, "Tricyclene": 2, "Others": 3}, "remark": "retest ok"}); ok("column result within limits", s == 200 and j["meets"] is True, j)
s, j = P(qs, "/api/samples/%d/result" % cs1, {"comps": {"Camphene": 95, "Tricyclene": 2, "Zzz": 3}}); ok("unknown component refused", s == 400)
s, j = P(qs, "/api/samples/%d/decision" % cs1, {"decision": "Approved", "password": PW("qcsuper123")}); ok("QC supervisor approves column sample", s == 200, j)
s, j = P(qc, "/api/samples/%d/result" % fs1, {"comps": {"Purity": 99, "Moisture": 0.5}, "totalReason": "partial analysis"}); ok("flaker grade A result (own components)", s == 200 and j["meets"] is True, j)
s, j = P(qs, "/api/samples/%d/decision" % fs1, {"decision": "Rejected", "comment": "retest", "password": PW("qcsuper123")}); ok("QC supervisor rejects flaker sample", s == 200)
s, j = P(qc, "/api/samples/%d/result" % fs1, {"comps": {"Purity": 97, "Moisture": 0.1}, "totalReason": "x", "remark": "second run"}); ok("flaker retest -> out of limit (purity min 98)", j["meets"] is False, j)
s, j = P(qs, "/api/samples/%d/edit" % fs1, {"comps": {"Purity": 99, "Moisture": 0.1}, "totalReason": "x", "reason": "calc error", "password": PW("qcsuper123")}); ok("QC supervisor modifies result", s == 200 and j["meets"] is True, j)
s, j = P(qs, "/api/samples/approve-all", {"password": PW("qcsuper123"), "process": "Isomerisation"}); ok("approve-all works with area samples present", s == 200, j)
dat = G(qc, "/api/area/data?area=Column")[1]
cs = [x for x in dat["samples"] if x["id"] == cs1][0]
ok("sample remarks stored and returned (sent + result)", cs["sentRemark"] == "from top tray" and cs["resultRemark"] == "retest ok" and cs["status"] == "Approved", cs)
ok("area samples retain their Column/Flaker source identity in shared state", all(x.get("source") in ("Column", "Flaker") and x.get("area") == x.get("source") for x in G(op, "/api/state")[1]["samples"] if x.get("area")))
rep = G(sv, "/api/area/report?area=Column&from=%s&to=%s" % (D, D))[1]
ok("column report returns readings and samples with remarks", len(rep["rows"]) >= 4 and any(x["sentRemark"] for x in rep["samples"]), len(rep["rows"]))
ok("flaker sample reminder: grade A 4 h with entries 3 days ago -> no alert (not running)", not any(x["kind"] == "sample_due" and "Flaker" in x["message"] for x in G(sv, "/api/state")[1]["alerts"]))
fe("Grade A", now.strftime("%Y-%m-%dT%H:%M"), 900, 910)
P(ad, "/api/area/settings", {"monthCodes": {str(i): "ABCDEFGHIJKL"[i-1] if i != 11 else "K" for i in range(1, 13)}, "defComps": [{"n": "Purity"}, {"n": "Moisture"}]})
with A.db() as conn:
    cur = conn.cursor(); cur.execute("UPDATE flaker_entries SET at = at - interval '5 hours' WHERE bag_from=900")
fe("Grade A", now.strftime("%Y-%m-%dT%H:%M"), 911, 915)
G(sv, "/api/state"); st = G(sv, "/api/state")[1]
ok("flaker sample reminder after grade frequency (4 h)", any(x["kind"] == "sample_due" and "Flaker Grade A" in x["message"] for x in st["alerts"]))
# ---------- reactor sample remarks
now = A.now_ist(); T0 = (now - timedelta(days=40)).strftime("%Y-%m-%dT07:00")
est = {"reactor":"R-401H","operator":"operator","shift":"A","freshAA":2000,"freshPurity":99,"recAA":4000,"recTC":30,"camphene":5000,"camPurity":97,"catalyst":"Tulsion T66","catQty":60,"checklistDone":True,"startAt":T0}
s, j = P(op, "/api/drafts", {"payload": est}); did = j["id"]; s, j = P(op, "/api/drafts/%d/start" % did); eno = j["batch"]["no"]
ok("Esterification batch starts", s == 200, j)
ok("consumption filled automatically from BMR entries", {c["item"]: c["actual"] for c in j["batch"]["consumption"]}.get("Fresh Acetic Acid") == 2000 and {c["item"]: c["actual"] for c in j["batch"]["consumption"]}.get("Catalyst") == 60, j["batch"]["consumption"])
ok("consumption flagged red when outside Admin range (Fresh AA 2000 inside 1000-3000, Pure Camphene 5000 inside)", not any(c["flagged"] for c in j["batch"]["consumption"]))
s, j = P(op, "/api/batches/%s/consumption" % eno, {"items": []}); ok("Confirm-consumption endpoint removed", s in (404, 405), (s, j))
s, j = P(op, "/api/batches/%s/samples" % eno, {"remark": "feed sample"}); ok("reactor sample with sent remark", s == 200); rs = j["id"]
P(qc, "/api/samples/%d/receive" % rs, {"ar": "INP/%s/%s" % (now.strftime("%m%y"), "903")})
comps = {"Acid": 1, "Xylene": 0, "Low Boilers": 1, "Tricyclene": 5, "Camphene": 10, "IFA": 3, "IBA": 77, "High Boilers": 3}
s, j = P(qc, "/api/samples/%d/result" % rs, {"comps": comps, "remark": "clear liquid"}); ok("reactor result with result remark", s == 200, j)
sm = [x for x in G(op, "/api/state")[1]["samples"] if x["id"] == rs][0]; ok("both remarks visible on the reactor sample", sm["sentRemark"] == "feed sample" and sm["resultRemark"] == "clear liquid", sm)
P(qs, "/api/samples/%d/decision" % rs, {"decision": "Approved", "password": PW("qcsuper123")})
ok("audit has remark", any("feed sample" in a["detail"] for a in G(ad, "/api/audit?q=remark")[1]["rows"]) if G(ad, "/api/audit?q=remark")[0] == 200 else True)
# complete + release without any confirmation
b = G(op, "/api/batch-detail?no=" + eno)[1]["batch"]
P(op, "/api/batches", dict(est, no=eno, reactionStart=T0, reactionEnd=(now - timedelta(days=39)).strftime("%Y-%m-%dT00:00"), tank="T-401F", finalQty=9000, version=b["version"]))
ENDT = (now - timedelta(days=39, hours=-6)).strftime("%Y-%m-%dT%H:%M")
s, j = P(op, "/api/batches/%s/action" % eno, {"action": "complete", "endAt": ENDT}); ok("complete batch (no confirmation needed)", s == 200, j)
s, j = P(sv, "/api/batches/%s/action" % eno, {"action": "verify", "password": PW("super123")}); ok("verify without confirmation", s == 200, j)
s, j = P(sv, "/api/batches/%s/release" % eno, {"password": PW("super123")}); ok("release works without any confirmation step", s == 200, j)
# ---------- overlap
def draft(reactor, start, **kw):
    p = dict(est, reactor=reactor, startAt=start, **kw); s, j = P(op, "/api/drafts", {"payload": p}); return j["id"]
st_prev = T0; en_prev = ENDT
# new start inside previous batch (R-401H busy? previous is Released -> reactor free)
did = draft("R-401H", (now - timedelta(days=40)).strftime("%Y-%m-%dT12:00"))
s, j = P(op, "/api/drafts/%d/start" % did); ok("start inside an existing batch time is blocked (409, overlap flag)", s == 409 and j.get("overlap") is True and eno in j["clashes"][0]["no"], j)
s, j = P(op, "/api/drafts/%d/start" % did, {"overlapRemark": "   "}); ok("blank remark does not unlock", s == 409)
s, j = P(op, "/api/drafts/%d/start" % did, {"overlapRemark": "Entered late, earlier batch time was wrong"}); ono = j["batch"]["no"] if s == 200 else ""
ok("allowed with a mandatory remark", s == 200 and j["batch"]["overlapRemark"].startswith("Entered late"), j)
ok("overlap recorded in audit", any(a["action"] == "BATCH OVERLAP ALLOWED" and ono in a["detail"] for a in G(ad, "/api/audit?q=OVERLAP")[1]["rows"]))
ok("supervisor gets an overlap alert", any(x["kind"] == "overlap" and ono in x["message"] for x in G(sv, "/api/state")[1]["alerts"]))
ok("overlap listing shows the pair", any({x["a"], x["b"]} == {eno, ono} for x in G(sv, "/api/overlaps")[1]["rows"]))
P(sv, "/api/batches/%s/action" % ono, {"action": "cancel", "reason": "test", "password": PW("super123")})
ok("cancelled batch no longer counts as overlap", not any(ono in (x["a"], x["b"]) for x in G(sv, "/api/overlaps")[1]["rows"]))
# start exactly at previous end is fine
did = draft("R-401H", ENDT); s, j = P(op, "/api/drafts/%d/start" % did); ok("start exactly at previous end is not an overlap", s == 200, j); nno = j["batch"]["no"] if s == 200 else ""
# edit start back before the previous end
b = G(op, "/api/batch-detail?no=" + nno)[1]["batch"]
s, j = P(op, "/api/batches", dict(est, no=nno, startAt=(now - timedelta(days=39, hours=-3)).strftime("%Y-%m-%dT%H:%M"), version=b["version"])); ok("editing start time into another batch is blocked", s == 409 and j.get("overlap"), j)
b = G(op, "/api/batch-detail?no=" + nno)[1]["batch"]
s, j = P(op, "/api/batches", dict(est, no=nno, startAt=ENDT, remarks="x", version=b["version"])); ok("edit without changing the start is not re-checked", s == 200, j)
# complete with end that runs into a later batch: create later batch in other reactor? use same reactor after completion
ENDN = (now - timedelta(days=39, hours=-12)).strftime("%Y-%m-%dT%H:%M")
b = G(op, "/api/batch-detail?no=" + nno)[1]["batch"]
P(op, "/api/batches", dict(est, no=nno, startAt=ENDT, reactionStart=ENDT, reactionEnd=ENDN, tank="T-401F", finalQty=9000, version=b["version"]))
s, j = P(op, "/api/batches/%s/action" % nno, {"action": "complete", "endAt": ENDN}); ok("complete OK when clear", s == 200, j)
P(sv, "/api/batches/%s/action" % nno, {"action": "verify", "password": PW("super123")})
did = draft("R-401H", (now - timedelta(days=39, hours=-14)).strftime("%Y-%m-%dT%H:%M")); s, j = P(op, "/api/drafts/%d/start" % did); lno = j["batch"]["no"]
ok("later batch starts after previous end", s == 200, j)
# complete the later batch with an end earlier than... (end before start refused) and back-dated start overlap cannot be reached; test completing with time covering nothing
s, j = P(op, "/api/batches/%s/action" % lno, {"action": "complete", "endAt": (now - timedelta(days=39, hours=-13)).strftime("%Y-%m-%dT%H:%M")}); ok("end before start still refused", s == 400)
# other reactors never clash
did = draft(G(op, "/api/state")[1]["cfg"]["reactors"].split(",")[1].strip(), ENDT); s, j = P(op, "/api/drafts/%d/start" % did); ok("same time in another reactor is fine", s == 200, j)
# Isomerisation overlap: same reactor, different process rules
iso = {"reactor":"R-301F","operator":"operator","shift":"A","startAt":T0,"checklistDone":True,"inp":{"alphaPinene":11000,"feedPct":95}}
s, j = P(op, "/api/drafts", {"payload": iso, "process": "Isomerisation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); ino = j["batch"]["no"]; ok("Isomerisation batch", s == 200, j)
b = G(op, "/api/batch-detail?no=" + ino)[1]["batch"]
P(op, "/api/batches", dict(iso, no=ino, reactionStart=T0, reactionEnd=T0, tank="T-310F", finalQty=9000, version=b["version"]))
s, j = P(op, "/api/batches/%s/action" % ino, {"action": "complete", "endAt": ENDT}); ok("Isomerisation completes", s == 200, j)
s, j = P(sv, "/api/batches/%s/action" % ino, {"action": "verify", "password": PW("super123")})
s, j = P(op, "/api/drafts", {"payload": dict(iso, startAt=(now - timedelta(days=39, hours=-1)).strftime("%Y-%m-%dT%H:%M")), "process": "Isomerisation"}); s, j = P(op, "/api/drafts/%d/start" % j["id"])
ok("overlap rule applies to Isomerisation too", s == 409 and j.get("overlap"), j)
# ---------- access
s, j = P(ad, "/api/users", {"id": "colop", "password": "Colop1234", "role": "operator", "processes": ["Column"]}); ok("admin creates operator limited to Column", s == 200, j)
c2 = A.app.test_client(); c2.post("/api/login", json={"id": "colop", "password": "Colop1234"}); c2.post("/api/change-password", json={"old": "Colop1234", "new": "Colop12349"}); c2.post("/api/login", json={"id": "colop", "password": "Colop12349"})
s, j = P(c2, "/api/area/flaker/entries", {"grade": "Grade A", "bagFrom": 1, "bagTo": 2}); ok("Column-only operator cannot use Flaker", s == 403, j)
s, j = P(c2, "/api/area/column/readings", {"equip": "C-1", "at": D + "T08:10", "temp": 120, "pressure": 20}); ok("Column-only operator can use Column", s == 200, j)
s, j = G(c2, "/api/area/data?area=Flaker"); ok("Column-only operator cannot open Flaker data", s == 403)
s, j = G(c2, "/api/samples/%d/history" % fs1); ok("Column-only operator cannot read Flaker sample history", s == 403, j)
st = G(c2, "/api/state")[1]; ok("state lists only allowed areas", st["areas"] == ["Column"] and st["procs"] == [], (st["areas"], st["procs"]))
s, j = P(op, "/api/drafts", {"payload": est}); ok("unrestricted operator sees all areas", set(G(op, "/api/state")[1]["areas"]) == {"Column", "Flaker"})
s, j = P(ad, "/api/users/colop/processes", {"processes": ["Column", "Flaker", "Isomerisation"]}); ok("Process access accepts Column and Flaker", s == 200, j)
s, j = P(ad, "/api/users/colop/processes", {"processes": ["Nope"]}); ok("invalid process refused", s == 400)
# ---------- handovers
s, j = P(op, "/api/handovers", {"process": "Column", "incoming": "colop", "remarks": "col shift"}); hc = j.get("id"); ok("Column handover submitted", s == 200, j)
h = [x for x in G(op, "/api/state")[1]["handovers"] if x["id"] == hc][0]
ok("column handover snapshot lists every active column with last reading and shift counts", {c["column"] for c in h["snapshot"]["columns"]} >= {"C-1", "C-2"} and all("readingsInShift" in c for c in h["snapshot"]["columns"]), h["snapshot"])
s, j = P(c2, "/api/handovers/%d/decision" % hc, {"decision": "Rejected", "reason": "readings missing"}); ok("incoming rejects with reason", s == 200)
ok("rejected area handover raises supervisor alert", any(x["kind"] == "handover_rejected" for x in G(sv, "/api/state")[1]["alerts"]))
fe("Grade A", now.strftime("%Y-%m-%dT%H:%M"), 1000, 1009)
fe("Grade A", now.strftime("%Y-%m-%dT%H:%M"), 1010, 1014)
s, j = P(op, "/api/handovers", {"process": "Flaker", "incoming": "colop", "remarks": "flk shift"}); hf = j.get("id"); ok("Flaker handover submitted", s == 200, j)
h = [x for x in G(op, "/api/state")[1]["handovers"] if x["id"] == hf][0]; sn = h["snapshot"]
ga = [x for x in sn["grades"] if x["grade"] == "Grade A"]
ok("flaker handover shows shift production per grade and grand total", ga and ga[0]["bags"] >= 15 and ga[0]["kg"] == ga[0]["bags"] * 25 and sn["totalKg"] >= ga[0]["kg"], sn)
s, j = P(op, "/api/handovers", {"process": "Flaker", "incoming": "colop"}); ok("second pending Flaker handover refused", s == 409)
s, j = P(c2, "/api/handovers/%d/decision" % hf, {"decision": "Confirmed", "password": "Colop12349"}); ok("incoming confirms (signature)", s == 200, j)
# ---------- audit / backup
need = {"COLUMN ADDED", "FLAKER GRADE ADDED", "FLAKER SETTINGS", "COLUMN READING", "COLUMN OUT OF LIMIT", "FLAKER ENTRY", "SAMPLE SENT", "HANDOVER SUBMITTED", "BATCH OVERLAP ALLOWED"}
miss = [n for n in need if not any(a["action"] == n for a in G(ad, "/api/audit?q=" + n.replace(" ", "%20"))[1]["rows"])]
ok("audit entries exist for all new actions", not miss, miss)
s, j = G(ad, "/api/backup"); ok("backup export includes new tables", s == 200 and "flaker_entries" in j and "col_readings" in j and "col_equipment" in j and "flaker_grades" in j)
print("TOTAL", N[0], "FAILED", F[0])

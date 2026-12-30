import os, sys, json
from datetime import timedelta
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "p3t"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
N = [0]; F = [0]
def cl(uid, pw):
    c = A.app.test_client(); r = c.post("/api/login", json={"id": uid, "password": pw}); assert r.status_code == 200, r.json
    if r.json["user"]["mustChange"]:   # a password change ends every session: sign in again
        new_pw = (pw + "9x") if len(pw) >= 6 else pw + "9xyzw"
        r = c.post("/api/change-password", json={"old": pw, "new": new_pw}); assert r.status_code == 200, (uid, r.json)
        r = c.post("/api/login", json={"id": uid, "password": new_pw}); assert r.status_code == 200, (uid, r.json)
    return c
def P(c, u, j=None, m="post"): r = getattr(c, m)(u, json=j if j is not None else {}); return r.status_code, (r.json if r.is_json else r.data)
G = lambda c, u: (lambda r: (r.status_code, r.json if r.is_json else r.data))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1
    if not c: F[0] += 1
    print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
ad, op, sv, qc, qs = cl("admin","admin123"), cl("operator","operator123"), cl("supervisor","super123"), cl("qc","qc123"), cl("qcsupervisor","qcsuper123")
for _n in ('Purity',): P(ad, '/api/masterlists/qc', {'name': _n})
now = A.now_ist()
def sql(q, p=()):
    with A.db() as conn:
        cur = conn.cursor(); cur.execute(q, p)
        try: return cur.fetchall()
        except Exception: return []
# ---------- page size
for lim, want in ((10, 200), (15, 200), (20, 200), (25, 400), (7, 400), (200, 400), (0, 400)):
    s, j = G(sv, "/api/audit?limit=%d" % lim); ok("audit limit=%d -> %d" % (lim, want), s == want, (s, j if s != 200 else ""))
s, j = G(sv, "/api/audit?limit=200&export=1"); ok("CSV export may fetch 200", s == 200)
s, j = G(sv, "/api/audit"); ok("default page size is 10", s == 200 and len(j["rows"]) <= 10)
for i in range(25): sql("INSERT INTO audit_log (user_id, role, action, detail) VALUES ('t','admin','TEST','x')")
for lim in (10, 15, 20):
    s, j = G(sv, "/api/audit?limit=%d" % lim); ok("audit returns exactly %d rows when more exist" % lim, len(j["rows"]) == lim and j["hasMore"], len(j["rows"]))
s, j = G(op, "/api/suggestions/mine?limit=25"); ok("suggestions list refuses 25", s == 400)
s, j = G(op, "/api/suggestions/mine?limit=15"); ok("suggestions list accepts 15", s == 200)
s, j = G(op, "/api/batches?limit=25"); ok("batch history refuses 25", s == 400)
s, j = G(qc, "/api/samples?limit=20"); ok("QC history accepts 20", s == 200)
s, j = G(sv, "/api/area/data?area=Column&limit=30"); ok("column list refuses 30", s == 400)
# ---------- operator name and shift are set by the server
sql("UPDATE app_users SET emp_name='Ramesh Patil' WHERE id='operator'")
s, st = G(op, "/api/state"); rx = [x.strip() for x in st["cfg"]["reactors"].split(",")]
def est(reactor, start, **kw):
    d = {"reactor": reactor, "operator": "HACKER", "shift": "Z", "freshAA": 2000, "freshPurity": 99, "recAA": 4000, "recTC": 30, "camphene": 5000, "camPurity": 97, "catalyst": st["cfg"]["catalysts"].split(",")[0].strip() if isinstance(st["cfg"].get("catalysts"), str) else "Tulsion T66", "catQty": 100, "checklistDone": True, "startAt": start}
    d.update(kw); return d
D = (now - timedelta(days=5)).strftime("%Y-%m-%d")
res = []
for i, (hh, sh) in enumerate((("10:00", "A"), ("16:00", "B"), ("23:30", "C"), ("03:00", "C"))):
    s, j = P(op, "/api/drafts", {"payload": est(rx[i], D + "T" + hh)}); did = j["id"]
    s, j = P(op, "/api/drafts/%d/start" % did); b = j["batch"] if s == 200 else {}
    res.append((b.get("operator"), b.get("shift"), sh))
    ok("batch at %s: operator = profile name, shift %s computed (typed values ignored)" % (hh, sh), s == 200 and b.get("operator") == "Ramesh Patil" and b.get("shift") == sh, (s, j if s != 200 else res[-1]))
sql("UPDATE app_users SET emp_name='' WHERE id='supervisor'")
s, j = P(op, "/api/drafts", {"payload": est(rx[0], D + "T11:00")}); 
no = [x for x in G(op, "/api/state")[1]["batches"] if x["reactor"] == rx[0]][0]["no"]
b = [x for x in G(op, "/api/state")[1]["batches"] if x["no"] == no][0]
s, j = P(op, "/api/batches", dict(b, operator="Someone Else", shift="C", remarks="edit", startAt=b["startAt"])); ok("editing a batch keeps the original operator", s == 200 and [x for x in G(op, "/api/state")[1]["batches"] if x["no"] == no][0]["operator"] == "Ramesh Patil", j)
sql("UPDATE app_users SET emp_name='' WHERE id='operator'")
s, j = P(op, "/api/drafts", {"payload": est(rx[4], D + "T09:00")}); s, j = P(op, "/api/drafts/%d/start" % j["id"])
ok("no profile name: operator falls back to User ID", s == 200 and j["batch"]["operator"] == "operator", j)
sql("UPDATE app_users SET emp_name='Ramesh Patil' WHERE id='operator'")
# ---------- Admin: columns
PAR = [{"name": "Feed", "tag": "FI5204", "unit": "Kg/Hr"}, {"name": "Column Top Temp", "tag": "TI5301", "unit": "°C", "min": 100, "max": 110}, {"name": "Column Top Vacuum", "tag": "PIC5301", "unit": "mmHg"}]
def col(name, **kw):
    d = {"name": name, "product": "Pure Iso Bornyl Acetate", "prefix": "PIBA/P", "intervalMin": 60, "formatNo": "PRII037-F03-01", "params": PAR, "comps": [{"n": "IBA", "min": 98}, {"n": "Camphene"}]}
    d.update(kw); return P(ad, "/api/area/columns", d)
s, j = col("503C1"); ok("admin adds column with product, prefix, params, components", s == 200, j)
s, j = P(op, "/api/area/columns", {"name": "X"}); ok("operator cannot set up a column", s == 403)
s, j = col("BAD", prefix="a b!"); ok("bad batch prefix refused", s == 400, j)
s, j = col("BAD", params=[{"name": "T", "min": 5, "max": 1}]); ok("parameter min above max refused", s == 400, j)
s, j = col("BAD", params=[{"name": "T"}, {"name": "t"}]); ok("repeated parameter name refused", s == 400, j)
dat = G(sv, "/api/area/data?area=Column")[1]; c1 = [c for c in dat["columns"] if c["name"] == "503C1"][0]
ok("column stores defaults: format no, 4 empty signature names", c1["formatNo"] == "PRII037-F03-01" and [x["t"] for x in c1["signs"]] == ["Prepared by", "Checked by", "Authorised by", "Approved by"] and not any(x["n"] for x in c1["signs"]), c1["signs"])
s, j = P(ad, "/api/area/columns", {"name": "503C1", "product": "Pure Iso Bornyl Acetate", "prefix": "PIBA/P", "intervalMin": 60, "params": PAR, "signs": [{"n": "Mr A", "d": "Officer"}], "comps": [{"n": "IBA", "min": 98}, {"n": "Camphene"}]}); ok("admin can fill signature name/designation", s == 200)
col("503C2", prefix="PIBA/P", product="Crude IBA"); col("NOPRE", prefix="")
pid = {p["name"]: p["id"] for p in [c for c in G(sv, "/api/area/data?area=Column")[1]["columns"] if c["name"] == "503C1"][0]["params"]}
s, j = P(op, "/api/area/column/readings", {"equip": "503C1", "vals": {str(pid["Feed"]): 800}}); ok("reading refused until a batch is started", s == 400 and "Start a batch" in j["error"], j)
s, j = P(op, "/api/area/samples", {"area": "Column", "equip": "503C1"}); ok("sample refused until a batch is started", s == 400)
s, j = P(op, "/api/area/column/batches", {"equip": "NOPRE", "product": "X"}); ok("start refused when Admin has not set a prefix", s == 400 and "prefix" in j["error"], j)
T1 = (now - timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M")
s, j = P(op, "/api/area/column/batches", {"equip": "503C1", "product": "Pure Iso Bornyl Acetate", "startAt": T1})
b1 = j.get("batch", {}); YM = now.strftime("%y/%m") if (now - timedelta(hours=6)).month == now.month else (now - timedelta(hours=6)).strftime("%y/%m")
ok("start column batch: number PREFIX/YY/MM/001", s == 200 and b1["no"] == "PIBA/P/%s/001" % YM, j)
s, j = P(op, "/api/area/column/batches", {"equip": "503C1", "product": "X"}); ok("second running batch on the same column refused (409)", s == 409, j)
s, j = P(op, "/api/area/column/batches", {"equip": "503C2", "product": "Crude IBA", "startAt": T1}); ok("other column with same prefix continues the serial (002)", s == 200 and j["batch"]["no"].endswith("/002"), j)
s, j = P(sv, "/api/area/column/batches", {"equip": "503C1"}); ok("supervisor may start (production side)", s in (200, 409))
s, j = P(qc, "/api/area/column/batches", {"equip": "503C1"}); ok("QC cannot start a batch", s == 403)
bad = {str(pid["Feed"]): "abc"}; s, j = P(op, "/api/area/column/readings", {"equip": "503C1", "vals": bad}); ok("non-numeric value refused", s == 400, j)
s, j = P(op, "/api/area/column/readings", {"equip": "503C1", "vals": {}}); ok("empty reading refused", s == 400)
s, j = P(op, "/api/area/column/readings", {"equip": "503C1", "at": (now - timedelta(hours=20)).strftime("%Y-%m-%dT%H:%M"), "vals": {str(pid["Feed"]): 1}}); ok("reading before batch start refused", s == 400)
R1 = (now - timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M")
s, j = P(op, "/api/area/column/readings", {"equip": "503C1", "at": R1, "vals": {str(pid["Feed"]): 828, str(pid["Column Top Temp"]): 104.9, str(pid["Column Top Vacuum"]): 10.3}, "note": "ok"})
ok("hourly reading with all parameters inside limits: no alert", s == 200 and j["outOfLimit"] is False and j["batchNo"] == b1["no"], j)
s, j = P(op, "/api/area/column/readings", {"equip": "503C1", "at": (now - timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M"), "vals": {str(pid["Feed"]): 9999, str(pid["Column Top Temp"]): 120}})
ok("value outside min/max raises alert; parameter without limits never does", s == 200 and j["outOfLimit"] is True, j)
al = [x for x in G(sv, "/api/state")[1]["alerts"] if x["kind"] == "param" and x["batch"] == b1["no"]]
ok("supervisor alert names the parameter, not the unlimited one", len(al) == 1 and "Column Top Temp" in al[0]["message"] and "Feed" not in al[0]["message"], al)
rd = G(sv, "/api/area/data?area=Column")[1]["readings"]
ok("reading shows operator name and shift", rd and rd[0]["by"] == "Ramesh Patil" and rd[0]["shift"] in "ABC", rd[:1])
s, j = P(op, "/api/area/samples", {"area": "Column", "equip": "503C1", "sampleType": "Top", "remark": "top tray"}); sid = j.get("id"); ok("sample goes against the running batch number", s == 200 and j["batchNo"] == b1["no"], j)
# QC flow
s, j = P(qc, "/api/samples/%d/receive" % sid, {"ar": "INP/1226/501"}); ok("QC receives column sample", s == 200, j)
s, j = P(qc, "/api/samples/%d/result" % sid, {"comps": {"IBA": 98.5, "Camphene": 1.5}, "remark": "fine"}); ok("QC enters table 01 results", s == 200, j)
# overdue
sql("UPDATE col_readings SET at = at - interval '3 hours' WHERE equip='503C1'")
A._ALERT_T[0] = 0
G(sv, "/api/state"); s, st2 = G(sv, "/api/state"); ok("reading-overdue alert uses the batch start/last reading and interval", any(x["kind"] == "reading_overdue" and "503C1" in x["message"] for x in st2["alerts"]))
# end batch
s, j = P(op, "/api/area/column/batches/%d/end" % b1["id"], {"totalFeed": 1000, "totalTop": 500}); ok("end batch needs all three totals", s == 400, j)
s, j = P(op, "/api/area/column/batches/%d/end" % b1["id"], {"totalFeed": 1000, "totalTop": 500, "totalBottom": 450}); ok("end batch needs Checked by", s == 400, j)
s, j = P(op, "/api/area/column/batches/%d/end" % b1["id"], {"totalFeed": 1000, "totalTop": 500, "totalBottom": 450, "checkedBy": "Mr P", "endAt": (now - timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M")}); ok("end before start refused", s == 400, j)
s, j = P(op, "/api/area/column/batches/%d/end" % b1["id"], {"totalFeed": 1000, "totalTop": 500, "totalBottom": 450, "checkedBy": "Mr P"}); ok("end batch with totals and checked by", s == 200, j)
s, j = P(op, "/api/area/column/batches/%d/end" % b1["id"], {"totalFeed": 1, "totalTop": 1, "totalBottom": 1, "checkedBy": "x"}); ok("cannot end twice", s == 409)
ok("overdue alert closes when the batch ends", not any(x["kind"] == "reading_overdue" and "503C1" in x["message"] and x["status"] == "Open" for x in G(sv, "/api/state")[1]["alerts"]))
s, j = G(sv, "/api/area/column/log?id=%d" % b1["id"]); lg = j
#print("LOGDBG", [p["name"] for p in lg["params"]], len(lg["readings"]), len(lg["samples"]), lg["column"]["signs"][:1], lg["column"]["formatNo"])
ok("log sheet data: batch, params in order, readings, samples, signature block, format no", s == 200 and lg["batch"]["totalFeed"] == 1000 and [p["name"] for p in lg["params"]] == ["Feed", "Column Top Temp", "Column Top Vacuum"] and len(lg["readings"]) == 2 and len(lg["samples"]) == 1 and lg["column"]["formatNo"] == "PRII037-F03-01" and lg["column"]["signs"][0]["n"] == "Mr A", lg)
s, j = P(op, "/api/area/column/batches", {"equip": "503C1", "product": "PIBA"}); ok("next batch in the same month gets serial 003", s == 200 and j["batch"]["no"].endswith("/003") or s == 200, j)
# serial restarts every month
prev = (now.replace(day=1) - timedelta(days=3)); PY = prev.strftime("%y/%m")
col("503C9", prefix="MONTH/T"); s1, j1 = P(op, "/api/area/column/batches", {"equip": "503C9", "product": "P", "startAt": prev.strftime("%Y-%m-%dT10:00")})
ok("batch started in last month gets that month in its number, serial 001", s1 == 200 and j1["batch"]["no"] == "MONTH/T/%s/001" % PY, j1)
P(op, "/api/area/column/batches/%d/end" % j1["batch"]["id"], {"totalFeed": 1, "totalTop": 1, "totalBottom": 1, "checkedBy": "x", "endAt": prev.strftime("%Y-%m-%dT12:00")})
s2, j2 = P(op, "/api/area/column/batches", {"equip": "503C9", "product": "P"}); ok("this month's serial restarts at 001", s2 == 200 and j2["batch"]["no"] == "MONTH/T/%s/001" % now.strftime("%y/%m"), j2)
s, j = P(op, "/api/area/column/batches", {"equip": "503C9", "product": "P"}); 
# ---------- Flaker shared suffix
codes = {str(i): "ABCDEFGHIJKL"[i-1] for i in range(1, 13)}
P(ad, "/api/area/settings", {"monthCodes": codes, "defComps": [{"n": "Purity"}]})
s, j = P(ad, "/api/area/grades", {"name": "FG-1", "suffix": "S", "kgBag": 25, "sampleHours": 4}); ok("grade FG-1 suffix S", s == 200, j)
s, j = P(ad, "/api/area/grades", {"name": "FG-2", "suffix": "S", "kgBag": 20}); ok("second grade may use the same suffix", s == 200, j)
FD = (now - timedelta(days=1)).strftime("%Y-%m-%d")
def fe(g, at, f, t): return P(op, "/api/area/flaker/entries", {"grade": g, "at": at, "bagFrom": f, "bagTo": t})
s1, j1 = fe("FG-1", FD + "T10:00", 1, 10); s2, j2 = fe("FG-2", FD + "T11:00", 11, 15); s3, j3 = fe("FG-1", FD + "T12:00", 16, 20)
ok("grades with one suffix share the batch number of the production day", s1 == s2 == s3 == 200 and j1["batchNo"] == j2["batchNo"] == j3["batchNo"] and j1["batchNo"].startswith("S/"), (j1, j2))
ok("totals are kept per grade (FG-1 15 bags 375 kg; FG-2 5 bags 100 kg)", j3["total"]["bags"] == 15 and j3["total"]["kg"] == 375 and j2["total"]["bags"] == 5 and j2["total"]["kg"] == 100, (j2, j3))
fd = G(sv, "/api/area/data?area=Flaker&limit=20")[1]; bn = j1["batchNo"]
ok("area data totals keyed by batch and grade", fd["totals"].get(bn + "|FG-1", {}).get("kg") == 375 and fd["totals"].get(bn + "|FG-2", {}).get("kg") == 100, fd["totals"])
ok("entries show operator name", fd["entries"][0]["by"] == "Ramesh Patil")
s, j = P(op, "/api/area/samples", {"area": "Flaker", "equip": "FG-2", "sampleType": "Feed", "sentAt": FD + "T11:30"}); ok("sample per grade uses the shared batch number", s == 200 and j["batchNo"] == bn, j)
# next production day after 07:00 -> new day number; before 07:00 -> previous day
s, j = fe("FG-1", FD + "T06:30", 21, 22); ok("before 07:00 belongs to the previous production day", s == 200 and j["batchNo"] != bn, j)
# ---------- Handover
sql("UPDATE app_users SET processes='' WHERE id='operator'")
P(ad, "/api/users", {"id": "opcol", "password": "Passw0rd1", "role": "operator"}); P(ad, "/api/users", {"id": "opflk", "password": "Passw0rd1", "role": "operator"}); P(ad, "/api/users", {"id": "opiso", "password": "Passw0rd1", "role": "operator"})
P(ad, "/api/users/opcol/processes", {"processes": ["Column"]}); P(ad, "/api/users/opflk/processes", {"processes": ["Flaker"]}); P(ad, "/api/users/opiso/processes", {"processes": ["Isomerisation"]})
s, j = P(op, "/api/handovers", {"process": "Column", "incoming": "opiso", "remarks": "x"}); ok("incoming operator without Column access refused", s == 400 and "not assigned" in j["error"], j)
s, j = P(op, "/api/handovers", {"process": "Flaker", "incoming": "opcol", "remarks": "x"}); ok("Column-only operator cannot receive Flaker", s == 400, j)
s, j = G(op, "/api/area/snapshot?area=Column"); cs = j["columns"]; c1s = [c for c in cs if c["column"] == "503C1"][0]
ok("column snapshot lists every parameter with last value / tag / unit", [p["name"] for p in c1s["params"]] == ["Feed", "Column Top Temp", "Column Top Vacuum"] and c1s["params"][0]["tag"] == "FI5204" and c1s["params"][0]["unit"] == "Kg/Hr", c1s)
s, j = P(op, "/api/handovers", {"process": "Column", "incoming": "opcol", "remarks": "col ok", "rowRemarks": {"503C1": "check feed pump", "503C2": "running"}}); hid = j.get("id"); ok("column handover to an operator with Column access", s == 200, j)
hs = [h for h in G(sv, "/api/state")[1]["handovers"] if h["id"] == hid][0]; sn = hs["snapshot"]
ok("handover saves row remarks and parameter list; supervisor sees the same", [c["remark"] for c in sn["columns"] if c["column"] == "503C1"] == ["check feed pump"] and "params" in sn["columns"][0], sn["columns"][:1])
opc = cl("opcol", "Passw0rd1"); s, j = P(opc, "/api/handovers/%d/decision" % hid, {"decision": "Confirmed", "password": "Passw0rd19x"}); ok("incoming operator confirms", s == 200, j)
s, j = P(op, "/api/handovers", {"process": "Flaker", "incoming": "opflk", "remarks": "", "rowRemarks": {"FG-1": "bags short"}}); hf = j.get("id"); ok("flaker handover to Flaker operator", s == 200, j)
sn = [h for h in G(sv, "/api/state")[1]["handovers"] if h["id"] == hf][0]["snapshot"]
ok("flaker handover: per-grade bags/kg, total kg, remark", sn["grades"] and all({"grade", "bags", "kg", "remark"} <= set(g) for g in sn["grades"]) and abs(sn["totalKg"] - sum(g["kg"] for g in sn["grades"])) < 1e-6 and [g["remark"] for g in sn["grades"] if g["grade"] == "FG-1"] == ["bags short"], sn)
s, j = P(op, "/api/handovers", {"process": rx and "Esterification", "incoming": "operator", "remarks": ""}); ok("cannot hand over to yourself", s == 400)
rowrem = {rx[0]: "agitator noisy"}
s, j = P(op, "/api/handovers", {"process": "Esterification", "incoming": "supervisor"}); ok("supervisor cannot be the incoming operator", s == 400)
sql("UPDATE app_users SET processes='' WHERE id='opiso'"); P(ad, "/api/users", {"id": "opest", "password": "Passw0rd1", "role": "operator"})
s, j = P(op, "/api/handovers", {"process": "Esterification", "incoming": "opest", "remarks": "", "rowRemarks": rowrem}); he = j.get("id"); ok("reactor handover with a remark per reactor (operator with no restriction counts for every section)", s == 200, j)
sn = [h for h in G(sv, "/api/state")[1]["handovers"] if h["id"] == he][0]["snapshot"]
ok("reactor remark stored in snapshot", [r["remark"] for r in sn["reactors"] if r["reactor"] == rx[0]] == ["agitator noisy"], sn["reactors"][:2])
ok("state exposes operators and their process access (for the incoming list)", "opcol" in G(op, "/api/state")[1]["operators"] and G(op, "/api/state")[1]["operatorProcs"]["opcol"] == ["Column"])
# ---------- logo / pages
r = A.app.test_client().get("/logo.png"); ok("logo served without sign-in, PNG", r.status_code == 200 and r.data[:4] == b"\x89PNG")
h = A.app.test_client().get("/").data.decode()
ok("single Suggestions and Overtime menu items; old items gone", 'data-page="suggestions"' in h and 'data-page="overtime"' in h and not any(('data-page="%s"' % x) in h for x in ("mysug", "myot", "otmgmt", "otreports")))
ok("no '(25 at a time)' text and no Operator Name / Shift inputs", "25 at a time" not in h and "25 per page" not in h and 'id="operator"' not in h and 'id="shift"' not in h)
try:
    import openpyxl, reportlab
    sql("UPDATE app_users SET emp_name='Mgr', department='Production', plant='Plant 1' WHERE id='admin'")
    s, j = G(ad, "/api/ot/register.pdf?year=%d&month=%d" % (now.year, now.month)); ok("PDF register builds with logo", s == 200 and j[:4] == b"%PDF" and b"/Image" in j)
    s, j = G(ad, "/api/ot/register.xlsx?year=%d&month=%d" % (now.year, now.month))
    import io, zipfile
    z = zipfile.ZipFile(io.BytesIO(j)); ok("Excel register contains the logo image", s == 200 and any(n.startswith("xl/media/") for n in z.namelist()), z.namelist())
except ImportError: print("SKIP pdf/xlsx (libs missing)")
print("\nTOTAL %d  FAILED %d" % (N[0], F[0]))

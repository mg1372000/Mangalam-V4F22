"""Disposable-database end-to-end BMR exercise for all four approved processes.

This is a test-only exercise. It creates synthetic batches and QC samples in the
fresh PostgreSQL database provisioned by p0-cloud-verify.yml. It never connects
to production and does not mutate source masters or historical fixtures.
"""
import os, sys, json
from datetime import timedelta

os.environ.update(
    DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest",
    DB_NAME=os.environ.get("TDB", "p0_bmr_full"),
    SECRET_KEY="ci-only-not-for-production",
)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
import pdefs

N, F = 0, 0
def ok(label, condition, detail=""):
    global N, F
    N += 1
    if not condition:
        F += 1
    print(("PASS " if condition else "FAIL ") + label +
          ((" | " + str(detail)[:500]) if detail and not condition else ""))

def login(uid, password):
    c = A.app.test_client()
    r = c.post("/api/login", json={"id": uid, "password": password})
    assert r.status_code == 200, (uid, r.status_code, r.json)
    if r.json["user"].get("mustChange"):
        new_password = password + ("A9x" if len(password) < 6 else "9x")
        changed = c.post("/api/change-password",
                         json={"old": password, "new": new_password})
        assert changed.status_code == 200, (uid, changed.json)
        r = c.post("/api/login", json={"id": uid, "password": new_password})
        assert r.status_code == 200 and not r.json["user"]["mustChange"], (uid, r.json)
        password = new_password
    return c, password

def call(c, method, path, body=None):
    r = getattr(c, method)(path, json=body if body is not None else {})
    try:
        payload = r.get_json()
    except Exception:
        payload = {"raw": r.get_data(as_text=True)[:300]}
    return r.status_code, payload

def must(c, method, path, body=None):
    status, payload = call(c, method, path, body)
    assert status == 200, (method, path, status, payload)
    return payload

def sample_components(process, names):
    out = {name: 0.0 for name in names}
    if process == "Esterification":
        for key, value in (("IBA", 60.0), ("Tricyclene", 20.0), ("Camphene", 20.0)):
            if key in out: out[key] = value
    elif process == "Isomerisation":
        vals = {"Low Boilers": 1, "Alpha Pinene": 0.5, "Tricyclene": 20,
                "Camphene": 60, "Beta Pinene": 3, "Carene": 3,
                "Dipentene": 3, "Terpinene": 3, "Terpinolene": 3, "Others": 3.5}
        out.update({k: v for k, v in vals.items() if k in out})
    elif process == "Saponification":
        vals = {"Xylene": 40, "Tricyclene / Camphene": 1, "Low Boilers": 1,
                "IFA": 1, "IBA": 0.6, "IFA-OL": 1, "IBO": 54,
                "Camphor": 0.4, "High Boilers": 1, "Others": 0}
        out.update({k: v for k, v in vals.items() if k in out})
    else:
        vals = {"Xylene": 30, "Tricyclene / Camphene": 1, "Low Boilers": 1,
                "IF-ol / IF-One": 1, "Camphor": 60, "IBO": 1.5,
                "BO": 1, "Others": 2.5, "High Boilers": 2}
        out.update({k: v for k, v in vals.items() if k in out})
    total = round(sum(out.values()), 3)
    if total < 100 and "Others" in out:
        out["Others"] = round(out["Others"] + 100 - total, 3)
    elif total < 100:
        last = next((k for k in reversed(list(out)) if k != "IBA"), list(out)[-1])
        out[last] = round(out[last] + 100 - total, 3)
    return out

def submit_sample(sender, qc, qcs, process, batch_no, cfg, serial, step=None, purpose="inprocess"):
    body = {"purpose": purpose, "remark": "SYNTHETIC BMR EXERCISE " + process}
    if step is not None:
        body["step"] = step
    sent = must(sender, "post", "/api/batches/%s/samples" % batch_no, body)
    sid = sent["id"]
    if step is not None:
        with A.db() as conn:
            row = conn.execute("SELECT sample_type,spec_snapshot FROM samples WHERE id=%s", (sid,)).fetchone()
        snap = row["spec_snapshot"] if row else {}
        ok("%s BMR step %d is linked to the exact QC sample type" % (process, step + 1),
           row is not None and snap.get("sampleStep") == step and row["sample_type"].startswith("Step %d —" % (step + 1)), row)
    ar = "TEST-AR-%s-%03d" % (pdefs.PROC_CODE[process], serial)
    must(qc, "post", "/api/samples/%d/receive" % sid, {"ar": ar})
    comps = sample_components(process, [x.strip() for x in cfg["qcComps"].split(",") if x.strip()])
    result = {"comps": comps, "remark": "Synthetic QC result"}
    if process == "Esterification":
        result["ratio"] = 1.4
    must(qc, "post", "/api/samples/%d/result" % sid, result)
    must(qcs, "post", "/api/samples/%d/decision" % sid,
         {"decision": "Approved", "comment": "Synthetic test approval",
          "password": "qcsuper1239x"})
    return sid, ar

def exercise_bmr(sender, qc, qcs, supervisor, process, batch_no, master, cfg, serial):
    data = master["data"]
    ok("%s master has editable phase sections" % process,
       bool(data.get("sections")) and len(data["sections"]) >= 3,
       data.get("sections"))
    ok("%s master has ordered process steps" % process,
       len(data.get("steps") or []) >= 10, len(data.get("steps") or []))

    # Record the equipment actually assigned to this synthetic batch.
    rx_group = next((g for g in data["equipment"]
                     if "reactor" in g["name"].lower()), None)
    assert rx_group, (process, data["equipment"])
    must(sender, "post", "/api/bmr/batch/%s/entry" % batch_no,
         {"op": "equipment", "selected": {rx_group["name"]: [must(sender, "get", "/api/batch-detail?no=" + batch_no)["batch"]["reactor"]]}})

    # Record an A.R./batch number for every BOM row before any linked step is signed.
    for idx, row in enumerate(data.get("bom") or [], 1):
        must(sender, "post", "/api/bmr/batch/%s/entry" % batch_no,
             {"op": "bomAr", "key": row["key"],
              "ar": "TEST-BOM-%s-%03d" % (pdefs.PROC_CODE[process], idx)})

    # Dehydrogenation requires the xylene source A.R. before step 4 is signed.
    if process == "Dehydrogenation":
        for key, value in (("xyAr", "TEST-XY-AR-001"), ("xylKg", "100"), ("xylAr", "TEST-XY-BATCH-001")):
            must(sender, "post", "/api/bmr/batch/%s/entry" % batch_no,
                 {"op": "dehSet", "key": key, "value": value})

    sample_no = 0
    for i, step in enumerate(data["steps"]):
        if step.get("ins"):
            continue
        for field in step.get("fields") or []:
            if field["type"] == "select":
                value = (field.get("options") or ["TEST"])[0]
            elif field["type"] == "number":
                lo, hi = field.get("min"), field.get("max")
                if lo is not None and hi is not None:
                    value = (float(lo) + float(hi)) / 2
                elif lo is not None:
                    value = float(lo)
                else:
                    value = 1
            else:
                value = "TEST-" + field["key"].upper()
            must(sender, "post", "/api/bmr/batch/%s/entry" % batch_no,
                 {"op": "stepVal", "index": i, "key": field["key"], "value": value})

        if step.get("kind") == "sample":
            sample_no += 1
            sid, ar = submit_sample(sender, qc, qcs, process, batch_no, cfg,
                                    serial * 100 + sample_no, step=i)
            ok("%s step %d sample sent, received, tested and approved" %
               (process, i + 1), sid > 0 and ar.startswith("TEST-AR-"))

        slots = data.get("stepSigns") or []
        for slot in slots:
            role = slot["role"]
            signer = sender if role == "operator" else supervisor if role == "supervisor" else qcs if role in ("qc", "qc_supervisor") else None
            if signer is None or (step.get("signMode") == "op" and role == "supervisor"):
                continue
            must(signer, "post", "/api/bmr/batch/%s/sign" % batch_no,
                 {"target": "step:%d:%s" % (i, slot["key"]),
                  "secret": "operator1239x" if role == "operator" else
                            "super1239x" if role == "supervisor" else "qcsuper1239x"})

    # Every configured BMR log table gets a real synthetic row and operator signature.
    for table in data.get("tables") or []:
        if table.get("kind") != "log":
            continue
        vals = []
        for col in table.get("columns") or []:
            label = col["label"].lower()
            if "date" in label: vals.append(A.now_ist().strftime("%d/%m/%Y"))
            elif "time" in label: vals.append(A.now_ist().strftime("%H:%M"))
            elif "batch" in label or "a.r." in label: vals.append("TEST-AR-%s-%03d" % (pdefs.PROC_CODE[process], serial))
            elif any(k in label for k in ("qty", "kg", "temp", "pressure", "hrs", "min")): vals.append("1")
            else: vals.append("TEST")
        out = must(sender, "post", "/api/bmr/batch/%s/entry" % batch_no,
                   {"op": "logAdd", "table": table["id"], "values": vals})
        rows = (out.get("extra") or {}).get("logs", {}).get(table["id"], [])
        if rows:
            must(sender, "post", "/api/bmr/batch/%s/sign" % batch_no,
                 {"target": "log:%s:0" % table["id"], "secret": "operator1239x"})
        ok("%s %s log row saved and signed" % (process, table["name"]), bool(rows))

    # Add a reasoned deviation and a breakdown entry when the approved master defines one.
    must(sender, "post", "/api/bmr/batch/%s/entry" % batch_no,
         {"op": "deviationAdd", "no": "TEST-DEV-%s-%03d" % (pdefs.PROC_CODE[process], serial),
          "desc": "Synthetic exercise: documented test deviation"})
    if data.get("breakdown"):
        must(sender, "post", "/api/bmr/batch/%s/entry" % batch_no,
             {"op": "breakdowns", "rows": [{"type": data["breakdown"][0],
              "start": A.now_ist().strftime("%Y-%m-%dT%H:%M"),
              "end": (A.now_ist() + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
              "remark": "Synthetic exercise"}]})
    result = must(sender, "get", "/api/bmr/batch/%s" % batch_no)
    saved = result["extra"]
    signed_steps = sum(1 for v in (saved.get("steps") or {}).values()
                       if any(v.get(s.get("key")) for s in data.get("stepSigns") or []))
    expected_steps = sum(1 for step in data["steps"] if not step.get("ins"))
    ok("%s every non-instruction BMR step is signed" % process, signed_steps == expected_steps, {"signed": signed_steps, "expected": expected_steps})
    ok("%s BMR deviation persisted" % process,
       any(x.get("no", "").startswith("TEST-DEV-") for x in saved.get("deviations") or []))

# Synthetic accounts and role fixtures in the disposable database only.
admin, APW = login("admin", "admin123")
operator, OPW = login("operator", "operator123")
supervisor, SPW = login("supervisor", "super123")
qc, QPW = login("qc", "qc123")
qcs, QSPW = login("qcsupervisor", "qcsuper123")
status, roster = call(admin, "post", "/api/roster/prod", {"users": ["operator"]})
assert status == 200, roster
status, roster = call(admin, "post", "/api/roster/qc", {"users": ["qc"]})
assert status == 200, roster

# Give every process a TEST-only prefix in this throwaway database.
prefixes = {"Esterification": "TEST-EST", "Isomerisation": "TEST-ISO",
            "Saponification": "TEST-SAP", "Dehydrogenation": "TEST-DEH"}
for process, prefix in prefixes.items():
    status, payload = call(admin, "put", "/api/config",
        {"process": process, "cfg": {"prefix": prefix}, "reason": "Disposable full BMR test"})
    assert status == 200, (process, status, payload)

now = A.now_ist()
start = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
masters = must(operator, "get", "/api/bmr/masters")["masters"]
cfgs = must(operator, "get", "/api/state")["cfgs"]

# Process-specific synthetic batch input data. Saponification is created before
# Dehydrogenation because it supplies the latter's traceable source material.
payloads = {
 "Esterification": {"reactor": "R-401H", "operator": "operator", "shift": "A",
   "freshAA": 2000, "freshPurity": 99, "recAA": 4000, "recTC": 30,
   "camphene": 5000, "camPurity": 97, "catalyst": "Tulsion T66", "catQty": 70,
   "checklistDone": True, "startAt": start},
 "Isomerisation": {"reactor": "R-301F", "operator": "operator", "shift": "A",
   "startAt": start, "checklistDone": True,
   "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12,
           "tio2SpentCharge": 18, "feedPct": 95}},
 "Saponification": {"reactor": "R-501H", "operator": "operator", "shift": "A",
   "startAt": start, "checklistDone": True,
   "inp": {"iba": 7000, "lye": 3150, "freshXylene": 3300, "iboML": 1000,
           "purWater": 3000, "procWater": 4000, "feedPct": 98}},
}

def start_batch(process, body, source=None):
    draft = must(operator, "post", "/api/drafts",
                 {"payload": body, "process": process})
    start_body = {"version": draft.get("version")} if draft.get("version") is not None else {}
    started = must(operator, "post", "/api/drafts/%d/start" % draft["id"], start_body)
    return started["batch"]["no"]

batch_numbers = {}
# Esterification special form (the legacy route defaults to Esterification).
d = must(operator, "post", "/api/drafts", {"payload": payloads["Esterification"]})
batch_numbers["Esterification"] = must(operator, "post", "/api/drafts/%d/start" % d["id"])["batch"]["no"]
for process in ("Isomerisation", "Saponification"):
    batch_numbers[process] = start_batch(process, payloads[process])

# Complete the Saponification BMR before using its material as a Dehydrogenation source.
for process in ("Esterification", "Isomerisation", "Saponification"):
    no = batch_numbers[process]
    detail = must(operator, "get", "/api/bmr/batch/" + no)
    master = detail["master"]
    exercise_bmr(operator, qc, qcs, supervisor, process, no, master,
                 cfgs[process], list(prefixes).index(process) + 1)

    # A final QC sample is separate from in-process BMR sample steps and is used
    # by the yield / verification gates.
    submit_sample(operator, qc, qcs, process, no, cfgs[process],
                  900 + list(prefixes).index(process), purpose="final")

    # Set process completion quantities and receiving tanks in the disposable DB.
    body = dict(payloads[process])
    body.update({"no": no, "reactionStart": start,
                 "reactionEnd": A.now_ist().strftime("%Y-%m-%dT%H:%M"),
                 "finalQty": {"Esterification": 5200, "Isomerisation": 9000,
                              "Saponification": 10000}[process]})
    if process == "Esterification": body["tank"] = "T-401F"
    elif process == "Isomerisation": body["tank"] = "T-310F"
    status, saved = call(operator, "post", "/api/batches", body)
    assert status == 200, (process, status, saved)
    must(operator, "post", "/api/batches/%s/readings" % no,
         ({"temp": 45} if process == "Esterification" else
          {"temp": 140, "p2": 540} if process == "Isomerisation" else
          {"temp": 160, "p2": 3.8}))
    must(supervisor, "post", "/api/batches/%s/action" % no,
         {"action": "hold", "reason": "Synthetic exercise hold"})
    must(operator, "post", "/api/batches/%s/action" % no, {"action": "resume"})
    must(operator, "post", "/api/batches/%s/action" % no, {"action": "complete"})
    verified = must(supervisor, "post", "/api/batches/%s/action" % no,
                     {"action": "verify", "password": "super1239x",
                      "reason": "Synthetic BMR verification"})
    ok("%s batch reaches Verified" % process, verified["batch"]["status"] == "Verified")
    batch_detail = must(operator, "get", "/api/batch-detail?no=" + no)["batch"]
    ok("%s yield is recorded when data supports the process formula" % process,
       batch_detail.get("yield") is not None, batch_detail.get("yield"))

# Dehydrogenation consumes synthetic, QC-approved Saponification material.
sap_no = batch_numbers["Saponification"]
deh_body = {"reactor": "R-601G", "operator": "operator", "shift": "A",
            "startAt": start, "checklistDone": True,
            "sources": [{"src": sap_no, "kg": 9000}],
            "inp": {"cuoFresh": 60, "freshXylene": 500}}
d = must(operator, "post", "/api/drafts",
         {"payload": deh_body, "process": "Dehydrogenation"})
batch_numbers["Dehydrogenation"] = must(operator, "post",
    "/api/drafts/%d/start" % d["id"])["batch"]["no"]
process = "Dehydrogenation"
no = batch_numbers[process]
detail = must(operator, "get", "/api/bmr/batch/" + no)
exercise_bmr(operator, qc, qcs, supervisor, process, no, detail["master"],
             cfgs[process], 4)
submit_sample(operator, qc, qcs, process, no, cfgs[process], 904, purpose="final")
body = dict(deh_body)
body.update({"no": no, "reactionStart": start,
             "reactionEnd": A.now_ist().strftime("%Y-%m-%dT%H:%M"),
             "finalQty": 8500, "tank": "T-602F"})
status, saved = call(operator, "post", "/api/batches", body)
assert status == 200, ("Dehydrogenation", status, saved)
must(operator, "post", "/api/batches/%s/readings" % no,
     {"temp": 192, "p2": 0.3})
must(operator, "post", "/api/batches/%s/action" % no, {"action": "complete"})
verified = must(supervisor, "post", "/api/batches/%s/action" % no,
                {"action": "verify", "password": "super1239x",
                 "reason": "Synthetic BMR verification"})
ok("Dehydrogenation batch reaches Verified",
   verified["batch"]["status"] == "Verified")
detail = must(operator, "get", "/api/batch-detail?no=" + no)["batch"]
ok("Dehydrogenation yield is recorded when data supports the process formula",
   detail.get("yield") is not None, detail.get("yield"))

# Manager and QA accounts are created only in this disposable database so
# their dashboards can be checked. They are not used to bypass signer policy.
must(admin, "post", "/api/users", {"id": "testmanager", "password": "Passw0rd1",
     "role": "manager", "name": "Synthetic Manager", "empNo": "TEST-MGR"})
must(admin, "post", "/api/users", {"id": "testqa", "password": "Passw0rd1",
     "role": "qa", "name": "Synthetic QA", "empNo": "TEST-QA"})
manager, _ = login("testmanager", "Passw0rd1")
qa, _ = login("testqa", "Passw0rd1")

# Dashboard/API state is checked under all seven operational roles, without
# granting permissions or using Admin to impersonate a GMP signer.
for label, client in (("Admin", admin), ("Operator", operator),
                      ("Supervisor", supervisor), ("Manager", manager),
                      ("QC", qc), ("QC Supervisor", qcs), ("QA", qa)):
    state = must(client, "get", "/api/state")
    ok("%s dashboard state loads" % label, isinstance(state.get("batches"), list)
       and isinstance(state.get("alerts"), list))
    for process, no in batch_numbers.items():
        visible = any(x.get("no") == no for x in state.get("batches") or [])
        # Role/process assignment can filter batch summaries; the detailed API
        # is the authoritative per-batch visibility check for assigned roles.
        if label in ("Operator", "Supervisor"):
            ok("%s dashboard includes %s synthetic batch" % (label, process), visible)

# Manager/QA final BMR sign-off is deliberately not impersonated here.
# Existing CI evidence identifies a shared core.py signer-eligibility blocker;
# leave these GMP signature slots unsigned pending security-owner coordination.
print("BLOCKED: Manager/QA final BMR sign-off requires coordinated signer-policy review.")
print("SYNTHETIC BATCHES " + json.dumps(batch_numbers, sort_keys=True))
print("BMR FULL EXERCISE TOTAL %d FAILED %d" % (N, F))
sys.exit(1 if F else 0)

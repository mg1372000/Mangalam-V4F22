import os, sys
from datetime import timedelta

os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest",
                  DB_NAME=os.environ.get("TDB", "unified_samples"), SECRET_KEY="test-only")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A

checks = [0, 0]
def ok(label, condition, detail=""):
    checks[0] += 1
    checks[1] += 0 if condition else 1
    print(("PASS " if condition else "FAIL ") + label + ((" | " + str(detail)[:250]) if not condition else ""))

def call(c, path, body=None, method="post"):
    r = getattr(c, method)(path, json=body if body is not None else {})
    return r.status_code, r.json

def login(uid, pw):
    c = A.app.test_client()
    r = c.post("/api/login", json={"id": uid, "password": pw})
    assert r.status_code == 200, r.json
    current = pw
    if r.json["user"]["mustChange"]:
        current = pw + ("A9x" if len(pw) < 6 else "9x")
        changed = c.post("/api/change-password", json={"old": pw, "new": current})
        assert changed.status_code == 200, changed.json
        r = c.post("/api/login", json={"id": uid, "password": current})
        assert r.status_code == 200 and not r.json["user"]["mustChange"], r.json
    return c, current

admin, admin_pw = login("admin", "admin123")
operator, operator_pw = login("operator", "operator123")
qc, qc_pw = login("qc", "qc123")
qcs, qcs_pw = login("qcsupervisor", "qcsuper123")
now = A.now_ist()
start = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")

# Create a disposable, active Isomerisation batch to verify BMR-derived sample types.
status, draft = call(operator, "/api/drafts", {
    "process": "Isomerisation",
    "payload": {"reactor": "R-301F", "operator": "operator", "shift": "A",
                "startAt": start, "checklistDone": True,
                "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12,
                        "tio2SpentCharge": 18, "feedPct": 95}}
})
ok("reactor test batch draft created", status == 200 and bool(draft.get("id")), (status, draft))
if status == 200 and draft.get("id"):
    status, started = call(operator, "/api/drafts/%s/start" % draft["id"])
    batch_no = started.get("batch", {}).get("no", "")
    ok("reactor test batch started", status == 200 and bool(batch_no), (status, started))
    if batch_no:
        status, opts = call(operator, "/api/samples/options?source=Reactor&batchNo=" + batch_no, method="get")
        sample_types = opts.get("sampleTypes") or []
        ok("reactor sample types are derived from BMR sampling steps", status == 200 and bool(sample_types), sample_types)
        if sample_types:
            choice = sample_types[0]
            status, sent = call(operator, "/api/batches/" + batch_no + "/samples",
                                {"sentAt": A.out_iso(now), "step": choice["step"]})
            ok("reactor sample accepts a valid BMR sampling step", status == 200, sent)
            if status == 200:
                row = None
                with A.db() as conn:
                    row = conn.execute("SELECT sample_type, sample_source, spec_snapshot FROM samples WHERE id=%s", (sent["id"],)).fetchone()
                 ok("reactor sample type and source are stored", row and row["sample_type"] == choice["label"] and row["sample_source"] == "Reactor" and row["spec_snapshot"].get("sampleStep") == choice["step"], row)
                reactor_sample_id = sent["id"]

# Area-page Send Sample must require the source-specific sample type as well.
for area, body in (
    ("Column", {"area": "Column", "equip": "UT-NOT-USED", "sentAt": A.out_iso(now)}),
    ("Flaker", {"area": "Flaker", "equip": "UT-NOT-USED", "sentAt": A.out_iso(now)}),
):
    status, result = call(admin, "/api/area/samples", body)
    ok("%s area-page sample rejects a missing sample type" % area,
       status == 400 and "sample type" in str(result).lower(), (status, result))
status, result = call(admin, "/api/area/samples", {
    "area": "Column", "equip": "UT-NOT-USED", "sampleType": "Unknown",
    "sentAt": A.out_iso(now)
})
ok("Column area-page sample rejects unsupported sample types",
   status == 400 and "Top, Feed, Reflux or Bottom" in str(result), (status, result))

# Create Material + Tank through Master Lists, then send a Tank sample with a frozen QC selection.
mat_name = "UT-Sample-Material"
tank_name = "UT-Sample-Tank"
status, result = call(admin, "/api/masterlists/material", {"name": mat_name, "density": "0.87"})
ok("Master Material accepts density in kg/L", status == 200, result)
status, result = call(admin, "/api/masterlists/equip", {
    "name": tank_name, "equipment_id": "UT-SAMPLE-TANK-01", "equipment_type": "Tank",
    "moc": "SS316", "material_name": mat_name, "capacity_l": "1200",
    "last_calibration_date": "2026-12-01", "next_calibration_due": "2027-12-01"
})
ok("Master Tank links its material and calibration dates", status == 200, result)
status, master = call(admin, "/api/masterlists", method="get")
qc_components = [x for x in master.get("qc", []) if x.get("active")]
component = next((x["name"] for x in qc_components if x["name"].lower().startswith("others")), qc_components[0]["name"] if qc_components else "")
status, options = call(operator, "/api/samples/options?source=Tank", method="get")
tank_option = next((x for x in options.get("tanks", []) if x["id"] == "UT-SAMPLE-TANK-01"), None)
ok("Tank options expose the selected equipment and linked product", status == 200 and tank_option and tank_option["product"] == mat_name, tank_option)
if component and tank_option:
    status, sent = call(operator, "/api/samples/send", {
        "source": "Tank", "equipmentId": "UT-SAMPLE-TANK-01", "sampleType": "Tank grab",
        "components": [component], "extraTests": [], "sentAt": A.out_iso(now)
    })
    ok("Tank sample sends without a batch number", status == 200, sent)
    tank_id = sent.get("id") if status == 200 else None
    if status == 200:
        with A.db() as conn:
            row = conn.execute("SELECT batch_no, sample_source, sample_type, product_name, spec_snapshot FROM samples WHERE id=%s",
                               (sent["id"],)).fetchone()
        ok("Tank sample stores no batch, linked product and immutable tests",
           row and row["batch_no"] is None and row["sample_source"] == "Tank" and
           row["sample_type"] == "Tank grab" and row["product_name"] == mat_name and
           row["spec_snapshot"]["names"] == [component], row)
        ar = "UT/TANK/" + str(sent["id"])
        status, received = call(qc, "/api/samples/%s/receive" % sent["id"], {"ar": ar, "receivedAt": A.out_iso(now)})
        ok("QC can receive Tank sample and assign A.R. number", status == 200, received)
        status, result = call(qc, "/api/samples/%s/result" % sent["id"], {"comps": {component: 100}, "extra": {}, "remark": "test"})
        ok("QC can enter Tank sample result using send-time component list", status == 200, result)
        status, decision = call(qcs, "/api/samples/%s/decision" % sent["id"],
                                {"decision": "Approved", "comment": "Test approval", "password": qcs_pw})
        ok("QC Supervisor can approve Tank sample through normal workflow", status == 200, decision)

# Other samples keep the manually entered batch number and sample type, but are not linked to a BMR batch.
if component:
    status, sent = call(operator, "/api/samples/send", {
        "source": "Other", "batchNo": "LAB-OTHER-001", "sampleType": "External lab",
        "components": [component], "extraTests": [], "sentAt": A.out_iso(now)
    })
    ok("Other sample keeps manually entered batch and sample type", status == 200, sent)
    other_id = sent.get("id") if status == 200 else None
    if status == 200:
        with A.db() as conn:
            row = conn.execute("SELECT batch_no, sample_source, sample_type FROM samples WHERE id=%s", (sent["id"],)).fetchone()
        ok("Other sample is stored as Other, not as a process batch",
           row and row["batch_no"] == "LAB-OTHER-001" and row["sample_source"] == "Other" and row["sample_type"] == "External lab", row)


# QC permissions: production and QC operator roles cannot make supervisor decisions or bulk approvals.
status, denied = call(qc, "/api/samples/approve-all", {"process": "Isomerisation", "password": qc_pw})
ok("QC Operator cannot invoke bulk approval", status == 403, (status, denied))

# Other-source sample must complete receipt, result, rejection, retest, approval and history.
if component and 'sent' in locals() and sent.get("id"):
    other_id = sent["id"]
    status, received = call(qc, "/api/samples/%s/receive" % other_id,
                            {"ar": "UT/OTHER/" + str(other_id), "receivedAt": A.out_iso(now)})
    ok("QC can receive Other sample", status == 200, received)
    status, result = call(qc, "/api/samples/%s/result" % other_id,
                          {"comps": {component: 100}, "extra": {}, "remark": "Other-source QC test"})
    ok("QC can enter Other sample result", status == 200, result)
    status, denied = call(qc, "/api/samples/%s/decision" % other_id,
                          {"decision": "Rejected", "comment": "QC role must not decide", "password": qc_pw})
    ok("QC Operator cannot approve or reject a result", status == 403, (status, denied))
    status, rejected = call(qcs, "/api/samples/%s/decision" % other_id,
                            {"decision": "Rejected", "comment": "Retest required", "password": qcs_pw})
    ok("QC Supervisor can reject Other sample with a reason", status == 200, rejected)
    status, result = call(qc, "/api/samples/%s/result" % other_id,
                          {"comps": {component: 100}, "extra": {}, "remark": "Retest result"})
    ok("QC can re-enter a rejected Other sample result", status == 200, result)
    status, approved = call(qcs, "/api/samples/%s/decision" % other_id,
                            {"decision": "Approved", "comment": "Retest accepted", "password": qcs_pw})
    ok("QC Supervisor can approve the retested Other sample", status == 200, approved)
    status, history = call(qc, "/api/samples/%s/history" % other_id, method="get")
    actions = [x["action"] for x in history.get("history", [])]
    ok("Other sample history preserves receipt, result, rejection and approval",
       status == 200 and all(x in actions for x in ("RECEIVED", "RESULT ENTERED", "REJECTED", "APPROVED")), actions)

# Column samples must be visible in central QC, and their Admin-defined limits must stay frozen after send.
if component:
    col_name = "UT-QC-Column"
    status, saved = call(admin, "/api/area/columns", {
        "name": col_name, "product": "QC Test Product", "prefix": "UTQC",
        "comps": [{"n": component, "min": 10, "max": 90}], "params": [], "active": True
    })
    ok("Admin can define Column QC component limits", status == 200, saved)
    if status == 200:
        status, started_col = call(admin, "/api/area/column/batches", {
            "equip": col_name, "product": "QC Test Product",
            "startAt": A.out_iso(now - timedelta(hours=1))
        })
        col_batch = (started_col.get("batch") or {}).get("no")
        ok("Column QC test batch started", status == 200 and bool(col_batch), started_col)
        if col_batch:
            status, col_sent = call(admin, "/api/area/samples", {
                "area": "Column", "equip": col_name, "sampleType": "Top",
                "process": "Recovery", "sentAt": A.out_iso(now)
            })
            ok("Column sample sent with Admin-defined QC limits", status == 200, col_sent)
            if status == 200:
                col_id = col_sent["id"]
                with A.db() as conn:
                    frozen = conn.execute("SELECT spec_snapshot FROM samples WHERE id=%s", (col_id,)).fetchone()
                frozen_max = (((frozen or {}).get("spec_snapshot") or {}).get("limits") or {}).get(component, {}).get("max")
                ok("Column sample freezes Admin-defined maximum limit", frozen_max is not None and float(frozen_max) == 90, frozen_max)
                # Changing the master after send must not alter this sample's applicable limit.
                status, changed = call(admin, "/api/area/columns", {
                    "name": col_name, "product": "QC Test Product", "prefix": "UTQC",
                    "comps": [{"n": component, "min": 10, "max": 100}], "params": [], "active": True
                })
                ok("Admin Column master can be updated without rewriting sent sample", status == 200, changed)
                status, received = call(qc, "/api/samples/%s/receive" % col_id,
                                        {"ar": "UT/COL/" + str(col_id), "receivedAt": A.out_iso(now)})
                ok("QC can receive Column sample in central QC workflow", status == 200, received)
                status, result = call(qc, "/api/samples/%s/result" % col_id,
                                      {"comps": {component: 100}, "extra": {}, "remark": "Frozen limit test"})
                ok("Column result uses frozen send-time maximum, not changed master",
                   status == 200 and result.get("meets") is False, (status, result))
                status, rejected = call(qcs, "/api/samples/%s/decision" % col_id,
                                        {"decision": "Rejected", "comment": "Outside frozen limit", "password": qcs_pw})
                ok("QC Supervisor can reject out-of-limit Column result", status == 200, rejected)
                status, listed = call(qc, "/api/samples?process=Isomerisation&q=UTQC", method="get")
                listed_ids = [x["id"] for x in listed.get("rows", [])]
                ok("Column sample appears in central QC history across process filters",
                   status == 200 and col_id in listed_ids, listed_ids)

# Dashboard state must carry all sample origins and lifecycle states to the QC work queue.
status, state = call(qc, "/api/state", method="get")
state_ids = {x["id"] for x in state.get("samples", [])}
required_ids = {x for x in (locals().get("reactor_sample_id"), locals().get("tank_id"),
                            locals().get("other_id"), locals().get("col_id")) if x}
ok("Dashboard state includes Reactor, Tank, Other and Column samples for QC tracking",
   status == 200 and required_ids.issubset(state_ids), sorted(required_ids - state_ids))

print("TOTAL", checks[0], "FAIL", checks[1])
sys.exit(1 if checks[1] else 0)

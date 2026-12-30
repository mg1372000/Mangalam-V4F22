"""Disposable PostgreSQL regression for the bugs and security risks fixed on version_p-0 (30 Dec)."""
import os, sys
from datetime import timedelta

os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest",
                  DB_NAME=os.environ.get("TDB", "p0_merge_fixes"), SECRET_KEY="test-only")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A

N = [0, 0]
def ok(label, cond, detail=""):
    N[0] += 1; N[1] += 0 if cond else 1
    print(("PASS " if cond else "FAIL ") + label + ((" | " + str(detail)[:300]) if not cond else ""))

def call(c, path, body=None, method="post"):
    r = getattr(c, method)(path, json=body if body is not None else {})
    return r.status_code, (r.get_json(silent=True) or {})

def login(uid, pw):
    c = A.app.test_client(); r = c.post("/api/login", json={"id": uid, "password": pw})
    assert r.status_code == 200, r.json
    if r.json["user"]["mustChange"]:
        new = pw + ("A9x" if len(pw) < 6 else "9x")
        assert c.post("/api/change-password", json={"old": pw, "new": new}).status_code == 200
        assert c.post("/api/login", json={"id": uid, "password": new}).status_code == 200
    return c

def one(q, p=()):
    with A.db() as conn:
        return conn.execute(q, p).fetchone()

admin, op = login("admin", "admin123"), login("operator", "operator123")
qc = login("qc", "qc123")
now = A.out_iso(A.now_ist())

# Equipment master: editing an existing item used to answer "Not found."
call(admin, "/api/masterlists/material", {"name": "MF-Material", "density": "0.9"})
s, j = call(admin, "/api/masterlists/equip", {"name": "MF-Tank", "equipment_id": "MF-TK1", "equipment_type": "Tank",
                                              "tag": "MF-TK1", "area": "Isomerisation", "material_name": "MF-Material"})
ok("tank added", s == 200, j)
s, j = call(admin, "/api/masterlists/equip/MF-Tank", {"name": "MF-Tank B", "equipment_id": "MF-TK1", "equipment_type": "Tank",
            "tag": "MF-TK1", "area": "Isomerisation", "material_name": "MF-Material", "reason": "rename"}, "put")
ok("equipment with an ID and material can be edited", s == 200, (s, j))

# Tank sample with QC limits used to fail with a server error
s, j = call(admin, "/api/masterlists/qc", {"name": "MF-Purity", "unit": "%", "lo": "90", "hi": "99"})
ok("component with limits added", s == 200, j)
call(admin, "/api/masterlists/test", {"name": "MF-SAT", "unit": "%", "lo": "1", "hi": "5"})
s, sent = call(op, "/api/samples/send", {"source": "Tank", "equipmentId": "MF-TK1", "sampleType": "Stock",
                                         "components": ["MF-Purity"], "extraTests": ["MF-SAT"], "sentAt": now})
ok("Tank sample with limits can be sent", s == 200, (s, sent))
tank_id = sent.get("id")

# Out-of-limit alert of a Tank sample is closed after the decision
qcs = login("qcsupervisor", "qcsuper123")
call(qc, "/api/samples/%s/receive" % tank_id, {"ar": "MF/0001"})
s, j = call(qc, "/api/samples/%s/result" % tank_id, {"comps": {"MF-Purity": "50"}, "extra": {"MF-SAT": "3"}, "totalReason": "test"})
ok("Tank result saved as out of limits", s == 200 and j.get("meets") is False, (s, j))
ok("extra test value is stored", one("SELECT extra FROM samples WHERE id=%s", (tank_id,))["extra"].get("MF-SAT") == 3, "")
s, j = call(qcs, "/api/samples/%s/decision" % tank_id, {"decision": "Rejected", "comment": "retest", "password": "qcsuper1239x"})
ok("Tank sample rejected", s == 200, (s, j))
ok("its out-of-limit alert is closed", not one("SELECT 1 AS x FROM alerts WHERE kind='qc_oos' AND ref_id=%s AND status='Open'", (tank_id,)), "")

# A batch, then an 'Other' sample that reuses its number must not become the batch's sample
s, d = call(op, "/api/drafts", {"process": "Isomerisation", "payload": {"reactor": "R-301F", "operator": "operator", "shift": "A",
            "startAt": (A.now_ist() - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M"), "checklistDone": True,
            "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}})
s, st = call(op, "/api/drafts/%s/start" % d.get("id"))
no = (st.get("batch") or {}).get("no", "")
ok("batch started", bool(no), (s, st))
s, j = call(op, "/api/samples/send", {"source": "Other", "batchNo": no, "sampleType": "Washing", "components": ["MF-Purity"], "sentAt": now})
ok("Other sample with a batch number is accepted", s == 200, (s, j))
with A.db() as conn:
    cur = conn.cursor()
    ok("Other sample is not the batch's last QC sample",
       not cur.execute("SELECT 1 FROM samples WHERE batch_no=%s AND area=''", (no,)).fetchone(), "")
s, j = call(op, "/api/batch-detail?no=" + no, method="get")
ok("Other sample is not listed inside the batch", s == 200 and not j.get("samples"), (s, j.get("samples")))

# Column log sheet sample must reach QC as a Column sample
s, j = call(op, "/api/clog/sample", {"column": "501C1", "date": A.now_ist().date().isoformat()})
ok("column log sample sent", s == 200, (s, j))
row = one("SELECT sample_source FROM samples WHERE id=%s", (j.get("id"),))
ok("column log sample is stored with source Column", row and row["sample_source"] == "Column", row)
s, h = call(qc, "/api/samples?limit=20", method="get")
ok("column log sample is in QC history", any(x["id"] == j.get("id") for x in h.get("rows", [])), "")

# Operator limited to one process sees no Column/Flaker samples and cannot send one
call(admin, "/api/users/operator/processes", {"processes": ["Isomerisation"]})
s, h = call(op, "/api/samples?limit=20", method="get")
ok("restricted operator does not see Column samples", s == 200 and not any(x.get("area") == "Column" for x in h.get("rows", [])), (s, h))
s, j2 = call(op, "/api/clog/sample", {"column": "501C1", "date": A.now_ist().date().isoformat()})
ok("restricted operator cannot send a Column log sample", s == 403, (s, j2))
call(admin, "/api/users/operator/processes", {"processes": []})

# Batch number correction: characters that could run script in a page are refused
call(admin, "/api/batch-number-edit-setting", {"enabled": True, "reason": "test"}, "put")
for bad in ("x');alert(1);//", "<b>1</b>", 'a"b', "a\\b"):
    s, j = call(op, "/api/batches/" + no + "/number", {"newBatchNo": bad, "reason": "test", "secret": "operator1239x"})
    ok("unsafe batch number refused: %r" % bad, s == 400 and "valid new batch number" in j.get("error", ""), (s, j))
s, j = call(op, "/api/batches/" + no + "/number", {"newBatchNo": no + "-A", "reason": "test", "secret": "operator1239x"})
ok("normal corrected batch number accepted", s == 200, (s, j))
for closed in ("Released", "Cancelled"):
    with A.db() as conn:
        conn.execute("UPDATE batches SET status=%s WHERE batch_no=%s", (closed, no + "-A"))
    s, j = call(op, "/api/batches/" + no + "-A/number", {"newBatchNo": no + "-B", "reason": "test", "secret": "operator1239x"})
    ok("%s batch number is locked" % closed, s == 409 and "locked" in j.get("error", ""), (s, j))

print("TOTAL", N[0], "FAIL", N[1])
raise SystemExit(1 if N[1] else 0)

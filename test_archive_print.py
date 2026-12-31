"""The archived BMR must print from the same data as the live BMR (needs ARCHIVE_DATABASE_URL)."""
import os, sys
from datetime import timedelta

os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest",
                  DB_NAME=os.environ.get("TDB", "p0_archive_print"), SECRET_KEY="test-only")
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

s, d = call(op, "/api/drafts", {"process": "Isomerisation", "payload": {"reactor": "R-301F", "operator": "operator", "shift": "A",
        "startAt": (A.now_ist() - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M"), "checklistDone": True,
        "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}})
s, st = call(op, "/api/drafts/%s/start" % d.get("id"))
no = (st.get("batch") or {}).get("no", "")
ok("batch started", bool(no), (s, st))
call(op, "/api/batches/%s/readings" % no, {"temp": 150, "at": now})
call(op, "/api/bmr/batch/%s/entry" % no, {"op": "stepVal", "index": 0, "key": "x", "value": "1"})
s, sent = call(op, "/api/batches/%s/samples" % no, {"sentAt": now, "remark": "archive check"})
with A.db() as conn:
    conn.execute("UPDATE batches SET status='Released', release_decision='Released', release_by='qa', release_at=now() WHERE batch_no=%s", (no,))
s, live_bmr = call(admin, "/api/bmr/batch/" + no, method="get")
s, state = call(admin, "/api/state", method="get")
live = next(b for b in state["batches"] if b["no"] == no)
if live.get("light"):
    s, det = call(admin, "/api/batch-detail?no=" + no, method="get"); live = det["batch"]
s, det = call(admin, "/api/batch-detail?no=" + no, method="get")
s, j = call(admin, "/api/archive/%s/transfer" % no)
ok("batch archived", s == 200, (s, j))
s, p = call(admin, "/api/archive/%s/print" % no, method="get")
ok("archive print data returned", s == 200, (s, p))
diff = {k: (live.get(k), p["batch"].get(k)) for k in live if k not in ("light", "transferred") and live.get(k) != p["batch"].get(k)}
ok("archived batch fields equal the live ones", not diff, diff)
ok("archived BMR master and entries equal the live ones",
   p["bmr"]["master"] == live_bmr["master"] and p["bmr"]["extra"] == live_bmr["extra"],
   [k for k in live_bmr["master"] if p["bmr"]["master"].get(k) != live_bmr["master"][k]])
ok("archived samples equal the live ones", p["samples"] == det["samples"], (p["samples"], det["samples"]))
call(admin, "/api/users/operator/processes", {"processes": ["Esterification"]})
s, j = call(op, "/api/archive/%s/print" % no, method="get")
ok("operator of another process cannot print it", s == 403, (s, j))

print("TOTAL", N[0], "FAIL", N[1])
raise SystemExit(1 if N[1] else 0)

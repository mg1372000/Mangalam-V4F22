"""Upgrade test: the previous build (/tmp/out/v3s6 = Phase 2) creates Column / Flaker / reactor data, then THIS build starts on the same database."""
import os, sys, subprocess
from datetime import datetime, timedelta
DB = "upgp3"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
N = [0]; F = [0]
def ok(t, c, i=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(i)[:250]) if (i and not c) else ""))
import glob
_ALL = "/tmp/_schema_all.sql"
open(_ALL, "w").write("\n".join(open(f, encoding="utf-8").read() for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema", "*.sql")))))
D = (datetime.now() - timedelta(days=4)).strftime("%Y-%m-%d"); YMD = (datetime.now() - timedelta(days=4)).strftime("%y%m%d")
if len(sys.argv) > 1 and sys.argv[1] == "old":
    os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=DB)
    sys.path.insert(0, "/tmp/out/v3s6"); import app as A
    def cl(u, p):
        c = A.app.test_client(); c.post("/api/login", json={"id": u, "password": p}); c.post("/api/change-password", json={"old": p, "new": p + "9x"}); return c
    ad, op = cl("admin", "admin123"), cl("operator", "operator123")
    est = {"reactor": "R-401H", "operator": "operator", "shift": "A", "freshAA": 2000, "freshPurity": 99, "recAA": 4000, "recTC": 30, "camphene": 5000, "camPurity": 97, "catalyst": "T66", "catQty": 100, "checklistDone": True, "startAt": D + "T07:00"}
    d = op.post("/api/drafts", json={"payload": est}).json["id"]; no = op.post("/api/drafts/%d/start" % d, json={}).json["batch"]["no"]
    ad.post("/api/area/columns", json={"name": "C-1", "comps": [{"n": "Camphene", "min": 90}], "tempMin": 100, "tempMax": 150, "pMin": 10, "pMax": 50, "intervalMin": 60})
    ad.post("/api/area/grades", json={"name": "Grade A", "suffix": "A", "kgBag": 25, "sampleHours": 4})
    ad.post("/api/area/settings", json={"monthCodes": {str(i): "ABCDEFGHIJKL"[i - 1] for i in range(1, 13)}, "defComps": [{"n": "Purity"}]})
    r1 = op.post("/api/area/column/readings", json={"equip": "C-1", "at": D + "T08:00", "temp": 120, "pressure": 20}).json
    r2 = op.post("/api/area/column/readings", json={"equip": "C-1", "at": D + "T09:00", "temp": 125, "pressure": 22, "note": "old note"}).json
    e = op.post("/api/area/flaker/entries", json={"grade": "Grade A", "at": D + "T10:00", "bagFrom": 1, "bagTo": 10}).json
    s = op.post("/api/area/samples", json={"area": "Column", "equip": "C-1", "sentAt": D + "T10:30", "remark": "old sample"}).json
    print("OLD DATA", no, r1.get("batchNo"), e.get("batchNo"), s.get("batchNo")); sys.exit(0)
subprocess.run("/usr/lib/postgresql/16/bin/psql -h /tmp -p 5433 -U pgtest -d postgres -qc 'drop database if exists %s' -c 'create database %s'" % (DB, DB), shell=True, check=True)
o = subprocess.run([sys.executable, __file__, "old"], capture_output=True, text=True); print(o.stdout.strip()[-200:], o.stderr.strip()[-300:])
ok("old build (Phase 2) created column, flaker, reactor data", "OLD DATA" in o.stdout and YMD in o.stdout, o.stdout + o.stderr)
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=DB)
import app as A
def cl(u, p):
    c = A.app.test_client()
    for pw in (p + "9x", p):
        r = c.post("/api/login", json={"id": u, "password": pw})
        if r.status_code == 200: return c
    raise SystemExit("login " + u)
ad, op, sv = cl("admin", "admin123"), cl("operator", "operator123"), cl("supervisor", "super123")
P = lambda c, u, j=None: (lambda r: (r.status_code, r.json))(c.post(u, json=j or {}))
def Q(q, p=()):
    with A.db() as conn:
        cur = conn.cursor(); cur.execute(q, p); return cur.fetchall()
st = ad.get("/api/state").json
ok("old reactor batch kept with its stored operator/shift", any(b["reactor"] == "R-401H" and b["operator"] == "operator" and b["shift"] == "A" for b in st["batches"]))
d = op.get("/api/area/data?area=Column").json; c = d["columns"][0]
ok("old column kept; standard parameters, interval 60, default components and signature block added", c["name"] == "C-1" and len(c["params"]) == 10 and c["intervalMin"] == 60 and c["formatNo"] == "PRII037-F03-01" and len(c["signs"]) == 4 and c["comps"], c)
ok("old readings (temperature / pressure) still listed", len(d["readings"]) == 2 and d["readings"][0]["temp"] == 125 and d["readings"][1]["temp"] == 120, d["readings"])
ok("old yymmdd batch number kept and a Completed legacy batch row exists", [b["no"] for b in d["batches"]] == [YMD] and d["batches"][0]["status"] == "Completed", d["batches"])
ok("old Column sample kept with its batch number", [s["no"] for s in d["samples"]] == [YMD])
ok("legacy batch log sheet data opens", ad.get("/api/area/column/log?id=%d" % d["batches"][0]["id"]).json["legacy"] is True)
s, j = P(op, "/api/area/column/readings", {"equip": "C-1", "vals": {"1": 1}}); ok("no running batch yet: new readings need a started batch", s == 400)
s, j = P(ad, "/api/area/columns", {"name": "C-1", "prefix": "OLD/C", "product": "Camphene", "params": c["params"], "comps": c["comps"], "intervalMin": 60}); ok("admin sets prefix on the old column", s == 200, j)
s, j = P(op, "/api/area/column/batches", {"equip": "C-1", "product": "Camphene"}); ok("start a new-style batch on the upgraded column", s == 200 and j["batch"]["no"].startswith("OLD/C/") and j["batch"]["no"].endswith("/001"), j)
f = op.get("/api/area/data?area=Flaker").json
ok("old Flaker entries and totals kept (keys per grade)", f["entries"][0]["bags"] == 10 and any(k.endswith("|Grade A") and v["kg"] == 250 for k, v in f["totals"].items()), f["totals"])
s, j = P(ad, "/api/area/grades", {"name": "Grade B", "suffix": "A", "kgBag": 20}); ok("second grade can now share suffix A", s == 200, j)
s, j = P(op, "/api/area/flaker/entries", {"grade": "Grade B", "at": D + "T11:00", "bagFrom": 11, "bagTo": 12}); ok("Grade B entry joins the same batch number as Grade A", s == 200 and j["batchNo"] == f["entries"][0]["batch"], j)
ok("schema.sql runs twice without error (idempotent)", all(subprocess.run("/usr/lib/postgresql/16/bin/psql -h /tmp -p 5433 -U pgtest -d %s -q -v ON_ERROR_STOP=1 -f %s" % (DB, _ALL), shell=True, capture_output=True, text=True).returncode == 0 for _ in range(2)))
ok("rows are unchanged after re-running schema.sql", len(Q("SELECT * FROM col_params WHERE equip='C-1'")) == 10 and len(Q("SELECT * FROM col_batches WHERE equip='C-1'")) == 2)
print("\nUPGRADE TOTAL %d  FAILED %d" % (N[0], F[0]))

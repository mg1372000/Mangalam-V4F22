import os, sys, json, copy
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "smt1"), SECRET_KEY="x")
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
def P(c, u, j=None): r = c.post(u, json=j if j is not None else {}); return r.status_code, r.json
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
ad, op, sv, qc, qs = cl("admin", "admin123"), cl("operator", "operator123"), cl("supervisor", "super123"), cl("qc", "qc123"), cl("qcsupervisor", "qcsuper123")
APW, OPW, SPW = "admin1239x", "operator1239x", "super1239x"
D = "2026-12-10"
s, j = G(ad, "/api/clog/columns"); cols = {c["id"]: c for c in j["columns"]}
ok("admin sees the 8 columns, 603C1 switched off", len(cols) == 8 and cols["603C1"]["active"] is False, list(cols))
s, j = G(op, "/api/clog/columns"); ok("operator sees only the 7 active columns", len(j["columns"]) == 7)
c5 = cols["501C1"]
ok("501C1 data as on the plant sheet", c5["reviewer"] == "Reviewed By" and [p["tag"] for p in c5["params"]][:4] == ["FIC5101", "FI5103", "FI5102", "FI5104"] and c5["comps"][0] == "Acetic Acid", c5["params"][:2])
ok("601C1: top temp tag as written (FI6101), totals feed+top only", [p["tag"] for p in cols["601C1"]["params"]][3] == "FI6101" and cols["601C1"]["totals"] == {"feed": True, "top": True, "bottom": False})
ok("602C1 totals top only; 301C1 has Beta Pinene, 401C1 not", cols["602C1"]["totals"] == {"feed": False, "top": True, "bottom": False} and "Beta Pinene" in cols["301C1"]["comps"] and "Beta Pinene" not in cols["401C1"]["comps"])
# ---- admin validation
c = copy.deepcopy(cols["502C1"]); c["id"] = "502C1"
def save(col, reason="test", orig=None, secret=APW, who=ad): return P(who, "/api/clog/column", {"column": col, "reason": reason, "secret": secret, "originalId": orig if orig is not None else col["id"]})
bad = copy.deepcopy(c); bad["params"][1]["tag"] = bad["params"][0]["tag"]; s, j = save(bad); ok("duplicate tag refused", s == 400 and "twice" in j["error"], j)
bad = copy.deepcopy(c); bad["params"][0]["min"], bad["params"][0]["max"] = 50, 10; s, j = save(bad); ok("low above high refused", s == 400, j)
bad = copy.deepcopy(c); bad["params"] = []; s, j = save(bad); ok("no parameter refused", s == 400, j)
bad = copy.deepcopy(c); bad["name"] = ""; s, j = save(bad); ok("name required", s == 400, j)
s, j = save(c, reason=""); ok("reason required", s == 400, j)
s, j = save(c); ok("saving without a change is refused", s == 400 and "No changes" in j["error"], j)
s, j = save(dict(c, name="Isobornyl Acetate B"), who=op); ok("operator cannot save settings", s == 403, j)
nw = copy.deepcopy(c); nw["name"] = "Isobornyl Acetate B"; nw["params"][0]["min"] = 100; nw["params"][0]["max"] = 5000
s, j = save(nw); ok("admin saves column (version 2)", s == 200 and j["version"] == 2, j)
dup = copy.deepcopy(nw); dup["id"] = "504C1"; s, j = save(dup, orig=""); ok("duplicate as a new column", s == 200 and j["version"] == 1, j)
s, j = save(dup, orig=""); ok("existing ID refused for a new column", s == 400, j)
s, j = G(ad, "/api/clog/changes"); ok("change log lists the saves", len(j["changes"]) >= 2 and j["changes"][0]["column"] == "504C1", j["changes"][:1])
# ---- operator sheet
col = "501C1"; ks = [p["key"] for p in c5["params"]]
s, j = G(op, "/api/clog/sheet?column=%s&date=%s" % (col, D)); ok("empty sheet loads", s == 200 and j["data"] == {} and j["samples"] == [], j)
s, j = P(op, "/api/clog/entry", {"column": col, "date": D, "op": "hour", "shift": 0, "row": 0, "vals": {ks[0]: 1200, ks[4]: 142}, "remark": "ok"}); ok("hour entry saved", s == 200 and j["data"]["hours"]["0:0"]["vals"][ks[0]] == 1200, j)
s, j = P(op, "/api/clog/entry", {"column": col, "date": D, "op": "hour", "shift": 0, "row": 0, "vals": {"nope": 1}}); ok("unknown parameter refused", s == 400, j)
s, j = P(op, "/api/clog/entry", {"column": col, "date": D, "op": "hour", "shift": 0, "row": 1, "vals": {ks[0]: "abc"}}); ok("text in a number box refused", s == 400, j)
s, j = P(op, "/api/clog/sign", {"column": col, "date": D, "target": "hour:0:1", "secret": "1111"}); ok("cannot sign an empty hour", s == 409, j)
s, j = P(op, "/api/clog/sign", {"column": col, "date": D, "target": "hour:0:0", "secret": "0000"}); ok("wrong MPIN refused", s in (400, 401, 403), j)
s, j = P(op, "/api/clog/sign", {"column": col, "date": D, "target": "hour:0:0", "secret": OPW}); ok("operator signs the hour", s == 200 and j["data"]["hours"]["0:0"]["sign"]["by"] == "operator", j)
s, j = P(op, "/api/clog/entry", {"column": col, "date": D, "op": "hour", "shift": 0, "row": 0, "vals": {ks[0]: 5}}); ok("signed hour is locked", s == 409, j)
s, j = P(op, "/api/clog/entry", {"column": col, "date": D, "op": "total", "shift": 0, "key": "feed", "value": 9500}); ok("shift total saved", s == 200 and j["data"]["totals"]["s0"]["feed"] == 9500, j)
s, j = P(op, "/api/clog/entry", {"column": "602C1", "date": D, "op": "total", "shift": 0, "key": "feed", "value": 5}); ok("column without feed total refuses it", s == 400, j)
s, j = P(sv, "/api/clog/sign", {"column": col, "date": D, "target": "shift:0:chk", "secret": SPW}); ok("Reviewed By locked until Done By", s == 409, j)
s, j = P(op, "/api/clog/sign", {"column": col, "date": D, "target": "shift:0:done", "secret": OPW}); ok("Done By signs", s == 200, j)
s, j = P(op, "/api/clog/entry", {"column": col, "date": D, "op": "hour", "shift": 0, "row": 2, "vals": {ks[0]: 5}}); ok("shift is locked after Done By", s == 409, j)
s, j = P(op, "/api/clog/sign", {"column": col, "date": D, "target": "shift:0:chk", "secret": OPW}); ok("operator cannot sign Reviewed By", s == 403, j)
s, j = P(sv, "/api/clog/sign", {"column": col, "date": D, "target": "shift:0:chk", "secret": SPW}); ok("supervisor signs Reviewed By", s == 200, j)
s, j = P(op, "/api/clog/sign", {"column": col, "date": D, "target": "day:done", "secret": OPW}); ok("daily Done By needs all three shifts", s == 409, j)
for sh in (1, 2):
    P(op, "/api/clog/sign", {"column": col, "date": D, "target": "shift:%d:done" % sh, "secret": OPW})
s, j = P(sv, "/api/clog/sign", {"column": col, "date": D, "target": "day:chk", "secret": SPW}); ok("daily sign order enforced", s == 409, j)
s, j = P(op, "/api/clog/sign", {"column": col, "date": D, "target": "day:done", "secret": OPW}); ok("daily Done By", s == 200, j)
P(sv, "/api/clog/sign", {"column": col, "date": D, "target": "day:chk", "secret": SPW})
P(ad, "/api/users", {"id": "qa1", "password": "Passw0rd1", "role": "qa", "name": "QA One", "empNo": "Q1"}); qa = cl("qa1", "Passw0rd1"); qa_mpin = str(680000 + 591)
P(qa, "/api/mpin/set", {"password": "Passw0rd19x", "mpin": qa_mpin})
s, j = P(qa, "/api/clog/sign", {"column": col, "date": D, "target": "day:qa", "secret": qa_mpin}); ok("QA signs last", s == 200 and j["data"]["signs"]["day"]["qa"]["role"] == "qa", j)
# ---- Table 01 through QC
with A.db() as conn:
    cur = conn.cursor()
    cur.execute("SELECT comps FROM col_equipment WHERE name=%s", (col,))
    master_before = cur.fetchone()
s, j = P(op, "/api/clog/sample", {"column": col, "date": D, "remark": "hourly check"}); sid = j["id"]; ok("sample sent from the log sheet", s == 200, j)
with A.db() as conn:
    cur = conn.cursor()
    cur.execute("SELECT comps FROM col_equipment WHERE name=%s", (col,))
    master_after = cur.fetchone()
ok("Column Log sample send does not overwrite Column Master limits", master_before == master_after, (master_before, master_after))
s, j = G(op, "/api/samples/%d/history" % sid); ok("sample history records the send event", s == 200 and any(x["action"] == "SENT" for x in j["history"]), j)
s, j = G(op, "/api/clog/sheet?column=%s&date=%s" % (col, D)); ok("sample listed as waiting for QC", len(j["samples"]) == 1 and j["samples"][0]["released"] is False and j["samples"][0]["ar"] == "", j["samples"])
s, j = P(qc, "/api/samples/%d/receive" % sid, {"ar": "INP/1226/501"}); ok("QC receives with A.R. no.", s == 200, j)
comps = {n: 0 for n in c5["comps"]}; comps["IBA"] = 90; comps["Xylene"] = 10
s, j = P(qc, "/api/samples/%d/result" % sid, {"comps": comps}); ok("QC enters the analysis", s == 200, j)
s, j = G(op, "/api/clog/sheet?column=%s&date=%s" % (col, D)); sm = j["samples"][0]
ok("A.R. no. and results come from QC (read only), total 100", sm["ar"] == "INP/1226/501" and sm["comps"]["IBA"] == 90 and sm["released"] is True, sm)
s, j = P(op, "/api/clog/sample", {"column": "603C1", "date": D}); ok("switched-off column refuses samples", s == 400, j)
# ---- dashboard cards
s, j = G(op, "/api/clog/dashboard?date=%s" % D); cd = {x["id"]: x for x in j["cards"]} if s == 200 else {}
ok("dashboard lists the active columns only", s == 200 and len(cd) >= 7 and "603C1" not in cd, list(cd))
cc = cd.get(col, {})
ok("card: total production from shift totals", cc.get("totals", {}).get("feed") == 9500, cc.get("totals"))
ok("card: latest analysis from QC (A.R., total 100, IBA 90)", (cc.get("analysis") or {}).get("ar") == "INP/1226/501" and cc["analysis"]["total"] == 100 and cc["analysis"]["top"][0]["name"] == "IBA" and cc["analysis"]["bad"] is False, cc.get("analysis"))
ok("card: status and last reading", cc.get("status") in ("Running", "Day signed") and cc.get("last") and cc["last"]["items"], cc)
s, j = G(op, "/api/clog/dashboard?date=bad"); ok("dashboard refuses a bad date", s == 400, j)

# ---- Column Master / logsheet association
s, j = G(ad, "/api/clog/columns")
options = j.get("equipmentOptions")
ok("logsheet API exposes Column Master options", s == 200 and isinstance(options, list), options)
invalid = copy.deepcopy(cols["502C1"])
invalid["equipmentName"] = "__NO_SUCH_COL__"
s, out = save(invalid, reason="test invalid equipment mapping")
ok("unknown Column Master link is refused", s == 400, out)
if options:
    current_cols = {x["id"]: x for x in j["columns"]}
    linked = copy.deepcopy(current_cols["502C1"])
    linked["equipmentName"] = options[0]
    s, out = save(linked, reason="test explicit equipment mapping")
    ok("existing logsheet can be linked to a Column Master record", s == 200, out)
    s, j2 = G(ad, "/api/clog/columns")
    current = next((x for x in j2["columns"] if x["id"] == "502C1"), {})
    ok("saved mapping is returned to the admin UI", current.get("equipmentName") == options[0], current)
    duplicate = next(x for x in j2["columns"] if x["id"] == "503C1")
    duplicate["equipmentName"] = options[0]
    s, out = save(duplicate, reason="test duplicate equipment mapping")
    ok("one Column Master record cannot be linked twice", s == 400, out)
    unlink = copy.deepcopy(current)
    unlink["equipmentName"] = ""
    s, out = save(unlink, reason="test remove equipment mapping")
    ok("equipment mapping can be removed without deleting the logsheet", s == 200, out)
    s, changes = G(ad, "/api/clog/changes")
    ok("mapping changes are recorded in the signed change log",
       s == 200 and any("Column Master link:" in x["summary"] for x in changes["changes"]), changes.get("changes", [])[:2])
else:
    print("BLOCKED Column Master mapping positive/duplicate tests: no Column Master records in test DB")

# ---- Additive migration against pre-existing logsheet and historical sheet rows
def test_clog_mapping_migration():
    import uuid
    import psycopg
    schema_name = "clog_map_mig_" + uuid.uuid4().hex[:12]
    conn = psycopg.connect(host=os.environ["DB_HOST"], port=os.environ["DB_PORT"],
                           user=os.environ["DB_USER"], dbname=os.environ["DB_NAME"])
    cur = conn.cursor()
    try:
        cur.execute('CREATE SCHEMA "' + schema_name + '"')
        cur.execute('SET search_path TO "' + schema_name + '"')
        cur.execute("""
            CREATE TABLE clog_columns (
              id TEXT PRIMARY KEY, name TEXT NOT NULL, reviewer TEXT NOT NULL DEFAULT 'Checked By',
              active BOOLEAN NOT NULL DEFAULT TRUE, params JSONB NOT NULL DEFAULT '[]'::jsonb,
              shifts JSONB NOT NULL DEFAULT '["07:00","15:00","23:00"]'::jsonb,
              totals JSONB NOT NULL DEFAULT '{"feed":true,"top":true,"bottom":true}'::jsonb,
              comps JSONB NOT NULL DEFAULT '[]'::jsonb, signoff JSONB NOT NULL DEFAULT '{"chk":true,"qa":true}'::jsonb,
              sort INTEGER NOT NULL DEFAULT 0, version INTEGER NOT NULL DEFAULT 1, updated_by TEXT,
              updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE TABLE clog_sheets (
              column_id TEXT NOT NULL, log_date DATE NOT NULL, data JSONB NOT NULL DEFAULT '{}'::jsonb,
              version INTEGER NOT NULL DEFAULT 0, updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
              PRIMARY KEY (column_id, log_date)
            );
            INSERT INTO clog_columns (id,name,params) VALUES ('OLD-COL','Existing column','[{"tag":"T1"}]'::jsonb);
            INSERT INTO clog_sheets (column_id,log_date,data,version)
              VALUES ('OLD-COL','2026-12-01','{"hours":{"0:0":{"vals":{"T1":123}}}}'::jsonb,7);
        """)
        conn.commit()
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema", "140_clog.sql"), encoding="utf-8") as fsql:
            migration_sql = fsql.read()
        for statement in migration_sql.split(";"):
            if statement.strip():
                cur.execute(statement)
        conn.commit()
        # Re-running the idempotent schema must remain safe.
        for statement in migration_sql.split(";"):
            if statement.strip():
                cur.execute(statement)
        conn.commit()
        cur.execute("SELECT id,name,params,sums,equipment_name FROM clog_columns WHERE id='OLD-COL'")
        old = cur.fetchone()
        cur.execute("SELECT data,version FROM clog_sheets WHERE column_id='OLD-COL' AND log_date='2026-12-01'")
        sheet = cur.fetchone()
        ok("migration adds nullable mapping and preserves existing column data",
           old is not None and old[0] == "OLD-COL" and old[1] == "Existing column" and old[2] == [{"tag":"T1"}]
           and old[3] == [] and old[4] is None, old)
        ok("migration preserves historical logsheet rows and version",
           sheet is not None and sheet[0] == {"hours":{"0:0":{"vals":{"T1":123}}}} and sheet[1] == 7, sheet)
        cur.execute("INSERT INTO clog_columns (id,name) VALUES ('SECOND-COL','Second column')")
        cur.execute("UPDATE clog_columns SET equipment_name='COL-MASTER-1' WHERE id='OLD-COL'")
        conn.commit()
        duplicate_rejected = False
        try:
            with conn.transaction():
                cur.execute("UPDATE clog_columns SET equipment_name='COL-MASTER-1' WHERE id='SECOND-COL'")
        except psycopg.errors.UniqueViolation:
            duplicate_rejected = True
        ok("partial unique index rejects duplicate non-null equipment links", duplicate_rejected)
        cur.execute("UPDATE clog_columns SET equipment_name=NULL WHERE id='OLD-COL'")
        conn.commit()
        cur.execute("SELECT count(*) FROM clog_columns WHERE equipment_name IS NULL")
        ok("partial unique index permits multiple unlinked logsheets", cur.fetchone()[0] == 2)
    finally:
        conn.rollback()
        cur.execute("SET search_path TO public")
        cur.execute('DROP SCHEMA IF EXISTS "' + schema_name + '" CASCADE')
        conn.commit()
        cur.close()
        conn.close()

try:
    test_clog_mapping_migration()
except Exception as exc:
    ok("disposable PostgreSQL mapping migration test", False, repr(exc))

print("TOTAL", N[0], "FAIL", F[0])

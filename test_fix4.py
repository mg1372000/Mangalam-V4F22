"""Regression tests for the four follow-up fixes to PR #1 (API level).
  1 recorded times are never overwritten silently (correction with reason + MPIN)
  2 persistent workflow identifier (new batches 'reactor-only-1', older batches NULL)
  3 server-side equipment validation
  4 duplicate protection for add-entries (readings, log rows, deviations) via request ID
Run with a fresh database:  TDB=<dbname> python3 test_fix4.py"""
import os, sys, json
from concurrent.futures import ThreadPoolExecutor
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "fix4"), SECRET_KEY="x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
from datetime import timedelta
N = [0]; F = [0]
def cl(uid, pw):
    c = A.app.test_client()
    r = c.post("/api/login", json={"id": uid, "password": pw})
    assert r.status_code == 200, r.json
    if r.json["user"]["mustChange"]:
        new_pw = pw + "A9x"
        while len(new_pw) < 8:
            new_pw += "A"
        changed = c.post("/api/change-password", json={"old": pw, "new": new_pw})
        assert changed.status_code == 200, changed.json
        # M1 revokes the current token: obtain a fresh session before continuing.
        r = c.post("/api/login", json={"id": uid, "password": new_pw})
        assert r.status_code == 200, r.json
        assert not r.json["user"]["mustChange"], r.json
    return c
def P(c, u, j=None, m="post"): r = getattr(c, m)(u, json=j if j is not None else {}); return r.status_code, r.json
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
def q(sql, *a):
    with A.db() as conn:
        cur = conn.cursor(); cur.execute(sql, a)
        return cur.fetchall() if cur.description else None
ad, op, qc = cl("admin", "admin123"), cl("operator", "operator123"), cl("qc", "qc123")
OPW = "operator123A9x"
now = A.now_ist(); T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
body = lambda r: {"reactor": r, "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True,
                  "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}
def start(r):
    s, j = P(op, "/api/drafts", {"payload": body(r), "process": "Isomerisation"}); assert s == 200, j
    s, j = P(op, "/api/drafts/%d/start" % j["id"]); assert s == 200, j
    return j["batch"]["no"]
nb, lg = start("R-301F"), start("R-301G")          # nb = new-workflow batch; lg is turned into an "older" batch below

# Sample No. is allocated by the database and must be stable, unique and exposed by QC APIs.
s, j = P(op, "/api/batches/" + nb + "/samples", {"sentAt": T0, "remark": "Sample No regression"})
ok("batch sample dispatch succeeds", s == 200, (s, j))
sample_row = q("SELECT id, sample_no FROM samples WHERE id=%s", j.get("id"))[0] if s == 200 else {}
sample_no = sample_row.get("sample_no") or ""
ok("new sample receives a formatted Sample No.", bool(__import__("re").fullmatch(r"SMP-\d{8,}", sample_no)), sample_row)
ok("Sample No. is unique", bool(sample_row) and q("SELECT count(*) AS n FROM samples WHERE sample_no=%s", sample_no)[0]["n"] == 1, sample_row)

# JSONB rename collision must return 409 without changing either result or the master list.
rename_old, rename_new = "P0 Rename Old", "P0 Rename New"
q("DELETE FROM master_items WHERE kind='qc' AND name IN (%s,%s)", rename_old, rename_new)
q("INSERT INTO master_items (kind,name,locked,created_by) VALUES ('qc',%s,FALSE,'admin')", rename_old)
q("UPDATE samples SET components=jsonb_build_object(%s::text, 12, %s::text, 13) WHERE id=%s", rename_old, rename_new, j["id"])
s, rj = P(ad, "/api/masterlists/qc/" + rename_old, {"name": rename_new, "reason": "P0 JSONB collision regression"}, m="put")
collision_row = q("SELECT components FROM samples WHERE id=%s", j["id"])[0]["components"]
old_master = q("SELECT 1 FROM master_items WHERE kind='qc' AND name=%s", rename_old)
new_master = q("SELECT 1 FROM master_items WHERE kind='qc' AND name=%s", rename_new)
ok("JSONB rename collision is rejected with HTTP 409", s == 409, (s, rj))
ok("collision preserves both sample result values", collision_row.get(rename_old) == 12 and collision_row.get(rename_new) == 13, collision_row)
ok("collision rolls back the master-list rename", bool(old_master) and not new_master, (old_master, new_master))
q("UPDATE samples SET components=jsonb_build_object(%s::text, 12) WHERE id=%s", rename_old, j["id"])
s, rj = P(ad, "/api/masterlists/qc/" + rename_old, {"name": rename_new, "reason": "P0 JSONB successful rename regression"}, m="put")
renamed_row = q("SELECT components FROM samples WHERE id=%s", j["id"])[0]["components"]
ok("JSONB rename succeeds when there is no key collision", s == 200 and rj.get("ok") is True, (s, rj))
ok("successful rename preserves the old result under the new key", renamed_row.get(rename_new) == 12 and rename_old not in renamed_row, renamed_row)
ok("successful rename updates the master-list name", bool(q("SELECT 1 FROM master_items WHERE kind='qc' AND name=%s", rename_new)) and not q("SELECT 1 FROM master_items WHERE kind='qc' AND name=%s", rename_old))

# Column/Flaker sample dispatch is production-only and must reject invalid equipment/linkage.
before_area_samples = q("SELECT count(*) AS n FROM samples WHERE area IN ('Column','Flaker')")[0]["n"]
s, rj = P(qc, "/api/area/samples", {"area": "Flaker", "equip": "P0 missing grade", "sentAt": T0})
ok("QC role cannot dispatch an area sample", s == 403, (s, rj))
s, rj = P(op, "/api/area/samples", {"area": "Unknown", "equip": "x", "sentAt": T0})
ok("unknown area is rejected", s == 400, (s, rj))
s, rj = P(op, "/api/area/samples", {"area": "Flaker", "equip": "P0 missing grade", "sentAt": T0})
ok("Flaker dispatch rejects an unconfigured grade", s == 400, (s, rj))
s, rj = P(op, "/api/area/samples", {"area": "Column", "equip": "P0 missing column", "sentAt": T0})
ok("Column dispatch rejects an unconfigured column", s == 400, (s, rj))
ok("rejected area dispatches do not create sample rows", q("SELECT count(*) AS n FROM samples WHERE area IN ('Column','Flaker')")[0]["n"] == before_area_samples)
s, rj = P(ad, "/api/area/settings", {"monthCodes": {str(now.month): "P0"}})
ok("Admin configures a disposable Flaker month code", s == 200, (s, rj))
s, rj = P(ad, "/api/area/grades", {"name": "P0 Grade", "suffix": "P0", "kgBag": 25, "sampleHours": 0, "active": True, "comps": []})
ok("Admin creates a disposable active Flaker grade", s == 200, (s, rj))
s, rj = P(op, "/api/area/samples", {"area": "Flaker", "equip": "P0 Grade", "sampleType": "Feed", "sentAt": T0, "remark": "P0 Flaker linkage"})
linked = q("SELECT batch_no, area, equip FROM samples WHERE id=%s", rj.get("id"))[0] if s == 200 else {}
ok("Flaker dispatch succeeds for the configured active grade", s == 200 and rj.get("batchNo") and linked.get("batch_no") == rj.get("batchNo"), (s, rj, linked))
ok("Flaker sample is linked to its selected grade", linked.get("area") == "Flaker" and linked.get("equip") == "P0 Grade", linked)
# Build an isolated Column fixture, start its batch, then prove dispatch uses that exact batch.
column_name = "P0-COL"
s, rj = P(ad, "/api/area/columns", {"name": column_name, "product": "P0 Test Product", "prefix": "P0C", "active": True})
ok("Admin creates the isolated Column fixture", s == 200, (s, rj))
s, rj = P(op, "/api/area/column/batches", {"equip": column_name, "product": "P0 Test Product", "startAt": T0})
column_batch = (rj.get("batch") or {}).get("no", "")
ok("production operator starts the Column batch", s == 200 and bool(column_batch), (s, rj))
s, rj = P(op, "/api/area/samples", {"area": "Column", "equip": column_name, "sampleType": "Top", "sentAt": T0, "remark": "P0 Column linkage"})
column_sample = q("SELECT batch_no, area, equip FROM samples WHERE id=%s", rj.get("id"))[0] if s == 200 else {}
ok("Column dispatch succeeds against the running batch", s == 200 and rj.get("batchNo") == column_batch, (s, rj))
ok("Column sample is linked to the selected running batch and column", column_sample.get("batch_no") == column_batch and column_sample.get("area") == "Column" and column_sample.get("equip") == column_name, column_sample)
q("UPDATE batches SET workflow=NULL WHERE batch_no=%s", lg)   # exactly what a pre-existing batch looks like after the upgrade
UN, UL = "/api/bmr/batch/" + nb, "/api/bmr/batch/" + lg
md = G(op, UN)[1]["master"]["data"]

print("--- 2 workflow identifier")
ok("new batch carries workflow 'reactor-only-1'", G(op, UN)[1].get("workflow") == "reactor-only-1", G(op, UN)[1].get("workflow"))
ok("older batch has no workflow (NULL)", G(op, UL)[1].get("workflow") is None)
P(op, UN + "/entry", {"op": "bomAr", "key": md["bom"][0]["key"], "ar": "X1"}); P(op, UL + "/entry", {"op": "bomAr", "key": md["bom"][0]["key"], "ar": "X1"})
ok("workflow is unchanged by later saves", G(op, UN)[1]["workflow"] == "reactor-only-1" and G(op, UL)[1]["workflow"] is None)
ok("stored in the batches table, not guessed", q("SELECT workflow FROM batches WHERE batch_no=%s", nb)[0]["workflow"] == "reactor-only-1")

print("--- 3 equipment validation")
rg = next(g["name"] for g in md["equipment"] if "reactor" in g["name"].lower())
tank = next(g for g in md["equipment"] if g["name"] == "Tank"); flt = next(g for g in md["equipment"] if g["name"] == "Sparkler Filter")
s, j = P(op, UN + "/entry", {"op": "equipment", "selected": {rg: ["R-301F"]}}); ok("new: correct reactor accepted", s == 200 and j["extra"]["equipment"][rg] == ["R-301F"], j)
s, j = P(op, UN + "/entry", {"op": "equipment", "selected": {rg: ["R-301G"]}}); ok("new: different reactor refused", s == 409, j)
s, j = P(op, UN + "/entry", {"op": "equipment", "selected": {rg: []}}); ok("new: reactor cannot be removed", s == 409, j)
s, j = P(op, UN + "/entry", {"op": "equipment", "selected": {"Tank": tank["items"][:1]}}); ok("new: tank cannot be added", s == 409, j)
s, j = P(op, UN + "/entry", {"op": "equipment", "selected": {"Sparkler Filter": flt["items"][:1]}}); ok("new: filter cannot be added", s == 409, j)
ok("new: nothing was stored by the refused calls", list(G(op, UN)[1]["extra"]["equipment"].keys()) == [rg] or G(op, UN)[1]["extra"]["equipment"].get("Tank") in (None, []), G(op, UN)[1]["extra"]["equipment"])
s, j = P(op, UN + "/entry", {"op": "equipment", "selected": {rg: ["R-301F"], "Tank": []}}); ok("new: sending the (empty) recorded tank again is harmless", s == 200, j)
# older batch: fill an empty group is allowed, then what is recorded is protected
s, j = P(op, UL + "/entry", {"op": "equipment", "selected": {rg: ["R-301G"], "Tank": tank["items"][:1], "Sparkler Filter": flt["items"][:1]}}); ok("older: recording equipment it never had still works", s == 200 and j["extra"]["equipment"]["Tank"] == tank["items"][:1], j)
rec = G(op, UL)[1]["extra"]["equipment"]
s, j = P(op, UL + "/entry", {"op": "equipment", "selected": {"Tank": tank["items"][1:2]}}); ok("older: recorded tank cannot be replaced", s == 409 and G(op, UL)[1]["extra"]["equipment"] == rec, j)
s, j = P(op, UL + "/entry", {"op": "equipment", "selected": {"Tank": []}}); ok("older: recorded tank cannot be deleted", s == 409 and G(op, UL)[1]["extra"]["equipment"] == rec, j)
s, j = P(op, UL + "/entry", {"op": "equipment", "selected": {"Sparkler Filter": []}}); ok("older: recorded filter cannot be deleted", s == 409, j)
s, j = P(op, UL + "/entry", {"op": "equipment", "selected": {rg: ["R-301F"]}}); ok("older: reactor must match the batch reactor", s == 409, j)
s, j = P(op, UL + "/entry", {"op": "equipment", "selected": {"Tank": tank["items"][:1]}}); ok("older: same value again is harmless", s == 200, j)
s, j = P(op, UL + "/entry", {"op": "equipment", "selected": {rg: ["R-301G"]}}); ok("older: reactor-only save keeps tank and filter (PR behaviour kept)", s == 200 and G(op, UL)[1]["extra"]["equipment"] == rec, j)
ok("unrelated modules unaffected: bomAr / patch still work", P(op, UN + "/patch", {"fields": {"remarks": "ok"}})[0] == 200)

# A production operator must be on the active shift roster before signing corrections.
# Use the normal Admin API so the test exercises the same roster contract as production.
s, roster = P(ad, "/api/roster/prod", {"users": ["operator"]})
ok("operator is assigned to the active production roster before signing", s == 200 and "operator" in roster.get("prod", []), (s, roster))

print("--- 4 recorded times")
si = next(i for i, s_ in enumerate(md["steps"]) if not s_.get("ins") and s_.get("timing", "range") != "none")
E = lambda **k: P(op, UN + "/entry", dict({"op": "stepTime", "index": si, "key": "from"}, **k))
s, j = E(value="2026-12-10T08:15"); ok("empty step time saves with one call", s == 200 and j["extra"]["steps"][str(si)]["from"] == "2026-12-10T08:15", j)
s, j = E(value="2026-12-10T08:15"); ok("same value again is fine", s == 200, j)
s, j = E(value="2026-12-17T17:09"); ok("recorded UNSIGNED time cannot be overwritten without a reason", s == 400 and G(op, UN)[1]["extra"]["steps"][str(si)]["from"] == "2026-12-10T08:15", j)
s, j = E(value="2026-12-17T17:09", reason="clock was wrong"); ok("reason without MPIN refused", s in (400, 403), j)
s, j = E(value="2026-12-17T17:09", reason="clock was wrong", secret="000000"); ok("wrong six-digit MPIN refused", s == 403, j)
ok("value still the original after refusals", G(op, UN)[1]["extra"]["steps"][str(si)]["from"] == "2026-12-10T08:15")
n0 = len(G(op, UN)[1]["extra"].get("corrections", []))
s, j = E(value="2026-12-11T09:00", reason="clock was wrong", secret=OPW); x = j["extra"]; c = x["corrections"][-1] if s == 200 else {}
ok("correction with reason + MPIN accepted", s == 200 and x["steps"][str(si)]["from"] == "2026-12-11T09:00" and len(x["corrections"]) == n0 + 1, j)
ok("original value, new value, reason and signer recorded", c.get("old") == "2026-12-10T08:15" and c.get("new") == "2026-12-11T09:00" and c.get("reason") == "clock was wrong" and c.get("by") == "operator", c)
ok("original kept in the step history", any(h["value"] == "2026-12-10T08:15" for h in x["steps"][str(si)].get("hist", [])), x["steps"][str(si)])
# signed step keeps its protection
sk = md["stepSigns"][0]["key"]
s, j = P(op, UN + "/sign", {"target": "step:%d:%s" % (si, sk), "secret": OPW}); ok("step signed", s == 200, j)
s, j = E(value="2026-12-12T10:00"); ok("signed time still needs reason + MPIN", s == 400, j)
s, j = E(value="2026-12-12T10:00", reason="typo", secret=OPW); ok("signed time corrected with reason + MPIN", s == 200 and j["extra"]["corrections"][-1]["new"] == "2026-12-12T10:00", j)
# batch-level times (reaction / settling)
cur_rs = G(op, "/api/state")[1]
bt = next(b_ for b_ in cur_rs["batches"] if b_["no"] == nb)
if bt.get("reactionStart"):
    P(op, UN + "/patch", {"fields": {"reactionStart": ""}, "reason": "reset for test", "secret": OPW})
s, j = P(op, UN + "/patch", {"fields": {"reactionStart": "2026-12-16T10:00"}}); ok("empty reaction start saves with one call", s == 200 and j["batchRec"]["reactionStart"] == "2026-12-16T10:00", j)
s, j = P(op, UN + "/patch", {"fields": {"reactionStart": "2026-12-16T10:00"}}); ok("reaction start: same value again is fine", s == 200, j)
s, j = P(op, UN + "/patch", {"fields": {"reactionStart": "2026-12-17T11:11"}}); ok("recorded reaction start cannot be overwritten without a reason", s == 400 and G(op, "/api/state")[1]["batches"][0] is not None and next(b_ for b_ in G(op, "/api/state")[1]["batches"] if b_["no"] == nb)["reactionStart"] == "2026-12-16T10:00", j)
s, j = P(op, UN + "/patch", {"fields": {"reactionStart": "2026-12-17T11:11"}, "reason": "entered wrong day", "secret": "0000"}); ok("wrong MPIN refused", s == 403, j)
nc = len(G(op, UN)[1]["extra"].get("corrections", []))
s, j = P(op, UN + "/patch", {"fields": {"reactionStart": "2026-12-17T11:11"}, "reason": "entered wrong day", "secret": OPW})
cc = j["extra"]["corrections"][-1] if s == 200 else {}
ok("reaction start corrected: new value stored, original kept in a numbered correction", s == 200 and j["batchRec"]["reactionStart"] == "2026-12-17T11:11" and len(j["extra"]["corrections"]) == nc + 1 and cc.get("old") == "2026-12-16T10:00" and cc.get("new") == "2026-12-17T11:11", j)
ok("correction is in the audit trail", any("Reaction start" in (a.get("detail") or "") and "2026-12-16T10:00" in (a.get("detail") or "") for a in q("SELECT detail FROM audit_log WHERE action='BMR CORRECTION' AND detail LIKE %s", "[" + nb + "]%")))
s, j = P(op, UN + "/patch", {"fields": {"remarks": "other field", "reactionStart": "2026-12-17T11:11"}}); ok("saving other fields (time unchanged) needs no reason", s == 200, j)

print("--- 1 duplicate protection")
cnt = lambda: q("SELECT count(*) AS n FROM temperature_readings WHERE batch_no=%s", nb)[0]["n"]
R = lambda rid, t=150: P(op, "/api/batches/%s/readings" % nb, {"temp": t, "p2": 100, "at": now.strftime("%Y-%m-%dT%H:%M"), "rid": rid} if rid else {"temp": t, "p2": 100, "at": now.strftime("%Y-%m-%dT%H:%M")})
c0 = cnt(); s, j = R("rid-a"); ok("reading saved", s == 200 and cnt() == c0 + 1, j)
s, j = R("rid-a"); ok("same request ID sent again (reply was lost): not stored twice, reported as OK", s == 200 and cnt() == c0 + 1 and j.get("duplicate") is True, j)
s, j = R("rid-b"); ok("a new request ID is a new reading", s == 200 and cnt() == c0 + 2, j)
# Parallel retries from separate browser sessions must persist one reading only.
op2 = cl("operator", OPW)
parallel_count = cnt()
def parallel_send(client):
    response = client.post("/api/batches/%s/readings" % nb, json={"temp": 151, "p2": 100, "at": now.strftime("%Y-%m-%dT%H:%M"), "rid": "rid-parallel"})
    return response.status_code, response.json
with ThreadPoolExecutor(max_workers=2) as pool:
    parallel_results = list(pool.map(parallel_send, (op, op2)))
ok("parallel duplicate callers both receive success", all(code == 200 for code, _ in parallel_results), parallel_results)
ok("parallel duplicate request persists one reading", cnt() == parallel_count + 1, (cnt(), parallel_count))
ok("one parallel caller receives duplicate confirmation", sum(1 for _, result in parallel_results if result.get("duplicate") is True) == 1, parallel_results)
s, j = R(None); ok("request without an ID behaves as before", s == 200 and cnt() == c0 + 4, j)
s, j = P(op, UL.replace("/bmr/batch/", "/batches/") + "/readings", {"temp": 150, "p2": 100, "rid": "rid-a"}); ok("an ID used for another batch is refused", s == 409, j)
lt = next((t for t in md["tables"] if t["kind"] == "log"), None)
if lt:
    rows = lambda: len((G(op, UN)[1]["extra"].get("logs") or {}).get(lt["id"], []))
    r0 = rows(); v = ["a"] + [""] * (len(lt["columns"]) - 1)
    s, j = P(op, UN + "/entry", {"op": "logAdd", "table": lt["id"], "values": v, "rid": "lg-1"}); ok("log row added", s == 200 and rows() == r0 + 1, j)
    s, j = P(op, UN + "/entry", {"op": "logAdd", "table": lt["id"], "values": v, "rid": "lg-1"}); ok("same request ID again: no second row", s == 200 and rows() == r0 + 1, j)
    s, j = P(op, UN + "/entry", {"op": "logAdd", "table": lt["id"], "values": v, "rid": "rid-a"}); ok("reading request ID cannot suppress a log row", s == 409 and rows() == r0 + 1, j)
    s, j = P(op, UN + "/entry", {"op": "logAdd", "table": lt["id"], "values": v, "rid": "lg-2"}); ok("different ID: second row", s == 200 and rows() == r0 + 2, j)
    s, j = P(op, UN + "/entry", {"op": "logAdd", "table": lt["id"], "values": v}); ok("no ID: behaves as before", s == 200 and rows() == r0 + 3, j)
    s, j = P(op, UN + "/entry", {"op": "logAdd", "table": lt["id"], "values": [""] * len(lt["columns"]), "rid": "lg-bad"}); ok("a refused entry does not burn its request ID", s == 400 and not q("SELECT 1 FROM request_ids WHERE req_id='lg-bad'"), j)
if md.get("deviationLog"):
    dv = lambda: len(G(op, UN)[1]["extra"].get("deviations", []))
    d0 = dv(); P(op, UN + "/entry", {"op": "deviationAdd", "no": "D1", "desc": "x", "rid": "dv-1"}); P(op, UN + "/entry", {"op": "deviationAdd", "no": "D1", "desc": "x", "rid": "dv-1"})
    ok("deviation: same request ID stored once", dv() == d0 + 1, dv())

print("--- review follow-ups: direct save path, atomicity, formats, equipment edge cases")
cur_rs = next(b_ for b_ in G(op, "/api/state")[1]["batches"] if b_["no"] == nb)
ver = lambda: next(b_ for b_ in G(op, "/api/state")[1]["batches"] if b_["no"] == nb)
rec = lambda **kw: dict({"no": nb, "version": ver()["version"], "reactor": "R-301F"}, **kw)
full = lambda: {k: v for k, v in ver().items()}
rs0 = ver()["reactionStart"]
b2 = full(); b2["reactionStart"] = "2026-12-19T01:01"
s, j = P(op, "/api/batches", b2); ok("POST /api/batches cannot overwrite a recorded reaction time", s == 409 and ver()["reactionStart"] == rs0, (s, j))
b3 = full(); b3["settleEnd"] = ""
s, j = P(op, "/api/batches", b3); ok("POST /api/batches: recorded time unchanged is fine", s == 200, (s, j))
ok("direct-path refusal left no correction behind", all("2026-12-19T01:01" not in c.get("what", "") for c in G(op, UN)[1]["extra"].get("corrections", []) or []))
nc = lambda: len(G(op, UN)[1]["extra"].get("corrections", []) or [])
n0 = nc(); same_other_fmt = rs0.replace("T", " ")
s, j = P(op, UN + "/patch", {"fields": {"reactionStart": same_other_fmt}}); ok("same instant in another text format is not a change", s == 200 and nc() == n0, (s, j))
n0 = nc(); stale = ver()["version"]
P(op, UN + "/patch", {"fields": {"remarks": "bump"}})
s, j = P(op, UN + "/patch", {"fields": {"reactionStart": "2026-12-18T05:05"}, "reason": "atomic test", "secret": OPW})
ok("correction applied together with the time (one correction, audited)", s == 200 and nc() == n0 + 1 and ver()["reactionStart"] == "2026-12-18T05:05", (s, j))
rg_n = rg
s, j = P(op, UN + "/entry", {"op": "equipment", "selected": {rg: "R-301F"}}); ok("non-list equipment value rejected", s == 400, (s, j))
recd = G(op, UL)[1]["extra"].get("equipment") or {}
s, j = P(op, UL + "/entry", {"op": "equipment", "selected": {g_["name"]: (["R-301G"] if g_["name"] == rg else list(recd.get(g_["name"]) or [])) for g_ in md["equipment"]}})
ok("older batch: resending an unchanged group set is accepted", s == 200, (s, j))
print("\n%d checks, %d failed" % (N[0], F[0]))
sys.exit(1 if F[0] else 0)

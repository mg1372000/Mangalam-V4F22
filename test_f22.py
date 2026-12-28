import os, sys, json
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "f22t"), SECRET_KEY="x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
N = [0]; F = [0]
def cl(uid, pw):
    c = A.app.test_client()
    r = c.post("/api/login", json={"id": uid, "password": pw})
    assert r.status_code == 200, r.json

    if r.json["user"]["mustChange"]:
        new_pw = pw + ("A9x" if len(pw) < 6 else "9x")
        changed = c.post(
            "/api/change-password",
            json={"old": pw, "new": new_pw},
        )
        assert changed.status_code == 200, changed.json

        r = c.post("/api/login", json={"id": uid, "password": new_pw})
        assert r.status_code == 200, r.json
        assert not r.json["user"]["mustChange"], r.json

    return c
def P(c, u, j=None): r = c.post(u, json=j if j is not None else {}); return r.status_code, r.json
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
ad, op, sv, qc, qs = cl("admin", "admin123"), cl("operator", "operator123"), cl("supervisor", "super123"), cl("qc", "qc123"), cl("qcsupervisor", "qcsuper123")
# Operator signatures in this suite require active-shift roster membership.
s, roster = P(ad, "/api/roster/prod", {"users": ["operator"]})
assert s == 200 and "operator" in roster.get("prod", []), ("production roster fixture", s, roster)
OPW = "operator1239x"
s, j = G(ad, "/api/state"); c = j["cfgs"]["Dehydrogenation"]
ok("IBO limit NMT 5 %", float(c["specLimit"]) == 5.0, c)
ok("pressure 0.1-0.5 and temperature up to 198", float(c["pMin"]) == 0.1 and float(c["tempMax"]) == 198, c)
s, j = G(ad, "/api/bmr/masters"); m = j["masters"]["Dehydrogenation"]
ok("master has one copper oxide table with operator sign", any(t["id"] == "t3" and t["columns"][0]["label"] == "Date & time" and t["signCol"] == "Operator sign" for t in m["data"]["tables"]), m["version"])
ok("top-up formula uses (100 - 30)", "÷ (100 − 30)" in json.dumps(m["data"]["cfg"], ensure_ascii=False))
s, j = P(op, "/api/drafts", {"payload": {"reactor": "R-601H", "operator": "operator", "shift": "A", "startAt": A.now_ist().strftime("%Y-%m-%dT%H:%M"), "checklistDone": True}, "process": "Dehydrogenation"})
s, j = P(op, "/api/drafts/%d/start" % j["id"]); no = j["batch"]["no"]; U = "/api/bmr/batch/%s/" % no
s, j = G(op, "/api/bmr/batch/" + no); ok("batch output carries the Dehydrogenation context", s == 200 and j["deh"] == {"srcQc": {}}, j.get("deh"))
k0 = (j["master"].get("data") or j["master"]).get("stepSigns", [{"key": "operator"}])[0]["key"]
s, j = P(op, U + "sign", {"target": "step:3:" + k0, "secret": OPW}); ok("operator cannot sign step 4 without the Xylene A.R.", s == 409 and "Xylene" in j["error"], (s, j))
s, j = P(op, U + "entry", {"op": "dehSet", "key": "xyAr", "value": "XY/1226/007"}); ok("Xylene A.R. saved", s == 200 and j["extra"]["deh"]["xyAr"]["value"] == "XY/1226/007", j)
s, j = P(op, U + "entry", {"op": "dehSet", "key": "xyAr", "value": "XY/1226/008"}); ok("changing it needs a reason and signature", s in (400, 403) , (s, j))
s, j = P(op, U + "entry", {"op": "dehSet", "key": "xyAr", "value": "XY/1226/008", "reason": "typing mistake", "secret": OPW}); ok("correction with reason and MPIN", s == 200 and j["extra"]["deh"]["xyAr"]["value"] == "XY/1226/008", j)
s, j = P(op, U + "entry", {"op": "dehSet", "key": "bogus", "value": "x"}); ok("unknown field refused", s == 400, j)
s, j = P(op, U + "entry", {"op": "dehSet", "key": "xylKg", "value": "-3"}); ok("negative xylene kg refused", s == 400, j)
for i in range(3):
    s, j = P(op, U + "sign", {"target": "step:%d:%s" % (i, k0), "secret": OPW})
ok("steps 1-3 sign, step 4 now allowed", s == 200, (s, j))
s, j = P(op, U + "sign", {"target": "step:3:" + k0, "secret": OPW}); ok("step 4 signed after A.R.", s == 200, j)
s, j = P(op, U + "sign", {"target": "src:0", "secret": OPW}); ok("no source row yet: refused", s == 400, (s, j))
import psycopg
with psycopg.connect(host="/tmp", port=5433, user="pgtest", dbname=os.environ.get("TDB", "f22t"), autocommit=True) as _c:
    _c.execute("SET session_replication_role = replica"); _c.execute("INSERT INTO batch_sources (batch_no, src_batch, kg, by_user) VALUES (%s,%s,%s,%s)", (no, "CMN/SP/X/001", 5000, "operator"))
s, j = P(op, U + "sign", {"target": "src:0", "secret": OPW}); ok("operator signs a source row", s == 200 and j["extra"]["deh"]["sign_src"]["0"]["by"] == "operator", j)
s, j = P(op, U + "sign", {"target": "src:0", "secret": OPW}); ok("a signed source row cannot be signed again", s == 409, j)
s, j = P(sv, U + "sign", {"target": "src:1", "secret": "supervisor1239x"}); ok("supervisor cannot sign a source row (operator only)", s == 403, (s, j))
s, j = P(op, "/api/batches/%s/readings" % no, {"temp": 194, "p2": 0.3}); rid = G(op, "/api/bmr/batch/" + no)[1]["extra"].get("readings") 
rows = G(op, "/api/state")[1]["batches"]; b = [x for x in rows if x["no"] == no][0]; rid = b["readings"][0]["id"]
s, j = P(op, U + "sign", {"target": "rd:%s" % rid, "secret": OPW}); ok("operator signs a reading row", s == 200 and str(rid) in j["extra"]["deh"]["sign_rd"], j)
s, j = P(sv, U + "sign", {"target": "rd:%s" % rid, "secret": "supervisor1239x"}); ok("supervisor cannot sign a reading row", s in (403, 409), (s, j))
s, j = P(op, U + "entry", {"op": "logAdd", "table": "t3", "values": ["13/12/2026 09:30", "Fresh", "CUO/1226/017", "20", "100"]}); ok("copper oxide row added", s == 200, j)
s, j = P(op, U + "sign", {"target": "log:t3:0", "secret": OPW}); ok("operator signs the copper oxide row", s == 200, j)
print("TOTAL", N[0], "FAIL", F[0])
sys.exit(1 if F[0] else 0)

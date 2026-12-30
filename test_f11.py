import os, sys, json, copy
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "smt1"), SECRET_KEY="x")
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
ad, op, sv = cl("admin", "admin123"), cl("operator", "operator123"), cl("supervisor", "super123")
# Operator-only signature coverage needs the operator assigned to this shift.
s, roster = P(ad, "/api/roster/prod", {"users": ["operator"]})
assert s == 200 and "operator" in roster.get("prod", []), ("production roster fixture", s, roster)
APW, OPW, SPW = "admin1239x", "operator1239x", "super1239x"
E = "Esterification"
ms = G(ad, "/api/bmr/masters")[1]["masters"]
ok("masters carry their sections and step section numbers", all(ms[p]["data"].get("sections") and all("sec" in s for s in ms[p]["data"]["steps"]) for p in ms), [p for p in ms if not ms[p]["data"].get("sections")])
ok("Esterification sections as on the approved screen", [x["name"] for x in ms[E]["data"]["sections"]] == ["Charging", "Reaction", "Settling and transfer"])
m = copy.deepcopy(ms[E]["data"])
m["steps"][0]["signMode"] = "op"
m["lists"] = [{"name": "Feed Tank", "options": ["T-539", "T-540"]}, {"name": "", "options": ["x"]}]
m["yieldCfg"] = {"method": "custom", "auto": "false", "precision": "1", "num": "actual", "den": "batch", "mult": "100"}
m["sections"].append({"name": "Extra"}); m["steps"].append({"text": "Extra step", "note": "", "sec": 3})
s, j = P(ad, "/api/bmr/master", {"process": E, "data": m, "reason": "F11 test", "secret": APW}); ok("master with sections, sign mode, lists and yield settings saved", s == 200, j)
n = G(ad, "/api/bmr/masters")[1]["masters"][E]["data"]
ok("operator-only sign mode kept", n["steps"][0].get("signMode") == "op")
ok("custom dropdown list kept, nameless one dropped", n["lists"] == [{"name": "Feed Tank", "options": ["T-539", "T-540"]}], n.get("lists"))
ok("yield settings cleaned (auto off, precision 1, custom)", n["yieldCfg"]["method"] == "custom" and n["yieldCfg"]["auto"] is False and n["yieldCfg"]["precision"] == 1 and n["yieldCfg"]["den"] == "batch", n.get("yieldCfg"))
bad = copy.deepcopy(n); bad["yieldCfg"]["mult"] = 0
s, j = P(ad, "/api/bmr/master", {"process": E, "data": bad, "reason": "x", "secret": APW}); ok("multiplier 0 refused", s == 400, j)
bad = copy.deepcopy(n); bad["steps"][2]["sec"] = 3
s, j = P(ad, "/api/bmr/master", {"process": E, "data": bad, "reason": "x", "secret": APW}); ok("steps out of section order refused", s == 400, j)
now = A.now_ist(); T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
RX = [i for g in n["equipment"] if "reactor" in g["name"].lower() for i in g["items"]][0]
s, j = P(op, "/api/drafts", {"payload": {"reactor": RX, "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True}, "process": E}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); no = j["batch"]["no"]; U = "/api/bmr/batch/%s/" % no
k0, k1 = n["stepSigns"][0]["key"], n["stepSigns"][1]["key"]
s, j = P(op, U + "sign", {"target": "step:0:" + k0, "secret": OPW}); ok("operator signs the operator-only step", s == 200, (s, j))
s, j = P(sv, U + "sign", {"target": "step:0:" + k1, "secret": SPW}); ok("supervisor slot refused on an operator-only step", s == 400 and "operator only" in str(j), (s, j))
print("TOTAL", N[0], "FAIL", F[0])
sys.exit(1 if F[0] else 0)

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
ad, op = cl("admin", "admin123"), cl("operator", "operator123")
# Operator signing assertions require an active-shift roster entry.
s, roster = P(ad, "/api/roster/prod", {"users": ["operator"]})
assert s == 200 and "operator" in roster.get("prod", []), ("production roster fixture", s, roster)
APW, OPW = "admin1239x", "operator1239x"
E = "Esterification"
m = G(ad, "/api/bmr/masters")[1]["masters"][E]["data"]
m2 = copy.deepcopy(m)
m2["steps"][0]["text"] = "**Clean** the area of {reactor}\n- first point\n- second point"
m2["steps"][0]["timing"] = "date"
m2["steps"][2]["after"] = 2
m2["header"]["revision"] = "03"
s, j = P(ad, "/api/bmr/master", {"process": E, "data": m2, "reason": "F9 test", "secret": APW}); ok("master with rich text, date-only mode and after-step saved", s == 200, j)
n = G(ad, "/api/bmr/masters")[1]["masters"][E]["data"]
ok("rich text keeps its line breaks and marks", n["steps"][0]["text"].startswith("**Clean**") and "\n- second point" in n["steps"][0]["text"], n["steps"][0]["text"])
ok("timing 'date' kept; bad value dropped", n["steps"][0]["timing"] == "date")
ok("after-step kept", n["steps"][2]["after"] == 2 and n["header"]["revision"] == "03")
m3 = copy.deepcopy(n); m3["steps"][1]["timing"] = "weird"; m3["steps"][1]["after"] = "x"
s, j = P(ad, "/api/bmr/master", {"process": E, "data": m3, "reason": "F9 test 2", "secret": APW}); n3 = G(ad, "/api/bmr/masters")[1]["masters"][E]["data"]
ok("invalid timing and after-step are ignored", s in (200, 400) and "timing" not in n3["steps"][1] and "after" not in n3["steps"][1], j)
now = A.now_ist(); T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
RX = [i for g in n3["equipment"] if "reactor" in g["name"].lower() for i in g["items"]][0]
b_ = {"reactor": RX, "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True}
s, j = P(op, "/api/drafts", {"payload": b_, "process": E}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); no = j["batch"]["no"]; U = "/api/bmr/batch/%s/" % no
k = n3["stepSigns"][0]["key"]
s, j = P(op, U + "sign", {"target": "step:2:" + k, "secret": OPW}); ok("step 3 refused before step 2 is signed", s == 409 and "after step 2" in str(j), (s, j))
s, j = P(op, U + "sign", {"target": "step:0:" + k, "secret": OPW}); ok("step 1 signs", s == 200, (s, j))
s, j = P(op, U + "sign", {"target": "step:1:" + k, "secret": OPW}); ok("step 2 signs or needs its A.R. (not blocked by the after rule)", s in (200, 409) and "after step" not in str(j), (s, j))
print("TOTAL", N[0], "FAIL", F[0])
sys.exit(1 if F[0] else 0)

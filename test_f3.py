import os, sys, json
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "smt1"), SECRET_KEY="x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
from datetime import timedelta
N = [0]; F = [0]
def cl(uid, pw):
    c = A.app.test_client(); r = c.post("/api/login", json={"id": uid, "password": pw}); assert r.status_code == 200, r.json
    if r.json["user"]["mustChange"]:   # a password change ends every session: sign in again
        new_pw = pw + ("A9x" if len(pw) < 6 else "9x")
        r = c.post("/api/change-password", json={"old": pw, "new": new_pw}); assert r.status_code == 200, (uid, r.json)
        r = c.post("/api/login", json={"id": uid, "password": new_pw}); assert r.status_code == 200, (uid, r.json)
    return c
def P(c, u, j=None, m="post"): r = getattr(c, m)(u, json=j if j is not None else {}); return r.status_code, r.json
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
ad, op, sv, qc = cl("admin","admin123"), cl("operator","operator123"), cl("supervisor","super123"), cl("qc","qc123")
now = A.now_ist(); T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
ms = G(ad, "/api/bmr/masters")[1]["masters"]
OPW = "operator1239x"
def stp(p, i): return ms[p]["data"]["steps"][i]
def auto(p, i): return [f for f in stp(p, i)["fields"] if f.get("auto")]
E, S, D = "Esterification", "Saponification", "Dehydrogenation"
ok("Esterification step 2: quantity with limits, tank dropdown, reactor, linked to fresh acetic acid", "{qty:1000-3000 kg}" in stp(E, 1)["text"] and "{reactor}" in stp(E, 1)["text"] and [(f["min"], f["max"]) for f in auto(E, 1) if f["key"] == "q1"] == [(1000.0, 3000.0)] and auto(E, 1)[0]["link"], stp(E, 1))
ok("Esterification: old plain qty field is gone", not any(f["key"] == "qty" for i in (1, 2, 3) for f in stp(E, i)["fields"]))
ok("Esterification: catalyst step has a type dropdown and a quantity", [f["type"] for f in auto(E, 4)] == ["number", "select"] or [f["type"] for f in auto(E, 4)] == ["select", "number"], auto(E, 4))
ok("Esterification: filter and tank dropdowns in step 12", len([f for f in auto(E, 11) if f["type"] == "select"]) == 2)
ok("Esterification: charge steps need the A.R. before signing", all(stp(E, i).get("arReq") for i in (1, 2, 3, 4)))
ok("Saponification: reactor marker in steps 1 and 3; no more R-501 H/I/J/K/L/M text", "{reactor}" in stp(S, 0)["text"] and "{reactor}" in stp(S, 3)["text"] and "H/I/J/K/L/M" not in stp(S, 3)["text"])
ok("Saponification: lye quantity 3100-3200 kg, linked", [(f["min"], f["max"], bool(f["link"])) for f in auto(S, 2) if f["key"] == "q1"] == [(3100.0, 3200.0, True)], auto(S, 2))
ok("Saponification: IBA quantity has no range but is linked", [(f["min"], f["max"], bool(f["link"])) for f in auto(S, 3) if f["key"] == "q1"] == [(None, None, True)], auto(S, 3))
ok("Saponification: CR and R-601 dropdowns", [f["options"] for f in auto(S, 31) if f.get("options")] == [["CR-I", "CR-J", "CR-K", "CR-P"]] and len([f for f in auto(S, 35) if f.get("options")][0]["options"]) == 6, (auto(S, 31), auto(S, 35)))
ok("Saponification: SAT result has NMT 0.02", any(f.get("max") == 0.02 for f in stp(S, 22)["fields"]))
ok("Dehydrogenation: reactor in step 1 and 2, no typed total (sources panel holds it)", "{reactor}" in stp(D, 0)["text"] and "{reactor}" in stp(D, 1)["text"] and not stp(D, 1)["fields"], stp(D, 1))
ok("Dehydrogenation: filter, carbon column, tank and clarity dropdowns", len(auto(D, 14)) == 1 and len(auto(D, 15)) == 2 and auto(D, 16)[0]["options"] == ["Clear", "Not clear"])
ok("Dehydrogenation: step 8 is an instruction row, top-up steps conditional", stp(D, 7).get("ins") is True and stp(D, 8).get("cond") is True)
# the quantity typed in a step reaches the batch and the BOM
RX = lambda p: [i for g in ms[p]["data"]["equipment"] if "reactor" in g["name"].lower() for i in g["items"]][0]
b_ = {"reactor": RX(E), "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True}
s, j = P(op, "/api/drafts", {"payload": b_, "process": E}); s, j = P(op, "/api/drafts/%d/start" % j["id"]); no = j["batch"]["no"]; U = "/api/bmr/batch/%s/" % no
s, j = P(op, U + "entry", {"op": "stepVal", "index": 1, "key": "q1", "value": 2000}); ok("quantity typed in step 2 saved", s == 200, (s, j))
s, j = G(op, "/api/batches/%s" % no) if False else (200, None)
s, j = G(op, "/api/bmr/batch/" + no); b1 = j["extra"]
s, j = P(op, U + "entry", {"op": "stepVal", "index": 1, "key": "q1", "value": 9000}); ok("a value outside the range is saved (shown red) but..", s == 200, (s, j))
s, j = P(op, U + "sign", {"target": "step:0:" + ms[E]["data"]["stepSigns"][0]["key"], "secret": OPW}); ok("step 1 signs", s == 200, (s, j))
s, j = P(op, U + "sign", {"target": "step:1:" + ms[E]["data"]["stepSigns"][0]["key"], "secret": OPW}); ok("step 2 refused without the A.R. number", s == 409, (s, j))
print("TOTAL", N[0], "FAIL", F[0])

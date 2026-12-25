import os, sys, json, copy
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "smt1"), SECRET_KEY="x")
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
APW = "admin1239x"
# ---- Raw Material Ledger list chosen by Admin
for _n in ("Camphene", "Acetic Acid", "Caustic Soda", "Xylene"): P(ad, "/api/masterlists/material", {"name": _n, "unit": "kg"})
s, j = G(op, "/api/ledger-materials"); allm = j["all"]; ok("everybody can read the material list; nothing chosen yet", s == 200 and j["selected"] is None and len(allm) >= 3, j)
s, j = P(op, "/api/ledger-materials", {"names": allm[:1]}); ok("operator cannot choose ledger materials", s == 403, j)
s, j = P(ad, "/api/ledger-materials", {"names": ["No such material"]}); ok("name outside the master list refused", s == 400, j)
pick = allm[:2]; s, j = P(ad, "/api/ledger-materials", {"names": pick}); ok("admin ticks two materials", s == 200 and j["selected"] == pick, j)
s, j = G(op, "/api/state"); ok("state carries the chosen list and ledger shows only those", j["ledgerMats"] == pick and {m["name"] for m in j["matBal"]} == set(pick), (j["ledgerMats"], j["matBal"]))
s, j = P(op, "/api/materials", {"name": allm[2], "type": "Receipt", "qty": 5, "user": "operator"}); ok("transaction for an unticked material refused", s == 400 and "Ledger list" in j["error"], j)
s, j = P(op, "/api/materials", {"name": pick[0], "type": "Receipt", "qty": 5, "user": "operator"}); ok("ticked material accepted", s == 200, j)
# ---- view only
P(ad, "/api/users", {"id": "voop", "password": "Passw0rd1", "role": "operator", "name": "View Only", "empNo": "V1"})
s, j = P(ad, "/api/users/voop/processes", {"processes": [], "viewOnly": ["Esterification", "Column"]}); ok("admin sets view-only for Esterification and Column", s == 200, j)
s, j = G(ad, "/api/users"); u = [x for x in j["users"] if x["id"] == "voop"][0]; ok("user list shows the view-only processes", u["viewOnly"] == ["Esterification", "Column"], u)
vo = cl("voop", "Passw0rd1")
s, j = G(vo, "/api/state"); ok("state tells the screen", j["me"]["viewOnly"] == ["Esterification", "Column"], j["me"])
s, j = P(vo, "/api/clog/entry", {"column": "501C1", "date": "2026-12-10", "op": "hour", "shift": 0, "row": 0, "vals": {}}); ok("Column entry refused for view-only", s == 403 and "view-only" in j["error"], j)
s, j = P(vo, "/api/clog/sample", {"column": "501C1", "date": "2026-12-10"}); ok("Column sample refused for view-only", s == 403, j)
s, j = P(vo, "/api/drafts", {"payload": {"reactor": "R-401"}, "process": "Esterification"}); ok("Esterification draft refused for view-only", s == 403, j)
s, j = P(vo, "/api/drafts", {"payload": {"reactor": "R-201"}, "process": "Isomerisation"}); ok("other process is not blocked", s != 403, j)
s, j = G(vo, "/api/clog/sheet?column=501C1&date=2026-12-10"); ok("view-only can still read the sheet", s == 200, j)
s, j = P(op, "/api/clog/entry", {"column": "501C1", "date": "2026-12-10", "op": "hour", "shift": 0, "row": 0, "vals": {}}); ok("normal operator not blocked", s != 403, j)
s, j = P(ad, "/api/users/voop/processes", {"processes": ["Isomerisation"], "viewOnly": ["Esterification"]}); ok("view-only process is added to the access list", s == 200, j)
s, j = G(ad, "/api/users"); u = [x for x in j["users"] if x["id"] == "voop"][0]; ok("access list now has both", set(u["procs"]) == {"Isomerisation", "Esterification"}, u)
s, j = P(ad, "/api/users/voop/processes", {"processes": ["Nonsense"], "viewOnly": []}); ok("invalid process refused", s == 400, j)
# ---- highlighted sums
s, j = G(ad, "/api/clog/columns"); c = [x for x in j["columns"] if x["id"] == "501C1"][0]
def save(col, reason="sums", who=ad): return P(who, "/api/clog/column", {"column": col, "reason": reason, "secret": APW, "originalId": col["id"]})
n1, n2 = c["comps"][0], c["comps"][1]
bad = copy.deepcopy(c); bad["sums"] = [{"name": "", "parts": [n1], "op": ""}]; s, j = save(bad); ok("sum needs a name", s == 400, j)
bad = copy.deepcopy(c); bad["sums"] = [{"name": "X", "parts": ["nope"], "op": ""}]; s, j = save(bad); ok("sum needs real components", s == 400, j)
bad = copy.deepcopy(c); bad["sums"] = [{"name": "X", "parts": [n1], "op": "NLT"}]; s, j = save(bad); ok("NLT needs a limit", s == 400, j)
nm = n1 + " + " + n2; good = copy.deepcopy(c); good["sums"] = [{"name": nm, "parts": [n1, n2], "op": "NLT", "lo": 95}]
s, j = save(good); ok("admin saves the highlighted sum", s == 200, j)
s, j = G(op, "/api/clog/columns"); c2 = [x for x in j["columns"] if x["id"] == "501C1"][0]; ok("operator gets the sum definition", c2["sums"][0]["name"] == nm and c2["sums"][0]["lo"] == 95.0 and c2["sums"][0]["hi"] is None, c2["sums"])
D = "2026-12-11"
s, j = P(op, "/api/clog/sample", {"column": "501C1", "date": D, "remark": "sum test"}); sid = j["id"]
P(qc, "/api/samples/%d/receive" % sid, {"ar": "INP/1226/901"})
comps = {n: 0 for n in c["comps"]}; comps[n1] = 90; comps[n2] = 3; comps[c["comps"][2]] = 7
s, j = P(qc, "/api/samples/%d/result" % sid, {"comps": comps}); ok("QC saves a result with the sum below spec", s == 200, j)
s, j = G(sv, "/api/state"); al = [a for a in j["alerts"] if a["kind"] == "col_sum" and a["status"] == "Open"]
ok("alert raised for the supervisor (Dashboard / bell)", len(al) == 1 and "93" in al[0]["message"] and "NLT 95" in al[0]["message"], al)
s, j = G(qc, "/api/state"); ok("QC sees the alert too", any(a["kind"] == "col_sum" for a in j["alerts"]))
s, j = G(op, "/api/state"); ok("plain operator is not alerted", not any(a["kind"] == "col_sum" for a in j["alerts"]))
s, j = G(op, "/api/clog/dashboard?date=" + D); card = [x for x in j["cards"] if x["id"] == "501C1"][0]
sm = card["analysis"]["sums"][0]; ok("Column card: sum 93 and NOT met", sm["value"] == 93.0 and sm["ok"] is False and sm["spec"] == "NLT 95 %", card["analysis"])

P(qs, "/api/samples/%d/decision" % sid, {"decision": "Approved", "comment": "ok", "password": "qcsuper1239x"})
comps[n1] = 95; comps[c["comps"][2]] = 2; s, j = P(qs, "/api/samples/%d/edit" % sid, {"comps": comps, "reason": "re-test", "ar": "INP/1226/901", "password": "qcsuper1239x"})
ok("QC supervisor modifies the result", s == 200, j)
s, j = G(sv, "/api/state"); ok("alert cleared when the sum now meets the spec", not any(a["kind"] == "col_sum" and a["status"] == "Open" for a in j["alerts"]), j["alerts"])
s, j = G(op, "/api/clog/dashboard?date=" + D); sm = [x for x in j["cards"] if x["id"] == "501C1"][0]["analysis"]["sums"][0]; ok("card shows met", sm["ok"] is True and sm["value"] == 98.0, sm)
print("TOTAL", N[0], "FAIL", F[0])
sys.exit(1 if F[0] else 0)

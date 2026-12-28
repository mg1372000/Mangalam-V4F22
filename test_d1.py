import os, sys, json
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "d1t1"), SECRET_KEY="x")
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
def P(c, u, j=None, m="post"): r = getattr(c, m)(u, json=j if j is not None else {}); return r.status_code, r.json
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
ad = cl("admin", "admin123")
def mkuser(i, role):
    s, j = P(ad, "/api/users", {"id": i, "password": "Passw0rd1", "role": role, "name": i.upper(), "empNo": i}); assert s == 200, j
    c = cl(i, "Passw0rd1"); P(c, "/api/mpin/set", {"password": "Passw0rd19x", "mpin": "482715"}); return c
op1, op2, op3, op4 = (mkuser("opa", "operator"), mkuser("opb", "operator"), mkuser("opc", "operator"), mkuser("opd", "operator"))
sv1, sv2, sv3 = mkuser("sva", "supervisor"), mkuser("svb", "supervisor"), mkuser("svc", "supervisor")
qa1, qa2 = mkuser("qca", "qc"), mkuser("qcb", "qc"); qm = mkuser("qcm", "qc_supervisor"); mg = mkuser("mgr", "manager")
PR = "Isomerisation"
def accept(c, hid, secret="482715", d="Confirmed", reason=""): return P(c, "/api/handovers/%d/decision" % hid, {"decision": d, "password": secret, "reason": reason})
# ---------------- operator handover to up to 3
s, j = P(op1, "/api/handovers", {"process": PR, "incomings": ["opa", "opb"]}); ok("cannot hand over to yourself", s == 400, j)
s, j = P(op1, "/api/handovers", {"process": PR, "incomings": ["opb", "opc", "opd", "operator"]}); ok("more than 3 incoming refused", s == 400, j)
s, j = P(op1, "/api/handovers", {"process": PR, "incomings": ["sva"]}); ok("a supervisor cannot be the incoming OPERATOR", s == 400, j)
s, j = P(op1, "/api/handovers", {"process": PR, "incomings": ["opb", "opc", "opd"], "remarks": "all ok", "rowRemarks": {"R-301F": "keep stirring"}}); ok("operator hands over to 3 people", s == 200, j); h1 = j["id"]
s, j = G(op1, "/api/state"); ho = [x for x in j["handovers"] if x["id"] == h1][0]
ok("handover lists the 3 incoming people, still Pending", ho["incomings"] == ["opb", "opc", "opd"] and ho["status"] == "Pending", ho)
ok("per-reactor remark saved in the report", any(r.get("remark") == "keep stirring" for r in ho["snapshot"]["reactors"]), ho["snapshot"])
s, j = P(op1, "/api/handovers", {"process": PR, "incomings": ["opb"]}); ok("second handover for the same section refused while one is pending", s == 409, j)
s, j = accept(op4, h1); ok("accept by MPIN: one of the three (opd) takes charge", s == 200, j)
s, j = accept(op2, h1); ok("another picked person cannot accept after that; message says who took charge", s == 400 and "opd" in j["error"], j)
ho = [x for x in G(op1, "/api/state")[1]["handovers"] if x["id"] == h1][0]; ok("status Confirmed, taken by opd", ho["status"] == "Confirmed" and ho["decidedBy"] == "opd" and ho["incoming"] == "opd", ho)
# not picked
s, j = P(op1, "/api/handovers", {"process": PR, "incomings": ["opb", "opc"]}); h2 = j["id"]
s, j = accept(op4, h2); ok("someone who was not picked cannot accept", s == 403, j)
s, j = accept(op2, h2, secret="111333"); ok("wrong MPIN does not accept", s == 403, j)
s, j = accept(op2, h2, d="Rejected"); ok("decline needs a reason", s == 400, j)
s, j = accept(op2, h2, d="Rejected", reason="busy"); ok("one declines: still waiting for the other", s == 200 and j.get("stillPending"), j)
ho = [x for x in G(op1, "/api/state")[1]["handovers"] if x["id"] == h2][0]; ok("declined person removed from list; still Pending", ho["incomings"] == ["opc"] and ho["status"] == "Pending", ho)
s, j = accept(op3, h2, d="Rejected", reason="not coming"); ok("last one declines: handover Rejected", s == 200 and not j.get("stillPending"), j)
ho = [x for x in G(op1, "/api/state")[1]["handovers"] if x["id"] == h2][0]; ok("status Rejected", ho["status"] == "Rejected", ho)
# cancel
s, j = P(op1, "/api/handovers", {"process": PR, "incomings": ["opb"]}); h3 = j["id"]
s, j = P(op2, "/api/handovers/%d/cancel" % h3); ok("only the sender can cancel", s == 403, j)
s, j = P(op1, "/api/handovers/%d/cancel" % h3); ok("sender cancels (reliever did not come)", s == 200, j)
ho = [x for x in G(op1, "/api/state")[1]["handovers"] if x["id"] == h3][0]; ok("status Cancelled", ho["status"] == "Cancelled", ho)
s, j = accept(op2, h3); ok("cancelled handover cannot be accepted", s == 400, j)
s, j = P(op1, "/api/handovers/%d/cancel" % h1); ok("confirmed handover cannot be cancelled", s == 400, j)
# ---------------- supervisor: whole plant
s, j = P(op1, "/api/handovers", {"process": "Plant", "incomings": ["svb"]}); ok("operator cannot do the plant handover", s == 403, j)
s, j = P(sv1, "/api/handovers", {"process": "Plant", "incomings": ["opa"]}); ok("incoming of a plant handover must be a supervisor", s == 400, j)
s, j = P(sv1, "/api/handovers", {"process": "Plant", "incomings": ["svb", "svc"], "remarks": "plant fine", "rowRemarks": {"Isomerisation|R-301F": "sup remark", "Column|COL-A": "x"}}); ok("supervisor hands over whole plant to 2 supervisors", s == 200, j); hp = j["id"]
st = G(sv1, "/api/state")[1]; ho = [x for x in st["handovers"] if x["id"] == hp][0]; sn = ho["snapshot"]
ok("plant report has every process with reactors", [p["process"] for p in sn["processes"]] == list(A.PROC_NAMES) and all(p["rows"] for p in sn["processes"]), [p["process"] for p in sn["processes"]])
ok("plant report has Column and Flaker", [a["area"] for a in sn["areas"]] == list(A.AREAS), [a.get("area") for a in sn["areas"]])
ok("per-equipment supervisor remark kept", any(r["remark"] == "sup remark" for p in sn["processes"] for r in p["rows"]), sn["processes"][0]["rows"][:1])
ok("plant report includes roster key", "shiftKey" in sn and isinstance(sn["roster"], list))
ok("operators do not see plant handovers", not [x for x in G(op1, "/api/state")[1]["handovers"] if x["process"] == "Plant"])
s, j = accept(sv3, hp); ok("supervisor svc accepts the plant handover", s == 200, j)
s, j = accept(sv2, hp); ok("svb is told it is already taken", s == 400, j)
# ---------------- roster (operators on duty)
s, j = G(op1, "/api/roster"); ok("roster is empty at first", s == 200 and j["prod"] == [] and j["qc"] == [], j)
ok("signer list shows only people signed in on this browser", {u["id"] for u in G(op1, "/api/signers")[1]["users"]} == {op1.get("/api/me").json.get("id", "opa")}, G(op1, "/api/signers")[1]["users"])
s, j = P(op1, "/api/roster/prod", {"users": ["opa"]}); ok("operator cannot set the roster", s == 403, j)
s, j = P(sv1, "/api/roster/prod", {"users": ["opa", "sva"]}); ok("only operators can be ticked", s == 400, j)
s, j = P(sv1, "/api/roster/prod", {"users": ["opa", "opb"]}); ok("supervisor ticks opa, opb", s == 200 and j["prod"] == ["opa", "opb"], j)
gj = G(op1, "/api/signers")[1]; sg = {u["id"] for u in gj["users"]}
ok("signers list carries each section's ticked operators", gj["bySection"]["Isomerisation"] == ["opa", "opb"] and gj["bySection"]["Column"] == ["opa", "opb"], gj["bySection"])
ok("ticking the roster does not add people to the signer list", not {"opb", "opc", "opd"} & sg, sg)
ok("quick-switch list follows the roster (ticked operators, supervisors, admin)", {"opa", "opb", "sva", "svb", "admin"} <= {u["id"] for u in gj["quickSwitchUsers"]} and not {"opc", "opd"} & {u["id"] for u in gj["quickSwitchUsers"]}, gj["quickSwitchUsers"])
# ---- per-section lists
s, j = P(sv1, "/api/roster/prod", {"sections": {"Isomerisation": ["opa"], "Esterification": ["opb", "opc"], "DCS": ["opd"]}}); ok("per-section lists saved (incl. DCS)", s == 200 and j["bySection"]["Isomerisation"] == ["opa"] and j["bySection"]["Esterification"] == ["opb", "opc"] and j["bySection"]["DCS"] == ["opd"], j.get("bySection"))
ok("sections not sent keep their list", j["bySection"]["Column"] == ["opa", "opb"] and j["bySection"]["Flaker"] == ["opa", "opb"], j["bySection"])
s, j = P(sv1, "/api/roster/prod", {"sections": {"Nowhere": ["opa"]}}); ok("unknown section refused", s == 400, j)
s, j = P(sv1, "/api/roster/prod", {"sections": {"DCS": ["sva"]}}); ok("only operators can be put on a section", s == 400, j)
s, j = P(op1, "/api/roster/prod", {"sections": {"DCS": ["opa"]}}); ok("operator cannot set section lists", s == 403, j)
s, j = P(sv1, "/api/roster/prod", {"sections": {"Esterification": ["opb"]}}); ok("saving one section leaves the others", s == 200 and j["bySection"]["Isomerisation"] == ["opa"] and j["bySection"]["Esterification"] == ["opb"], j.get("bySection"))
P(sv1, "/api/roster/prod", {"users": ["opa", "opb", "opc"]})
s, j = P(mg, "/api/roster/prod", {"users": ["opa", "opb", "opc"]}); ok("manager can change the roster", s == 200 and j["prod"] == ["opa", "opb", "opc"], j)
s, j = P(ad, "/api/roster/prod", {"users": []}); ok("admin clears the roster: every section empty", s == 200 and all(v == [] for v in G(op1, "/api/signers")[1]["bySection"].values()), j)
ok("roster in state for the screens", "roster" in G(op1, "/api/state")[1] and "shiftKey" in G(op1, "/api/state")[1]["roster"])
# ---------------- QC list
s, j = P(qa1, "/api/roster/qc", {"users": ["qca"]}); ok("QC analyst cannot set the QC list", s == 403, j)
s, j = P(sv1, "/api/roster/qc", {"users": ["qca"]}); ok("supervisor cannot set the QC list", s == 403, j)
s, j = P(qm, "/api/roster/qc", {"users": ["qca", "opa"]}); ok("only QC analysts can be on the QC list", s == 400, j)
s, j = P(qm, "/api/roster/qc", {"users": ["qca"]}); ok("QC manager sets the QC list", s == 200 and j["qc"] == ["qca"], j)
sg = {u["id"] for u in G(op1, "/api/signers")[1]["quickSwitchUsers"]}; ok("quick-switch QC list shows only the ticked QC; QC manager still shown", "qca" in sg and "qcb" not in sg and "qcm" in sg, sg)
s, j = P(ad, "/api/roster/qc", {"users": ["qca", "qcb"]}); ok("admin can set the QC list too", s == 200 and j["qc"] == ["qca", "qcb"], j)
with A.db() as c_:
    cu = c_.cursor(); cu.execute("SELECT count(*) n FROM audit_log WHERE action IN ('ROSTER SET','QC LIST SET','HANDOVER CANCELLED','HANDOVER DECLINED')"); ok("roster, QC list, decline and cancel are audited", cu.fetchone()["n"] >= 6)
print("\nD1 API TOTAL %d  FAILED %d" % (N[0], F[0]))

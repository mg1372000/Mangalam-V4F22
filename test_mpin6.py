"""API tests: 6-digit MPIN rules and who may sign (duty roster, Manager, QA, old 4-digit MPINs).
Run with a fresh database:  TDB=<dbname> python3 test_mpin6.py"""
import os, sys
os.environ.setdefault("DB_HOST", "/tmp"); os.environ.setdefault("DB_PORT", "5433"); os.environ.setdefault("DB_USER", "pgtest")
os.environ["DB_NAME"] = os.environ.get("TDB", "mpin6"); os.environ.setdefault("SECRET_KEY", "x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app as A, core
from flask import g
from werkzeug.security import generate_password_hash as H

N = [0]; F = [0]
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:200]) if (info and not c) else ""))

PIN = "482715"
ROLES = ["admin", "supervisor", "qc_supervisor", "operator", "qc", "manager", "qa"]
with core.db() as c:
    cur = c.cursor()
    for uid, role in [("p_" + r, r) for r in ROLES] + [("p_operator2", "operator"), ("p_qc2", "qc")]:
        cur.execute("INSERT INTO app_users (id,role,pw_hash,mpin_hash,mpin_version,emp_name,active,must_change) VALUES (%s,%s,%s,%s,6,%s,true,false)",
                    (uid, role, H("x"), H(PIN), uid))

def sign(uid, role, pin=PIN):
    with A.app.test_request_context("/"):
        u = {"id": uid, "role": role}; g.user = u
        try:
            with core.db() as c:
                core.sign(c.cursor(), u, {"password": pin})
            return "ok"
        except core.ApiError as e:
            return str(e.args[0])

# nobody ticked on the duty roster: every role can sign
for r in ROLES:
    res = sign("p_" + r, r); ok("empty roster: %s can sign" % r, res == "ok", res)

with core.db() as c:
    c.cursor().execute("INSERT INTO duty_roster (kind,shift_key,user_id) VALUES ('prod',%s,'p_operator'),('qc','all','p_qc')", (core.roster_key(),))
# roster ticked: only ticked operators / QC, while Manager, QA and supervisors are not roster roles
for r in ROLES:
    res = sign("p_" + r, r); ok("roster ticked: %s can sign" % r, res == "ok", res)
for uid, role in (("p_operator2", "operator"), ("p_qc2", "qc")):
    res = sign(uid, role); ok("roster ticked: unticked %s is refused" % role, "roster" in res, res)

for bad in ("4827", "48271", "4827150", "abcdef"):
    res = sign("p_admin", "admin", bad); ok("signing refuses a non 6-digit MPIN: " + bad, "6-digit" in res, res)

# a user who still has the old 4-digit MPIN
with core.db() as c:
    c.cursor().execute("UPDATE app_users SET mpin_hash=%s, mpin_version=4 WHERE id='p_qa'", (H("4827"),))
res = sign("p_qa", "qa", "4827"); ok("old 4-digit MPIN cannot sign", "MPIN_UPGRADE_REQUIRED" in res, res)
cl = A.app.test_client()
with core.db() as c:
    c.cursor().execute("UPDATE app_users SET pw_hash=%s WHERE id='p_qa'", (H("Passw0rd19x"),))
tok = cl.post("/api/login", json={"id": "p_qa", "password": "Passw0rd19x"}).json["token"]
r = cl.post("/api/mpin/set", json={"oldMpin": "4827", "mpin": "640283"}, headers={"X-Session": tok})
ok("old MPIN can be changed to a 6-digit one", r.status_code == 200, r.json)
res = sign("p_qa", "qa", "640283"); ok("new 6-digit MPIN signs", res == "ok", res)

print("\nTOTAL %d  FAILED %d" % (N[0], F[0]))
sys.exit(1 if F[0] else 0)

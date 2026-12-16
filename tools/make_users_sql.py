"""Make an SQL file that bulk-loads users into Mangalam Production Monitor.

Usage (on the server PC, in the app folder, same Python as the app):
    python make_users_sql.py users.csv            -> writes users_import.sql
    python make_users_sql.py users.xlsx           -> needs: python -m pip install openpyxl

Columns (first row = headers, any order):
    Employee Code | id | Employee Name | Password | role
  optional extra columns: Designation | Plant | Department | Email

role accepts: admin, operator, supervisor, qc, qc_supervisor, manager
  or the names: Production Operator, Production Supervisor, QC Operator, QC Supervisor, Manager, Admin.
Passwords are turned into secure hashes here; the plain password is never written to the SQL.
Every user must change the password at first sign-in. Existing IDs are NOT overwritten.
"""
import csv, sys, re
from werkzeug.security import generate_password_hash

ROLES = {"admin": "admin", "operator": "operator", "production operator": "operator",
         "supervisor": "supervisor", "production supervisor": "supervisor",
         "qc": "qc", "qc operator": "qc", "qc_supervisor": "qc_supervisor",
         "qc supervisor": "qc_supervisor", "manager": "manager"}
ALIASES = {"employee code": "emp_no", "employee no": "emp_no", "emp code": "emp_no", "emp_no": "emp_no",
           "id": "id", "user id": "id", "login id": "id", "userid": "id",
           "employee name": "emp_name", "name": "emp_name", "emp_name": "emp_name",
           "password": "password", "role": "role", "designation": "designation",
           "plant": "plant", "department": "department", "dept": "department", "email": "email"}

def q(s):
    return "'" + str(s).replace("'", "''") + "'"

def read_rows(path):
    if path.lower().endswith(".xlsx"):
        import openpyxl
        ws = openpyxl.load_workbook(path, read_only=True).active
        rows = [[("" if c is None else str(c).strip()) for c in r] for r in ws.iter_rows(values_only=True)]
    else:
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = [[c.strip() for c in r] for r in csv.reader(f)]
    return [r for r in rows if any(r)]

def main(path):
    rows = read_rows(path)
    head = [ALIASES.get(h.strip().lower(), h.strip().lower()) for h in rows[0]]
    for need in ("id", "password", "role"):
        if need not in head:
            sys.exit("Missing column: " + need)
    out, bad, seen = ["BEGIN;"], [], set()
    for n, r in enumerate(rows[1:], start=2):
        d = dict(zip(head, r + [""] * (len(head) - len(r))))
        uid, pw = d.get("id", "").strip(), d.get("password", "")
        role = ROLES.get(d.get("role", "").strip().lower())
        if not uid or not re.fullmatch(r"[A-Za-z0-9._@-]{2,60}", uid): bad.append((n, "bad id")); continue
        if uid in seen: bad.append((n, "duplicate id in file")); continue
        if not role: bad.append((n, "unknown role '%s'" % d.get("role"))); continue
        if len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
            bad.append((n, "password needs 8+ characters with letters and digits")); continue
        seen.add(uid)
        out.append("INSERT INTO app_users (id, role, pw_hash, active, must_change, emp_name, emp_no, designation, plant, department, email) "
                   "VALUES (%s,%s,%s,TRUE,TRUE,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING;" % (
                   q(uid), q(role), q(generate_password_hash(pw)), q(d.get("emp_name", "")), q(d.get("emp_no", "")),
                   q(d.get("designation", "")), q(d.get("plant", "")), q(d.get("department", "")), q(d.get("email", ""))))
    out.append("COMMIT;")
    open("users_import.sql", "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("Users written: %d   Skipped: %d" % (len(seen), len(bad)))
    for n, why in bad: print("  row %d skipped: %s" % (n, why))
    print("Now open users_import.sql in pgAdmin Query Tool and press F5.")

if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])

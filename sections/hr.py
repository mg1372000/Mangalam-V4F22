# SECTION: HR foundation
# VERSION: 1.0
# OWNS: Company master, employee master, individual employee accounts and immutable employment history.
SECTION = "HR foundation"
VERSION = "1.0"

import re
from datetime import date
from flask import jsonify, request
from werkzeug.security import generate_password_hash

from core import app, ApiError, ROLES, audit, db, now_ist, pw_ok, require, revoke_user_sessions

NEEDS_FROM = {"training": ["assign_default_induction"]}

def _clean(value, label, limit=120, required=False):
    value = " ".join(str(value or "").split())
    if required and not value:
        raise ApiError("%s is required." % label)
    if len(value) > limit:
        raise ApiError("%s must be %d characters or fewer." % (label, limit))
    return value

def _date(value, label):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        raise ApiError("%s must be a valid date (YYYY-MM-DD)." % label)

def _hr_user():
    return require({"admin", "hr"})

def _company_out(r):
    return {"id": r["id"], "code": r["code"], "name": r["name"], "active": r["active"]}

@app.route("/api/hr/companies", methods=["GET"])
def hr_companies_get():
    _hr_user()
    with db() as conn:
        rows = conn.execute("SELECT id,code,name,active FROM hr_companies ORDER BY name").fetchall()
    return jsonify({"companies": [_company_out(r) for r in rows]})

@app.route("/api/hr/companies", methods=["POST"])
def hr_companies_add():
    u = _hr_user()
    b = request.get_json(silent=True) or {}
    code = _clean(b.get("code"), "Company code", 12, True).upper()
    name = _clean(b.get("name"), "Company name", 120, True)
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{1,11}", code):
        raise ApiError("Company code must be 2–12 letters, digits, hyphens or underscores.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT count(*) AS n FROM hr_companies")
        if cur.fetchone()["n"] >= 5:
            raise ApiError("This HR setup supports up to five companies.")
        cur.execute("INSERT INTO hr_companies(code,name,created_by) VALUES (%s,%s,%s) RETURNING id,code,name,active",
                    (code, name, u["id"]))
        row = cur.fetchone()
        cur.execute("INSERT INTO hr_employee_id_sequences(company_id,last_no) VALUES (%s,0)", (row["id"],))
        audit(cur, "HR COMPANY ADDED", "%s (%s)" % (name, code))
    return jsonify({"ok": True, "company": _company_out(row)}), 201

@app.route("/api/hr/employees", methods=["GET"])
def hr_employees_get():
    _hr_user()
    with db() as conn:
        rows = conn.execute(
            "SELECT e.user_id,e.company_id,c.code AS company_code,c.name AS company_name,e.employee_no,e.full_name,"
            "e.designation,e.department,e.plant,e.email,e.phone,e.date_of_birth,e.employment_status,e.joining_date,e.resignation_date,a.role AS application_role "
            "FROM hr_employees e JOIN hr_companies c ON c.id=e.company_id JOIN app_users a ON a.id=e.user_id "
            "ORDER BY c.name,e.full_name"
        ).fetchall()
    return jsonify({"employees": [{
        "userId": r["user_id"], "companyId": r["company_id"], "companyCode": r["company_code"],
        "companyName": r["company_name"], "employeeNo": r["employee_no"], "name": r["full_name"],
        "designation": r["designation"], "department": r["department"], "plant": r["plant"],
        "email": r["email"], "phone": r["phone"], "dateOfBirth": r["date_of_birth"].isoformat() if r["date_of_birth"] else None, "applicationRole": r["application_role"], "status": r["employment_status"],
        "joiningDate": r["joining_date"].isoformat(), "resignationDate": r["resignation_date"].isoformat() if r["resignation_date"] else None
    } for r in rows]})

@app.route("/api/hr/employees", methods=["POST"])
def hr_employee_add():
    u = _hr_user()
    b = request.get_json(silent=True) or {}
    uid = _clean(b.get("userId"), "Login ID", 30, True)
    password = b.get("temporaryPassword", "")
    role = b.get("applicationRole") or "employee"
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,30}", uid):
        raise ApiError("Login ID must be 3–30 letters, digits, dots, underscores or hyphens.")
    if not pw_ok(password):
        raise ApiError("Temporary password must be 8+ characters with letters and digits.")
    if role not in (ROLES - {"admin", "hr"}):
        raise ApiError("Invalid application role. HR cannot grant Admin or HR permissions.")
    company_id = b.get("companyId")
    try:
        company_id = int(company_id)
    except (TypeError, ValueError):
        raise ApiError("Select a valid company.")
    name = _clean(b.get("name"), "Employee name", 120, True)
    designation = _clean(b.get("designation"), "Designation", 100)
    department = _clean(b.get("department"), "Department", 100)
    plant = _clean(b.get("plant"), "Plant", 100)
    email = _clean(b.get("email"), "Email", 160)
    phone = _clean(b.get("phone"), "Phone", 30)
    joining_date = _date(b.get("joiningDate") or now_ist().date().isoformat(), "Joining date")
    dob = _date(b.get("dateOfBirth"), "Date of birth") if b.get("dateOfBirth") else None
    if dob and dob >= joining_date: raise ApiError("Date of birth must be before the joining date.")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ApiError("Email address is not valid.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM hr_companies WHERE id=%s AND active", (company_id,))
        if not cur.fetchone():
            raise ApiError("Company not found or inactive.")
        cur.execute("SELECT 1 FROM app_users WHERE id=%s", (uid,))
        if cur.fetchone():
            raise ApiError("Login ID already exists.")
        cur.execute("INSERT INTO app_users(id,role,pw_hash,must_change,emp_name,designation,plant,department,email) "
                    "VALUES (%s,%s,%s,TRUE,%s,%s,%s,%s,%s)",
                    (uid, role, generate_password_hash(password), name, designation, plant, department, email))
        cur.execute("INSERT INTO hr_employee_id_sequences(company_id,last_no) VALUES (%s,0) ON CONFLICT (company_id) DO NOTHING",
                    (company_id,))
        cur.execute("UPDATE hr_employee_id_sequences SET last_no=last_no+1 WHERE company_id=%s RETURNING last_no",
                    (company_id,))
        seq = cur.fetchone()["last_no"]
        cur.execute("SELECT code FROM hr_companies WHERE id=%s", (company_id,))
        code = cur.fetchone()["code"]
        employee_no = "%s-%05d" % (code, seq)
        cur.execute("UPDATE app_users SET emp_no=%s WHERE id=%s", (employee_no, uid))
        cur.execute("INSERT INTO hr_employees(user_id,company_id,employee_no,full_name,designation,department,plant,email,phone,joining_date,date_of_birth,created_by) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (uid,company_id,employee_no,name,designation,department,plant,email,phone,joining_date,dob,u["id"]))
        cur.execute("INSERT INTO hr_employment_history(user_id,company_id,employee_no,event_type,event_date,designation,department,recorded_by) "
                    "VALUES (%s,%s,%s,'JOINED',%s,%s,%s,%s)",
                    (uid,company_id,employee_no,joining_date,designation,department,u["id"]))
        assign_default_induction(cur, uid, company_id, joining_date, u["id"])
        audit(cur, "HR EMPLOYEE ADDED", "%s / %s / company %s / app role %s" % (name, employee_no, code, role))
    return jsonify({"ok": True, "userId": uid, "employeeNo": employee_no, "applicationRole": role}), 201

@app.route("/api/hr/employees/link-existing", methods=["POST"])
def hr_employee_link_existing():
    u = _hr_user()
    b = request.get_json(silent=True) or {}
    uid = _clean(b.get("userId"), "Existing login ID", 30, True)
    try:
        company_id = int(b.get("companyId"))
    except (TypeError, ValueError):
        raise ApiError("Select a valid company.")
    name = _clean(b.get("name"), "Employee name", 120, True)
    designation = _clean(b.get("designation"), "Designation", 100)
    department = _clean(b.get("department"), "Department", 100)
    plant = _clean(b.get("plant"), "Plant", 100)
    email = _clean(b.get("email"), "Email", 160)
    phone = _clean(b.get("phone"), "Phone", 30)
    joining_date = _date(b.get("joiningDate") or now_ist().date().isoformat(), "Joining date")
    dob = _date(b.get("dateOfBirth"), "Date of birth") if b.get("dateOfBirth") else None
    if dob and dob >= joining_date: raise ApiError("Date of birth must be before the joining date.")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ApiError("Email address is not valid.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id FROM app_users WHERE id=%s AND active", (uid,))
        if not cur.fetchone():
            raise ApiError("Existing active login not found.", 404)
        cur.execute("SELECT 1 FROM hr_employees WHERE user_id=%s", (uid,))
        if cur.fetchone():
            raise ApiError("This login is already linked to an HR employee record.")
        cur.execute("SELECT code FROM hr_companies WHERE id=%s AND active", (company_id,))
        company = cur.fetchone()
        if not company:
            raise ApiError("Company not found or inactive.")
        cur.execute("INSERT INTO hr_employee_id_sequences(company_id,last_no) VALUES (%s,0) ON CONFLICT (company_id) DO NOTHING",
                    (company_id,))
        cur.execute("UPDATE hr_employee_id_sequences SET last_no=last_no+1 WHERE company_id=%s RETURNING last_no",
                    (company_id,))
        employee_no = "%s-%05d" % (company["code"],cur.fetchone()["last_no"])
        cur.execute("INSERT INTO hr_employees(user_id,company_id,employee_no,full_name,designation,department,plant,email,phone,joining_date,date_of_birth,created_by) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (uid,company_id,employee_no,name,designation,department,plant,email,phone,joining_date,dob,u["id"]))
        cur.execute("UPDATE app_users SET emp_name=%s,emp_no=%s,designation=%s,department=%s,plant=%s,email=%s WHERE id=%s",
                    (name,employee_no,designation,department,plant,email,uid))
        cur.execute("INSERT INTO hr_employment_history(user_id,company_id,employee_no,event_type,event_date,designation,department,recorded_by) "
                    "VALUES (%s,%s,%s,'JOINED',%s,%s,%s,%s)",
                    (uid,company_id,employee_no,joining_date,designation,department,u["id"]))
        assign_default_induction(cur, uid, company_id, joining_date, u["id"])
        audit(cur, "HR EXISTING LOGIN LINKED", "%s / %s / company %s" % (uid,employee_no,company["code"]))
    return jsonify({"ok": True, "userId": uid, "employeeNo": employee_no}), 201

@app.route("/api/hr/employees/<uid>/profile", methods=["POST"])
def hr_employee_profile_set(uid):
    u = _hr_user()
    b = request.get_json(silent=True) or {}
    name = _clean(b.get("name"), "Employee name", 120, True)
    designation = _clean(b.get("designation"), "Designation", 100)
    department = _clean(b.get("department"), "Department", 100)
    plant = _clean(b.get("plant"), "Plant", 100)
    email = _clean(b.get("email"), "Email", 160)
    phone = _clean(b.get("phone"), "Phone", 30)
    dob = _date(b.get("dateOfBirth"), "Date of birth") if b.get("dateOfBirth") else None
    if dob and dob >= now_ist().date(): raise ApiError("Date of birth must be in the past.")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ApiError("Email address is not valid.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE hr_employees SET full_name=%s,designation=%s,department=%s,plant=%s,email=%s,phone=%s,date_of_birth=COALESCE(%s,date_of_birth),department_id=NULL,designation_id=NULL,updated_at=now() "
                    "WHERE user_id=%s", (name,designation,department,plant,email,phone,dob,uid))
        if not cur.rowcount:
            raise ApiError("Employee not found.", 404)
        cur.execute("UPDATE app_users SET emp_name=%s,designation=%s,department=%s,plant=%s,email=%s WHERE id=%s",
                    (name,designation,department,plant,email,uid))
        audit(cur, "HR EMPLOYEE PROFILE", "%s: %s / %s" % (uid,name,designation))
    return jsonify({"ok": True})

@app.route("/api/hr/employees/<uid>/resign", methods=["POST"])
def hr_employee_resign(uid):
    u = _hr_user()
    b = request.get_json(silent=True) or {}
    end_date = _date(b.get("resignationDate"), "Resignation date")
    remarks = _clean(b.get("remarks"), "Remarks", 500)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT e.company_id,e.employee_no,e.designation,e.department,e.joining_date,e.employment_status,a.role AS application_role FROM hr_employees e JOIN app_users a ON a.id=e.user_id WHERE e.user_id=%s FOR UPDATE OF e,a", (uid,))
        emp = cur.fetchone()
        if not emp:
            raise ApiError("Employee not found.", 404)
        if emp["employment_status"] != "Active":
            raise ApiError("Employee is already marked Former.")
        if emp["application_role"]=="admin" and u["role"]!="admin":
            raise ApiError("Only an Admin can mark an Admin account as Former.",403)
        if end_date < emp["joining_date"]:
            raise ApiError("Resignation date cannot be before the current joining date.")
        cur.execute("UPDATE hr_employees SET employment_status='Former',resignation_date=%s,updated_at=now() WHERE user_id=%s",
                    (end_date,uid))
        cur.execute("UPDATE app_users SET active=FALSE,must_change=TRUE WHERE id=%s",(uid,))
        revoke_user_sessions(cur,uid)
        cur.execute("UPDATE hr_shift_assignments SET effective_to=%s WHERE user_id=%s AND effective_from<=%s AND (effective_to IS NULL OR effective_to>%s)",
                    (end_date,uid,end_date,end_date))
        cur.execute("DELETE FROM hr_shift_assignments WHERE user_id=%s AND effective_from>%s",(uid,end_date))
        cur.execute("DELETE FROM hr_employee_rotations WHERE user_id=%s",(uid,))
        cur.execute("INSERT INTO hr_employment_history(user_id,company_id,employee_no,event_type,event_date,designation,department,remarks,recorded_by) "
                    "VALUES (%s,%s,%s,'RESIGNED',%s,%s,%s,%s,%s)",
                    (uid,emp["company_id"],emp["employee_no"],end_date,emp["designation"],emp["department"],remarks,u["id"]))
        audit(cur, "HR EMPLOYEE RESIGNED", "%s / %s / %s" % (uid,emp["employee_no"],end_date.isoformat()))
    return jsonify({"ok": True, "status": "Former"})

@app.route("/api/hr/employees/<uid>/rejoin", methods=["POST"])
def hr_employee_rejoin(uid):
    u = _hr_user()
    b = request.get_json(silent=True) or {}
    start_date = _date(b.get("joiningDate"), "Rejoining date")
    remarks = _clean(b.get("remarks"), "Remarks", 500)
    try:
        company_id = int(b.get("companyId"))
    except (TypeError, ValueError):
        raise ApiError("Select a valid company.")
    designation = _clean(b.get("designation"), "Designation", 100)
    department = _clean(b.get("department"), "Department", 100)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT e.company_id,e.employee_no,e.designation,e.department,e.joining_date,e.resignation_date,e.employment_status,a.role AS application_role "
                    "FROM hr_employees e JOIN app_users a ON a.id=e.user_id WHERE e.user_id=%s FOR UPDATE OF e,a", (uid,))
        emp = cur.fetchone()
        if not emp:
            raise ApiError("Employee not found.", 404)
        if emp["employment_status"] != "Former":
            raise ApiError("Only a Former employee can be rejoined.")
        if emp["application_role"]=="admin" and u["role"]!="admin":
            raise ApiError("Only an Admin can reactivate an Admin account.",403)
        if emp["resignation_date"] and start_date <= emp["resignation_date"]:
            raise ApiError("Rejoining date must be after the previous resignation date.")
        cur.execute("SELECT code FROM hr_companies WHERE id=%s AND active", (company_id,))
        company = cur.fetchone()
        if not company:
            raise ApiError("Company not found or inactive.")
        employee_no = emp["employee_no"]
        event_type = "REJOINED"
        if company_id != emp["company_id"]:
            cur.execute("INSERT INTO hr_employee_id_sequences(company_id,last_no) VALUES (%s,0) ON CONFLICT (company_id) DO NOTHING",
                        (company_id,))
            cur.execute("UPDATE hr_employee_id_sequences SET last_no=last_no+1 WHERE company_id=%s RETURNING last_no",
                        (company_id,))
            seq = cur.fetchone()["last_no"]
            employee_no = "%s-%05d" % (company["code"],seq)
            event_type = "COMPANY_CHANGED"
        if company_id != emp["company_id"]:
            cur.execute("DELETE FROM hr_employee_weekly_offs WHERE user_id=%s",(uid,))
        cur.execute("UPDATE hr_employees SET company_id=%s,employee_no=%s,designation=%s,department=%s,"
                    "department_id=NULL,designation_id=NULL,reports_to_user_id=NULL,"
                    "employment_status='Active',joining_date=%s,resignation_date=NULL,updated_at=now() WHERE user_id=%s",
                    (company_id,employee_no,designation,department,start_date,uid))
        cur.execute("UPDATE app_users SET active=TRUE,must_change=TRUE,emp_no=%s,designation=%s,department=%s WHERE id=%s",(employee_no,designation,department,uid))
        cur.execute("INSERT INTO hr_employment_history(user_id,company_id,employee_no,event_type,event_date,designation,department,remarks,recorded_by) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (uid,company_id,employee_no,event_type,start_date,designation,department,remarks,u["id"]))
        assign_default_induction(cur, uid, company_id, start_date, u["id"])
        audit(cur, "HR EMPLOYEE REJOINED", "%s / %s / company %s" % (uid,employee_no,company["code"]))
    return jsonify({"ok": True, "employeeNo": employee_no, "status": "Active"})

@app.route("/api/hr/employees/<uid>/history", methods=["GET"])
def hr_employee_history(uid):
    _hr_user()
    with db() as conn:
        rows = conn.execute(
            "SELECT h.id,h.employee_no,h.event_type,h.event_date,h.designation,h.department,h.remarks,h.recorded_by,"
            "c.code AS company_code,c.name AS company_name,h.recorded_at "
            "FROM hr_employment_history h JOIN hr_companies c ON c.id=h.company_id "
            "WHERE h.user_id=%s ORDER BY h.event_date,h.id", (uid,)
        ).fetchall()
    return jsonify({"history": [{
        "id":r["id"],"employeeNo":r["employee_no"],"event":r["event_type"],"date":r["event_date"].isoformat(),
        "designation":r["designation"],"department":r["department"],"remarks":r["remarks"],
        "recordedBy":r["recorded_by"],"companyCode":r["company_code"],"companyName":r["company_name"],
        "recordedAt":r["recorded_at"].isoformat()
    } for r in rows]})

@app.route("/api/hr/me", methods=["GET"])
def hr_me():
    u = require()
    with db() as conn:
        r = conn.execute("SELECT e.user_id,e.company_id,e.employee_no,e.full_name,e.designation,e.department,e.plant,e.email,e.phone,e.date_of_birth,e.employment_status,e.joining_date,e.resignation_date,c.code AS company_code,c.name AS company_name,a.role AS application_role FROM hr_employees e JOIN hr_companies c ON c.id=e.company_id JOIN app_users a ON a.id=e.user_id WHERE e.user_id=%s", (u["id"],)).fetchone()
    if not r:
        return jsonify({"employee": None})
    return jsonify({"employee": {"userId":r["user_id"],"companyId":r["company_id"],"employeeNo":r["employee_no"],"name":r["full_name"],"designation":r["designation"],"department":r["department"],"plant":r["plant"],"email":r["email"],"phone":r["phone"],"dateOfBirth":r["date_of_birth"].isoformat() if r["date_of_birth"] else None,"status":r["employment_status"],"joiningDate":r["joining_date"].isoformat(),"resignationDate":r["resignation_date"].isoformat() if r["resignation_date"] else None,"companyCode":r["company_code"],"companyName":r["company_name"],"applicationRole":r["application_role"]}})

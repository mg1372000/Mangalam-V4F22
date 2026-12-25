# SECTION: HR organisation and shifts
# VERSION: 1.0
# OWNS: Company-scoped departments, designations, reporting hierarchy, holidays, policies, shifts and rotations.
from datetime import date
from flask import jsonify, request
from core import app, ApiError, audit, db, require

NEEDS_FROM = {}

def _hr():
    return require({"admin","hr"})

def _txt(v,label,n=160,required=True):
    s=" ".join(str(v or "").split())
    if required and not s: raise ApiError("%s is required." % label)
    if len(s)>n: raise ApiError("%s is too long." % label)
    return s

def _company(cur,cid):
    try: cid=int(cid)
    except (TypeError,ValueError): raise ApiError("Select a valid company.")
    cur.execute("SELECT id,code,name FROM hr_companies WHERE id=%s AND active",(cid,))
    r=cur.fetchone()
    if not r: raise ApiError("Company not found or inactive.")
    return r

@app.route("/api/hr/org/<int:company_id>",methods=["GET"])
def hr_org_get(company_id):
    _hr()
    with db() as conn:
        cur=conn.cursor();_company(cur,company_id)
        cur.execute("SELECT id,parent_id,name,active FROM hr_departments WHERE company_id=%s ORDER BY COALESCE(parent_id,0),name",(company_id,))
        deps=[{"id":r["id"],"parentId":r["parent_id"],"name":r["name"],"active":r["active"]} for r in cur.fetchall()]
        cur.execute("SELECT id,name,active FROM hr_designations WHERE company_id=%s ORDER BY name",(company_id,))
        des=[{"id":r["id"],"name":r["name"],"active":r["active"]} for r in cur.fetchall()]
    return jsonify({"departments":deps,"designations":des})

@app.route("/api/hr/departments",methods=["POST"])
def hr_department_add():
    u=_hr();b=request.get_json(silent=True) or {}
    name=_txt(b.get("name"),"Department")
    with db() as conn:
        cur=conn.cursor();company=_company(cur,b.get("companyId"))
        parent=b.get("parentId")
        if parent:
            cur.execute("SELECT 1 FROM hr_departments WHERE id=%s AND company_id=%s AND active",(parent,company["id"]))
            if not cur.fetchone(): raise ApiError("Parent department must belong to the selected company.")
        cur.execute("INSERT INTO hr_departments(company_id,parent_id,name,created_by) VALUES (%s,%s,%s,%s) RETURNING id",
                    (company["id"],int(parent) if parent else None,name,u["id"]))
        did=cur.fetchone()["id"];audit(cur,"HR DEPARTMENT ADDED","%s / company %s"%(name,b["companyId"]))
    return jsonify({"ok":True,"id":did}),201

@app.route("/api/hr/designations",methods=["POST"])
def hr_designation_add():
    u=_hr();b=request.get_json(silent=True) or {};name=_txt(b.get("name"),"Designation",100)
    with db() as conn:
        cur=conn.cursor();company=_company(cur,b.get("companyId"))
        cur.execute("INSERT INTO hr_designations(company_id,name,created_by) VALUES (%s,%s,%s) RETURNING id",
                    (company["id"],name,u["id"]))
        did=cur.fetchone()["id"];audit(cur,"HR DESIGNATION ADDED","%s / company %s"%(name,b["companyId"]))
    return jsonify({"ok":True,"id":did}),201

@app.route("/api/hr/employees/<uid>/organisation",methods=["POST"])
def hr_employee_org_set(uid):
    u=_hr();b=request.get_json(silent=True) or {}
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s FOR UPDATE",(uid,));emp=cur.fetchone()
        if not emp: raise ApiError("Employee not found.",404)
        dep=int(b["departmentId"]) if b.get("departmentId") else None;des=int(b["designationId"]) if b.get("designationId") else None;manager=b.get("reportsToUserId") or None
        if dep:
            cur.execute("SELECT name FROM hr_departments WHERE id=%s AND company_id=%s AND active",(dep,emp["company_id"]))
            r=cur.fetchone()
            if not r: raise ApiError("Department must belong to the employee's company.")
            department=r["name"]
        else: department=""
        if des:
            cur.execute("SELECT name FROM hr_designations WHERE id=%s AND company_id=%s AND active",(des,emp["company_id"]))
            r=cur.fetchone()
            if not r: raise ApiError("Designation must belong to the employee's company.")
            designation=r["name"]
        else: designation=""
        if manager:
            cur.execute("SELECT 1 FROM hr_employees WHERE user_id=%s AND company_id=%s AND employment_status='Active'",(manager,emp["company_id"]))
            if not cur.fetchone(): raise ApiError("Reporting manager must be an active employee of the same company.")
            if manager==uid: raise ApiError("Employee cannot report to themselves.")
        cur.execute("UPDATE hr_employees SET department_id=%s,designation_id=%s,reports_to_user_id=%s,department=%s,designation=%s,updated_at=now() WHERE user_id=%s",
                    (int(dep) if dep else None,int(des) if des else None,manager,department,designation,uid))
        cur.execute("UPDATE app_users SET department=%s,designation=%s WHERE id=%s",(department,designation,uid))
        audit(cur,"HR ORG ASSIGNMENT","%s / %s / %s / reports to %s"%(uid,department,designation,manager or "none"))
    return jsonify({"ok":True})

@app.route("/api/hr/org-chart/<int:company_id>",methods=["GET"])
def hr_org_chart(company_id):
    _hr()
    with db() as conn:
        cur=conn.cursor();_company(cur,company_id)
        cur.execute("SELECT e.user_id,e.employee_no,e.full_name,e.designation,e.department,e.reports_to_user_id "
                    "FROM hr_employees e WHERE e.company_id=%s AND e.employment_status='Active' ORDER BY e.department,e.full_name",(company_id,))
        rows=cur.fetchall()
    return jsonify({"employees":[{"userId":r["user_id"],"employeeNo":r["employee_no"],"name":r["full_name"],
        "designation":r["designation"],"department":r["department"],"reportsTo":r["reports_to_user_id"]} for r in rows]})

@app.route("/api/hr/holidays/<int:company_id>",methods=["GET"])
def hr_holidays_get(company_id):
    require()
    with db() as conn:
        cur=conn.cursor();_company(cur,company_id)
        cur.execute("SELECT id,holiday_date,name,holiday_type FROM hr_company_holidays WHERE company_id=%s ORDER BY holiday_date",(company_id,))
        rows=cur.fetchall()
    return jsonify({"holidays":[{"id":r["id"],"date":r["holiday_date"].isoformat(),"name":r["name"],"type":r["holiday_type"]} for r in rows]})

@app.route("/api/hr/holidays",methods=["POST"])
def hr_holiday_add():
    u=_hr();b=request.get_json(silent=True) or {}
    try:d=date.fromisoformat(str(b.get("date")))
    except ValueError:raise ApiError("Holiday date must be YYYY-MM-DD.")
    name=_txt(b.get("name"),"Holiday name")
    kind=b.get("type") or "Public"
    if kind not in ("Public","Company","Optional"):raise ApiError("Invalid holiday type.")
    with db() as conn:
        cur=conn.cursor();company=_company(cur,b.get("companyId"))
        cur.execute("INSERT INTO hr_company_holidays(company_id,holiday_date,name,holiday_type,created_by) VALUES (%s,%s,%s,%s,%s) RETURNING id",
                    (company["id"],d,name,kind,u["id"]))
        hid=cur.fetchone()["id"];audit(cur,"HR HOLIDAY ADDED","%s / %s"%(name,d.isoformat()))
    return jsonify({"ok":True,"id":hid}),201

@app.route("/api/hr/policies/<int:company_id>",methods=["GET"])
def hr_policies_get(company_id):
    require()
    with db() as conn:
        cur=conn.cursor();_company(cur,company_id)
        cur.execute("SELECT id,title,body,effective_from,expires_on,acknowledgement_required,active FROM hr_company_policies WHERE company_id=%s AND active ORDER BY effective_from DESC",(company_id,))
        rows=cur.fetchall()
    return jsonify({"policies":[{"id":r["id"],"title":r["title"],"body":r["body"],"effectiveFrom":r["effective_from"].isoformat(),
        "expiresOn":r["expires_on"].isoformat() if r["expires_on"] else None,"ackRequired":r["acknowledgement_required"],"active":r["active"]} for r in rows]})

@app.route("/api/hr/policies",methods=["POST"])
def hr_policy_add():
    u=_hr();b=request.get_json(silent=True) or {}
    title=_txt(b.get("title"),"Policy title");body=_txt(b.get("body"),"Policy text",10000)
    try:start=date.fromisoformat(str(b.get("effectiveFrom")))
    except ValueError:raise ApiError("Effective date must be YYYY-MM-DD.")
    end=None
    if b.get("expiresOn"):
        try:end=date.fromisoformat(str(b["expiresOn"]))
        except ValueError:raise ApiError("Expiry date must be YYYY-MM-DD.")
    if end and end<start:raise ApiError("Expiry date cannot be before effective date.")
    with db() as conn:
        cur=conn.cursor();company=_company(cur,b.get("companyId"))
        cur.execute("INSERT INTO hr_company_policies(company_id,title,body,effective_from,expires_on,acknowledgement_required,created_by) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                    (company["id"],title,body,start,end,bool(b.get("ackRequired")),u["id"]))
        pid=cur.fetchone()["id"];audit(cur,"HR POLICY ADDED",title)
    return jsonify({"ok":True,"id":pid}),201

@app.route("/api/hr/shifts/<int:company_id>",methods=["GET"])
def hr_shifts_get(company_id):
    require()
    with db() as conn:
        cur=conn.cursor();_company(cur,company_id)
        cur.execute("SELECT id,code,name,start_time,end_time,break_minutes,crosses_midnight,active FROM hr_shifts WHERE company_id=%s ORDER BY code",(company_id,))
        rows=cur.fetchall()
    return jsonify({"shifts":[{"id":r["id"],"code":r["code"],"name":r["name"],"start":r["start_time"].isoformat(),
        "end":r["end_time"].isoformat(),"breakMinutes":r["break_minutes"],"crossesMidnight":r["crosses_midnight"],"active":r["active"]} for r in rows]})

@app.route("/api/hr/shifts",methods=["POST"])
def hr_shift_add():
    u=_hr();b=request.get_json(silent=True) or {}
    code=_txt(b.get("code"),"Shift code",20).upper();name=_txt(b.get("name"),"Shift name")
    try:
        from datetime import time
        st=time.fromisoformat(str(b.get("start")));en=time.fromisoformat(str(b.get("end")))
        br=int(b.get("breakMinutes") or 0)
    except (TypeError,ValueError):raise ApiError("Enter valid shift start, end and break minutes.")
    if st==en:raise ApiError("Shift start and end cannot be identical.")
    cross=bool(b.get("crossesMidnight")) or en<st
    with db() as conn:
        cur=conn.cursor();company=_company(cur,b.get("companyId"))
        cur.execute("INSERT INTO hr_shifts(company_id,code,name,start_time,end_time,break_minutes,crosses_midnight,created_by) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",(company["id"],code,name,st,en,br,cross,u["id"]))
        sid=cur.fetchone()["id"];audit(cur,"HR SHIFT ADDED","%s (%s)"%(name,code))
    return jsonify({"ok":True,"id":sid}),201

@app.route("/api/hr/shifts/assign",methods=["POST"])
def hr_shift_assign():
    u=_hr();b=request.get_json(silent=True) or {}
    uid=_txt(b.get("userId"),"Employee login",30)
    try:sid=int(b.get("shiftId"));start=date.fromisoformat(str(b.get("effectiveFrom")))
    except (TypeError,ValueError):raise ApiError("Choose a shift and valid effective date.")
    end=None
    if b.get("effectiveTo"):
        try:end=date.fromisoformat(str(b["effectiveTo"]))
        except ValueError:raise ApiError("End date must be YYYY-MM-DD.")
    if end and end<start:raise ApiError("Shift end date cannot be before its start date.")
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT e.company_id,s.company_id AS shift_company FROM hr_employees e JOIN hr_shifts s ON s.id=%s WHERE e.user_id=%s AND e.employment_status='Active'",(sid,uid))
        r=cur.fetchone()
        if not r or r["company_id"]!=r["shift_company"]:raise ApiError("Shift and employee must belong to the same company.")
        cur.execute("INSERT INTO hr_shift_assignments(user_id,shift_id,effective_from,effective_to,assigned_by) VALUES (%s,%s,%s,%s,%s)",
                    (uid,sid,start,end,u["id"]))
        audit(cur,"HR SHIFT ASSIGNED","%s / shift %s / %s"%(uid,sid,start.isoformat()))
    return jsonify({"ok":True}),201

def effective_shift(cur,uid,on_date):
    cur.execute("SELECT r.pattern_id,r.start_date FROM hr_employee_rotations r WHERE r.user_id=%s AND r.start_date<=%s",(uid,on_date))
    rot=cur.fetchone()
    if rot:
        cur.execute("SELECT sum(days_count) AS cycle FROM hr_shift_rotation_steps WHERE pattern_id=%s",(rot["pattern_id"],))
        cycle=cur.fetchone()["cycle"]
        if cycle:
            day=(on_date-rot["start_date"]).days%int(cycle)
            cur.execute("SELECT shift_id,days_count FROM hr_shift_rotation_steps WHERE pattern_id=%s ORDER BY step_no",(rot["pattern_id"],))
            sid=None
            for step in cur.fetchall():
                if day < int(step["days_count"]):
                    sid=step["shift_id"]
                    break
                day-=int(step["days_count"])
            if sid:
                cur.execute("SELECT id,code,name,start_time,end_time,break_minutes,crosses_midnight FROM hr_shifts WHERE id=%s",(sid,))
                r=cur.fetchone()
                if r:return r
    cur.execute("SELECT s.id,s.code,s.name,s.start_time,s.end_time,s.break_minutes,s.crosses_midnight "
                "FROM hr_shift_assignments a JOIN hr_shifts s ON s.id=a.shift_id "
                "WHERE a.user_id=%s AND a.effective_from<=%s AND (a.effective_to IS NULL OR a.effective_to>=%s) "
                "ORDER BY a.effective_from DESC,a.id DESC LIMIT 1",(uid,on_date,on_date))
    return cur.fetchone()

@app.route("/api/hr/shifts/my")
def hr_my_shift():
    u=require()
    try:d=date.fromisoformat(request.args.get("date") or date.today().isoformat())
    except ValueError:raise ApiError("Date must be YYYY-MM-DD.")
    with db() as conn:
        cur=conn.cursor();r=effective_shift(cur,u["id"],d)
    return jsonify({"shift":None if not r else {"id":r["id"],"code":r["code"],"name":r["name"],
        "start":r["start_time"].isoformat(),"end":r["end_time"].isoformat(),"breakMinutes":r["break_minutes"],
        "crossesMidnight":r["crosses_midnight"]}})

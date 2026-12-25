# SECTION: HR organisation and shifts
# VERSION: 1.0
# OWNS: Company-scoped departments, designations, reporting hierarchy, holidays, policies, shifts and rotations.
from datetime import date
from flask import jsonify, request
from core import app, ApiError, audit, db, now_ist, require

NEEDS_FROM = {"hr_comms": ["notify_user"]}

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

def _company_access(cur,u,cid):
    company=_company(cur,cid)
    if u["role"] not in ("admin","hr"):
        cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(u["id"],))
        emp=cur.fetchone()
        if not emp or emp["company_id"]!=company["id"]:raise ApiError("Not permitted for this company.",403)
    return company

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
            cur.execute("SELECT a.role FROM hr_employees e JOIN app_users a ON a.id=e.user_id "
                        "WHERE e.user_id=%s AND e.company_id=%s AND e.employment_status='Active' AND a.active",(manager,emp["company_id"]))
            manager_row=cur.fetchone()
            if not manager_row: raise ApiError("Reporting manager must be an active employee of the same company.")
            if manager_row["role"] not in ("manager","admin","hr"):
                raise ApiError("The reporting employee must separately have the Manager, HR or Admin application role to approve leave.")
            if manager==uid: raise ApiError("Employee cannot report to themselves.")
            cur.execute("WITH RECURSIVE chain(user_id,reports_to_user_id) AS ("
                        "SELECT user_id,reports_to_user_id FROM hr_employees WHERE user_id=%s "
                        "UNION ALL SELECT e.user_id,e.reports_to_user_id FROM hr_employees e JOIN chain c ON e.user_id=c.reports_to_user_id) "
                        "SELECT 1 FROM chain WHERE user_id=%s",(manager,uid))
            if cur.fetchone():raise ApiError("This reporting assignment would create an organisation-chart cycle.")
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
    u=require()
    with db() as conn:
        cur=conn.cursor();_company_access(cur,u,company_id)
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
    u=require()
    with db() as conn:
        cur=conn.cursor();_company_access(cur,u,company_id)
        cur.execute("SELECT p.id,p.title,p.body,p.effective_from,p.expires_on,p.acknowledgement_required,p.active,"
                    "EXISTS(SELECT 1 FROM hr_policy_acknowledgements a WHERE a.policy_id=p.id AND a.user_id=%s) AS acknowledged "
                    "FROM hr_company_policies p WHERE p.company_id=%s AND p.active ORDER BY p.effective_from DESC",(u["id"],company_id))
        rows=cur.fetchall()
    return jsonify({"policies":[{"id":r["id"],"title":r["title"],"body":r["body"],"effectiveFrom":r["effective_from"].isoformat(),
        "expiresOn":r["expires_on"].isoformat() if r["expires_on"] else None,"ackRequired":r["acknowledgement_required"],"acknowledged":r["acknowledged"],"active":r["active"]} for r in rows]})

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
        pid=cur.fetchone()["id"]
        cur.execute("SELECT user_id FROM hr_employees WHERE company_id=%s AND employment_status='Active'",(company["id"],))
        for recipient in cur.fetchall():
            notify_user(cur,recipient["user_id"],"policy","New company policy published",title,"policy",pid)
        audit(cur,"HR POLICY ADDED",title)
    return jsonify({"ok":True,"id":pid}),201

@app.route("/api/hr/shifts/<int:company_id>",methods=["GET"])
def hr_shifts_get(company_id):
    u=require()
    with db() as conn:
        cur=conn.cursor();_company_access(cur,u,company_id)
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
        cur.execute("SELECT 1 FROM hr_shift_assignments WHERE user_id=%s AND effective_from<=COALESCE(%s,DATE '9999-12-31') "
                    "AND COALESCE(effective_to,DATE '9999-12-31')>=%s",(uid,end,start))
        if cur.fetchone(): raise ApiError("This employee already has a shift assignment overlapping those dates.")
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
    try:d=date.fromisoformat(request.args.get("date") or now_ist().date().isoformat())
    except ValueError:raise ApiError("Date must be YYYY-MM-DD.")
    with db() as conn:
        cur=conn.cursor();r=effective_shift(cur,u["id"],d)
    return jsonify({"shift":None if not r else {"id":r["id"],"code":r["code"],"name":r["name"],
        "start":r["start_time"].isoformat(),"end":r["end_time"].isoformat(),"breakMinutes":r["break_minutes"],
        "crossesMidnight":r["crosses_midnight"]}})

@app.route("/api/hr/shift-rotations",methods=["POST"])
def hr_rotation_add():
    u=_hr();b=request.get_json(silent=True) or {}
    name=_txt(b.get("name"),"Rotation name",100);steps=b.get("steps")
    if not isinstance(steps,list) or not steps:raise ApiError("Add at least one shift step.")
    with db() as conn:
        cur=conn.cursor();company=_company(cur,b.get("companyId"))
        checked=[]
        for item in steps:
            try:sid=int(item.get("shiftId"));days=int(item.get("days"))
            except (TypeError,ValueError):raise ApiError("Each rotation step needs a valid shift and number of days.")
            if days<1 or days>365:raise ApiError("Rotation step days must be between 1 and 365.")
            cur.execute("SELECT 1 FROM hr_shifts WHERE id=%s AND company_id=%s AND active",(sid,company["id"]))
            if not cur.fetchone():raise ApiError("Every rotation shift must belong to the selected company.")
            checked.append((sid,days))
        cur.execute("INSERT INTO hr_shift_rotation_patterns(company_id,name,created_by) VALUES (%s,%s,%s) RETURNING id",
                    (company["id"],name,u["id"]))
        pid=cur.fetchone()["id"]
        for n,(sid,days) in enumerate(checked,1):
            cur.execute("INSERT INTO hr_shift_rotation_steps(pattern_id,step_no,shift_id,days_count) VALUES (%s,%s,%s,%s)",
                        (pid,n,sid,days))
        audit(cur,"HR SHIFT ROTATION ADDED","%s / %d steps"%(name,len(checked)))
    return jsonify({"ok":True,"id":pid}),201

@app.route("/api/hr/shift-rotations/assign",methods=["POST"])
def hr_rotation_assign():
    u=_hr();b=request.get_json(silent=True) or {}
    uid=_txt(b.get("userId"),"Employee login",30)
    try:pid=int(b.get("patternId"));start=date.fromisoformat(str(b.get("startDate")))
    except (TypeError,ValueError):raise ApiError("Choose a rotation and valid start date.")
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT e.company_id,p.company_id AS pattern_company FROM hr_employees e JOIN hr_shift_rotation_patterns p ON p.id=%s "
                    "WHERE e.user_id=%s AND e.employment_status='Active' AND p.active",(pid,uid))
        r=cur.fetchone()
        if not r or r["company_id"]!=r["pattern_company"]:raise ApiError("Employee and rotation must belong to the same company.")
        cur.execute("INSERT INTO hr_employee_rotations(user_id,pattern_id,start_date,assigned_by) VALUES (%s,%s,%s,%s) "
                    "ON CONFLICT(user_id) DO UPDATE SET pattern_id=EXCLUDED.pattern_id,start_date=EXCLUDED.start_date,assigned_by=EXCLUDED.assigned_by,created_at=now()",
                    (uid,pid,start,u["id"]))
        audit(cur,"HR SHIFT ROTATION ASSIGNED","%s / pattern %s / %s"%(uid,pid,start.isoformat()))
    return jsonify({"ok":True})

@app.route("/api/hr/weekly-offs",methods=["POST"])
def hr_weekly_offs_set():
    u=_hr();b=request.get_json(silent=True) or {};uid=_txt(b.get("userId"),"Employee login",30)
    days=b.get("weekdays")
    if not isinstance(days,list) or any(not isinstance(x,int) or x<0 or x>6 for x in days):
        raise ApiError("Weekdays must be a list of integers from 0 (Monday) to 6 (Sunday).")
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT 1 FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(uid,))
        if not cur.fetchone():raise ApiError("Active employee not found.",404)
        cur.execute("DELETE FROM hr_employee_weekly_offs WHERE user_id=%s",(uid,))
        for day in sorted(set(days)):
            cur.execute("INSERT INTO hr_employee_weekly_offs(user_id,weekday) VALUES (%s,%s)",(uid,day))
        audit(cur,"HR WEEKLY OFFS SET","%s / %s"%(uid,",".join(map(str,sorted(set(days))))))
    return jsonify({"ok":True})

@app.route("/api/hr/employees/<uid>/schedule",methods=["GET"])
def hr_employee_schedule(uid):
    u=require()
    if u["role"] not in ("admin","hr") and u["id"]!=uid:raise ApiError("Not permitted.",403)
    try:
        start=date.fromisoformat(request.args.get("from") or date.today().isoformat())
        end=date.fromisoformat(request.args.get("to") or start.isoformat())
    except ValueError:raise ApiError("Schedule dates must be YYYY-MM-DD.")
    if (end-start).days<0 or (end-start).days>92:raise ApiError("Schedule range must be 0–92 days.")
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s",(uid,));emp=cur.fetchone()
        if not emp:raise ApiError("Employee not found.",404)
        cur.execute("SELECT weekday FROM hr_employee_weekly_offs WHERE user_id=%s",(uid,))
        offs={r["weekday"] for r in cur.fetchall()}
        cur.execute("SELECT holiday_date,name FROM hr_company_holidays WHERE company_id=%s AND holiday_date BETWEEN %s AND %s",
                    (emp["company_id"],start,end))
        holidays={r["holiday_date"].isoformat():r["name"] for r in cur.fetchall()}
        rows=[];day=start
        while day<=end:
            shift=effective_shift(cur,uid,day)
            rows.append({"date":day.isoformat(),"weeklyOff":day.weekday() in offs,"holiday":holidays.get(day.isoformat()),
                "shift":None if not shift else {"id":shift["id"],"code":shift["code"],"name":shift["name"],
                "start":shift["start_time"].isoformat(),"end":shift["end_time"].isoformat(),"breakMinutes":shift["break_minutes"],
                "crossesMidnight":shift["crosses_midnight"]}})
            day=day.fromordinal(day.toordinal()+1)
    return jsonify({"schedule":rows})

# SECTION: HR leave management
# VERSION: 1.0
# OWNS: Company-specific leave types, allocations, balances, applications and configurable sequential approvals.
from datetime import date, timedelta
from decimal import Decimal
from flask import jsonify, request
from core import app, ApiError, ROLES, audit, db, now_ist, require

NEEDS_FROM = {"hr_comms": ["notify_user"]}

def _hr(): return require({"admin","hr"})
def _text(v,label,n=100):
    s=" ".join(str(v or "").split())
    if not s or len(s)>n: raise ApiError("%s is required (maximum %d characters)."%(label,n))
    return s
def _asdate(v,label):
    try:return date.fromisoformat(str(v))
    except (TypeError,ValueError):raise ApiError("%s must be YYYY-MM-DD."%label)
def _company_employee(cur,uid):
    cur.execute("SELECT company_id,employment_status,reports_to_user_id FROM hr_employees WHERE user_id=%s",(uid,))
    r=cur.fetchone()
    if not r or r["employment_status"]!="Active":raise ApiError("Active employee record not found.",404)
    return r
def _balance(cur,uid,leave_type_id,year):
    cur.execute("SELECT * FROM hr_leave_balances WHERE user_id=%s AND leave_type_id=%s AND leave_year=%s FOR UPDATE",
                (uid,leave_type_id,year))
    return cur.fetchone()
def _available(b):
    return Decimal(b["allocated"])+Decimal(b["carried_forward"])+Decimal(b["adjustment"])-Decimal(b["used"])-Decimal(b["encashed"])

def _company_access(cur,u,cid):
    cur.execute("SELECT id FROM hr_companies WHERE id=%s AND active",(cid,))
    if not cur.fetchone():raise ApiError("Company not found or inactive.")
    if u["role"] not in ("admin","hr"):
        cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(u["id"],))
        emp=cur.fetchone()
        if not emp or emp["company_id"]!=cid:raise ApiError("Not permitted for this company.",403)

@app.route("/api/hr/leave/types/<int:company_id>",methods=["GET"])
def hr_leave_types_get(company_id):
    u=require()
    with db() as conn:
        cur=conn.cursor();_company_access(cur,u,company_id)
        rows=cur.execute("SELECT id,code,name,paid,half_day_allowed,carry_forward_allowed,carry_forward_limit,encashment_allowed,active "
                         "FROM hr_leave_types WHERE company_id=%s ORDER BY name",(company_id,)).fetchall()
    return jsonify({"types":[{"id":r["id"],"code":r["code"],"name":r["name"],"paid":r["paid"],"halfDayAllowed":r["half_day_allowed"],
        "carryForwardAllowed":r["carry_forward_allowed"],"carryForwardLimit":float(r["carry_forward_limit"]),
        "encashmentAllowed":r["encashment_allowed"],"active":r["active"]} for r in rows]})

@app.route("/api/hr/leave/types",methods=["POST"])
def hr_leave_type_add():
    u=_hr();b=request.get_json(silent=True) or {}
    try:cid=int(b.get("companyId"))
    except (TypeError,ValueError):raise ApiError("Select a valid company.")
    code=_text(b.get("code"),"Leave code",20).upper();name=_text(b.get("name"),"Leave name")
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT 1 FROM hr_companies WHERE id=%s AND active",(cid,))
        if not cur.fetchone():raise ApiError("Company not found or inactive.")
        cur.execute("INSERT INTO hr_leave_types(company_id,code,name,paid,half_day_allowed,carry_forward_allowed,carry_forward_limit,encashment_allowed,created_by) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                    (cid,code,name,bool(b.get("paid",True)),bool(b.get("halfDayAllowed",True)),bool(b.get("carryForwardAllowed",False)),
                     Decimal(str(b.get("carryForwardLimit") or 0)),bool(b.get("encashmentAllowed",False)),u["id"]))
        lid=cur.fetchone()["id"];audit(cur,"HR LEAVE TYPE ADDED","%s / company %s"%(code,cid))
    return jsonify({"ok":True,"id":lid}),201

@app.route("/api/hr/leave/workflows",methods=["POST"])
def hr_leave_workflow_add():
    u=_hr();b=request.get_json(silent=True) or {};name=_text(b.get("name"),"Workflow name")
    try:cid=int(b.get("companyId"))
    except (TypeError,ValueError):raise ApiError("Select a valid company.")
    steps=b.get("steps")
    if not isinstance(steps,list) or not steps:raise ApiError("Configure at least one approval step.")
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT 1 FROM hr_companies WHERE id=%s AND active",(cid,))
        if not cur.fetchone():raise ApiError("Company not found or inactive.")
        if bool(b.get("isDefault")):
            cur.execute("UPDATE hr_leave_workflows SET is_default=FALSE WHERE company_id=%s",(cid,))
        cur.execute("INSERT INTO hr_leave_workflows(company_id,name,is_default,created_by) VALUES (%s,%s,%s,%s) RETURNING id",
                    (cid,name,bool(b.get("isDefault")),u["id"]))
        wid=cur.fetchone()["id"]
        for n,step in enumerate(steps,1):
            kind=step.get("type")
            role=step.get("role") if kind=="Role" else None
            user=step.get("userId") if kind=="User" else None
            if kind not in ("Manager","Role","User"):raise ApiError("Approval step type must be Manager, Role or User.")
            if kind=="Role" and role not in ("admin","hr","manager"):raise ApiError("Role approvers must have Admin, HR or Manager application permissions.")
            if kind=="User":
                if user==u["id"]:raise ApiError("An employee cannot be their own leave approver.")
                cur.execute("SELECT 1 FROM app_users WHERE id=%s AND active",(user,))
                if not cur.fetchone():raise ApiError("Approval user not found or inactive.")
                cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s",(user,))
                assigned_emp=cur.fetchone()
                if assigned_emp and assigned_emp["company_id"]!=cid:raise ApiError("Specific approver must belong to the same company.")
            cur.execute("INSERT INTO hr_leave_workflow_steps(workflow_id,step_no,approver_type,approver_role,approver_user_id) "
                        "VALUES (%s,%s,%s,%s,%s)",(wid,n,kind,role,user))
        audit(cur,"HR LEAVE WORKFLOW ADDED","%s / %d steps"%(name,len(steps)))
    return jsonify({"ok":True,"id":wid}),201

@app.route("/api/hr/leave/balances",methods=["GET"])
def hr_leave_balances_get():
    u=require();uid=request.args.get("userId") or u["id"]
    if u["role"] not in ("admin","hr") and uid!=u["id"]:raise ApiError("Not permitted.",403)
    year=int(request.args.get("year") or now_ist().date().year)
    with db() as conn:
        rows=conn.execute("SELECT b.leave_year,b.allocated,b.carried_forward,b.adjustment,b.used,b.encashed,t.id AS type_id,t.code,t.name "
                          "FROM hr_leave_balances b JOIN hr_leave_types t ON t.id=b.leave_type_id "
                          "WHERE b.user_id=%s AND b.leave_year=%s ORDER BY t.name",(uid,year)).fetchall()
    return jsonify({"year":year,"balances":[{"leaveTypeId":r["type_id"],"code":r["code"],"name":r["name"],
        "allocated":float(r["allocated"]),"carriedForward":float(r["carried_forward"]),"adjustment":float(r["adjustment"]),
        "used":float(r["used"]),"encashed":float(r["encashed"]),
        "available":float(Decimal(r["allocated"])+Decimal(r["carried_forward"])+Decimal(r["adjustment"])-Decimal(r["used"])-Decimal(r["encashed"]))} for r in rows]})

@app.route("/api/hr/leave/allocate",methods=["POST"])
def hr_leave_allocate():
    u=_hr();b=request.get_json(silent=True) or {};uid=_text(b.get("userId"),"Employee login",30)
    try:tid=int(b.get("leaveTypeId"));year=int(b.get("year"));amount=Decimal(str(b.get("allocated")))
    except Exception:raise ApiError("Enter valid leave type, year and allocation.")
    if amount<0 or amount>366:raise ApiError("Allocation must be between 0 and 366.")
    with db() as conn:
        cur=conn.cursor();emp=_company_employee(cur,uid)
        cur.execute("SELECT company_id FROM hr_leave_types WHERE id=%s AND active",(tid,));typ=cur.fetchone()
        if not typ or typ["company_id"]!=emp["company_id"]:raise ApiError("Leave type must belong to the employee's company.")
        cur.execute("INSERT INTO hr_leave_balances(user_id,leave_type_id,leave_year,allocated,updated_by) VALUES (%s,%s,%s,%s,%s) "
                    "ON CONFLICT(user_id,leave_type_id,leave_year) DO UPDATE SET allocated=EXCLUDED.allocated,updated_by=EXCLUDED.updated_by,updated_at=now()",
                    (uid,tid,year,amount,u["id"]))
        cur.execute("INSERT INTO hr_leave_balance_events(user_id,leave_type_id,leave_year,event_type,amount,remarks,recorded_by) "
                    "VALUES (%s,%s,%s,'Allocation',%s,%s,%s)",(uid,tid,year,amount,str(b.get("remarks") or "")[:500],u["id"]))
        audit(cur,"HR LEAVE ALLOCATED","%s / type %s / %s days / %s"%(uid,tid,amount,year))
    return jsonify({"ok":True})

def _leave_days(cur,uid,cid,start,end,half):
    if half:
        if start!=end:raise ApiError("Half-day leave must be for a single date.")
        cur.execute("SELECT weekday FROM hr_employee_weekly_offs WHERE user_id=%s",(uid,))
        if start.weekday() in {r["weekday"] for r in cur.fetchall()}:raise ApiError("Half-day leave cannot be requested on a weekly off.")
        cur.execute("SELECT 1 FROM hr_company_holidays WHERE company_id=%s AND holiday_date=%s",(cid,start))
        if cur.fetchone():raise ApiError("Half-day leave cannot be requested on a company holiday.")
        return Decimal("0.5")
    cur.execute("SELECT weekday FROM hr_employee_weekly_offs WHERE user_id=%s",(uid,))
    offs={r["weekday"] for r in cur.fetchall()}
    cur.execute("SELECT holiday_date FROM hr_company_holidays WHERE company_id=%s AND holiday_date BETWEEN %s AND %s",(cid,start,end))
    holidays={r["holiday_date"] for r in cur.fetchall()}
    days=0;d=start
    while d<=end:
        if d.weekday() not in offs and d not in holidays:days+=1
        d+=timedelta(days=1)
    if days<=0:raise ApiError("Selected dates contain no working days.")
    return Decimal(days)

@app.route("/api/hr/leave/apply",methods=["POST"])
def hr_leave_apply():
    u=require();b=request.get_json(silent=True) or {};start=_asdate(b.get("startDate"),"Start date");end=_asdate(b.get("endDate"),"End date")
    if end<start:raise ApiError("End date cannot be before start date.")
    if start.year!=end.year:raise ApiError("A leave request cannot cross calendar years; submit separate requests.")
    reason=_text(b.get("reason"),"Reason",1000);half=bool(b.get("halfDay"))
    try:tid=int(b.get("leaveTypeId"))
    except (TypeError,ValueError):raise ApiError("Select a leave type.")
    with db() as conn:
        cur=conn.cursor();emp=_company_employee(cur,u["id"]);cid=emp["company_id"]
        cur.execute("SELECT half_day_allowed FROM hr_leave_types WHERE id=%s AND company_id=%s AND active",(tid,cid))
        typ=cur.fetchone()
        if not typ:raise ApiError("Leave type not available for your company.")
        if half and not typ["half_day_allowed"]:raise ApiError("Half-day leave is not allowed for this leave type.")
        days=_leave_days(cur,u["id"],cid,start,end,half)
        bal=_balance(cur,u["id"],tid,start.year)
        if not bal or _available(bal)<days:raise ApiError("Insufficient leave balance. Contact HR.")
        cur.execute("SELECT 1 FROM hr_leave_requests WHERE user_id=%s AND status IN ('Pending','Approved') AND start_date<=%s AND end_date>=%s",
                    (u["id"],end,start))
        if cur.fetchone():raise ApiError("You already have a pending or approved leave request overlapping these dates.")
        cur.execute("SELECT id FROM hr_leave_workflows WHERE company_id=%s AND active AND is_default",(cid,))
        wf=cur.fetchone()
        if not wf:raise ApiError("Your company has no default leave approval workflow. Contact HR.")
        cur.execute("SELECT step_no,approver_type,approver_role,approver_user_id FROM hr_leave_workflow_steps WHERE workflow_id=%s ORDER BY step_no",(wf["id"],))
        steps=cur.fetchall()
        if not steps:raise ApiError("The configured leave workflow has no approval steps.")
        cur.execute("INSERT INTO hr_leave_requests(user_id,company_id,leave_type_id,start_date,end_date,days,half_day,reason) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",(u["id"],cid,tid,start,end,days,half,reason))
        rid=cur.fetchone()["id"]
        for step in steps:
            approver=step["approver_user_id"]
            if step["approver_type"]=="Manager":
                approver=emp["reports_to_user_id"]
                if not approver:raise ApiError("Your employee profile has no reporting manager; contact HR.")
            cur.execute("INSERT INTO hr_leave_request_approvals(request_id,step_no,approver_type,approver_role,approver_user_id) "
                        "VALUES (%s,%s,%s,%s,%s)",(rid,step["step_no"],step["approver_type"],step["approver_role"],approver))
        first=steps[0]
        first_user=first["approver_user_id"] if first["approver_type"]=="User" else (
            emp["reports_to_user_id"] if first["approver_type"]=="Manager" else None)
        if first_user:
            notify_user(cur,first_user,"leave_approval","Leave approval required","Request #%s is awaiting your review."%rid,"leave",rid)
        elif first["approver_type"]=="Role":
            if first["approver_role"]=="manager":
                cur.execute("SELECT e.user_id FROM hr_employees e JOIN app_users a ON a.id=e.user_id AND a.active WHERE e.company_id=%s AND a.role=%s",(cid,first["approver_role"]))
            else:
                cur.execute("SELECT id AS user_id FROM app_users WHERE active AND role=%s",(first["approver_role"],))
            for recipient in cur.fetchall():
                notify_user(cur,recipient["user_id"],"leave_approval","Leave approval required","Request #%s is awaiting your review."%rid,"leave",rid)
        audit(cur,"HR LEAVE APPLIED","Request #%s / %s days / %s to %s"%(rid,days,start,end))
    return jsonify({"ok":True,"requestId":rid,"days":float(days),"status":"Pending"}),201

@app.route("/api/hr/leave/mine",methods=["GET"])
def hr_leave_mine():
    u=require()
    with db() as conn:
        rows=conn.execute("SELECT r.id,r.start_date,r.end_date,r.days,r.reason,r.status,t.name AS leave_type "
                          "FROM hr_leave_requests r JOIN hr_leave_types t ON t.id=r.leave_type_id "
                          "WHERE r.user_id=%s ORDER BY r.start_date DESC LIMIT 200",(u["id"],)).fetchall()
    return jsonify({"requests":[{"id":r["id"],"startDate":r["start_date"].isoformat(),"endDate":r["end_date"].isoformat(),
        "days":float(r["days"]),"reason":r["reason"],"status":r["status"],"leaveType":r["leave_type"]} for r in rows]})

@app.route("/api/hr/leave/queue",methods=["GET"])
def hr_leave_queue():
    u=require()
    with db() as conn:
        cur=conn.cursor()
        q=("SELECT r.id,r.user_id,e.full_name,e.employee_no,r.start_date,r.end_date,r.days,r.reason,t.name AS leave_type,"
           "a.step_no,a.approver_type,a.approver_role,a.approver_user_id "
           "FROM hr_leave_requests r JOIN hr_employees e ON e.user_id=r.user_id "
           "JOIN hr_leave_types t ON t.id=r.leave_type_id JOIN hr_leave_request_approvals a ON a.request_id=r.id "
           "WHERE r.status='Pending' AND a.status='Pending' AND a.step_no=r.current_step "
           "AND (a.approver_user_id=%s OR (a.approver_type='Role' AND a.approver_role=%s) OR %s='admin')")
        params=[u["id"],u["role"],u["role"]]
        if u["role"] not in ("admin","hr"):
            cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(u["id"],))
            emp=cur.fetchone()
            if not emp:raise ApiError("Employee record not found.",403)
            q+=" AND r.company_id=%s";params.append(emp["company_id"])
            if u["role"] not in ("manager","hr"):
                q+=" AND a.approver_type<>'Manager'"
        q+=" ORDER BY r.submitted_at"
        cur.execute(q,params)
        rows=cur.fetchall()
    return jsonify({"requests":[{"id":r["id"],"userId":r["user_id"],"name":r["full_name"],"employeeNo":r["employee_no"],
        "startDate":r["start_date"].isoformat(),"endDate":r["end_date"].isoformat(),"days":float(r["days"]),
        "reason":r["reason"],"leaveType":r["leave_type"],"step":r["step_no"]} for r in rows]})

@app.route("/api/hr/leave/<int:request_id>/decide",methods=["POST"])
def hr_leave_decide(request_id):
    u=require();b=request.get_json(silent=True) or {};decision=b.get("decision")
    if decision not in ("Approve","Reject"):raise ApiError("Decision must be Approve or Reject.")
    remarks=str(b.get("remarks") or "").strip()[:1000]
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT * FROM hr_leave_requests WHERE id=%s FOR UPDATE",(request_id,));req=cur.fetchone()
        if not req:raise ApiError("Leave request not found.",404)
        if u["role"] not in ("admin","hr"):
            cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(u["id"],))
            approver_emp=cur.fetchone()
            if not approver_emp or approver_emp["company_id"]!=req["company_id"]:
                raise ApiError("You cannot approve leave for another company.",403)
        if req["status"]!="Pending":raise ApiError("Leave request is no longer pending.")
        cur.execute("SELECT * FROM hr_leave_request_approvals WHERE request_id=%s AND step_no=%s FOR UPDATE",(request_id,req["current_step"]))
        step=cur.fetchone()
        if not step or step["status"]!="Pending":raise ApiError("Current approval step is not pending.")
        allowed=(u["role"]=="admin" or
                 (step["approver_type"]=="User" and step["approver_user_id"]==u["id"]) or
                 (step["approver_type"]=="Manager" and step["approver_user_id"]==u["id"] and u["role"] in ("manager","hr")) or
                 (step["approver_type"]=="Role" and step["approver_role"]==u["role"]))
        if not allowed or u["id"]==req["user_id"]:raise ApiError("You are not the assigned approver for this step.",403)
        st="Approved" if decision=="Approve" else "Rejected"
        cur.execute("UPDATE hr_leave_request_approvals SET status=%s,remarks=%s,decided_at=now() WHERE id=%s",(st,remarks,step["id"]))
        if decision=="Reject":
            cur.execute("UPDATE hr_leave_request_approvals SET status='Skipped' WHERE request_id=%s AND step_no>%s AND status='Pending'",(request_id,req["current_step"]))
            cur.execute("UPDATE hr_leave_requests SET status='Rejected',decided_at=now() WHERE id=%s",(request_id,))
            notify_user(cur,req["user_id"],"leave_rejected","Leave request rejected","Your leave request #%s was rejected."%request_id,"leave",request_id)
        else:
            cur.execute("SELECT count(*) AS n FROM hr_leave_request_approvals WHERE request_id=%s AND status='Pending'",(request_id,))
            if cur.fetchone()["n"]==0:
                cur.execute("UPDATE hr_leave_requests SET status='Approved',decided_at=now() WHERE id=%s",(request_id,))
                year=req["start_date"].year
                balance=_balance(cur,req["user_id"],req["leave_type_id"],year)
                if not balance or _available(balance)<Decimal(req["days"]):
                    raise ApiError("Leave balance is no longer sufficient. HR must adjust the balance before final approval.")
                cur.execute("UPDATE hr_leave_balances SET used=used+%s,updated_by=%s,updated_at=now() WHERE user_id=%s AND leave_type_id=%s AND leave_year=%s",
                            (req["days"],u["id"],req["user_id"],req["leave_type_id"],year))
                cur.execute("INSERT INTO hr_leave_balance_events(user_id,leave_type_id,leave_year,event_type,amount,remarks,recorded_by) "
                            "VALUES (%s,%s,%s,'Leave Used',%s,%s,%s)",
                            (req["user_id"],req["leave_type_id"],year,req["days"],"Approved leave request #%s"%request_id,u["id"]))
                notify_user(cur,req["user_id"],"leave_approved","Leave request approved","Your leave request #%s was approved."%request_id,"leave",request_id)
            else:
                next_no=req["current_step"]+1
                cur.execute("UPDATE hr_leave_requests SET current_step=current_step+1 WHERE id=%s",(request_id,))
                cur.execute("SELECT * FROM hr_leave_request_approvals WHERE request_id=%s AND step_no=%s",(request_id,next_no))
                nxt=cur.fetchone()
                if nxt:
                    recipients=[nxt["approver_user_id"]] if nxt["approver_user_id"] else []
                    if nxt["approver_type"]=="Role":
                        if nxt["approver_role"]=="manager":
                            cur.execute("SELECT e.user_id FROM hr_employees e JOIN app_users a ON a.id=e.user_id AND a.active WHERE e.company_id=%s AND a.role=%s",(req["company_id"],nxt["approver_role"]))
                        else:
                            cur.execute("SELECT id AS user_id FROM app_users WHERE active AND role=%s",(nxt["approver_role"],))
                        recipients.extend(r["user_id"] for r in cur.fetchall())
                    for recipient in recipients:
                        notify_user(cur,recipient,"leave_approval","Leave approval required","Request #%s is awaiting your review."%request_id,"leave",request_id)
        audit(cur,"HR LEAVE "+st,"Request #%s / step %s"%(request_id,req["current_step"]))
    return jsonify({"ok":True,"decision":st})

@app.route("/api/hr/leave/<int:request_id>/cancel",methods=["POST"])
def hr_leave_cancel(request_id):
    u=require()
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT user_id,status FROM hr_leave_requests WHERE id=%s FOR UPDATE",(request_id,));r=cur.fetchone()
        if not r:raise ApiError("Leave request not found.",404)
        if r["user_id"]!=u["id"] or r["status"]!="Pending":raise ApiError("Only your pending leave request can be cancelled.",403)
        cur.execute("UPDATE hr_leave_requests SET status='Cancelled',decided_at=now() WHERE id=%s",(request_id,))
        cur.execute("UPDATE hr_leave_request_approvals SET status='Skipped' WHERE request_id=%s AND status='Pending'",(request_id,))
        audit(cur,"HR LEAVE CANCELLED","Request #%s"%request_id)
    return jsonify({"ok":True})

@app.route("/api/hr/leave/carry-forward",methods=["POST"])
def hr_leave_carry_forward():
    u=_hr();b=request.get_json(silent=True) or {}
    try:from_year=int(b.get("fromYear"));uid=str(b.get("userId"));tid=int(b.get("leaveTypeId"))
    except (TypeError,ValueError):raise ApiError("Enter employee, leave type and source year.")
    with db() as conn:
        cur=conn.cursor();emp=_company_employee(cur,uid)
        cur.execute("SELECT company_id,carry_forward_allowed,carry_forward_limit FROM hr_leave_types WHERE id=%s AND active",(tid,))
        typ=cur.fetchone()
        if not typ or typ["company_id"]!=emp["company_id"] or not typ["carry_forward_allowed"]:raise ApiError("Carry-forward is not enabled for this leave type.")
        cur.execute("SELECT 1 FROM hr_leave_balance_events WHERE user_id=%s AND leave_type_id=%s AND leave_year=%s AND event_type='Carry Forward'",(uid,tid,from_year+1))
        if cur.fetchone():raise ApiError("Carry-forward has already been processed for this employee and leave type.")
        old=_balance(cur,uid,tid,from_year)
        if not old:raise ApiError("Previous-year leave balance not found.")
        amount=max(Decimal("0"),_available(old))
        amount=min(amount,Decimal(typ["carry_forward_limit"]))
        cur.execute("INSERT INTO hr_leave_balances(user_id,leave_type_id,leave_year,carried_forward,updated_by) VALUES (%s,%s,%s,%s,%s) "
                    "ON CONFLICT(user_id,leave_type_id,leave_year) DO UPDATE SET carried_forward=EXCLUDED.carried_forward,updated_by=EXCLUDED.updated_by,updated_at=now()",
                    (uid,tid,from_year+1,amount,u["id"]))
        cur.execute("INSERT INTO hr_leave_balance_events(user_id,leave_type_id,leave_year,event_type,amount,remarks,recorded_by) "
                    "VALUES (%s,%s,%s,'Carry Forward',%s,%s,%s)",(uid,tid,from_year+1,amount,"Carry-forward from %s"%from_year,u["id"]))
        audit(cur,"HR LEAVE CARRIED FORWARD","%s / %s days / %s"%(uid,amount,from_year+1))
    return jsonify({"ok":True,"carriedForward":float(amount)})

@app.route("/api/hr/leave/encash",methods=["POST"])
def hr_leave_encash():
    u=_hr();b=request.get_json(silent=True) or {}
    try:uid=str(b.get("userId"));tid=int(b.get("leaveTypeId"));year=int(b.get("year"));amount=Decimal(str(b.get("days")))
    except Exception:raise ApiError("Enter employee, leave type, year and days.")
    if amount<=0:raise ApiError("Encashment days must be positive.")
    with db() as conn:
        cur=conn.cursor();emp=_company_employee(cur,uid)
        cur.execute("SELECT company_id,encashment_allowed FROM hr_leave_types WHERE id=%s AND active",(tid,))
        typ=cur.fetchone()
        if not typ or typ["company_id"]!=emp["company_id"] or not typ["encashment_allowed"]:raise ApiError("Encashment is not enabled for this leave type.")
        bal=_balance(cur,uid,tid,year)
        if not bal or _available(bal)<amount:raise ApiError("Insufficient available balance for encashment.")
        cur.execute("UPDATE hr_leave_balances SET encashed=encashed+%s,updated_by=%s,updated_at=now() WHERE id=%s",(amount,u["id"],bal["id"]))
        cur.execute("INSERT INTO hr_leave_balance_events(user_id,leave_type_id,leave_year,event_type,amount,remarks,recorded_by) "
                    "VALUES (%s,%s,%s,'Encashment',%s,%s,%s)",(uid,tid,year,amount,str(b.get("remarks") or "")[:500],u["id"]))
        audit(cur,"HR LEAVE ENCASHED","%s / %s days / %s"%(uid,amount,year))
    return jsonify({"ok":True})

@app.route("/api/hr/leave/calendar/<int:company_id>",methods=["GET"])
def hr_leave_calendar(company_id):
    u=require()
    try:start=_asdate(request.args.get("from") or date.today().isoformat(),"From date");end=_asdate(request.args.get("to") or (start+timedelta(days=90)).isoformat(),"To date")
    except ApiError:raise
    if (end-start).days>366:raise ApiError("Calendar range cannot exceed 366 days.")
    with db() as conn:
        cur=conn.cursor();_company_access(cur,u,company_id)
        rows=cur.execute("SELECT r.id,e.full_name,e.employee_no,t.name AS leave_type,r.start_date,r.end_date,r.days,r.status "
                          "FROM hr_leave_requests r JOIN hr_employees e ON e.user_id=r.user_id JOIN hr_leave_types t ON t.id=r.leave_type_id "
                          "WHERE r.company_id=%s AND r.status='Approved' AND r.start_date<=%s AND r.end_date>=%s ORDER BY r.start_date",
                          (company_id,end,start)).fetchall()
    return jsonify({"events":[{"id":r["id"],"name":r["full_name"],"employeeNo":r["employee_no"],"leaveType":r["leave_type"],
        "startDate":r["start_date"].isoformat(),"endDate":r["end_date"].isoformat(),"days":float(r["days"]),"status":r["status"]} for r in rows]})

@app.route("/api/hr/leave/workflows/<int:company_id>",methods=["GET"])
def hr_leave_workflows_get(company_id):
    u=require()
    with db() as conn:
        cur=conn.cursor();_company_access(cur,u,company_id)
        cur.execute("SELECT id,name,is_default,active FROM hr_leave_workflows WHERE company_id=%s ORDER BY name",(company_id,))
        rows=cur.fetchall()
        out=[]
        for w in rows:
            cur.execute("SELECT step_no,approver_type,approver_role,approver_user_id FROM hr_leave_workflow_steps WHERE workflow_id=%s ORDER BY step_no",(w["id"],))
            out.append({"id":w["id"],"name":w["name"],"isDefault":w["is_default"],"active":w["active"],
                "steps":[{"step":r["step_no"],"type":r["approver_type"],"role":r["approver_role"],"userId":r["approver_user_id"]} for r in cur.fetchall()]})
    return jsonify({"workflows":out})

@app.route("/api/hr/leave/adjust",methods=["POST"])
def hr_leave_adjust():
    u=_hr();b=request.get_json(silent=True) or {}
    uid=_text(b.get("userId"),"Employee login",30)
    try:tid=int(b.get("leaveTypeId"));year=int(b.get("year"));amount=Decimal(str(b.get("amount")))
    except Exception:raise ApiError("Enter employee, leave type, year and adjustment amount.")
    if amount==0 or abs(amount)>366:raise ApiError("Adjustment must be non-zero and within 366 days.")
    remarks=_text(b.get("remarks"),"Adjustment reason",500)
    with db() as conn:
        cur=conn.cursor();emp=_company_employee(cur,uid)
        cur.execute("SELECT company_id FROM hr_leave_types WHERE id=%s AND active",(tid,));typ=cur.fetchone()
        if not typ or typ["company_id"]!=emp["company_id"]:raise ApiError("Leave type must belong to the employee's company.")
        cur.execute("INSERT INTO hr_leave_balances(user_id,leave_type_id,leave_year,adjustment,updated_by) VALUES (%s,%s,%s,%s,%s) "
                    "ON CONFLICT(user_id,leave_type_id,leave_year) DO UPDATE SET adjustment=hr_leave_balances.adjustment+EXCLUDED.adjustment,updated_by=EXCLUDED.updated_by,updated_at=now()",
                    (uid,tid,year,amount,u["id"]))
        cur.execute("INSERT INTO hr_leave_balance_events(user_id,leave_type_id,leave_year,event_type,amount,remarks,recorded_by) "
                    "VALUES (%s,%s,%s,'Adjustment',%s,%s,%s)",(uid,tid,year,amount,remarks,u["id"]))
        audit(cur,"HR LEAVE BALANCE ADJUSTED","%s / %s days / %s"%(uid,amount,year))
    return jsonify({"ok":True})

@app.route("/api/hr/leave/report/<int:company_id>",methods=["GET"])
def hr_leave_report(company_id):
    u=_hr()
    try:start=_asdate(request.args.get("from") or date(date.today().year,1,1).isoformat(),"From date")
    except ApiError:raise
    try:end=_asdate(request.args.get("to") or date.today().isoformat(),"To date")
    except ApiError:raise
    with db() as conn:
        cur=conn.cursor();_company_access(cur,u,company_id)
        rows=cur.execute("SELECT t.name AS leave_type,r.status,count(*) AS requests,sum(r.days) AS days "
                         "FROM hr_leave_requests r JOIN hr_leave_types t ON t.id=r.leave_type_id "
                         "WHERE r.company_id=%s AND r.start_date<=%s AND r.end_date>=%s "
                         "GROUP BY t.name,r.status ORDER BY t.name,r.status",(company_id,end,start)).fetchall()
    return jsonify({"rows":[{"leaveType":r["leave_type"],"status":r["status"],"requests":r["requests"],"days":float(r["days"])} for r in rows]})

@app.route("/api/hr/leave/comp-off",methods=["POST"])
def hr_leave_comp_off_credit():
    u=_hr();b=request.get_json(silent=True) or {}
    uid=_text(b.get("userId"),"Employee login",30)
    try:tid=int(b.get("leaveTypeId"));year=int(b.get("year"));amount=Decimal(str(b.get("days")))
    except Exception:raise ApiError("Enter employee, Comp Off leave type, year and days.")
    if amount<=0 or amount>30:raise ApiError("Comp Off credit must be greater than 0 and at most 30 days.")
    remarks=_text(b.get("remarks"),"Comp Off reason",500)
    with db() as conn:
        cur=conn.cursor();emp=_company_employee(cur,uid)
        cur.execute("SELECT company_id,code FROM hr_leave_types WHERE id=%s AND active",(tid,));typ=cur.fetchone()
        if not typ or typ["company_id"]!=emp["company_id"] or typ["code"]!="COMP_OFF":
            raise ApiError("Select the employee's active COMP_OFF leave type.")
        cur.execute("INSERT INTO hr_leave_balances(user_id,leave_type_id,leave_year,adjustment,updated_by) VALUES (%s,%s,%s,%s,%s) "
                    "ON CONFLICT(user_id,leave_type_id,leave_year) DO UPDATE SET adjustment=hr_leave_balances.adjustment+EXCLUDED.adjustment,updated_by=EXCLUDED.updated_by,updated_at=now()",
                    (uid,tid,year,amount,u["id"]))
        cur.execute("INSERT INTO hr_leave_balance_events(user_id,leave_type_id,leave_year,event_type,amount,remarks,recorded_by) "
                    "VALUES (%s,%s,%s,'Comp Off',%s,%s,%s)",(uid,tid,year,amount,remarks,u["id"]))
        audit(cur,"HR COMP OFF CREDITED","%s / %s days / %s"%(uid,amount,year))
    return jsonify({"ok":True,"creditedDays":float(amount)})

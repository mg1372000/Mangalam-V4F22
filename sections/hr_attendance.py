# SECTION: HR attendance
# VERSION: 1.0
# OWNS: HR/Admin-only manual attendance, Excel template/import and pending attendance review.
import base64
import binascii
import io
import json
import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from flask import jsonify, request, send_file
from openpyxl import Workbook, load_workbook

from core import app, ApiError, audit, db, now_ist, require
NEEDS_FROM = {"hr_org": ["effective_shift"]}

IST = ZoneInfo("Asia/Kolkata")
STATUSES = {"Present","Absent","Half Day","Leave","Weekly Off","Holiday"}

def _hr():
    return require({"admin","hr"})

def _date(v):
    if isinstance(v,datetime): return v.date()
    if isinstance(v,date): return v
    try:return date.fromisoformat(str(v).strip())
    except (TypeError,ValueError):raise ApiError("Attendance date must be YYYY-MM-DD.")

def _time(v,label):
    if v in (None,""):return None
    if isinstance(v,datetime):return v.time().replace(tzinfo=None)
    if isinstance(v,time):return v.replace(tzinfo=None)
    if isinstance(v,(int,float)) and 0<=float(v)<1:
        return (datetime.min+timedelta(seconds=round(float(v)*86400))).time()
    raw=str(v).strip()
    for fmt in ("%H:%M","%H:%M:%S"):
        try:return datetime.strptime(raw,fmt).time()
        except ValueError:pass
    raise ApiError("%s must be HH:MM or HH:MM:SS."%label)

def _cell(v):
    if isinstance(v,(date,datetime,time)):return v.isoformat()
    return v

def _headers(ws,column_map=None):
    row=next(ws.iter_rows(min_row=1,max_row=1,values_only=True),())
    norm=lambda x:re.sub(r"[^a-z0-9]","",str(x or "").lower())
    aliases={
      "employeeNo":{"employeeno","employeeid","empno","empid","employeecode","badgeid","staffcode","cardno"},
      "userId":{"userid","loginid","username","user","login"},
      "date":{"date","attendancedate","workdate","punchdate"},
      "status":{"status","attendancestatus","attendance"},
      "checkIn":{"checkin","intime","punchin","firstin","timein"},
      "checkOut":{"checkout","outtime","punchout","lastout","timeout"},
      "shift":{"shift","shiftcode","shiftname"},
      "remarks":{"remarks","remark","note","notes"}
    }
    mapping={}
    if isinstance(column_map,dict):
        for key,value in column_map.items():
            if key in aliases and value: mapping[key]=norm(value)
    for key,known in aliases.items():
        if key in mapping:continue
        for h in row:
            if norm(h) in known:
                mapping[key]=norm(h);break
    indexes={norm(h):i for i,h in enumerate(row)}
    found={k:indexes[v] for k,v in mapping.items() if v in indexes}
    if "date" not in found or "status" not in found or not ({"employeeNo","userId"}&set(found)):
        raise ApiError("Excel headers must include Employee ID or Login ID, Date and Status. Use the downloadable template or provide columnMap.")
    return found

def _work_hours(check_in,check_out):
    if not check_in or not check_out:return 0
    end=check_out
    if end<check_in:end+=timedelta(days=1)
    return round((end-check_in).total_seconds()/3600,2)

def _resolve_employee(cur,company_id,employee_no,user_id):
    if employee_no:
        cur.execute("SELECT user_id,company_id FROM hr_employees WHERE company_id=%s AND employee_no=%s AND employment_status='Active'",
                    (company_id,str(employee_no).strip()))
    else:
        cur.execute("SELECT user_id,company_id FROM hr_employees WHERE company_id=%s AND user_id=%s AND employment_status='Active'",
                    (company_id,str(user_id).strip()))
    r=cur.fetchone()
    if not r:raise ApiError("Active employee was not found in the selected company.")
    return r["user_id"]

def _insert(cur,company_id,uid,day,status,cin,cout,shift_id,source,entered_by,remarks,import_id=None):
    if status not in STATUSES:raise ApiError("Invalid attendance status.")
    cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(uid,))
    emp=cur.fetchone()
    if not emp or emp["company_id"]!=company_id:raise ApiError("Employee does not belong to the selected company.")
    if cin and cout and cin==cout:raise ApiError("Check-in and check-out cannot be identical.")
    if cin and cout and _work_hours(cin,cout)>24:raise ApiError("Attendance duration cannot exceed 24 hours.")
    if shift_id:
        cur.execute("SELECT 1 FROM hr_shifts WHERE id=%s AND company_id=%s AND active",(shift_id,company_id))
        if not cur.fetchone():raise ApiError("Selected shift does not belong to the employee's company.")
    else:
        shift=effective_shift(cur,uid,day)
        shift_id=shift["id"] if shift else None
    cur.execute("SELECT id,approval_status FROM hr_attendance WHERE user_id=%s AND attendance_date=%s FOR UPDATE",(uid,day))
    existing=cur.fetchone()
    if existing:
        if existing["approval_status"]!="Rejected":
            raise ApiError("Attendance already exists for this employee and date.")
        cur.execute("UPDATE hr_attendance SET company_id=%s,shift_id=%s,check_in=%s,check_out=%s,attendance_status=%s,work_hours=%s,"
                    "source=%s,approval_status='Pending',import_id=%s,remarks=%s,entered_by=%s,entered_at=now(),reviewed_by=NULL,reviewed_at=NULL,review_remarks='' "
                    "WHERE id=%s",
                    (company_id,shift_id,cin,cout,status,_work_hours(cin,cout),"Excel" if import_id else source,import_id,remarks,entered_by,existing["id"]))
        return existing["id"]
    cur.execute("INSERT INTO hr_attendance(user_id,company_id,attendance_date,shift_id,check_in,check_out,attendance_status,work_hours,source,approval_status,import_id,remarks,entered_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'Pending',%s,%s,%s) RETURNING id",
                (uid,company_id,day,shift_id,cin,cout,status,_work_hours(cin,cout),"Excel" if import_id else source,import_id,remarks,entered_by))
    return cur.fetchone()["id"]

@app.route("/api/hr/attendance/template",methods=["GET"])
def hr_attendance_template():
    _hr()
    wb=Workbook();ws=wb.active;ws.title="Attendance"
    ws.append(["Employee ID","Login ID","Date","Status","Check In","Check Out","Shift Code","Remarks"])
    ws.append(["COMPANY-00001","",now_ist().date().isoformat(),"Present","07:00","15:00","A","Example row — replace or delete"])
    ws.freeze_panes="A2";ws.auto_filter.ref="A1:H2"
    for col,width in {"A":20,"B":20,"C":16,"D":18,"E":14,"F":14,"G":16,"H":40}.items():ws.column_dimensions[col].width=width
    bio=io.BytesIO();wb.save(bio);bio.seek(0)
    return send_file(bio,as_attachment=True,download_name="Mangalam_HR_Attendance_Template.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.route("/api/hr/attendance/manual",methods=["POST"])
def hr_attendance_manual():
    u=_hr();b=request.get_json(silent=True) or {}
    try:company_id=int(b.get("companyId"))
    except (TypeError,ValueError):raise ApiError("Select a valid company.")
    day=_date(b.get("date"));status=b.get("status")
    with db() as conn:
        cur=conn.cursor()
        if b.get("employeeNo") or b.get("userId"):
            uid=_resolve_employee(cur,company_id,b.get("employeeNo"),b.get("userId"))
        else:raise ApiError("Select an employee by Employee ID or Login ID.")
        cin_t=_time(b.get("checkIn"),"Check-in");cout_t=_time(b.get("checkOut"),"Check-out")
        cin=datetime.combine(day,cin_t,IST) if cin_t else None
        cout=datetime.combine(day,cout_t,IST) if cout_t else None
        if cin and cout and cout<cin:cout+=timedelta(days=1)
        sid=int(b["shiftId"]) if b.get("shiftId") else None
        aid=_insert(cur,company_id,uid,day,status,cin,cout,sid,"Manual",u["id"],str(b.get("remarks") or "")[:1000])
        audit(cur,"HR ATTENDANCE ENTERED","%s / %s / %s pending review"%(uid,day.isoformat(),status))
    return jsonify({"ok":True,"id":aid,"approvalStatus":"Pending"}),201

@app.route("/api/hr/attendance/import",methods=["POST"])
def hr_attendance_import():
    u=_hr();b=request.get_json(silent=True) or {}
    try:company_id=int(b.get("companyId"));raw=base64.b64decode(b.get("contentBase64",""),validate=True)
    except (TypeError,ValueError,binascii.Error):raise ApiError("Upload a valid base64-encoded Excel workbook.")
    if not raw or len(raw)>5*1024*1024:raise ApiError("Excel file must be between 1 byte and 5 MB.")
    filename=re.sub(r"[^A-Za-z0-9._-]","_",str(b.get("filename") or "attendance.xlsx"))[:120]
    try:wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
    except Exception:raise ApiError("Could not read the Excel workbook. Save it as .xlsx and try again.")
    ws=wb.active
    try:idx=_headers(ws,b.get("columnMap"))
    except ApiError:wb.close();raise
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT id FROM hr_companies WHERE id=%s AND active",(company_id,))
        if not cur.fetchone():wb.close();raise ApiError("Company not found or inactive.")
        data=list(ws.iter_rows(min_row=2,values_only=True))
        total=len([row for row in data if any(v not in (None,"") for v in row)])
        cur.execute("INSERT INTO hr_attendance_imports(company_id,filename,total_rows,uploaded_by) VALUES (%s,%s,%s,%s) RETURNING id",
                    (company_id,filename,total,u["id"]))
        import_id=cur.fetchone()["id"];accepted=errors=0
        for row_no,row in enumerate(data,2):
            if not any(v not in (None,"") for v in row):continue
            raw_row={str(i):str(_cell(v)) if v is not None else "" for i,v in enumerate(row)}
            try:
                get=lambda key:row[idx[key]] if key in idx and idx[key]<len(row) else None
                uid=_resolve_employee(cur,company_id,get("employeeNo"),get("userId"))
                day=_date(get("date"));status=str(get("status") or "").strip().title()
                cin_t=_time(get("checkIn"),"Check-in");cout_t=_time(get("checkOut"),"Check-out")
                cin=datetime.combine(day,cin_t,IST) if cin_t else None
                cout=datetime.combine(day,cout_t,IST) if cout_t else None
                if cin and cout and cout<cin:cout+=timedelta(days=1)
                shift_id=None
                if get("shift"):
                    cur.execute("SELECT id FROM hr_shifts WHERE company_id=%s AND active AND (code ILIKE %s OR name ILIKE %s)",
                                (company_id,str(get("shift")).strip(),str(get("shift")).strip()))
                    sh=cur.fetchone()
                    if not sh:raise ApiError("Unknown shift code/name: %s"%get("shift"))
                    shift_id=sh["id"]
                _insert(cur,company_id,uid,day,status,cin,cout,shift_id,"Excel",u["id"],str(get("remarks") or "")[:1000],import_id)
                accepted+=1
            except ApiError as e:
                cur.execute("INSERT INTO hr_attendance_import_errors(import_id,row_no,raw_data,error) VALUES (%s,%s,%s,%s)",
                            (import_id,row_no,json.dumps(raw_row),e.msg))
                errors+=1
        status="Pending Review" if accepted else "Rejected"
        cur.execute("UPDATE hr_attendance_imports SET accepted_rows=%s,error_rows=%s,status=%s WHERE id=%s",
                    (accepted,errors,status,import_id))
        audit(cur,"HR ATTENDANCE EXCEL IMPORT","Import #%s: %s accepted, %s errors"%(import_id,accepted,errors))
    wb.close()
    return jsonify({"ok":True,"importId":import_id,"totalRows":total,"acceptedRows":accepted,"errorRows":errors,"status":status}),201

@app.route("/api/hr/attendance/imports/<int:import_id>/errors",methods=["GET"])
def hr_attendance_import_errors(import_id):
    _hr()
    with db() as conn:
        rows=conn.execute("SELECT row_no,raw_data,error FROM hr_attendance_import_errors WHERE import_id=%s ORDER BY row_no",(import_id,)).fetchall()
    return jsonify({"errors":[{"row":r["row_no"],"data":r["raw_data"],"error":r["error"]} for r in rows]})

@app.route("/api/hr/attendance/pending",methods=["GET"])
def hr_attendance_pending():
    _hr()
    company=request.args.get("companyId")
    with db() as conn:
        cur=conn.cursor()
        q="SELECT a.id,a.user_id,e.employee_no,e.full_name,c.name AS company_name,a.attendance_date,a.attendance_status,a.check_in,a.check_out,a.work_hours,a.source,a.import_id,a.remarks "
        q+="FROM hr_attendance a JOIN hr_employees e ON e.user_id=a.user_id JOIN hr_companies c ON c.id=a.company_id WHERE a.approval_status='Pending'"
        params=[]
        if company:
            try:cid=int(company)
            except ValueError:raise ApiError("Invalid company ID.")
            q+=" AND a.company_id=%s";params.append(cid)
        q+=" ORDER BY a.attendance_date DESC,e.full_name LIMIT 1000"
        rows=cur.execute(q,params).fetchall()
    return jsonify({"rows":[{"id":r["id"],"userId":r["user_id"],"employeeNo":r["employee_no"],"name":r["full_name"],
        "company":r["company_name"],"date":r["attendance_date"].isoformat(),"status":r["attendance_status"],
        "checkIn":r["check_in"].isoformat() if r["check_in"] else None,"checkOut":r["check_out"].isoformat() if r["check_out"] else None,
        "hours":float(r["work_hours"]),"source":r["source"],"importId":r["import_id"],"remarks":r["remarks"]} for r in rows]})

@app.route("/api/hr/attendance/<int:attendance_id>/review",methods=["POST"])
def hr_attendance_review(attendance_id):
    u=_hr();b=request.get_json(silent=True) or {};decision=b.get("decision")
    if decision not in ("Approve","Reject"):raise ApiError("Decision must be Approve or Reject.")
    remarks=str(b.get("remarks") or "").strip()[:1000]
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT user_id,attendance_date,approval_status,import_id FROM hr_attendance WHERE id=%s FOR UPDATE",(attendance_id,))
        r=cur.fetchone()
        if not r:raise ApiError("Attendance record not found.",404)
        if r["approval_status"]!="Pending":raise ApiError("Only pending attendance can be reviewed.")
        status="Approved" if decision=="Approve" else "Rejected"
        cur.execute("UPDATE hr_attendance SET approval_status=%s,reviewed_by=%s,reviewed_at=now(),review_remarks=%s WHERE id=%s",
                    (status,u["id"],remarks,attendance_id))
        if r["import_id"]:
            cur.execute("SELECT count(*) FILTER (WHERE approval_status='Pending') AS pending,"
                        "count(*) FILTER (WHERE approval_status='Approved') AS approved,"
                        "count(*) FILTER (WHERE approval_status='Rejected') AS rejected "
                        "FROM hr_attendance WHERE import_id=%s",(r["import_id"],))
            counts=cur.fetchone()
            if counts["pending"]==0:
                cur.execute("SELECT error_rows FROM hr_attendance_imports WHERE id=%s",(r["import_id"],))
                err=cur.fetchone()["error_rows"]
                batch_status="Approved" if counts["approved"] and not counts["rejected"] and not err else (
                    "Rejected" if counts["rejected"] and not counts["approved"] else "Partially Approved")
                cur.execute("UPDATE hr_attendance_imports SET status=%s,reviewed_by=%s,reviewed_at=now() WHERE id=%s",
                            (batch_status,u["id"],r["import_id"]))
        audit(cur,"HR ATTENDANCE "+status,"%s / %s"%(r["user_id"],r["attendance_date"].isoformat()))
    return jsonify({"ok":True,"approvalStatus":status})

@app.route("/api/hr/attendance/imports/<int:import_id>/review",methods=["POST"])
def hr_attendance_import_review(import_id):
    u=_hr();b=request.get_json(silent=True) or {};decision=b.get("decision")
    if decision not in ("Approve","Reject"):raise ApiError("Decision must be Approve or Reject.")
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT status,error_rows FROM hr_attendance_imports WHERE id=%s FOR UPDATE",(import_id,))
        imp=cur.fetchone()
        if not imp:raise ApiError("Import batch not found.",404)
        if imp["status"]!="Pending Review":raise ApiError("Import batch has already been reviewed.")
        target="Approved" if decision=="Approve" else "Rejected"
        cur.execute("UPDATE hr_attendance SET approval_status=%s,reviewed_by=%s,reviewed_at=now(),review_remarks=%s "
                    "WHERE import_id=%s AND approval_status='Pending'",(target,u["id"],str(b.get("remarks") or "")[:1000],import_id))
        count=cur.rowcount
        final="Partially Approved" if decision=="Approve" and imp["error_rows"] else target
        cur.execute("UPDATE hr_attendance_imports SET status=%s,reviewed_by=%s,reviewed_at=now() WHERE id=%s",(final,u["id"],import_id))
        audit(cur,"HR ATTENDANCE IMPORT "+final,"Import #%s / %s records"%(import_id,count))
    return jsonify({"ok":True,"status":final,"reviewedRows":count})

@app.route("/api/hr/attendance/mine",methods=["GET"])
def hr_attendance_mine():
    u=require()
    with db() as conn:
        rows=conn.execute("SELECT attendance_date,attendance_status,check_in,check_out,work_hours,approval_status,remarks,review_remarks "
                          "FROM hr_attendance WHERE user_id=%s ORDER BY attendance_date DESC LIMIT 366",(u["id"],)).fetchall()
    return jsonify({"rows":[{"date":r["attendance_date"].isoformat(),"status":r["attendance_status"],
        "checkIn":r["check_in"].isoformat() if r["check_in"] else None,"checkOut":r["check_out"].isoformat() if r["check_out"] else None,
        "hours":float(r["work_hours"]),"approvalStatus":r["approval_status"],"remarks":r["remarks"],"reviewRemarks":r["review_remarks"]} for r in rows]})

@app.route("/api/hr/attendance/records",methods=["GET"])
def hr_attendance_records():
    _hr()
    try:
        end=_date(request.args.get("to") or date.today().isoformat())
        start=_date(request.args.get("from") or (end-timedelta(days=30)).isoformat())
    except ApiError:raise
    if (end-start).days<0 or (end-start).days>366:raise ApiError("Attendance range must be 0–366 days.")
    company=request.args.get("companyId")
    with db() as conn:
        cur=conn.cursor()
        q=("SELECT a.id,a.user_id,e.employee_no,e.full_name,c.name AS company_name,a.attendance_date,a.attendance_status,"
           "a.check_in,a.check_out,a.work_hours,a.approval_status,a.remarks,a.review_remarks,a.source "
           "FROM hr_attendance a JOIN hr_employees e ON e.user_id=a.user_id JOIN hr_companies c ON c.id=a.company_id "
           "WHERE a.attendance_date BETWEEN %s AND %s")
        params=[start,end]
        if company:
            try:cid=int(company)
            except ValueError:raise ApiError("Invalid company ID.")
            q+=" AND a.company_id=%s";params.append(cid)
        q+=" ORDER BY a.attendance_date DESC,e.full_name LIMIT 2000"
        rows=cur.execute(q,params).fetchall()
    return jsonify({"rows":[{"id":r["id"],"userId":r["user_id"],"employeeNo":r["employee_no"],"name":r["full_name"],
        "company":r["company_name"],"date":r["attendance_date"].isoformat(),"status":r["attendance_status"],
        "checkIn":r["check_in"].strftime("%H:%M") if r["check_in"] else "",
        "checkOut":r["check_out"].strftime("%H:%M") if r["check_out"] else "",
        "hours":float(r["work_hours"]),"approvalStatus":r["approval_status"],"remarks":r["remarks"],
        "reviewRemarks":r["review_remarks"],"source":r["source"]} for r in rows]})

@app.route("/api/hr/attendance/<int:attendance_id>/correct",methods=["POST"])
def hr_attendance_correct(attendance_id):
    u=_hr();b=request.get_json(silent=True) or {}
    status=b.get("status")
    if status not in STATUSES:raise ApiError("Invalid attendance status.")
    remarks=str(b.get("remarks") or "")[:1000]
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT user_id,company_id,attendance_date,shift_id,approval_status FROM hr_attendance WHERE id=%s FOR UPDATE",(attendance_id,))
        r=cur.fetchone()
        if not r:raise ApiError("Attendance record not found.",404)
        cin_t=_time(b.get("checkIn"),"Check-in");cout_t=_time(b.get("checkOut"),"Check-out")
        cin=datetime.combine(r["attendance_date"],cin_t,IST) if cin_t else None
        cout=datetime.combine(r["attendance_date"],cout_t,IST) if cout_t else None
        if cin and cout and cout<cin:cout+=timedelta(days=1)
        if cin and cout and _work_hours(cin,cout)>24:raise ApiError("Attendance duration cannot exceed 24 hours.")
        cur.execute("UPDATE hr_attendance SET check_in=%s,check_out=%s,attendance_status=%s,work_hours=%s,source='Manual',"
                    "approval_status='Pending',import_id=NULL,remarks=%s,entered_by=%s,entered_at=now(),reviewed_by=NULL,reviewed_at=NULL,review_remarks='' "
                    "WHERE id=%s",
                    (cin,cout,status,_work_hours(cin,cout),remarks,u["id"],attendance_id))
        audit(cur,"HR ATTENDANCE CORRECTED","Record #%s / %s / %s; previous approval %s"%(attendance_id,r["user_id"],status,r["approval_status"]))
    return jsonify({"ok":True,"approvalStatus":"Pending"})

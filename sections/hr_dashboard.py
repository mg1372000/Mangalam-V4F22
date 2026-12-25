# SECTION: HR dashboards
# VERSION: 1.0
# OWNS: Read-only manager team dashboard and HR workforce summary.
from datetime import date
from flask import jsonify
from core import app, ApiError, db, now_ist, require
from hr_org import effective_shift

NEEDS_FROM = {"hr_org":["effective_shift"]}

@app.route("/api/hr/manager/dashboard",methods=["GET"])
def hr_manager_dashboard():
    u=require({"manager"})
    day=now_ist().date()
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT e.user_id,e.employee_no,e.full_name,e.designation,e.department,e.plant "
                    "FROM hr_employees e WHERE e.reports_to_user_id=%s AND e.employment_status='Active' ORDER BY e.full_name",(u["id"],))
        team=cur.fetchall();out=[]
        for e in team:
            cur.execute("SELECT attendance_status,approval_status,work_hours,check_in,check_out FROM hr_attendance "
                        "WHERE user_id=%s AND attendance_date=%s",(e["user_id"],day))
            att=cur.fetchone()
            shift=effective_shift(cur,e["user_id"],day)
            out.append({"userId":e["user_id"],"employeeNo":e["employee_no"],"name":e["full_name"],
                "designation":e["designation"],"department":e["department"],"plant":e["plant"],
                "attendance":None if not att else {"status":att["attendance_status"],"approvalStatus":att["approval_status"],
                    "hours":float(att["work_hours"]),"checkIn":att["check_in"].isoformat() if att["check_in"] else None,
                    "checkOut":att["check_out"].isoformat() if att["check_out"] else None},
                "shift":None if not shift else {"code":shift["code"],"name":shift["name"],
                    "start":shift["start_time"].isoformat(),"end":shift["end_time"].isoformat()}})
        cur.execute("SELECT count(*) AS n FROM hr_leave_requests r JOIN hr_leave_request_approvals a ON a.request_id=r.id "
                    "WHERE r.status='Pending' AND a.status='Pending' AND a.step_no=r.current_step AND a.approver_user_id=%s",(u["id"],))
        pending=cur.fetchone()["n"]
    return jsonify({"date":day.isoformat(),"teamCount":len(team),"pendingLeaveApprovals":pending,"team":out})

@app.route("/api/hr/dashboard",methods=["GET"])
def hr_dashboard_summary():
    require({"admin","hr"})
    day=now_ist().date()
    with db() as conn:
        cur=conn.cursor()
        cur.execute("SELECT count(*) AS n FROM hr_companies WHERE active");companies=cur.fetchone()["n"]
        cur.execute("SELECT count(*) FILTER (WHERE employment_status='Active') AS active,"
                    "count(*) FILTER (WHERE employment_status='Former') AS former FROM hr_employees")
        emp=cur.fetchone()
        cur.execute("SELECT count(*) AS n FROM hr_attendance WHERE attendance_date=%s AND approval_status='Pending'",(day,))
        att=cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM hr_leave_requests WHERE status='Pending'")
        leave=cur.fetchone()["n"]
        cur.execute("SELECT count(*) AS n FROM hr_announcements WHERE active AND (expires_on IS NULL OR expires_on>=%s)",(day,))
        ann=cur.fetchone()["n"]
    return jsonify({"date":day.isoformat(),"companies":companies,"activeEmployees":emp["active"],"formerEmployees":emp["former"],
        "pendingAttendance":att,"pendingLeaveRequests":leave,"activeAnnouncements":ann})

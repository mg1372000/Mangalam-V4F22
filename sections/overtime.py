# SECTION: Overtime
# VERSION: 1.0
# OWNS: Overtime requests, queue and decisions, register (Excel/PDF) and employee history exports.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Overtime'
VERSION = '1.0'

import io
import json
import re
from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ApiError,
    audit,
    db,
    now_ist,
    num,
    out_iso,
    require,
    to_num)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'suggestions': ['ATT_TYPES'],
    'users': ['_txt', 'assigned_to', 'hist_add', 'hist_get', 'may_review', 'mgr_depts', 'my_profile', 'scope_depts'],
    'static_pages': ['logo_bytes'],
    'auth': ['profile_out'],
    'hr_org': ['effective_shift'],
}

OT_REASONS = ["Extra Work", "Reliever Absent", "PH (Public Holiday)", "Other"]

OT_SHIFTS = ["A", "B", "C", "General"]

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

def ot_out(r):
    reason = r["reason"] + (": " + r["reason_other"] if r["reason"] == "Other" and r["reason_other"] else "")
    return {"id": r["id"], "date": r["ot_date"].isoformat(), "empName": r["emp_name"], "empNo": r["emp_no"], "loginId": r["login_id"],
            "plant": r["plant"], "department": r["department"], "designation": r["designation"],
            "regularShift": r["regular_shift"], "extraShift": r["extra_shift"], "hours": num(r["hours"]),
            "reason": r["reason"], "reasonOther": r["reason_other"], "reasonText": reason, "details": r["details"], "remarks": r["remarks"],
            "status": r["status"], "decidedBy": r["decided_by"] or "", "decidedAt": out_iso(r["decided_at"]),
            "approvalRemarks": r["approval_remarks"], "createdAt": out_iso(r["created_at"])}

@app.route("/api/ot/meta")
def ot_meta():
    require()
    with db() as conn:
        cur = conn.cursor()
        pr = profile_out(cur, g.user["id"])
        hr_context = None
        cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(g.user["id"],))
        emp=cur.fetchone()
        if emp:
            day=now_ist().date()
            shift=effective_shift(cur,g.user["id"],day)
            cur.execute("SELECT id,attendance_status,approval_status,work_hours,check_in,check_out FROM hr_attendance WHERE user_id=%s AND attendance_date=%s",(g.user["id"],day))
            att=cur.fetchone()
            hr_context={
                "date":day.isoformat(),
                "scheduledShift":None if not shift else {"id":shift["id"],"code":shift["code"],"name":shift["name"],
                    "start":shift["start_time"].isoformat(),"end":shift["end_time"].isoformat(),"breakMinutes":shift["break_minutes"]},
                "attendance":None if not att else {"id":att["id"],"status":att["attendance_status"],"approvalStatus":att["approval_status"],
                    "workHours":float(att["work_hours"]),"checkIn":out_iso(att["check_in"]),"checkOut":out_iso(att["check_out"])}
            }
        return jsonify({"reasons": OT_REASONS, "shifts": OT_SHIFTS, "profile": pr, "assignedTo": assigned_to(cur, pr["department"]),
                        "hrContext":hr_context,"serverNow": out_iso(now_ist())})

@app.route("/api/ot", methods=["POST"])
def ot_submit():
    u = require()
    b = request.get_json() or {}
    with db() as conn:
        cur = conn.cursor()
        pr = my_profile(cur, need_dept=True)
        try:
            d = datetime.strptime(str(b.get("date") or ""), "%Y-%m-%d").date()
        except ValueError:
            raise ApiError("OT date is required.")
        if d > now_ist().date():
            raise ApiError("OT date cannot be in the future.")
        reg = b.get("regularShift")
        if reg not in OT_SHIFTS:
            raise ApiError("Choose the regular shift.")
        ext = b.get("extraShift") or ""
        if ext and ext not in OT_SHIFTS:
            raise ApiError("Choose the extra shift.")
        hrs = to_num(b.get("hours"), "Exgratia hours", minimum=0)
        if hrs <= 0 or hrs > 24 or (hrs * 2) % 1:
            raise ApiError("Exgratia hours must be more than 0, at most 24, in steps of 0.5.")
        reason = b.get("reason")
        if reason not in OT_REASONS:
            raise ApiError("Choose the reason.")
        other = _txt(b.get("reasonOther"), "Other reason", 200)
        if reason == "Other" and not other:
            raise ApiError("Please specify the other reason.")
        if reason != "Other":
            other = ""
        details = _txt(b.get("details"), "Details", 2000)
        if reason != "Other" and not details:
            raise ApiError({"Extra Work": "Write the details of the extra work.", "Reliever Absent": "Write the name of the reliever.",
                            "PH (Public Holiday)": "Write the name of the public holiday."}[reason])
        remarks = _txt(b.get("remarks"), "Remarks", 1000)
        cur.execute("SELECT 1 FROM ot_requests WHERE user_id=%s AND ot_date=%s AND extra_shift=%s AND status <> 'Rejected'", (u["id"], d, ext))
        if cur.fetchone():
            raise ApiError("You already have an overtime request for this date and extra shift.")
        cur.execute("INSERT INTO ot_requests (user_id, emp_name, emp_no, login_id, plant, department, designation, ot_date, regular_shift, extra_shift, hours, reason, reason_other, details, remarks) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                    (u["id"], pr["name"], pr["empNo"], u["id"], pr["plant"], pr["department"], pr["designation"], d, reg, ext, hrs, reason, other, details, remarks))
        oid = cur.fetchone()["id"]
        cur.execute("SELECT company_id FROM hr_employees WHERE user_id=%s AND employment_status='Active'",(u["id"],))
        emp=cur.fetchone()
        if emp:
            shift=effective_shift(cur,u["id"],d)
            cur.execute("SELECT id,attendance_status,approval_status,work_hours,check_in,check_out FROM hr_attendance WHERE user_id=%s AND attendance_date=%s",(u["id"],d))
            att=cur.fetchone()
            shift_snapshot={} if not shift else {"id":shift["id"],"code":shift["code"],"name":shift["name"],
                "start":shift["start_time"].isoformat(),"end":shift["end_time"].isoformat(),"breakMinutes":shift["break_minutes"]}
            attendance_snapshot={} if not att else {"id":att["id"],"status":att["attendance_status"],
                "approvalStatus":att["approval_status"],"workHours":float(att["work_hours"]),
                "checkIn":out_iso(att["check_in"]),"checkOut":out_iso(att["check_out"])}
            cur.execute("INSERT INTO hr_overtime_context(ot_request_id,user_id,company_id,ot_date,shift_id,attendance_id,shift_snapshot,attendance_snapshot) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb)",
                        (oid,u["id"],emp["company_id"],d,shift["id"] if shift else None,att["id"] if att else None,
                         json.dumps(shift_snapshot),json.dumps(attendance_snapshot)))
        hist_add(cur, "overtime", oid, "Submitted")
        audit(cur, "OT SUBMITTED", "#%d %s %s h" % (oid, d.isoformat(), hrs))
        to = assigned_to(cur, pr["department"])
    return jsonify({"ok": True, "id": oid, "assignedTo": to})

@app.route("/api/ot/mine")
def ot_mine():
    u = require()
    year = int(request.args.get("year") or now_ist().year)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM ot_requests WHERE user_id=%s ORDER BY ot_date DESC, id DESC LIMIT 200", (u["id"],))
        rows = [ot_out(r) for r in cur.fetchall()]
        cur.execute("SELECT COALESCE(sum(hours),0) AS h FROM ot_requests WHERE user_id=%s AND status='Approved' AND extract(year FROM ot_date)=%s", (u["id"], year))
        ytd = num(cur.fetchone()["h"])
    return jsonify({"rows": rows, "ytdApproved": ytd, "year": year})

def _ot_scope_sql(cur, u, alias=""):
    sc = scope_depts(cur, u)
    if sc is None:
        return "", []
    return " AND " + alias + "department = ANY(%s)", [sorted(sc)]

@app.route("/api/ot/queue")
def ot_queue():
    u = require({"manager", "admin"})
    status = request.args.get("status", "Pending Approval")
    with db() as conn:
        cur = conn.cursor()
        sc, par = _ot_scope_sql(cur, u)
        cond = "TRUE" + sc
        if u["role"] == "manager":
            cond += " AND user_id <> %s"; par.append(u["id"])
        if status != "all":
            cond += " AND status=%s"; par.append(status)
        cur.execute("SELECT * FROM ot_requests WHERE " + cond + " ORDER BY ot_date DESC, id DESC LIMIT 300", par)
        rows = [ot_out(r) for r in cur.fetchall()]
    return jsonify({"rows": rows})

def _ot_get(cur, oid, lock=False):
    cur.execute("SELECT * FROM ot_requests WHERE id=%s" + (" FOR UPDATE" if lock else ""), (oid,))
    r = cur.fetchone()
    if not r:
        raise ApiError("Overtime request not found.", 404)
    return r

@app.route("/api/ot/<int:oid>")
def ot_detail(oid):
    u = require()
    with db() as conn:
        cur = conn.cursor()
        r = _ot_get(cur, oid)
        if r["user_id"] != u["id"] and not may_review(cur, u, r["department"], r["user_id"]) and not (u["role"] == "manager" and r["department"] in mgr_depts(cur, u["id"])):
            raise ApiError("Not permitted.", 403)
        d = ot_out(r)
        d["history"] = hist_get(cur, "overtime", oid)
        d["assignedTo"] = assigned_to(cur, r["department"])
        cur.execute("SELECT ot_date,shift_snapshot,attendance_snapshot,captured_at FROM hr_overtime_context WHERE ot_request_id=%s",(oid,))
        hc=cur.fetchone()
        d["hrContext"] = None if not hc else {"date":hc["ot_date"].isoformat(),"scheduledShift":hc["shift_snapshot"],"attendance":hc["attendance_snapshot"],"capturedAt":out_iso(hc["captured_at"])}
    return jsonify(d)

@app.route("/api/ot/<int:oid>/decision", methods=["POST"])
def ot_decision(oid):
    u = require({"manager", "admin"})
    b = request.get_json() or {}
    dec = b.get("decision")
    if dec not in ("approve", "reject"):
        raise ApiError("Choose approve or reject.")
    remarks = _txt(b.get("remarks"), "Approval remarks", 1000)
    if dec == "reject" and not remarks:
        raise ApiError("Please write a remark when rejecting.")
    with db() as conn:
        cur = conn.cursor()
        r = _ot_get(cur, oid, True)
        if not may_review(cur, u, r["department"], r["user_id"]):
            raise ApiError("This request belongs to a department you do not manage, or it is your own.", 403)
        if r["status"] != "Pending Approval":
            raise ApiError("This request was already %s." % r["status"].lower(), 409)
        st = "Approved" if dec == "approve" else "Rejected"
        cur.execute("UPDATE ot_requests SET status=%s, decided_by=%s, decided_at=now(), approval_remarks=%s WHERE id=%s", (st, u["id"], remarks, oid))
        hist_add(cur, "overtime", oid, st, remarks)
        audit(cur, "OT " + st.upper(), "#%d %s %s h (%s)" % (oid, r["ot_date"].isoformat(), num(r["hours"]), r["emp_name"]))
    return jsonify({"ok": True, "status": st})

def _need_libs():
    try:
        import openpyxl  # noqa
        import reportlab  # noqa
    except ImportError:
        raise ApiError("Excel/PDF export needs two extra packages on the server. Run: python -m pip install openpyxl reportlab  and restart the server.", 503)

def _ym():
    try:
        y, m = int(request.args.get("year")), int(request.args.get("month"))
    except (TypeError, ValueError):
        raise ApiError("Choose month and year.")
    if not (1 <= m <= 12 and 2000 <= y <= 2100):
        raise ApiError("Month or year is not valid.")
    return y, m

def register_rows(cur, u, y, m, dept, plant):
    sc, par = _ot_scope_sql(cur, u)
    cond = "status='Approved' AND extract(year FROM ot_date)=%s AND extract(month FROM ot_date)=%s" + sc
    par = [y, m] + par
    if dept:
        cond += " AND department=%s"; par.append(dept)
    if plant:
        cond += " AND plant=%s"; par.append(plant)
    cur.execute("SELECT * FROM ot_requests WHERE " + cond + " ORDER BY ot_date, department, emp_name, id", par)
    return [ot_out(r) for r in cur.fetchall()]

REG_COLS = ["Sr. No.", "DATE", "NAME OF EMPLOYEE", "DESIGNATION", "DEPT", "REGULAR SHIFT", "EXTRA SHIFT", "EXGRATIA-HOURS",
            "REASON-EXTRA WORK / RELIVER ABSENT / PH", "DETAILS EXTRA WORK / NAME OF RELIVER / NAME OF PH", "REMARKS"]

def _dmy(iso):
    return iso[8:10] + "/" + iso[5:7] + "/" + iso[0:4]

def reg_table(rows):
    body = [[i + 1, _dmy(r["date"]), r["empName"], r["designation"], r["department"], r["regularShift"], r["extraShift"],
             r["hours"], r["reasonText"], r["details"], r["remarks"]] for i, r in enumerate(rows)]
    return body, sum(r["hours"] for r in rows)

def _reg_args(u):
    y, m = _ym()
    dept, plant = request.args.get("department", "").strip(), request.args.get("plant", "").strip()
    return y, m, dept, plant

@app.route("/api/ot/register")
def ot_register():
    u = require({"manager", "admin"})
    y, m, dept, plant = _reg_args(u)
    with db() as conn:
        cur = conn.cursor()
        rows = register_rows(cur, u, y, m, dept, plant)
    body, tot = reg_table(rows)
    return jsonify({"columns": REG_COLS, "rows": body, "total": tot, "month": MONTHS[m - 1], "year": y})

def _reg_title(y, m, dept, plant):
    return "MONTHLY OVERTIME REGISTER - %s %d%s%s" % (MONTHS[m - 1].upper(), y, " - " + dept if dept else "", " - " + plant if plant else "")

def _xl_logo(ws, anchor):
    """Logo in an Excel header; skipped quietly when the imaging library (Pillow) is not installed."""
    try:
        from openpyxl.drawing.image import Image as XImage
        im = XImage(io.BytesIO(logo_bytes()))
        im.width, im.height = 150, 47
        ws.add_image(im, anchor)
        ws.row_dimensions[1].height = 38
    except Exception:
        pass

@app.route("/api/ot/register.xlsx")
def ot_register_xlsx():
    u = require({"manager", "admin"})
    _need_libs()
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
    y, m, dept, plant = _reg_args(u)
    with db() as conn:
        cur = conn.cursor()
        rows = register_rows(cur, u, y, m, dept, plant)
        audit(cur, "OT REGISTER", "xlsx %02d/%d %s %s" % (m, y, dept, plant))
    body, tot = reg_table(rows)
    wb = Workbook(); ws = wb.active; ws.title = "OT Register"
    ws.append([_reg_title(y, m, dept, plant)]); ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    ws.append(REG_COLS)
    _xl_logo(ws, "C1")
    thin = Side(style="thin", color="999999")
    for c in ws[3]:
        c.font = Font(bold=True); c.fill = PatternFill("solid", fgColor="DCE6F1"); c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        c.border = Border(top=thin, bottom=thin, left=thin, right=thin)
    for r in body:
        ws.append(r)
    ws.append(["", "", "", "", "", "", "TOTAL", tot, "", "", ""])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    for row in ws.iter_rows(min_row=4, max_row=ws.max_row):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top"); c.border = Border(top=thin, bottom=thin, left=thin, right=thin)
    for col, w in zip("ABCDEFGHIJK", (7, 12, 24, 18, 16, 10, 10, 11, 26, 36, 26)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A4"
    bio = io.BytesIO(); wb.save(bio)
    resp = Response(bio.getvalue(), mimetype=ATT_TYPES["xlsx"])
    resp.headers["Content-Disposition"] = "attachment; filename=OT_Register_%d_%02d.xlsx" % (y, m)
    return resp

@app.route("/api/ot/register.pdf")
def ot_register_pdf():
    u = require({"manager", "admin"})
    _need_libs()
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    y, m, dept, plant = _reg_args(u)
    with db() as conn:
        cur = conn.cursor()
        rows = register_rows(cur, u, y, m, dept, plant)
        audit(cur, "OT REGISTER", "pdf %02d/%d %s %s" % (m, y, dept, plant))
    body, tot = reg_table(rows)
    st = getSampleStyleSheet()["BodyText"]; st.fontSize = 6.5; st.leading = 8
    hd = getSampleStyleSheet()["BodyText"]; hd.fontSize = 6.5; hd.leading = 8; hd.fontName = "Helvetica-Bold"
    data = [[Paragraph(c, hd) for c in REG_COLS]]
    for r in body:
        data.append([Paragraph(str(x if x is not None else ""), st) for x in r])
    data.append([Paragraph("", st)] * 6 + [Paragraph("<b>TOTAL</b>", st), Paragraph("<b>%s</b>" % tot, st), "", "", ""])
    bio = io.BytesIO()
    doc = SimpleDocTemplate(bio, pagesize=landscape(A4), leftMargin=18, rightMargin=18, topMargin=22, bottomMargin=22,
                            title="Monthly Overtime Register")
    widths = [24, 44, 80, 58, 50, 38, 38, 42, 88, 140, 88]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE6F1")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    head = []
    try:
        from reportlab.platypus import Image as RImage
        lg = RImage(io.BytesIO(logo_bytes()), width=120, height=37.7)
        lg.hAlign = "LEFT"
        head = [lg, Spacer(1, 4)]
    except Exception:
        head = []
    doc.build(head + [Paragraph("<b>%s</b>" % _reg_title(y, m, dept, plant), getSampleStyleSheet()["Title"]), Spacer(1, 6), t])
    resp = Response(bio.getvalue(), mimetype="application/pdf")
    resp.headers["Content-Disposition"] = "attachment; filename=OT_Register_%d_%02d.pdf" % (y, m)
    return resp

@app.route("/api/ot/employees")
def ot_employees():
    u = require({"manager", "admin"})
    with db() as conn:
        cur = conn.cursor()
        sc = scope_depts(cur, u)
        if sc is None:
            cur.execute("SELECT id, emp_name, emp_no, department FROM app_users ORDER BY emp_name, id")
        else:
            cur.execute("SELECT id, emp_name, emp_no, department FROM app_users WHERE department = ANY(%s) ORDER BY emp_name, id", (sorted(sc),))
        rows = [{"id": r["id"], "name": r["emp_name"] or r["id"], "empNo": r["emp_no"], "department": r["department"]} for r in cur.fetchall()]
    return jsonify({"rows": rows})

def emp_history(cur, u, uid, y, m):
    cur.execute("SELECT department, emp_name, emp_no, designation FROM app_users WHERE id=%s", (uid,))
    e = cur.fetchone()
    if not e:
        raise ApiError("Employee not found.", 404)
    sc = scope_depts(cur, u)
    if sc is not None and e["department"] not in sc:
        raise ApiError("This employee belongs to a department you do not manage.", 403)
    cur.execute("SELECT * FROM ot_requests WHERE user_id=%s AND status='Approved' AND extract(year FROM ot_date)=%s "
                "AND extract(month FROM ot_date) <= %s ORDER BY ot_date, id", (uid, y, m))
    rows = [ot_out(r) for r in cur.fetchall()]
    prev = sum(r["hours"] for r in rows if int(r["date"][5:7]) < m)
    cur_m = sum(r["hours"] for r in rows if int(r["date"][5:7]) == m)
    return {"employee": {"id": uid, "name": e["emp_name"] or uid, "empNo": e["emp_no"], "department": e["department"], "designation": e["designation"]},
            "year": y, "month": m, "monthName": MONTHS[m - 1], "previous": prev, "current": cur_m, "ytd": prev + cur_m, "rows": rows}

def _hist_args():
    uid = request.args.get("user", "")
    y, m = _ym()
    return uid, y, m

@app.route("/api/ot/history")
def ot_history():
    u = require({"manager", "admin"})
    uid, y, m = _hist_args()
    with db() as conn:
        return jsonify(emp_history(conn.cursor(), u, uid, y, m))

@app.route("/api/ot/history.xlsx")
def ot_history_xlsx():
    u = require({"manager", "admin"})
    _need_libs()
    from openpyxl import Workbook
    from openpyxl.styles import Font
    uid, y, m = _hist_args()
    with db() as conn:
        cur = conn.cursor()
        h = emp_history(cur, u, uid, y, m)
        audit(cur, "OT HISTORY", "xlsx %s %d" % (uid, y))
    wb = Workbook(); ws = wb.active; ws.title = "OT History"
    e = h["employee"]
    ws.append(["OVERTIME HISTORY - %s (%s)" % (e["name"], e["empNo"] or e["id"])]); ws["A1"].font = Font(bold=True, size=13)
    _xl_logo(ws, "E1")
    ws.append(["Department: %s" % e["department"], "Year: %d" % y, "Current month: %s" % h["monthName"]])
    ws.append([])
    ws.append(["Period", "Total OT Hours"])
    for c in ws[4]:
        c.font = Font(bold=True)
    ws.append(["Previous Months", h["previous"]]); ws.append(["Current Month", h["current"]]); ws.append(["Year-to-Date Total", h["ytd"]])
    ws.append([])
    ws.append(["DATE", "REGULAR SHIFT", "EXTRA SHIFT", "EXGRATIA-HOURS", "REASON", "DETAILS", "REMARKS"])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    for r in h["rows"]:
        ws.append([_dmy(r["date"]), r["regularShift"], r["extraShift"], r["hours"], r["reasonText"], r["details"], r["remarks"]])
    for col, w in zip("ABCDEFG", (20, 16, 12, 15, 26, 36, 26)):
        ws.column_dimensions[col].width = w
    bio = io.BytesIO(); wb.save(bio)
    resp = Response(bio.getvalue(), mimetype=ATT_TYPES["xlsx"])
    resp.headers["Content-Disposition"] = "attachment; filename=OT_History_%s_%d.xlsx" % (re.sub(r"[^A-Za-z0-9_-]", "_", uid), y)
    return resp

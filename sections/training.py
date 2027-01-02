# SECTION: HR Training
# VERSION: 1.0
# OWNS: Training library, assignments, self-assessments, induction and practical competency approval.
SECTION = "HR Training"
VERSION = "1.0"

import base64
import binascii
import hashlib
import json
import mimetypes
import os
import re
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from flask import jsonify, request, send_file

from core import app, ApiError, audit, db, now_ist, require, roster_key

NEEDS_FROM = {}

CATEGORIES = {"Induction", "Departmental", "Safety", "CAPA", "SOP", "Technical", "General", "Compliance"}
DELIVERY_MODES = {"SELF_PACED", "INSTRUCTOR_LED", "BOTH"}
ACCESS_MODES = {"ASSIGNED", "SELF_SERVICE", "BOTH"}
SCOPES = {"INDIVIDUAL", "DEPARTMENT", "SHIFT", "CURRENT_DUTY_ROSTER", "SAFETY_PERSONNEL", "CAPA"}
CONTEXT_TYPES = {"GENERAL", "CAPA", "SAFETY", "INDUCTION"}
AUTHOR_ROLES = {"admin", "hr", "manager", "supervisor", "qa"}
MAX_GROUP_SIZE = 500
MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_VIDEO_BYTES = 80 * 1024 * 1024


def _text(value, label, limit=200, required=True):
    value = " ".join(str(value or "").split())
    if required and not value:
        raise ApiError("%s is required." % label)
    if len(value) > limit:
        raise ApiError("%s must be %s characters or fewer." % (label, limit))
    return value


def _date(value, label="Date", optional=True):
    if value in (None, "") and optional:
        return None
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        raise ApiError("%s must use YYYY-MM-DD." % label)


def _enum(value, allowed, label, default=None):
    value = str(value or default or "").strip().upper().replace("-", "_").replace(" ", "_")
    if value not in allowed:
        raise ApiError("Invalid %s." % label)
    return value


def _json_dict(value, label, default=None):
    if value is None:
        return default if default is not None else {}
    if not isinstance(value, dict):
        raise ApiError("%s must be an object." % label)
    return value


def _json_list(value, label, default=None):
    if value is None:
        return default if default is not None else []
    if not isinstance(value, list):
        raise ApiError("%s must be a list." % label)
    return value


def _employee(cur, uid, company_id=None, active=True):
    q = ("SELECT user_id,company_id,employee_no,full_name,designation,department,plant,"
         "employment_status,joining_date,reports_to_user_id FROM hr_employees WHERE user_id=%s")
    params = [uid]
    if company_id is not None:
        q += " AND company_id=%s"
        params.append(company_id)
    if active:
        q += " AND employment_status='Active'"
    cur.execute(q, params)
    row = cur.fetchone()
    if not row:
        raise ApiError("Active HR employee record was not found.", 404)
    return row


def _manager_department_scope(cur, user, company_id=None):
    """Return the active manager record and normalized departments they oversee.

    Direct reports are checked separately at each endpoint. The manager's own
    department is part of their scope, in addition to explicit manager_depts.
    """
    manager = _employee(cur, user["id"], company_id)
    cur.execute("SELECT department FROM manager_depts WHERE user_id=%s", (user["id"],))
    departments = {
        (row["department"] or "").strip().casefold()
        for row in cur.fetchall()
        if (row["department"] or "").strip()
    }
    own_department = (manager["department"] or "").strip().casefold()
    if own_department:
        departments.add(own_department)
    return manager, departments


def _company(cur, company_id):
    try:
        company_id = int(company_id)
    except (TypeError, ValueError):
        raise ApiError("Select a valid company.")
    cur.execute("SELECT id,code,name FROM hr_companies WHERE id=%s AND active", (company_id,))
    row = cur.fetchone()
    if not row:
        raise ApiError("Company not found or inactive.")
    return row


def _company_for_user(cur, user, requested_id=None):
    if user["role"] in {"admin", "hr"}:
        if requested_id is None:
            raise ApiError("Select a company.")
        return _company(cur, requested_id)
    emp = _employee(cur, user["id"])
    if requested_id is not None and int(requested_id) != emp["company_id"]:
        raise ApiError("You are not permitted for this company.", 403)
    return _company(cur, emp["company_id"])


def _course(cur, course_id, company_id=None):
    try:
        course_id = int(course_id)
    except (TypeError, ValueError):
        raise ApiError("Invalid training course.", 404)
    q = "SELECT * FROM hr_training_courses WHERE id=%s"
    params = [course_id]
    if company_id is not None:
        q += " AND company_id=%s"
        params.append(company_id)
    cur.execute(q, params)
    row = cur.fetchone()
    if not row:
        raise ApiError("Training course not found.", 404)
    return row


def _can_manage_course(user, course):
    if user["role"] in {"admin", "hr"}:
        return True
    if user["id"] != course["created_by"]:
        return False
    # Any employee may draft and prepare their own proposal. Publishing or
    # assigning it remains a separate privileged action.
    return course["status"] == "DRAFT" or user["role"] in AUTHOR_ROLES


def _can_manage_company(user):
    return user["role"] in {"admin", "hr"}


def _assignment_event(cur, assignment_id, event_type, actor_id, detail=None):
    cur.execute(
        "INSERT INTO hr_training_assignment_events(assignment_id,event_type,actor_user_id,detail) "
        "VALUES (%s,%s,%s,%s::jsonb)",
        (assignment_id, event_type, actor_id, json.dumps(detail or {}, ensure_ascii=False))
    )


def _training_storage_dir():
    configured = os.getenv("HR_TRAINING_STORAGE_DIR", "").strip()
    root = Path(configured).expanduser() if configured else Path(__file__).resolve().parents[1] / "instance" / "hr-training"
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def _store_material_upload(resource_type, original_name, encoded):
    original_name = _text(original_name, "Filename", 180)
    suffix = Path(original_name).suffix.lower()
    if not isinstance(encoded, str) or not encoded:
        raise ApiError("Upload content is required.")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise ApiError("File content must be valid base64.")
    if not raw:
        raise ApiError("The uploaded file is empty.")
    if resource_type == "PDF":
        if suffix != ".pdf" or len(raw) > MAX_PDF_BYTES or not raw.startswith(b"%PDF-"):
            raise ApiError("Upload a valid PDF no larger than 20 MB.")
        mime = "application/pdf"
    elif resource_type == "VIDEO":
        allowed = {".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime"}
        if suffix not in allowed or len(raw) > MAX_VIDEO_BYTES:
            raise ApiError("Upload an MP4, WebM or MOV video no larger than 80 MB.")
        if suffix == ".mp4" and (len(raw) < 12 or raw[4:8] != b"ftyp"):
            raise ApiError("The uploaded MP4 file is not valid.")
        mime = allowed[suffix]
    else:
        raise ApiError("Only PDF and video uploads are supported.")
    root = _training_storage_dir()
    storage_key = secrets.token_hex(24) + suffix
    target = (root / storage_key).resolve()
    if target.parent != root:
        raise ApiError("Invalid training file path.")
    with open(target, "xb") as handle:
        handle.write(raw)
    return storage_key, original_name, mime, len(raw), hashlib.sha256(raw).hexdigest()


def _material_access(cur, user, material):
    cur.execute(
        "SELECT c.company_id,c.created_by,c.status,a.employee_user_id,a.course_version "
        "FROM hr_training_courses c LEFT JOIN hr_training_assignments a "
        "ON a.course_id=c.id AND a.employee_user_id=%s AND a.course_version=%s "
        "WHERE c.id=%s ORDER BY a.assigned_at DESC LIMIT 1",
        (user["id"], material["course_version"], material["course_id"])
    )
    row = cur.fetchone()
    if not row:
        raise ApiError("Training material not found.", 404)
    if user["role"] in {"admin", "hr"}:
        return
    if row["created_by"] == user["id"]:
        return
    if row["employee_user_id"] != user["id"]:
        raise ApiError("You are not assigned or enrolled in this training.", 403)


def _resolve_target(cur, company_id, target):
    scope = _enum(target.get("scope"), SCOPES, "assignment target")
    ids = []
    scope_value = ""
    if scope in {"INDIVIDUAL", "CAPA"}:
        values = _json_list(target.get("employeeIds"), "Employee IDs")
        if not values or len(values) > MAX_GROUP_SIZE:
            raise ApiError("Select between 1 and %s employees." % MAX_GROUP_SIZE)
        values = list(dict.fromkeys(str(x).strip() for x in values if str(x).strip()))
        cur.execute(
            "SELECT user_id FROM hr_employees WHERE company_id=%s AND employment_status='Active' "
            "AND user_id = ANY(%s) ORDER BY user_id",
            (company_id, values)
        )
        ids = [r["user_id"] for r in cur.fetchall()]
        if len(ids) != len(values):
            raise ApiError("One or more selected employees are inactive or belong to another company.")
        scope_value = ",".join(values)
    elif scope == "DEPARTMENT":
        department = _text(target.get("department"), "Department", 100)
        cur.execute(
            "SELECT user_id FROM hr_employees WHERE company_id=%s AND employment_status='Active' "
            "AND lower(department)=lower(%s) ORDER BY user_id LIMIT %s",
            (company_id, department, MAX_GROUP_SIZE + 1)
        )
        ids = [r["user_id"] for r in cur.fetchall()]
        scope_value = department
    elif scope == "SHIFT":
        try:
            shift_id = int(target.get("shiftId"))
        except (TypeError, ValueError):
            raise ApiError("Select a valid shift.")
        today = now_ist().date()
        cur.execute(
            "SELECT DISTINCT e.user_id FROM hr_shift_assignments s "
            "JOIN hr_shifts h ON h.id=s.shift_id AND h.company_id=%s AND h.active "
            "JOIN hr_employees e ON e.user_id=s.user_id AND e.company_id=%s AND e.employment_status='Active' "
            "WHERE s.shift_id=%s AND s.effective_from<=%s AND (s.effective_to IS NULL OR s.effective_to>=%s) "
            "ORDER BY e.user_id LIMIT %s",
            (company_id, company_id, shift_id, today, today, MAX_GROUP_SIZE + 1)
        )
        ids = [r["user_id"] for r in cur.fetchall()]
        scope_value = str(shift_id)
    elif scope == "CURRENT_DUTY_ROSTER":
        key = roster_key()
        cur.execute(
            "SELECT DISTINCT e.user_id FROM duty_roster r "
            "JOIN hr_employees e ON e.user_id=r.user_id AND e.company_id=%s AND e.employment_status='Active' "
            "WHERE r.shift_key=%s AND (r.kind IN ('prod','qc') OR r.kind LIKE 'prod:%%') "
            "ORDER BY e.user_id LIMIT %s",
            (company_id, key, MAX_GROUP_SIZE + 1)
        )
        ids = [r["user_id"] for r in cur.fetchall()]
        scope_value = key
    elif scope == "SAFETY_PERSONNEL":
        cur.execute(
            "SELECT user_id FROM hr_employees WHERE company_id=%s AND employment_status='Active' "
            "AND (department ILIKE '%%safety%%' OR designation ILIKE '%%safety%%') "
            "ORDER BY user_id LIMIT %s",
            (company_id, MAX_GROUP_SIZE + 1)
        )
        ids = [r["user_id"] for r in cur.fetchall()]
        scope_value = "Safety department/designation"
    if not ids:
        raise ApiError("No active employees matched the selected training audience.")
    if len(ids) > MAX_GROUP_SIZE:
        raise ApiError("The selected audience exceeds the 500 employee limit.")
    return scope, scope_value, ids


def _assert_assignment_authority(cur, user, company_id, employee_ids, context_type):
    if user["role"] in {"admin", "hr"}:
        return
    if user["role"] == "qa":
        # QA may issue CAPA-related or safety training, but not general HR training.
        if context_type not in {"CAPA", "SAFETY"}:
            raise ApiError("QA users may assign CAPA or Safety training only.", 403)
        return
    if user["role"] == "manager":
        _, managed = _manager_department_scope(cur, user, company_id)
        for employee_id in employee_ids:
            emp = _employee(cur, employee_id, company_id)
            if (emp["department"] or "").strip().casefold() not in managed and emp["reports_to_user_id"] != user["id"]:
                raise ApiError("Managers can assign training only within their authorised departments or direct reports.", 403)
        return
    if user["role"] == "supervisor":
        cur.execute(
            "SELECT DISTINCT user_id FROM duty_roster WHERE shift_key=%s "
            "AND (kind IN ('prod','qc') OR kind LIKE 'prod:%%')",
            (roster_key(),)
        )
        roster = {r["user_id"] for r in cur.fetchall()}
        if not set(employee_ids).issubset(roster):
            raise ApiError("Supervisors can assign training only to employees on the current duty roster.", 403)
        return
    raise ApiError("You may create a training draft, but you are not authorised to assign it.", 403)


def _assignment_row(cur, assignment_id, for_update=False):
    query = (
        "SELECT a.*,c.code AS course_code,c.title AS course_title,c.category,c.pass_mark,"
        "c.requires_assessment,c.max_attempts,c.validity_days,c.requires_competency,"
        "e.employee_no,e.full_name,e.department,"
        "p.title AS induction_program_title,p.duration_days AS induction_duration_days,"
        "p.day_schedule AS induction_day_schedule,p.assessment_settings AS induction_assessment_settings "
        "FROM hr_training_assignments a "
        "JOIN hr_training_courses c ON c.id=a.course_id "
        "JOIN hr_employees e ON e.user_id=a.employee_user_id "
        "LEFT JOIN hr_training_induction_programs p ON p.id=a.induction_program_id "
        "WHERE a.id=%s"
    )
    if for_update:
        query += " FOR UPDATE OF a"
    cur.execute(query, (assignment_id,))
    row = cur.fetchone()
    if not row:
        raise ApiError("Training assignment not found.", 404)
    return row


def _assignment_output(row):
    status = row["status"]
    if status in {"ASSIGNED", "IN_PROGRESS"} and row["due_date"] and row["due_date"] < now_ist().date():
        display_status = "OVERDUE"
    elif status == "COMPLETED" and row["expires_at"] and row["expires_at"] < now_ist():
        display_status = "EXPIRED"
    else:
        display_status = status
    return {
        "id": row["id"],
        "courseId": row["course_id"],
        "courseCode": row["course_code"],
        "courseTitle": row["course_title"],
        "category": row["category"],
        "courseVersion": row["course_version"],
        "employeeUserId": row["employee_user_id"],
        "employeeNo": row["employee_no"],
        "employeeName": row["full_name"],
        "department": row["department"],
        "targetScope": row["target_scope"],
        "scopeValue": row["scope_value"],
        "contextType": row["context_type"],
        "contextRef": row["context_ref"],
        "dueDate": row["due_date"].isoformat() if row["due_date"] else None,
        "mandatory": row["mandatory"],
        "status": status,
        "displayStatus": display_status,
        "assignedAt": row["assigned_at"].isoformat(),
        "startedAt": row["started_at"].isoformat() if row["started_at"] else None,
        "completedAt": row["completed_at"].isoformat() if row["completed_at"] else None,
        "expiresAt": row["expires_at"].isoformat() if row["expires_at"] else None,
        "requiresAssessment": row["requires_assessment"],
        "requiresCompetency": row["requires_competency"],
        "inductionProgram": ({
            "id": row["induction_program_id"],
            "title": row["induction_program_title"],
            "durationDays": row["induction_duration_days"],
            "daySchedule": row["induction_day_schedule"],
            "assessmentSettings": row["induction_assessment_settings"]
        } if row["induction_program_id"] else None)
    }


def _record_completion(cur, assignment, actor_id):
    now = now_ist()
    expires = now + timedelta(days=assignment["validity_days"]) if assignment["validity_days"] else None
    cur.execute(
        "UPDATE hr_training_assignments SET status='COMPLETED',completed_at=%s,expires_at=%s "
        "WHERE id=%s",
        (now, expires, assignment["id"])
    )
    _assignment_event(cur, assignment["id"], "COMPLETED", actor_id, {
        "expiresAt": expires.isoformat() if expires else None
    })


def assign_default_induction(cur, uid, company_id, joining_date, actor_id, program_id=None):
    """Called inside the HR employee transaction; absence of an active programme is a no-op."""
    q = (
        "SELECT p.id,p.course_id,p.course_version,p.duration_days,c.mandatory_default "
        "FROM hr_training_induction_programs p "
        "JOIN hr_training_courses c ON c.id=p.course_id AND c.status='PUBLISHED' "
        "WHERE p.company_id=%s AND p.active=TRUE"
    )
    params = [company_id]
    if program_id is not None:
        q += " AND p.id=%s"
        params.append(program_id)
    q += " ORDER BY p.created_at DESC LIMIT 1"
    cur.execute(q, params)
    program = cur.fetchone()
    if not program:
        return None
    cur.execute(
        "SELECT id FROM hr_training_assignments WHERE course_id=%s AND employee_user_id=%s "
        "AND induction_program_id=%s ORDER BY assigned_at DESC LIMIT 1",
        (program["course_id"], uid, program["id"])
    )
    existing = cur.fetchone()
    if existing:
        return existing["id"]
    group_id = secrets.token_urlsafe(12)
    due_date = joining_date + timedelta(days=max(0, program["duration_days"] - 1))
    cur.execute(
        "INSERT INTO hr_training_assignments(company_id,course_id,course_version,employee_user_id,"
        "assignment_group_id,target_scope,scope_value,context_type,context_ref,induction_program_id,"
        "assigned_by,due_date,mandatory) "
        "VALUES (%s,%s,%s,%s,%s,'NEW_JOINER','New employee','INDUCTION',%s,%s,%s,%s,TRUE) RETURNING id",
        (company_id, program["course_id"], program["course_version"], uid, group_id,
         str(program["id"]), program["id"], actor_id, due_date)
    )
    assignment_id = cur.fetchone()["id"]
    _assignment_event(cur, assignment_id, "INDUCTION_ASSIGNED", actor_id, {
        "programId": program["id"], "joiningDate": joining_date.isoformat(), "dueDate": due_date.isoformat()
    })
    return assignment_id


@app.route("/api/hr/training/overview", methods=["GET"])
def hr_training_overview():
    user = require()
    with db() as conn:
        cur = conn.cursor()
        if user["role"] in {"admin", "hr"}:
            company = _company_for_user(cur, user, request.args.get("companyId"))
            cur.execute(
                "SELECT count(*) AS total,"
                "count(*) FILTER (WHERE status IN ('ASSIGNED','IN_PROGRESS') AND due_date<%s) AS overdue,"
                "count(*) FILTER (WHERE status='COMPLETED') AS completed,"
                "count(*) FILTER (WHERE status='ASSIGNED') AS assigned,"
                "count(*) FILTER (WHERE status='IN_PROGRESS') AS in_progress "
                "FROM hr_training_assignments WHERE company_id=%s",
                (now_ist().date(), company["id"])
            )
            stats = cur.fetchone()
            cur.execute(
                "SELECT count(*) AS courses FROM hr_training_courses WHERE company_id=%s AND status='PUBLISHED'",
                (company["id"],)
            )
            courses = cur.fetchone()["courses"]
            return jsonify({"companyId": company["id"], "courses": courses, "assignments": dict(stats)})
        emp = _employee(cur, user["id"])
        cur.execute(
            "SELECT count(*) AS total,"
            "count(*) FILTER (WHERE status IN ('ASSIGNED','IN_PROGRESS') AND due_date<%s) AS overdue,"
            "count(*) FILTER (WHERE status='COMPLETED') AS completed,"
            "count(*) FILTER (WHERE status='ASSIGNED') AS assigned,"
            "count(*) FILTER (WHERE status='IN_PROGRESS') AS in_progress "
            "FROM hr_training_assignments WHERE employee_user_id=%s",
            (now_ist().date(), user["id"])
        )
        return jsonify({"companyId": emp["company_id"], "assignments": dict(cur.fetchone())})


@app.route("/api/hr/training/courses", methods=["GET"])
def hr_training_courses_get():
    user = require()
    with db() as conn:
        cur = conn.cursor()
        company = _company_for_user(cur, user, request.args.get("companyId"))
        if user["role"] in {"admin", "hr"}:
            rows = cur.execute(
                "SELECT * FROM hr_training_courses WHERE company_id=%s ORDER BY updated_at DESC,id DESC",
                (company["id"],)
            ).fetchall()
        else:
            rows = cur.execute(
                "SELECT c.* FROM hr_training_courses c WHERE c.company_id=%s AND "
                "((c.status='PUBLISHED' AND (c.access_mode IN ('SELF_SERVICE','BOTH') OR EXISTS "
                "(SELECT 1 FROM hr_training_assignments a WHERE a.course_id=c.id AND a.employee_user_id=%s))) "
                "OR c.created_by=%s) ORDER BY c.category,c.title",
                (company["id"], user["id"], user["id"])
            ).fetchall()
    return jsonify({"courses": [{
        "id": r["id"], "code": r["code"], "title": r["title"], "category": r["category"],
        "description": r["description"], "version": r["version_no"], "deliveryMode": r["delivery_mode"],
        "accessMode": r["access_mode"], "mandatory": r["mandatory_default"],
        "requiresAssessment": r["requires_assessment"], "passMark": float(r["pass_mark"]),
        "requiresCompetency": r["requires_competency"], "status": r["status"],
        "createdBy": r["created_by"]
    } for r in rows]})


@app.route("/api/hr/training/courses", methods=["POST"])
def hr_training_course_create():
    user = require()
    body = request.get_json(silent=True) or {}
    category = _text(body.get("category") or "General", "Category", 30)
    if category not in CATEGORIES:
        raise ApiError("Invalid training category.")
    code = _text(body.get("code"), "Course code", 30).upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{1,29}", code):
        raise ApiError("Course code must use 2–30 letters, digits, hyphens or underscores.")
    title = _text(body.get("title"), "Training title", 180)
    description = _text(body.get("description"), "Description", 4000, required=False)
    delivery = _enum(body.get("deliveryMode", "BOTH"), DELIVERY_MODES, "delivery mode")
    access = _enum(body.get("accessMode", "BOTH"), ACCESS_MODES, "access mode")
    pass_mark = body.get("passMark", 70)
    max_attempts = body.get("maxAttempts", 3)
    validity_days = body.get("validityDays")
    try:
        pass_mark = float(pass_mark)
        max_attempts = int(max_attempts)
        validity_days = int(validity_days) if validity_days not in (None, "") else None
    except (TypeError, ValueError):
        raise ApiError("Invalid assessment or validity settings.")
    if not 0 <= pass_mark <= 100 or not 1 <= max_attempts <= 10:
        raise ApiError("Pass mark must be 0–100 and attempts must be 1–10.")
    if validity_days is not None and not 1 <= validity_days <= 3650:
        raise ApiError("Validity must be 1–3650 days.")
    mandatory = bool(body.get("mandatory", False))
    requires_assessment = bool(body.get("requiresAssessment", True))
    requires_competency = bool(body.get("requiresCompetency", False))
    with db() as conn:
        cur = conn.cursor()
        company = _company_for_user(cur, user, body.get("companyId"))
        cur.execute(
            "INSERT INTO hr_training_courses(company_id,code,title,category,description,delivery_mode,access_mode,"
            "mandatory_default,requires_assessment,pass_mark,max_attempts,validity_days,requires_competency,created_by) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id,version_no,status",
            (company["id"], code, title, category, description, delivery, access, mandatory,
             requires_assessment, pass_mark, max_attempts, validity_days, requires_competency, user["id"])
        )
        row = cur.fetchone()
        audit(cur, "HR TRAINING COURSE CREATED", "%s / %s / company %s" % (code, title, company["code"]))
    return jsonify({"ok": True, "courseId": row["id"], "version": row["version_no"], "status": row["status"]}), 201


@app.route("/api/hr/training/courses/<int:course_id>/new-version", methods=["POST"])
def hr_training_course_new_version(course_id):
    user = require(AUTHOR_ROLES)
    body = request.get_json(silent=True) or {}
    with db() as conn:
        cur = conn.cursor()
        course = _course(cur, course_id)
        if not _can_manage_course(user, course):
            raise ApiError("Not permitted to revise this course.", 403)
        if course["status"] != "PUBLISHED":
            raise ApiError("Only a published course can be revised.")
        cur.execute(
            "UPDATE hr_training_courses SET version_no=version_no+1,status='DRAFT',"
            "title=COALESCE(NULLIF(%s,''),title),description=COALESCE(NULLIF(%s,''),description),"
            "updated_by=%s,updated_at=now() WHERE id=%s RETURNING version_no",
            (str(body.get("title") or "").strip(), str(body.get("description") or "").strip(), user["id"], course_id)
        )
        version = cur.fetchone()["version_no"]
        audit(cur, "HR TRAINING COURSE VERSION CREATED", "%s / version %s" % (course["code"], version))
    return jsonify({"ok": True, "courseId": course_id, "version": version, "status": "DRAFT"})


@app.route("/api/hr/training/courses/<int:course_id>/materials", methods=["GET"])
def hr_training_materials_get(course_id):
    user = require()
    with db() as conn:
        cur = conn.cursor()
        course = _course(cur, course_id)
        version_no = course["version_no"]
        assignment_id = request.args.get("assignmentId")
        assigned = False
        if assignment_id:
            try:
                assignment_id = int(assignment_id)
            except (TypeError, ValueError):
                raise ApiError("Invalid assignment ID.")
            cur.execute(
                "SELECT employee_user_id,course_version FROM hr_training_assignments "
                "WHERE id=%s AND course_id=%s",
                (assignment_id, course_id)
            )
            assignment = cur.fetchone()
            if not assignment:
                raise ApiError("Training assignment not found.", 404)
            if user["role"] not in {"admin", "hr"} and assignment["employee_user_id"] != user["id"]:
                raise ApiError("You are not assigned to this training.", 403)
            version_no = assignment["course_version"]
            assigned = True
        if user["role"] not in {"admin", "hr"}:
            _employee(cur, user["id"], course["company_id"])
            if not assigned:
                cur.execute(
                    "SELECT 1 FROM hr_training_assignments WHERE course_id=%s AND employee_user_id=%s "
                    "AND course_version=%s",
                    (course_id, user["id"], version_no)
                )
                assigned = bool(cur.fetchone())
                if not assigned and (course["status"] != "PUBLISHED" or course["access_mode"] not in {"SELF_SERVICE", "BOTH"}):
                    raise ApiError("This training content is not available to you.", 403)
        rows = cur.execute(
            "SELECT id,title,resource_type,source_type,external_url,original_filename,mime_type,file_size,"
            "sort_order FROM hr_training_materials WHERE course_id=%s AND course_version=%s AND active "
            "ORDER BY sort_order,id",
            (course_id, version_no)
        ).fetchall()
    return jsonify({"materials": [{
        "id": r["id"], "title": r["title"], "type": r["resource_type"],
        "source": r["source_type"], "url": r["external_url"] if r["source_type"] == "EXTERNAL"
        else ("/api/hr/training/materials/%s/download" % r["id"] if r["source_type"] == "LOCAL" else None),
        "filename": r["original_filename"], "mimeType": r["mime_type"], "size": r["file_size"]
    } for r in rows]})


@app.route("/api/hr/training/courses/<int:course_id>/materials", methods=["POST"])
def hr_training_material_add(course_id):
    user = require()
    body = request.get_json(silent=True) or {}
    title = _text(body.get("title"), "Material title", 180)
    resource_type = _enum(body.get("resourceType"), {"PDF", "VIDEO", "LINK", "TEXT"}, "resource type")
    with db() as conn:
        cur = conn.cursor()
        course = _course(cur, course_id)
        if not _can_manage_course(user, course):
            raise ApiError("Only the course owner, HR or Admin can add content.", 403)
        if course["status"] != "DRAFT":
            raise ApiError("Create a new course version before changing published content.")
        try:
            sort_order = int(body.get("sortOrder", 0))
        except (TypeError, ValueError):
            raise ApiError("Material sort order must be a whole number.")
        if sort_order < 0 or sort_order > 10000:
            raise ApiError("Material sort order must be between 0 and 10000.")
        common = {
            "course_id": course_id, "version": course["version_no"], "title": title,
            "resource_type": resource_type, "sort_order": sort_order,
            "created_by": user["id"]
        }
        if resource_type in {"PDF", "VIDEO"}:
            source_type = _enum(body.get("sourceType", "LOCAL"), {"LOCAL", "EXTERNAL"}, "content source")
            if source_type == "LOCAL":
                storage_key, filename, mime, size, digest = _store_material_upload(
                    resource_type, body.get("filename"), body.get("contentBase64")
                )
                cur.execute(
                    "INSERT INTO hr_training_materials(course_id,course_version,title,resource_type,source_type,"
                    "storage_key,original_filename,mime_type,file_size,sha256,sort_order,created_by) "
                    "VALUES (%s,%s,%s,%s,'LOCAL',%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                    (course_id, course["version_no"], title, resource_type, storage_key, filename, mime, size,
                     digest, common["sort_order"], user["id"])
                )
            else:
                url = _text(body.get("externalUrl"), "External URL", 1000)
                parsed = urlparse(url)
                if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
                    raise ApiError("Training links must be valid HTTPS URLs.")
                cur.execute(
                    "INSERT INTO hr_training_materials(course_id,course_version,title,resource_type,source_type,"
                    "external_url,sort_order,created_by) VALUES (%s,%s,%s,%s,'EXTERNAL',%s,%s,%s) RETURNING id",
                    (course_id, course["version_no"], title, resource_type, url, common["sort_order"], user["id"])
                )
        elif resource_type == "LINK":
            url = _text(body.get("externalUrl"), "External URL", 1000)
            parsed = urlparse(url)
            if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
                raise ApiError("Training links must be valid HTTPS URLs.")
            cur.execute(
                "INSERT INTO hr_training_materials(course_id,course_version,title,resource_type,source_type,"
                "external_url,sort_order,created_by) VALUES (%s,%s,%s,'LINK','EXTERNAL',%s,%s,%s) RETURNING id",
                (course_id, course["version_no"], title, url, common["sort_order"], user["id"])
            )
        else:
            body_text = _text(body.get("body"), "Training text", 20000)
            cur.execute(
                "INSERT INTO hr_training_materials(course_id,course_version,title,resource_type,source_type,"
                "body,sort_order,created_by) VALUES (%s,%s,%s,'TEXT','INLINE',%s,%s,%s) RETURNING id",
                (course_id, course["version_no"], title, body_text, common["sort_order"], user["id"])
            )
        material_id = cur.fetchone()["id"]
        audit(cur, "HR TRAINING MATERIAL ADDED", "%s / %s / material %s" % (course["code"], title, material_id))
    return jsonify({"ok": True, "materialId": material_id}), 201


@app.route("/api/hr/training/materials/<int:material_id>/download", methods=["GET"])
def hr_training_material_download(material_id):
    user = require()
    with db() as conn:
        row = conn.execute(
            "SELECT id,course_id,course_version,source_type,storage_key,original_filename,mime_type "
            "FROM hr_training_materials WHERE id=%s AND active",
            (material_id,)
        ).fetchone()
        if not row or row["source_type"] != "LOCAL":
            raise ApiError("Training file not found.", 404)
        _material_access(conn.cursor(), user, row)
        root = _training_storage_dir()
        target = (root / row["storage_key"]).resolve()
        if target.parent != root or not target.is_file():
            raise ApiError("Training file is unavailable.", 404)
    return send_file(target, as_attachment=True, download_name=row["original_filename"],
                     mimetype=row["mime_type"] or mimetypes.guess_type(row["original_filename"])[0] or "application/octet-stream")


@app.route("/api/hr/training/courses/<int:course_id>/questions", methods=["POST"])
def hr_training_question_add(course_id):
    user = require()
    body = request.get_json(silent=True) or {}
    question = _text(body.get("question"), "Question", 1000)
    options = _json_list(body.get("options"), "Options")
    if not 2 <= len(options) <= 6 or any(not isinstance(x, str) or not x.strip() or len(x) > 300 for x in options):
        raise ApiError("Each question needs 2–6 text options.")
    try:
        correct = int(body.get("correctOptionIndex"))
        points = float(body.get("points", 1))
        order = int(body.get("sortOrder", 0))
    except (TypeError, ValueError):
        raise ApiError("Invalid assessment question settings.")
    if not 0 <= correct < len(options) or points <= 0 or points > 100:
        raise ApiError("Correct option or question points are invalid.")
    with db() as conn:
        cur = conn.cursor()
        course = _course(cur, course_id)
        if not _can_manage_course(user, course):
            raise ApiError("Not permitted to edit this course.", 403)
        if course["status"] != "DRAFT":
            raise ApiError("Create a new course version before changing assessment questions.")
        cur.execute(
            "INSERT INTO hr_training_questions(course_id,course_version,question_text,options,correct_option_index,"
            "points,sort_order,required,created_by) VALUES (%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s) RETURNING id",
            (course_id, course["version_no"], question, json.dumps(options), correct, points, order,
             bool(body.get("required", True)), user["id"])
        )
        question_id = cur.fetchone()["id"]
        audit(cur, "HR TRAINING QUESTION ADDED", "%s / question %s" % (course["code"], question_id))
    return jsonify({"ok": True, "questionId": question_id}), 201


@app.route("/api/hr/training/courses/<int:course_id>/publish", methods=["POST"])
def hr_training_course_publish(course_id):
    user = require(AUTHOR_ROLES)
    with db() as conn:
        cur = conn.cursor()
        course = _course(cur, course_id)
        if not _can_manage_course(user, course):
            raise ApiError("Not permitted to publish this course.", 403)
        if course["status"] != "DRAFT":
            raise ApiError("Only a draft course version can be published.")
        cur.execute(
            "SELECT count(*) AS n FROM hr_training_materials WHERE course_id=%s AND course_version=%s AND active",
            (course_id, course["version_no"])
        )
        if cur.fetchone()["n"] == 0:
            raise ApiError("Add at least one PDF, video, link or text material before publishing.")
        if course["requires_assessment"]:
            cur.execute(
                "SELECT count(*) AS n FROM hr_training_questions WHERE course_id=%s AND course_version=%s",
                (course_id, course["version_no"])
            )
            if cur.fetchone()["n"] == 0:
                raise ApiError("Add at least one self-assessment question or disable assessment.")
        cur.execute(
            "UPDATE hr_training_courses SET status='PUBLISHED',updated_by=%s,updated_at=now() WHERE id=%s",
            (user["id"], course_id)
        )
        audit(cur, "HR TRAINING COURSE PUBLISHED", "%s / version %s" % (course["code"], course["version_no"]))
    return jsonify({"ok": True, "status": "PUBLISHED"})


@app.route("/api/hr/training/courses/<int:course_id>/enrol", methods=["POST"])
def hr_training_course_enrol(course_id):
    user = require()
    with db() as conn:
        cur = conn.cursor()
        emp = _employee(cur, user["id"])
        course = _course(cur, course_id, emp["company_id"])
        if course["status"] != "PUBLISHED" or course["access_mode"] not in {"SELF_SERVICE", "BOTH"}:
            raise ApiError("This course is not open for self-enrolment.", 403)
        cur.execute(
            "SELECT id FROM hr_training_assignments WHERE course_id=%s AND employee_user_id=%s "
            "AND status IN ('ASSIGNED','IN_PROGRESS')",
            (course_id, user["id"])
        )
        if cur.fetchone():
            raise ApiError("You already have an active assignment for this course.", 409)
        group_id = secrets.token_urlsafe(12)
        cur.execute(
            "INSERT INTO hr_training_assignments(company_id,course_id,course_version,employee_user_id,"
            "assignment_group_id,target_scope,scope_value,context_type,assigned_by,mandatory) "
            "VALUES (%s,%s,%s,%s,%s,'SELF_ENROLLED','Self-enrolled','GENERAL',%s,%s) RETURNING id",
            (emp["company_id"], course_id, course["version_no"], user["id"], group_id, user["id"],
             course["mandatory_default"])
        )
        assignment_id = cur.fetchone()["id"]
        _assignment_event(cur, assignment_id, "SELF_ENROLLED", user["id"], {"courseVersion": course["version_no"]})
        audit(cur, "HR TRAINING SELF ENROLLED", "%s / employee %s" % (course["code"], user["id"]))
    return jsonify({"ok": True, "assignmentId": assignment_id}), 201


@app.route("/api/hr/training/assignments", methods=["POST"])
def hr_training_assignment_create():
    user = require()
    body = request.get_json(silent=True) or {}
    target = _json_dict(body.get("target"), "Target")
    due_date = _date(body.get("dueDate"), "Due date")
    mandatory = bool(body.get("mandatory", False))
    context_type = _enum(body.get("contextType", "GENERAL"), CONTEXT_TYPES, "context type")
    context_ref = _text(body.get("contextRef"), "Context reference", 120, required=False)
    if context_type == "CAPA" and not context_ref:
        raise ApiError("CAPA reference is required for CAPA training.")
    with db() as conn:
        cur = conn.cursor()
        course = _course(cur, body.get("courseId"))
        if user["role"] not in {"admin", "hr"}:
            _employee(cur, user["id"], course["company_id"])
        if course["status"] != "PUBLISHED" or course["access_mode"] not in {"ASSIGNED", "BOTH"}:
            raise ApiError("Only published courses open for assignment can be assigned.")
        scope, scope_value, employee_ids = _resolve_target(cur, course["company_id"], target)
        _assert_assignment_authority(cur, user, course["company_id"], employee_ids, context_type)
        group_id = secrets.token_urlsafe(16)
        created = []
        skipped = []
        for employee_id in employee_ids:
            cur.execute(
                "SELECT id FROM hr_training_assignments WHERE course_id=%s AND employee_user_id=%s "
                "AND status IN ('ASSIGNED','IN_PROGRESS')",
                (course["id"], employee_id)
            )
            if cur.fetchone():
                skipped.append(employee_id)
                continue
            cur.execute(
                "INSERT INTO hr_training_assignments(company_id,course_id,course_version,employee_user_id,"
                "assignment_group_id,target_scope,scope_value,context_type,context_ref,assigned_by,due_date,mandatory) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                (course["company_id"], course["id"], course["version_no"], employee_id, group_id, scope,
                 scope_value, context_type, context_ref, user["id"], due_date, mandatory)
            )
            assignment_id = cur.fetchone()["id"]
            _assignment_event(cur, assignment_id, "ASSIGNED", user["id"], {
                "scope": scope, "scopeValue": scope_value, "contextType": context_type, "contextRef": context_ref
            })
            created.append(assignment_id)
        if created:
            audit(cur, "HR TRAINING ASSIGNED", "%s / %s employees / scope %s" %
                  (course["code"], len(created), scope))
    return jsonify({"ok": True, "assignmentGroupId": group_id, "created": created,
                    "skippedAlreadyActive": skipped, "count": len(created)}), 201


@app.route("/api/hr/training/my", methods=["GET"])
def hr_training_my_assignments():
    user = require()
    with db() as conn:
        _employee(conn.cursor(), user["id"])
        rows = conn.execute(
            "SELECT a.id FROM hr_training_assignments a WHERE a.employee_user_id=%s "
            "ORDER BY a.due_date NULLS LAST,a.assigned_at DESC LIMIT 500",
            (user["id"],)
        ).fetchall()
        out = [_assignment_output(_assignment_row(conn.cursor(), row["id"])) for row in rows]
    return jsonify({"assignments": out})


@app.route("/api/hr/training/assignments", methods=["GET"])
def hr_training_assignments_get():
    user = require()
    if user["role"] not in {"admin", "hr", "manager", "supervisor", "qa"}:
        raise ApiError("Not permitted to view the training assignment register.", 403)
    with db() as conn:
        cur = conn.cursor()
        if user["role"] in {"admin", "hr"}:
            company = _company_for_user(cur, user, request.args.get("companyId"))
            company_id = company["id"]
        else:
            emp = _employee(cur, user["id"])
            company_id = emp["company_id"]
        q = "SELECT id FROM hr_training_assignments WHERE company_id=%s"
        params = [company_id]
        if user["role"] == "manager":
            cur.execute("SELECT department FROM manager_depts WHERE user_id=%s", (user["id"],))
            managed = [r["department"] for r in cur.fetchall()]
            q += " AND employee_user_id IN (SELECT user_id FROM hr_employees WHERE company_id=%s AND (reports_to_user_id=%s OR department = ANY(%s)))"
            params.extend([company_id, user["id"], managed])
        elif user["role"] == "supervisor":
            cur.execute(
                "SELECT DISTINCT user_id FROM duty_roster WHERE shift_key=%s "
                "AND (kind IN ('prod','qc') OR kind LIKE 'prod:%%')",
                (roster_key(),)
            )
            roster = [r["user_id"] for r in cur.fetchall()]
            q += " AND employee_user_id = ANY(%s)"
            params.append(roster)
        elif user["role"] == "qa":
            q += " AND context_type IN ('CAPA','SAFETY')"
        status = request.args.get("status")
        if status:
            q += " AND status=%s"
            params.append(_enum(status, {"ASSIGNED","IN_PROGRESS","COMPLETED","FAILED","WAIVED"}, "status"))
        department = request.args.get("department")
        if department:
            q += " AND employee_user_id IN (SELECT user_id FROM hr_employees WHERE lower(department)=lower(%s))"
            params.append(_text(department, "Department", 100))
        q += " ORDER BY assigned_at DESC,id DESC LIMIT 1000"
        ids = cur.execute(q, params).fetchall()
        rows = [_assignment_output(_assignment_row(cur, r["id"])) for r in ids]
    return jsonify({"assignments": rows})


@app.route("/api/hr/training/assignments/<int:assignment_id>/start", methods=["POST"])
def hr_training_assignment_start(assignment_id):
    user = require()
    with db() as conn:
        cur = conn.cursor()
        assignment = _assignment_row(cur, assignment_id)
        if assignment["employee_user_id"] != user["id"]:
            raise ApiError("Only the assigned employee can start this training.", 403)
        if assignment["status"] not in {"ASSIGNED", "IN_PROGRESS"}:
            raise ApiError("This training assignment is no longer active.", 409)
        if assignment["status"] == "ASSIGNED":
            cur.execute(
                "UPDATE hr_training_assignments SET status='IN_PROGRESS',started_at=now() WHERE id=%s",
                (assignment_id,)
            )
            _assignment_event(cur, assignment_id, "STARTED", user["id"])
            audit(cur, "HR TRAINING STARTED", "%s / assignment %s" % (assignment["course_code"], assignment_id))
    return jsonify({"ok": True, "status": "IN_PROGRESS"})


@app.route("/api/hr/training/assignments/<int:assignment_id>/complete", methods=["POST"])
def hr_training_assignment_complete(assignment_id):
    user = require()
    with db() as conn:
        cur = conn.cursor()
        assignment = _assignment_row(cur, assignment_id)
        if assignment["employee_user_id"] != user["id"]:
            raise ApiError("Only the assigned employee can complete this training.", 403)
        if assignment["requires_assessment"]:
            raise ApiError("Complete the self-assessment before marking this training complete.", 409)
        if assignment["status"] not in {"ASSIGNED", "IN_PROGRESS"}:
            raise ApiError("This training assignment is not active.", 409)
        if assignment["status"] == "ASSIGNED":
            cur.execute(
                "UPDATE hr_training_assignments SET status='IN_PROGRESS',started_at=COALESCE(started_at,now()) WHERE id=%s",
                (assignment_id,)
            )
        _record_completion(cur, assignment, user["id"])
        audit(cur, "HR TRAINING COMPLETED", "%s / assignment %s" % (assignment["course_code"], assignment_id))
    return jsonify({"ok": True, "status": "COMPLETED"})


@app.route("/api/hr/training/assignments/<int:assignment_id>/assessment/start", methods=["POST"])
def hr_training_assessment_start(assignment_id):
    user = require()
    with db() as conn:
        cur = conn.cursor()
        # Serialize concurrent starts for the same assignment. This guarantees
        # unique attempt numbers and enforces max_attempts under parallel requests.
        assignment = _assignment_row(cur, assignment_id, for_update=True)
        if assignment["employee_user_id"] != user["id"]:
            raise ApiError("Only the assigned employee can take this assessment.", 403)
        if not assignment["requires_assessment"]:
            raise ApiError("This course does not require a self-assessment.")
        if assignment["status"] not in {"ASSIGNED", "IN_PROGRESS", "FAILED"}:
            raise ApiError("This assignment cannot be assessed in its current state.", 409)
        cur.execute("SELECT count(*) AS n FROM hr_training_attempts WHERE assignment_id=%s", (assignment_id,))
        attempt_no = cur.fetchone()["n"] + 1
        if attempt_no > assignment["max_attempts"]:
            raise ApiError("The maximum number of assessment attempts has been reached.", 409)
        if assignment["status"] == "ASSIGNED":
            cur.execute(
                "UPDATE hr_training_assignments SET status='IN_PROGRESS',started_at=COALESCE(started_at,now()) WHERE id=%s",
                (assignment_id,)
            )
        elif assignment["status"] == "FAILED":
            cur.execute("UPDATE hr_training_assignments SET status='IN_PROGRESS' WHERE id=%s", (assignment_id,))
        cur.execute(
            "INSERT INTO hr_training_attempts(assignment_id,attempt_no,started_by) VALUES (%s,%s,%s) RETURNING id",
            (assignment_id, attempt_no, user["id"])
        )
        attempt_id = cur.fetchone()["id"]
        questions = cur.execute(
            "SELECT id,question_text,options,points,sort_order,required FROM hr_training_questions "
            "WHERE course_id=%s AND course_version=%s ORDER BY sort_order,id",
            (assignment["course_id"], assignment["course_version"])
        ).fetchall()
        if not questions:
            raise ApiError("Assessment questions are not configured for this course version.", 409)
        _assignment_event(cur, assignment_id, "ASSESSMENT_STARTED", user["id"], {"attempt": attempt_no})
    return jsonify({"attemptId": attempt_id, "attemptNo": attempt_no, "questions": [{
        "id": q["id"], "question": q["question_text"], "options": q["options"],
        "points": float(q["points"]), "required": q["required"]
    } for q in questions]}), 201


@app.route("/api/hr/training/attempts/<int:attempt_id>/submit", methods=["POST"])
def hr_training_assessment_submit(attempt_id):
    user = require()
    body = request.get_json(silent=True) or {}
    answers = _json_dict(body.get("answers"), "Answers")
    with db() as conn:
        cur = conn.cursor()
        attempt = cur.execute(
            "SELECT t.*,a.employee_user_id,a.course_id,a.course_version,a.id AS assignment_id,"
            "c.pass_mark,c.validity_days,c.max_attempts "
            "FROM hr_training_attempts t JOIN hr_training_assignments a ON a.id=t.assignment_id "
            "JOIN hr_training_courses c ON c.id=a.course_id WHERE t.id=%s FOR UPDATE OF t,a",
            (attempt_id,)
        ).fetchone()
        if not attempt:
            raise ApiError("Assessment attempt not found.", 404)
        if attempt["employee_user_id"] != user["id"] or attempt["started_by"] != user["id"]:
            raise ApiError("Only the assigned employee can submit this assessment.", 403)
        if attempt["status"] != "STARTED":
            raise ApiError("This assessment attempt has already been submitted.", 409)
        questions = cur.execute(
            "SELECT id,options,correct_option_index,points,required FROM hr_training_questions "
            "WHERE course_id=%s AND course_version=%s",
            (attempt["course_id"], attempt["course_version"])
        ).fetchall()
        allowed_ids = {str(q["id"]) for q in questions}
        if set(answers) - allowed_ids:
            raise ApiError("Answers contain a question that is not part of this assessment.")
        total = 0.0
        earned = 0.0
        cleaned = {}
        for q in questions:
            key = str(q["id"])
            total += float(q["points"])
            if key not in answers:
                if q["required"]:
                    raise ApiError("Answer every required question before submitting.")
                continue
            try:
                selected = int(answers[key])
            except (TypeError, ValueError):
                raise ApiError("Each answer must select an option number.")
            if not 0 <= selected < len(q["options"]):
                raise ApiError("An answer option is outside the allowed range.")
            cleaned[key] = selected
            if selected == q["correct_option_index"]:
                earned += float(q["points"])
        if total <= 0:
            raise ApiError("Assessment has no scorable questions.", 409)
        score = round((earned / total) * 100, 2)
        passed = score >= float(attempt["pass_mark"])
        now = now_ist()
        cur.execute(
            "UPDATE hr_training_attempts SET status='SUBMITTED',score=%s,passed=%s,answers=%s::jsonb,submitted_at=%s WHERE id=%s",
            (score, passed, json.dumps(cleaned), now, attempt_id)
        )
        cur.execute(
            "SELECT count(*) AS n FROM hr_training_attempts WHERE assignment_id=%s",
            (attempt["assignment_id"],)
        )
        attempts_used = cur.fetchone()["n"]
        if passed:
            assignment = _assignment_row(cur, attempt["assignment_id"])
            _record_completion(cur, assignment, user["id"])
            status = "COMPLETED"
        elif attempts_used >= attempt["max_attempts"]:
            cur.execute("UPDATE hr_training_assignments SET status='FAILED' WHERE id=%s", (attempt["assignment_id"],))
            _assignment_event(cur, attempt["assignment_id"], "ASSESSMENT_FAILED_FINAL", user["id"], {
                "score": score, "attemptsUsed": attempts_used
            })
            status = "FAILED"
        else:
            _assignment_event(cur, attempt["assignment_id"], "ASSESSMENT_FAILED_RETRY_ALLOWED", user["id"], {
                "score": score, "attemptsUsed": attempts_used
            })
            status = "IN_PROGRESS"
        audit(cur, "HR TRAINING ASSESSMENT SUBMITTED", "Assignment %s / attempt %s / score %s / %s" %
              (attempt["assignment_id"], attempt_id, score, status))
    return jsonify({"ok": True, "score": score, "passed": passed, "status": status,
                    "attemptsUsed": attempts_used, "maxAttempts": attempt["max_attempts"]})


@app.route("/api/hr/training/history", methods=["GET"])
def hr_training_history():
    user = require()
    employee_id = request.args.get("employeeId") or user["id"]
    with db() as conn:
        cur = conn.cursor()
        if employee_id != user["id"]:
            if user["role"] not in {"admin", "hr", "manager"}:
                raise ApiError("Not permitted to view another employee's training history.", 403)
            target_emp = _employee(cur, employee_id)
            if user["role"] == "manager":
                manager_emp = _employee(cur, user["id"], target_emp["company_id"])
                cur.execute("SELECT department FROM manager_depts WHERE user_id=%s", (user["id"],))
                managed = {r["department"].casefold() for r in cur.fetchall()}
                dept = (target_emp["department"] or "").casefold()
                if target_emp["reports_to_user_id"] != user["id"] and dept not in managed and dept != (manager_emp["department"] or "").casefold():
                    raise ApiError("Managers can view only their authorised employees' training history.", 403)
        rows = cur.execute(
            "SELECT a.id,a.course_id,a.course_version,a.target_scope,a.context_type,a.context_ref,a.status,"
            "a.mandatory,a.due_date,a.assigned_at,a.completed_at,a.expires_at,c.code,c.title,c.category "
            "FROM hr_training_assignments a JOIN hr_training_courses c ON c.id=a.course_id "
            "WHERE a.employee_user_id=%s ORDER BY a.assigned_at DESC,a.id DESC LIMIT 1000",
            (employee_id,)
        ).fetchall()
        events = cur.execute(
            "SELECT ev.assignment_id,ev.event_type,ev.actor_user_id,ev.detail,ev.created_at "
            "FROM hr_training_assignment_events ev JOIN hr_training_assignments a ON a.id=ev.assignment_id "
            "WHERE a.employee_user_id=%s ORDER BY ev.created_at DESC,ev.id DESC LIMIT 1000",
            (employee_id,)
        ).fetchall()
    return jsonify({
        "assignments": [{
            "id": r["id"], "courseId": r["course_id"], "courseCode": r["code"], "courseTitle": r["title"],
            "category": r["category"], "courseVersion": r["course_version"], "targetScope": r["target_scope"],
            "contextType": r["context_type"], "contextRef": r["context_ref"], "mandatory": r["mandatory"],
            "status": r["status"], "dueDate": r["due_date"].isoformat() if r["due_date"] else None,
            "assignedAt": r["assigned_at"].isoformat(), "completedAt": r["completed_at"].isoformat() if r["completed_at"] else None,
            "expiresAt": r["expires_at"].isoformat() if r["expires_at"] else None
        } for r in rows],
        "events": [{
            "assignmentId": r["assignment_id"], "type": r["event_type"], "actor": r["actor_user_id"],
            "detail": r["detail"], "at": r["created_at"].isoformat()
        } for r in events]
    })


@app.route("/api/hr/training/reminders", methods=["GET"])
def hr_training_reminders():
    user = require()
    try:
        days = int(request.args.get("days", "7"))
    except ValueError:
        raise ApiError("Reminder days must be a number.")
    if not 0 <= days <= 60:
        raise ApiError("Reminder days must be between 0 and 60.")
    with db() as conn:
        cur = conn.cursor()
        if user["role"] in {"admin", "hr"}:
            company = _company_for_user(cur, user, request.args.get("companyId"))
            where = "a.company_id=%s"
            params = [company["id"]]
        else:
            _employee(cur, user["id"])
            where = "a.employee_user_id=%s"
            params = [user["id"]]
        today = now_ist().date()
        rows = cur.execute(
            "SELECT a.id FROM hr_training_assignments a WHERE " + where +
            " AND ((a.status IN ('ASSIGNED','IN_PROGRESS') AND a.due_date<=%s) "
            "OR (a.status='COMPLETED' AND a.expires_at<=%s)) "
            "ORDER BY a.due_date NULLS LAST,a.assigned_at DESC LIMIT 500",
            params + [today + timedelta(days=days), now_ist() + timedelta(days=days)]
        ).fetchall()
        reminders = [_assignment_output(_assignment_row(cur, r["id"])) for r in rows]
    return jsonify({"reminders": reminders, "windowDays": days})


@app.route("/api/hr/training/competencies", methods=["GET"])
def hr_training_competencies_get():
    user = require()
    if user["role"] not in {"admin", "hr", "manager", "qa"}:
        raise ApiError("Not permitted to view practical competency approvals.", 403)
    with db() as conn:
        cur = conn.cursor()
        q = (
            "SELECT x.*,a.course_id,c.title AS course_title,e.employee_no,e.full_name,e.department,e.reports_to_user_id "
            "FROM hr_training_competencies x JOIN hr_training_assignments a ON a.id=x.assignment_id "
            "JOIN hr_training_courses c ON c.id=a.course_id "
            "JOIN hr_employees e ON e.user_id=x.employee_user_id "
            "WHERE x.status IN ('PENDING_DEPARTMENT','PENDING_QA','REJECTED','APPROVED')"
        )
        params = []
        if user["role"] in {"admin", "hr"}:
            company = _company_for_user(cur, user, request.args.get("companyId"))
            q += " AND e.company_id=%s"
            params.append(company["id"])
        elif user["role"] == "manager":
            manager, managed = _manager_department_scope(cur, user)
            q += (
                " AND e.company_id=%s AND "
                "(e.reports_to_user_id=%s OR lower(coalesce(e.department,'')) = ANY(%s))"
            )
            params.extend([manager["company_id"], user["id"], sorted(managed)])
        elif user["role"] == "qa":
            emp = _employee(cur, user["id"])
            q += " AND e.company_id=%s"
            params.append(emp["company_id"])
        q += " ORDER BY x.requested_at DESC LIMIT 500"
        rows = cur.execute(q, params).fetchall()
    return jsonify({"competencies": [{
        "id": r["id"], "assignmentId": r["assignment_id"], "employeeUserId": r["employee_user_id"],
        "employeeNo": r["employee_no"], "employeeName": r["full_name"], "department": r["department"],
        "courseId": r["course_id"], "courseTitle": r["course_title"], "status": r["status"],
        "evidence": r["evidence"], "departmentReviewer": r["department_reviewer"],
        "departmentDecision": r["department_decision"], "departmentRemarks": r["department_remarks"],
        "qaReviewer": r["qa_reviewer"], "qaDecision": r["qa_decision"], "qaRemarks": r["qa_remarks"],
        "requestedAt": r["requested_at"].isoformat()
    } for r in rows]})


@app.route("/api/hr/training/assignments/<int:assignment_id>/competency", methods=["POST"])
def hr_training_competency_request(assignment_id):
    user = require()
    body = request.get_json(silent=True) or {}
    evidence = _json_dict(body.get("evidence"), "Evidence")
    with db() as conn:
        cur = conn.cursor()
        assignment = _assignment_row(cur, assignment_id)
        if assignment["employee_user_id"] != user["id"]:
            raise ApiError("Only the assigned employee can request practical competency approval.", 403)
        if assignment["status"] != "COMPLETED":
            raise ApiError("Complete the training and self-assessment before requesting practical approval.", 409)
        if not assignment["requires_competency"]:
            raise ApiError("This course does not require practical competency approval.")
        cur.execute(
            "INSERT INTO hr_training_competencies(assignment_id,employee_user_id,evidence,requested_by) "
            "VALUES (%s,%s,%s::jsonb,%s) ON CONFLICT (assignment_id) DO NOTHING RETURNING id",
            (assignment_id, user["id"], json.dumps(evidence), user["id"])
        )
        row = cur.fetchone()
        if not row:
            cur.execute("SELECT id,status FROM hr_training_competencies WHERE assignment_id=%s", (assignment_id,))
            existing = cur.fetchone()
            raise ApiError("A practical approval request already exists (%s)." % existing["status"], 409)
        competency_id = row["id"]
        _assignment_event(cur, assignment_id, "COMPETENCY_REQUESTED", user["id"], {
            "competencyId": competency_id
        })
        audit(cur, "HR TRAINING COMPETENCY REQUESTED", "Assignment %s / competency %s" %
              (assignment_id, competency_id))
    return jsonify({"ok": True, "competencyId": competency_id, "status": "PENDING_DEPARTMENT"}), 201


@app.route("/api/hr/training/competencies/<int:competency_id>/department-review", methods=["POST"])
def hr_training_competency_department_review(competency_id):
    user = require({"manager"})
    body = request.get_json(silent=True) or {}
    decision = _enum(body.get("decision"), {"APPROVE", "REJECT"}, "department decision")
    remarks = _text(body.get("remarks"), "Remarks", 1000, required=False)
    with db() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT x.id,x.status,x.employee_user_id,a.id AS assignment_id,a.company_id,e.department,e.reports_to_user_id "
            "FROM hr_training_competencies x JOIN hr_training_assignments a ON a.id=x.assignment_id "
            "JOIN hr_employees e ON e.user_id=x.employee_user_id WHERE x.id=%s FOR UPDATE OF x",
            (competency_id,)
        )
        review = cur.fetchone()
        if not review:
            raise ApiError("Competency request not found.", 404)
        if review["status"] != "PENDING_DEPARTMENT":
            raise ApiError("This competency is not awaiting Department approval.", 409)
        if review["employee_user_id"] == user["id"]:
            raise ApiError("You cannot approve your own practical competency.", 403)
        _, managed = _manager_department_scope(cur, user, review["company_id"])
        dept = (review["department"] or "").strip().casefold()
        allowed = review["reports_to_user_id"] == user["id"] or (dept and dept in managed)
        if not allowed:
            raise ApiError("Only the authorised Department Head/Manager can review this competency.", 403)
        status = "PENDING_QA" if decision == "APPROVE" else "REJECTED"
        cur.execute(
            "UPDATE hr_training_competencies SET status=%s,department_reviewer=%s,department_decision=%s,"
            "department_remarks=%s,department_reviewed_at=now(),completed_at=CASE WHEN %s='REJECT' THEN now() ELSE completed_at END "
            "WHERE id=%s",
            (status, user["id"], decision, remarks, decision, competency_id)
        )
        _assignment_event(cur, review["assignment_id"], "DEPARTMENT_" + decision, user["id"], {
            "competencyId": competency_id, "remarks": remarks, "nextStatus": status
        })
        audit(cur, "HR TRAINING DEPARTMENT " + decision, "Competency %s" % competency_id)
    return jsonify({"ok": True, "status": status})


@app.route("/api/hr/training/competencies/<int:competency_id>/qa-review", methods=["POST"])
def hr_training_competency_qa_review(competency_id):
    user = require({"qa"})
    body = request.get_json(silent=True) or {}
    decision = _enum(body.get("decision"), {"APPROVE", "REJECT"}, "QA decision")
    remarks = _text(body.get("remarks"), "Remarks", 1000, required=False)
    with db() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT x.id,x.status,x.employee_user_id,x.department_reviewer,a.id AS assignment_id,a.company_id "
            "FROM hr_training_competencies x JOIN hr_training_assignments a ON a.id=x.assignment_id WHERE x.id=%s FOR UPDATE OF x",
            (competency_id,)
        )
        review = cur.fetchone()
        if not review:
            raise ApiError("Competency request not found.", 404)
        if review["status"] != "PENDING_QA":
            raise ApiError("This competency is not awaiting QA approval.", 409)
        if review["employee_user_id"] == user["id"] or review["department_reviewer"] == user["id"]:
            raise ApiError("QA approval must be completed by a different person.", 403)
        _employee(cur, user["id"], review["company_id"])
        status = "APPROVED" if decision == "APPROVE" else "REJECTED"
        cur.execute(
            "UPDATE hr_training_competencies SET status=%s,qa_reviewer=%s,qa_decision=%s,"
            "qa_remarks=%s,qa_reviewed_at=now(),completed_at=now() WHERE id=%s",
            (status, user["id"], decision, remarks, competency_id)
        )
        _assignment_event(cur, review["assignment_id"], "QA_" + decision, user["id"], {
            "competencyId": competency_id, "remarks": remarks, "nextStatus": status
        })
        audit(cur, "HR TRAINING QA " + decision, "Competency %s" % competency_id)
    return jsonify({"ok": True, "status": status})


@app.route("/api/hr/training/induction-programs", methods=["GET"])
def hr_training_induction_get():
    user = require({"admin", "hr"})
    with db() as conn:
        cur = conn.cursor()
        company = _company_for_user(cur, user, request.args.get("companyId"))
        rows = cur.execute(
            "SELECT p.*,c.code AS course_code,c.title AS course_title FROM hr_training_induction_programs p "
            "JOIN hr_training_courses c ON c.id=p.course_id WHERE p.company_id=%s ORDER BY p.created_at DESC",
            (company["id"],)
        ).fetchall()
    return jsonify({"programs": [{
        "id": r["id"], "companyId": r["company_id"], "courseId": r["course_id"],
        "courseVersion": r["course_version"], "courseCode": r["course_code"], "courseTitle": r["course_title"],
        "title": r["title"], "durationDays": r["duration_days"], "daySchedule": r["day_schedule"],
        "assessmentSettings": r["assessment_settings"], "active": r["active"]
    } for r in rows]})


@app.route("/api/hr/training/induction-programs", methods=["POST"])
def hr_training_induction_create():
    user = require({"admin", "hr"})
    body = request.get_json(silent=True) or {}
    title = _text(body.get("title"), "Induction programme title", 180)
    try:
        duration = int(body.get("durationDays"))
    except (TypeError, ValueError):
        raise ApiError("Induction duration must be a whole number of days.")
    if not 1 <= duration <= 90:
        raise ApiError("Induction duration must be between 1 and 90 days.")
    schedule = _json_list(body.get("daySchedule"), "Day-wise schedule")
    if not schedule or len(schedule) > duration:
        raise ApiError("Provide a day-wise schedule within the configured programme duration.")
    normalized_schedule = []
    seen_days = set()
    scheduled_material_ids = set()
    for item in schedule:
        item = _json_dict(item, "Schedule day")
        try:
            day_no = int(item.get("day"))
        except (TypeError, ValueError):
            raise ApiError("Each schedule item must contain a day number.")
        if not 1 <= day_no <= duration or day_no in seen_days:
            raise ApiError("Schedule day numbers must be unique and within the programme duration.")
        seen_days.add(day_no)
        day_title = _text(item.get("title"), "Schedule title", 180)
        description = _text(item.get("description"), "Day description", 2000, required=False)
        topics = _json_list(item.get("topics"), "Day topics", default=[])
        if len(topics) > 30:
            raise ApiError("Each induction day may contain no more than 30 topics.")
        clean_topics = [_text(topic, "Topic", 200) for topic in topics]
        raw_material_ids = _json_list(item.get("materialIds"), "Day material IDs", default=[])
        if len(raw_material_ids) > 50:
            raise ApiError("Each induction day may reference no more than 50 materials.")
        day_material_ids = []
        for raw_id in raw_material_ids:
            try:
                material_id = int(raw_id)
            except (TypeError, ValueError):
                raise ApiError("Day material IDs must be valid positive integers.")
            if material_id <= 0 or material_id in day_material_ids:
                raise ApiError("Day material IDs must be positive and unique within each day.")
            day_material_ids.append(material_id)
            scheduled_material_ids.add(material_id)
        normalized_schedule.append({
            "day": day_no,
            "title": day_title,
            "description": description,
            "topics": clean_topics,
            "materialIds": day_material_ids
        })
    normalized_schedule.sort(key=lambda item: item["day"])
    assessment_settings = _json_dict(body.get("assessmentSettings"), "Assessment settings")
    unknown_settings = set(assessment_settings) - {"requiresAssessment", "passMark"}
    if unknown_settings:
        raise ApiError("Unsupported induction assessment setting: %s." % sorted(unknown_settings)[0])
    with db() as conn:
        cur = conn.cursor()
        company = _company_for_user(cur, user, body.get("companyId"))
        course = _course(cur, body.get("courseId"), company["id"])
        if course["category"] != "Induction" or course["status"] != "PUBLISHED":
            raise ApiError("Select a published Induction category course.")
        configured_assessment = assessment_settings.get("requiresAssessment", course["requires_assessment"])
        if not isinstance(configured_assessment, bool):
            raise ApiError("Assessment setting 'requiresAssessment' must be true or false.")
        if configured_assessment != course["requires_assessment"]:
            raise ApiError("Programme assessment settings must match the published course assessment policy.")
        try:
            configured_pass_mark = float(assessment_settings.get("passMark", course["pass_mark"]))
        except (TypeError, ValueError):
            raise ApiError("Programme pass mark must be a number between 0 and 100.")
        if not 0 <= configured_pass_mark <= 100:
            raise ApiError("Programme pass mark must be between 0 and 100.")
        if configured_pass_mark != float(course["pass_mark"]):
            raise ApiError("Programme pass mark must match the published course assessment policy.")
        if scheduled_material_ids:
            valid_materials = cur.execute(
                "SELECT id FROM hr_training_materials WHERE course_id=%s AND course_version=%s "
                "AND active=TRUE AND id = ANY(%s)",
                (course["id"], course["version_no"], list(scheduled_material_ids))
            ).fetchall()
            if {row["id"] for row in valid_materials} != scheduled_material_ids:
                raise ApiError("Every day-wise material must be active and belong to the selected published course version.")
        active_value = body.get("active", False)
        if not isinstance(active_value, bool):
            raise ApiError("Induction programme active setting must be true or false.")
        active = active_value
        normalized_assessment_settings = {
            "requiresAssessment": configured_assessment,
            "passMark": configured_pass_mark
        }
        if active:
            cur.execute("UPDATE hr_training_induction_programs SET active=FALSE WHERE company_id=%s", (company["id"],))
        cur.execute(
            "INSERT INTO hr_training_induction_programs(company_id,course_id,course_version,title,duration_days,"
            "day_schedule,assessment_settings,active,created_by) VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s) RETURNING id",
            (company["id"], course["id"], course["version_no"], title, duration, json.dumps(normalized_schedule),
             json.dumps(normalized_assessment_settings), active, user["id"])
        )
        program_id = cur.fetchone()["id"]
        audit(cur, "HR COMMON INDUCTION PROGRAM CREATED", "%s / programme %s / %s days" %
              (title, program_id, duration))
    return jsonify({"ok": True, "programId": program_id, "active": active}), 201


@app.route("/api/hr/training/induction-programs/<int:program_id>/activate", methods=["POST"])
def hr_training_induction_activate(program_id):
    user = require({"admin", "hr"})
    with db() as conn:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT company_id,title FROM hr_training_induction_programs WHERE id=%s FOR UPDATE",
            (program_id,)
        ).fetchone()
        if not row:
            raise ApiError("Induction programme not found.", 404)
        _company_for_user(cur, user, row["company_id"])
        cur.execute("UPDATE hr_training_induction_programs SET active=FALSE WHERE company_id=%s", (row["company_id"],))
        cur.execute(
            "UPDATE hr_training_induction_programs SET active=TRUE,updated_at=now() WHERE id=%s",
            (program_id,)
        )
        audit(cur, "HR COMMON INDUCTION PROGRAM ACTIVATED", "%s / programme %s" % (row["title"], program_id))
    return jsonify({"ok": True, "active": True})


@app.route("/api/hr/training/induction-programs/<int:program_id>/enrol-new-joiners", methods=["POST"])
def hr_training_induction_enrol_new_joiners(program_id):
    user = require({"admin", "hr"})
    body = request.get_json(silent=True) or {}
    since = _date(body.get("joiningDateFrom"), "Joining date from") or (now_ist().date() - timedelta(days=30))
    until = _date(body.get("joiningDateTo"), "Joining date to") or now_ist().date()
    if until < since:
        raise ApiError("Joining date range is invalid.")
    with db() as conn:
        cur = conn.cursor()
        program = cur.execute(
            "SELECT company_id FROM hr_training_induction_programs WHERE id=%s AND active=TRUE",
            (program_id,)
        ).fetchone()
        if not program:
            raise ApiError("Activate this induction programme before enrolling new joiners.", 409)
        _company_for_user(cur, user, program["company_id"])
        employees = cur.execute(
            "SELECT user_id,joining_date FROM hr_employees WHERE company_id=%s AND employment_status='Active' "
            "AND joining_date BETWEEN %s AND %s ORDER BY joining_date,user_id LIMIT 1000",
            (program["company_id"], since, until)
        ).fetchall()
        created = []
        for employee in employees:
            assignment_id = assign_default_induction(
                cur, employee["user_id"], program["company_id"], employee["joining_date"], user["id"], program_id
            )
            if assignment_id:
                created.append(assignment_id)
        audit(cur, "HR INDUCTION NEW JOINERS ENROLLED", "Programme %s / %s assignments" % (program_id, len(created)))
    return jsonify({"ok": True, "created": created, "count": len(created)}), 201


@app.route("/api/hr/training/reports", methods=["GET"])
def hr_training_reports():
    user = require({"admin", "hr", "manager"})
    with db() as conn:
        cur = conn.cursor()
        if user["role"] in {"admin", "hr"}:
            company = _company_for_user(cur, user, request.args.get("companyId"))
            company_id = company["id"]
            rows = cur.execute(
                "SELECT c.id,c.code,c.title,c.category,count(a.id) AS assigned,"
                "count(a.id) FILTER (WHERE a.status='COMPLETED') AS completed,"
                "count(a.id) FILTER (WHERE a.status='FAILED') AS failed,"
                "count(a.id) FILTER (WHERE a.status IN ('ASSIGNED','IN_PROGRESS') AND a.due_date<%s) AS overdue "
                "FROM hr_training_courses c LEFT JOIN hr_training_assignments a ON a.course_id=c.id "
                "WHERE c.company_id=%s GROUP BY c.id,c.code,c.title,c.category ORDER BY c.title",
                (now_ist().date(), company["id"])
            ).fetchall()
        else:
            manager, managed = _manager_department_scope(cur, user)
            company_id = manager["company_id"]
            rows = cur.execute(
                "WITH manager_employees AS ("
                "SELECT user_id FROM hr_employees WHERE company_id=%s AND employment_status='Active' "
                "AND (reports_to_user_id=%s OR lower(coalesce(department,'')) = ANY(%s))"
                ") "
                "SELECT c.id,c.code,c.title,c.category,count(a.id) AS assigned,"
                "count(a.id) FILTER (WHERE a.status='COMPLETED') AS completed,"
                "count(a.id) FILTER (WHERE a.status='FAILED') AS failed,"
                "count(a.id) FILTER (WHERE a.status IN ('ASSIGNED','IN_PROGRESS') AND a.due_date<%s) AS overdue "
                "FROM hr_training_courses c "
                "LEFT JOIN hr_training_assignments a ON a.course_id=c.id "
                "AND a.employee_user_id IN (SELECT user_id FROM manager_employees) "
                "WHERE c.company_id=%s AND (c.created_by=%s OR EXISTS ("
                "SELECT 1 FROM hr_training_assignments visible "
                "WHERE visible.course_id=c.id "
                "AND visible.employee_user_id IN (SELECT user_id FROM manager_employees)"
                ")) "
                "GROUP BY c.id,c.code,c.title,c.category ORDER BY c.title",
                (company_id, user["id"], sorted(managed), now_ist().date(), company_id, user["id"])
            ).fetchall()
    return jsonify({"reports": [{
        "courseId": r["id"], "code": r["code"], "title": r["title"], "category": r["category"],
        "assigned": r["assigned"], "completed": r["completed"], "failed": r["failed"], "overdue": r["overdue"]
    } for r in rows]})

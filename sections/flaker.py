# SECTION: Flaker
# VERSION: 1.0
# OWNS: Flaker grades, grade-wise entries and shared batch numbers.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Flaker'
VERSION = '1.0'

import json
import re
from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ApiError,
    IST,
    PROD,
    audit,
    check_area,
    db,
    get_setting,
    now_ist,
    num,
    parse_ts,
    require,
    shift_of,
    to_num)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'areas': ['_name', '_past', 'month_codes', 'norm_comps', 'op_name'],
}

def default_flaker_comps(cur):
    try:
        v = json.loads(get_setting(cur, "flakerComps", "[]") or "[]")
    except ValueError:
        v = []
    return v if isinstance(v, list) else []

def flk_batch_no(cur, grade, at):
    """suffix/yy/monthcode/0dd – the production day runs 07:00 to 07:00 next day. Grades may share a suffix (and so a batch number)."""
    day = (at.astimezone(IST) - timedelta(hours=7)).date()
    code = month_codes(cur).get(str(day.month))
    if not code:
        raise ApiError("Admin has not set the Flaker month code for %s. Set it in Settings → Flaker." % day.strftime("%B"))
    return "%s/%s/%s/%03d" % (grade["suffix"], day.strftime("%y"), code, day.day)

def grade_out(r):
    return {"name": r["name"], "suffix": r["suffix"], "kgBag": num(r["kg_bag"]), "sampleHours": num(r["sample_hours"]) if r["sample_hours"] is not None else None,
            "camphorPurityTarget": num(r["camphor_purity_target"]) if r.get("camphor_purity_target") is not None else None, "active": r["active"]}

def flaker_totals(cur, batch_nos):
    """Totals per batch number AND grade (grades can share one batch number). Key: 'batch|grade'."""
    cur.execute("SELECT batch_no, grade, count(*) AS n, sum(bags) AS bags, sum(kg) AS kg FROM flaker_entries WHERE batch_no = ANY(%s) GROUP BY batch_no, grade", (batch_nos,))
    return {"%s|%s" % (r["batch_no"], r["grade"]): {"entries": r["n"], "bags": int(r["bags"]), "kg": num(r["kg"])} for r in cur.fetchall()}

@app.route("/api/area/grades", methods=["POST"])
def area_grade_save():
    """Admin: Flaker grades (name, batch suffix, kg per bag, sample reminder hours, own component list). Grades may share a suffix."""
    require({"admin"})
    b = request.get_json() or {}
    name = _name(b.get("name"), "Grade name", 30)
    suffix = str(b.get("suffix") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9]{1,6}", suffix):
        raise ApiError("Batch suffix: 1–6 letters or digits.")
    kg = to_num(b.get("kgBag"), "Kg per bag", allow_null=True)
    if not kg or kg <= 0:
        raise ApiError("Enter the kg per bag (more than 0).")
    sh = to_num(b.get("sampleHours"), "Sample frequency", allow_null=True, minimum=0)
    sh = sh or None
    comps = norm_comps(b.get("comps")) if "comps" in b else None
    target = to_num(b.get("camphorPurityTarget"), "Camphor Purity target", allow_null=True, minimum=0)
    if target is not None and target > 100:
        raise ApiError("Camphor Purity target must be between 0 and 100%.")
    active = bool(b.get("active", True))
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT comps FROM flaker_grades WHERE name=%s", (name,))
        old_grade = cur.fetchone()
        new = old_grade is None
        if comps is None:
            comps = (old_grade["comps"] or []) if old_grade else []
        cur.execute("INSERT INTO flaker_grades (name,suffix,kg_bag,sample_hours,comps,camphor_purity_target,active) VALUES (%s,%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT (name) DO UPDATE SET suffix=EXCLUDED.suffix, kg_bag=EXCLUDED.kg_bag, sample_hours=EXCLUDED.sample_hours, "
                    "comps=EXCLUDED.comps, camphor_purity_target=EXCLUDED.camphor_purity_target, active=EXCLUDED.active",
                    (name, suffix, kg, sh, json.dumps(comps), target, active))
        audit(cur, "FLAKER GRADE ADDED" if new else "FLAKER GRADE UPDATED",
              "%s · suffix %s · %g kg/bag · sample every %s h · %s · %d component(s)" % (name, suffix, kg, ("%g" % sh) if sh else "no reminder", "active" if active else "DISABLED", len(comps)))
    return jsonify({"ok": True})

@app.route("/api/area/flaker/entries", methods=["POST"])
def flaker_entry():
    u = require(PROD)
    check_area(u, "Flaker")
    b = request.get_json() or {}
    at = parse_ts(b.get("at")) or now_ist()
    _past(at)
    try:
        f, t = int(b.get("bagFrom")), int(b.get("bagTo"))
    except (TypeError, ValueError):
        raise ApiError("Enter bag FROM and bag TO as whole numbers.")
    if f < 0 or t < 0:
        raise ApiError("Bag numbers cannot be negative.")
    if t < f:
        raise ApiError("Bag TO cannot be less than bag FROM.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM flaker_grades WHERE name=%s", (str(b.get("grade") or ""),))
        gr = cur.fetchone()
        if not gr:
            raise ApiError("Select a grade.")
        if not gr["active"]:
            raise ApiError("Grade %s is disabled by Admin." % gr["name"])
        bno = flk_batch_no(cur, gr, at)
        bags = t - f + 1
        kg = round(bags * float(gr["kg_bag"]), 3)
        cur.execute("INSERT INTO flaker_entries (batch_no,grade,at,bag_from,bag_to,bags,kg,note,by_user,operator,shift) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (bno, gr["name"], at, f, t, bags, kg, str(b.get("note") or "").strip()[:500], u["id"], op_name(cur, u["id"]), shift_of(at)))
        tot = flaker_totals(cur, [bno])["%s|%s" % (bno, gr["name"])]
        audit(cur, "FLAKER ENTRY", "%s %s: bags %d–%d = %d bags · %g kg (grade total for the batch %d bags · %g kg)" % (gr["name"], bno, f, t, bags, kg, tot["bags"], tot["kg"]))
    return jsonify({"ok": True, "batchNo": bno, "bags": bags, "kg": kg, "total": tot})

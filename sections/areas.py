# SECTION: Column and Flaker (shared)
# VERSION: 1.0
# OWNS: Shared Column/Flaker data: area data, settings, sample sending, snapshots, area report, overlap list, area alerts.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Column and Flaker (shared)'
VERSION = '1.5'

import json
import re
from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ApiError,
    IST,
    PROD,
    QCOP,
    _limit,
    audit,
    auto_close,
    check_area,
    db,
    get_setting,
    now_ist,
    num,
    out_iso,
    out_local,
    parse_ts,
    raise_alert,
    require,
    set_setting,
    shift_of,
    to_num)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'e1': ['ui_settings'],
    'column': ['_active_col_batch', 'col_batch_out', 'col_out', 'col_params', 'col_reading_out'],
    'flaker': ['default_flaker_comps', 'flaker_totals', 'flk_batch_no', 'grade_out'],
    'qc': ['sample_out', 'snapshot_area_spec', 'hist'],
    'masterlists': ['names_ok'],
}

def month_codes(cur):
    try:
        d = json.loads(get_setting(cur, "flakerMonthCodes", "{}") or "{}")
    except ValueError:
        d = {}
    return {str(k): str(v) for k, v in d.items() if str(k).isdigit() and 1 <= int(k) <= 12 and str(v).strip()}

def norm_comps(raw, what="Component"):
    """[{n, min, max}] from the Admin page. Names are unique, no commas; limits optional (empty = no limit)."""
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise ApiError("Component list is not valid.")
    out, seen = [], set()
    for it in raw:
        n = str((it or {}).get("n") or "").strip()
        if not n:
            continue
        if len(n) > 40 or "," in n:
            raise ApiError("%s name must be up to 40 characters and without commas." % what)
        if n.lower() in seen:
            raise ApiError("%s '%s' is repeated." % (what, n))
        seen.add(n.lower())
        lo = to_num(it.get("min"), n + " minimum", allow_null=True, minimum=0)
        hi = to_num(it.get("max"), n + " maximum", allow_null=True, minimum=0)
        if (lo is not None and lo > 100) or (hi is not None and hi > 100):
            raise ApiError("%s limits cannot be more than 100." % n)
        if lo is not None and hi is not None and lo > hi:
            raise ApiError("%s: minimum is above maximum." % n)
        out.append({"n": n, "min": lo, "max": hi})
    if out:
        with db() as conn:
            names_ok(conn.cursor(), "qc", [c["n"] for c in out], "QC component")
    return out

def area_comps(cur, area, equip):
    if area == "Column":
        cur.execute("SELECT comps FROM col_equipment WHERE name=%s", (equip,))
        r = cur.fetchone()
        if not r:
            raise ApiError("Column %s not found." % equip, 404)
        lst = r["comps"] or []
    else:
        cur.execute("SELECT comps, camphor_purity_target FROM flaker_grades WHERE name=%s AND active", (equip,))
        r = cur.fetchone()
        if not r:
            raise ApiError("Active Flaker grade %s not found." % equip)
        # Grade-specific limits override the common list. Older grades without
        # their own list use the Admin default, then the shared QC master.
        lst = list(r["comps"] or [])
        if not lst:
            lst = default_flaker_comps(cur)
        if not lst:
            cur.execute("SELECT name, lo, hi FROM master_items WHERE kind='qc' AND active ORDER BY lower(name)")
            lst = [{"n": x["name"], "min": num(x["lo"]), "max": num(x["hi"])} for x in cur.fetchall()]
        if r["camphor_purity_target"] is not None:
            cam = next((x for x in lst if "camphor" in x["n"].lower()), None)
            if not cam:
                raise ApiError("Add a Camphor component to the Flaker grade or Admin default component list before setting a Flaker purity target.")
            cam["min"] = float(r["camphor_purity_target"])
            cam["required"] = True
    if not lst:
        raise ApiError("Admin has not defined the analysis components for %s %s yet." % (area, equip))
    return [c["n"] for c in lst], {c["n"]: {"min": c.get("min"), "max": c.get("max"), "required": bool(c.get("required"))} for c in lst}

def shift_start(now):
    now = now.astimezone(IST)
    h = now.hour
    base = now.replace(minute=0, second=0, microsecond=0)
    if h >= 23:
        return base.replace(hour=23)
    if h >= 15:
        return base.replace(hour=15)
    if h >= 7:
        return base.replace(hour=7)
    return (base - timedelta(days=1)).replace(hour=23)

def op_name(cur, uid):
    """Operator name shown on records = the logged-in user's full name (profile), else the User ID."""
    cur.execute("SELECT emp_name FROM app_users WHERE id=%s", (uid,))
    r = cur.fetchone()
    return ((r and r["emp_name"]) or "").strip() or uid

def area_samples(cur, area):
    cur.execute("SELECT * FROM samples WHERE area=%s AND (status IN ('Sent','Received','Pending Approval','Rejected') OR id IN "
                "(SELECT id FROM samples WHERE area=%s ORDER BY id DESC LIMIT 100)) ORDER BY id", (area, area))
    return [sample_out(r) for r in cur.fetchall()]

def _off():
    try:
        return max(0, int(request.args.get("offset", 0)))
    except ValueError:
        raise ApiError("Invalid paging.")

@app.route("/api/area/data")
def area_data():
    u = require(PROD | QCOP)
    area = request.args.get("area") or ""
    check_area(u, area)
    now = now_ist()
    off, lim = _off(), _limit()
    with db() as conn:
        cur = conn.cursor()
        out = {"area": area, "serverNow": out_iso(now), "shift": shift_of(now), "samples": area_samples(cur, area), "operatorName": op_name(cur, u["id"])}
        if area == "Column":
            cur.execute("SELECT * FROM col_equipment ORDER BY name")
            cols = [col_out(r, cur) for r in cur.fetchall()]
            for c in cols:
                cur.execute("SELECT * FROM col_batches WHERE equip=%s AND status='Running'", (c["name"],))
                ab = cur.fetchone()
                c["active_batch"] = col_batch_out(ab) if ab else None
                cur.execute("SELECT * FROM col_readings WHERE equip=%s ORDER BY at DESC, id DESC LIMIT 1", (c["name"],))
                lr = cur.fetchone()
                c["last"] = col_reading_out(lr) if lr else None
                if ab and c["last"] and c["last"]["batch"] != ab["batch_no"]:
                    c["last"] = None
            out["columns"] = cols
            cur.execute("SELECT * FROM col_readings ORDER BY at DESC, id DESC OFFSET %s LIMIT %s", (off, lim + 1))
            rows = cur.fetchall()
            out["readings"] = [col_reading_out(r) for r in rows[:lim]]
            out["readingsMore"] = len(rows) > lim
            boff = max(0, int(request.args.get("bOffset", 0) or 0))
            cur.execute("SELECT * FROM col_batches ORDER BY start_at DESC, id DESC OFFSET %s LIMIT %s", (boff, lim + 1))
            rows = cur.fetchall()
            out["batches"] = [col_batch_out(r) for r in rows[:lim]]
            out["batchesMore"] = len(rows) > lim
        else:
            cur.execute("SELECT * FROM flaker_grades ORDER BY name")
            gr = cur.fetchall()
            out["grades"] = [grade_out(r) for r in gr]
            out["monthCodes"] = month_codes(cur)
            cur.execute("SELECT name, lo, hi FROM master_items WHERE kind='qc' AND active ORDER BY lower(name)")
            out["defComps"] = [{"n": r["name"], "min": num(r["lo"]), "max": num(r["hi"])} for r in cur.fetchall()]
            cur.execute("SELECT * FROM flaker_entries ORDER BY at DESC, id DESC OFFSET %s LIMIT %s", (off, lim + 1))
            more = cur.fetchall()
            ents = more[:lim]
            out["entriesMore"] = len(more) > lim
            out["totals"] = flaker_totals(cur, list({e["batch_no"] for e in ents}))
            out["entries"] = [{"id": e["id"], "batch": e["batch_no"], "grade": e["grade"], "at": out_local(e["at"]), "bagFrom": e["bag_from"],
                               "bagTo": e["bag_to"], "bags": e["bags"], "kg": num(e["kg"]), "note": e["note"], "by": e["operator"] or e["by_user"],
                               "shift": e["shift"]} for e in ents]
            cur.execute("SELECT bag_to FROM flaker_entries ORDER BY at DESC, id DESC LIMIT 1")
            lt = cur.fetchone()
            out["nextFrom"] = (lt["bag_to"] + 1) if lt else 1
            out["monthName"] = (now - timedelta(hours=7)).strftime("%B")
            out["prodDay"] = (now - timedelta(hours=7)).strftime("%d/%m/%Y")
            batches = {}
            for r in gr:
                if r["active"]:
                    try:
                        batches[r["name"]] = flk_batch_no(cur, r, now)
                    except ApiError:
                        batches[r["name"]] = ""
            out["batchNow"] = batches
    return jsonify(out)

def _name(raw, what, n=40):
    v = str(raw or "").strip()
    if not v or len(v) > n:
        raise ApiError("%s: enter 1–%d characters." % (what, n))
    return v

@app.route("/api/area/settings", methods=["POST"])
def area_settings_save():
    """Admin: Flaker month codes (one per month) and the default component list used by grades without their own."""
    require({"admin"})
    b = request.get_json() or {}
    codes = {}
    for k, v in (b.get("monthCodes") or {}).items():
        v = str(v or "").strip()
        if not str(k).isdigit() or not 1 <= int(k) <= 12:
            raise ApiError("Month must be 1–12.")
        if v:
            if not re.fullmatch(r"[A-Za-z0-9]{1,3}", v):
                raise ApiError("Month code: 1–3 letters or digits.")
            codes[str(int(k))] = v
    comps = norm_comps(b.get("defComps"))
    with db() as conn:
        cur = conn.cursor()
        set_setting(cur, "flakerMonthCodes", json.dumps(codes))
        set_setting(cur, "flakerComps", json.dumps(comps))
        audit(cur, "FLAKER SETTINGS", "month codes: %s · default components: %s" %
              (", ".join("%s=%s" % (m, codes[m]) for m in sorted(codes, key=int)) or "none", ", ".join(c["n"] for c in comps) or "none"))
    return jsonify({"ok": True})

def _past(at):
    if at > now_ist() + timedelta(minutes=1):
        raise ApiError("Time cannot be in the future.")

@app.route("/api/area/samples", methods=["POST"])
def area_send_sample():
    u = require(PROD)
    b = request.get_json() or {}
    area = b.get("area") or ""
    check_area(u, area)
    sent = parse_ts(b.get("sentAt")) or now_ist()
    _past(sent)
    rmk = str(b.get("remark") or "").strip()[:500]
    equip = str(b.get("equip") or "")
    sample_type = str(b.get("sampleType") or "").strip()
    if area == "Column":
        if sample_type not in ("Top", "Feed", "Reflux", "Bottom"):
            raise ApiError("Select a Column sample type: Top, Feed, Reflux or Bottom.")
    else:
        if not sample_type:
            raise ApiError("Enter the Flaker sample type (for example, Feed).")
        if len(sample_type) > 80:
            raise ApiError("Sample type is too long.")
    product = ""
    process_name = str(b.get("process") or "").strip()
    if area == "Column":
        process_name = process_name or "Recovery"
        if process_name != "Recovery":
            raise ApiError("Select the supported Column process: Recovery.")
    with db() as conn:
        cur = conn.cursor()
        if area == "Column":
            cur.execute("SELECT active FROM col_equipment WHERE name=%s", (equip,))
            r = cur.fetchone()
            if not r:
                raise ApiError("Select a column.")
            if not r["active"]:
                raise ApiError("Column %s is disabled by Admin." % equip)
            ab = _active_col_batch(cur, equip)
            if not ab:
                raise ApiError("Start a batch on column %s before sending a sample." % equip)
            if sent < ab["start_at"]:
                raise ApiError("Sample time is before the batch start.")
            bno = ab["batch_no"]
            product = ab.get("product") or ""
        else:
            cur.execute("SELECT * FROM flaker_grades WHERE name=%s", (equip,))
            r = cur.fetchone()
            if not r:
                raise ApiError("Select a grade.")
            if not r["active"]:
                raise ApiError("Grade %s is disabled by Admin." % equip)
            bno = flk_batch_no(cur, r, sent)
            product = equip
        snap = snapshot_area_spec(cur, area, equip)
        cur.execute("INSERT INTO samples (batch_no,sample_type,sent_at,sent_by,status,sent_remark,area,equip,operator,spec_snapshot,sample_source,product_name,sample_process) "
                    "VALUES (%s,%s,%s,%s,'Sent',%s,%s,%s,%s,%s::jsonb,%s,%s,%s) RETURNING id",
                    (bno, sample_type, sent, u["id"], rmk, area, equip, op_name(cur, u["id"]), json.dumps(snap), area, product, process_name))
        sid = cur.fetchone()["id"]
        hist(cur, sid, u["id"], "SENT", None, {"status": "Sent", "area": area, "equip": equip, "batch": bno}, rmk)
        auto_close(cur, "sample_due", bno, note="Sample sent by " + u["id"])
        audit(cur, "SAMPLE SENT", "%s %s %s: sample #%s sent to QC%s" % (area, equip, bno, sid, (" | remark: " + rmk) if rmk else ""))
    return jsonify({"ok": True, "id": sid, "batchNo": bno})

def area_snapshot(cur, area, row_remarks=None):
    """Handover snapshot. Column: running batch and the last value of every parameter. Flaker: this shift's bags and kg per grade."""
    now = now_ist()
    s0 = shift_start(now)
    rr = row_remarks or {}
    def rem(k):
        return str(rr.get(k) or "").strip()[:300]
    if area == "Column":
        rows = []
        cur.execute("SELECT * FROM col_equipment WHERE active ORDER BY name")
        for c in cur.fetchall():
            ab = _active_col_batch(cur, c["name"])
            params = col_params(cur, c["name"])
            lr = None
            if ab:
                cur.execute("SELECT * FROM col_readings WHERE equip=%s AND batch_no=%s ORDER BY at DESC, id DESC LIMIT 1", (c["name"], ab["batch_no"]))
                lr = cur.fetchone()
            vals = (lr["vals"] or {}) if lr else {}
            cur.execute("SELECT count(*) AS n FROM col_readings WHERE equip=%s AND at>=%s", (c["name"], s0))
            rn = cur.fetchone()["n"]
            cur.execute("SELECT count(*) AS n FROM samples WHERE area='Column' AND equip=%s AND sent_at>=%s", (c["name"], s0))
            sn = cur.fetchone()["n"]
            cur.execute("SELECT count(*) AS n FROM samples WHERE area='Column' AND equip=%s AND status IN ('Sent','Received','Pending Approval')", (c["name"],))
            sp = cur.fetchone()["n"]
            rows.append({"column": c["name"], "batch": ab["batch_no"] if ab else "", "product": ab["product"] if ab else (c["product"] or ""),
                         "lastAt": out_local(lr["at"]) if lr else "",
                         "params": [{"name": p["name"], "tag": p["tag"], "unit": p["unit"], "value": vals.get(str(p["id"]))} for p in params],
                         "readingsInShift": rn, "samplesInShift": sn, "samplesPending": sp, "remark": rem(c["name"])})
        return {"area": "Column", "shiftStart": out_local(s0), "columns": rows}
    cur.execute("SELECT grade, sum(bags) AS bags, sum(kg) AS kg FROM flaker_entries WHERE at>=%s GROUP BY grade ORDER BY grade", (s0,))
    got = {r["grade"]: r for r in cur.fetchall()}
    cur.execute("SELECT name FROM flaker_grades WHERE active ORDER BY name")
    names = sorted({r["name"] for r in cur.fetchall()} | set(got))
    rows = [{"grade": n, "bags": int(got[n]["bags"]) if n in got else 0, "kg": num(got[n]["kg"]) if n in got else 0.0, "remark": rem(n)} for n in names]
    cur.execute("SELECT count(*) AS n FROM samples WHERE area='Flaker' AND sent_at>=%s", (s0,))
    sn = cur.fetchone()["n"]
    cur.execute("SELECT count(*) AS n FROM samples WHERE area='Flaker' AND status IN ('Sent','Received','Pending Approval')")
    sp = cur.fetchone()["n"]
    return {"area": "Flaker", "shiftStart": out_local(s0), "grades": rows, "totalBags": sum(r["bags"] for r in rows),
            "totalKg": round(sum(r["kg"] for r in rows), 3), "samplesInShift": sn, "samplesPending": sp}

@app.route("/api/area/snapshot")
def area_snapshot_preview():
    """What the handover will contain right now (used by the Submit handover form)."""
    u = require(PROD)
    area = request.args.get("area") or ""
    check_area(u, area)
    with db() as conn:
        return jsonify(area_snapshot(conn.cursor(), area))

@app.route("/api/area/report")
def area_report():
    """Readings / entries and samples (with both remarks) of one area between two dates, for the Reports page and CSV."""
    u = require(PROD | QCOP)
    area = request.args.get("area") or ""
    check_area(u, area)
    d0 = parse_ts((request.args.get("from") or "") + "T00:00") if request.args.get("from") else None
    d1 = parse_ts((request.args.get("to") or "") + "T00:00") if request.args.get("to") else None
    d1 = d1 + timedelta(days=1) if d1 else None
    with db() as conn:
        cur = conn.cursor()
        rng = " AND at >= COALESCE(%s::timestamptz,'-infinity') AND at < COALESCE(%s::timestamptz,'infinity')"
        if area == "Column":
            cur.execute("SELECT * FROM col_readings WHERE true" + rng + " ORDER BY at, id LIMIT 5000", (d0, d1))
            rdg = cur.fetchall()
            pn = {}
            cur.execute("SELECT id, name, unit FROM col_params")
            for p in cur.fetchall():
                pn[str(p["id"])] = p["name"] + ((" (" + p["unit"] + ")") if p["unit"] else "")
            rows = [{"batch": r["batch_no"], "equip": r["equip"], "at": out_local(r["at"]), "shift": r["shift"], "by": r["operator"] or r["by_user"], "note": r["note"],
                     "values": "; ".join("%s=%g" % (pn.get(k, k), v) for k, v in (r["vals"] or {}).items()) or
                               ("temp=%s; pressure=%s" % (num(r["temp"]), num(r["pressure"])) if r["temp"] is not None else "")} for r in rdg]
        else:
            cur.execute("SELECT * FROM flaker_entries WHERE true" + rng + " ORDER BY at, id LIMIT 5000", (d0, d1))
            rows = [{"batch": r["batch_no"], "equip": r["grade"], "at": out_local(r["at"]), "bagFrom": r["bag_from"], "bagTo": r["bag_to"],
                     "bags": r["bags"], "kg": num(r["kg"]), "shift": r["shift"], "by": r["operator"] or r["by_user"], "note": r["note"]} for r in cur.fetchall()]
        cur.execute("SELECT * FROM samples WHERE area=%s AND sent_at >= COALESCE(%s::timestamptz,'-infinity') AND sent_at < COALESCE(%s::timestamptz,'infinity') "
                    "ORDER BY sent_at, id LIMIT 5000", (area, d0, d1))
        samples = [sample_out(r) for r in cur.fetchall()]
    return jsonify({"area": area, "rows": rows, "samples": samples})

@app.route("/api/overlaps")
def overlaps_list():
    """Batches that overlap another batch in the same reactor. Admin options (Master Data → Display & Alerts): minimum gap in minutes,
    include cancelled batches. Optional filters: process, from, to (start time window)."""
    require(PROD | QCOP)
    with db() as conn:
        cur = conn.cursor()
        ui = ui_settings(cur)
        gap = "%d minutes" % ui["overlapGap"]
        q = ("SELECT a.reactor, a.batch_no a_no, a.start_at a_start, a.end_at a_end, b.batch_no b_no, b.start_at b_start, b.end_at b_end, "
             "(a.overlap_remark || b.overlap_remark) AS remark FROM batches a JOIN batches b ON a.reactor=b.reactor AND a.batch_no < b.batch_no "
             "AND a.start_at < COALESCE(b.end_at,'infinity'::timestamptz) + %s::interval AND b.start_at < COALESCE(a.end_at,'infinity'::timestamptz) + %s::interval")
        p = [gap, gap]
        if not ui["overlapCancelled"]:
            q += " AND a.status<>'Cancelled' AND b.status<>'Cancelled'"
        if request.args.get("process"):
            q += " AND a.process=%s AND b.process=%s"
            p += [request.args["process"]] * 2
        t0, t1 = parse_ts(request.args.get("from")), parse_ts(request.args.get("to"))
        if t0:
            q += " AND a.start_at >= %s"
            p.append(t0)
        if t1:
            q += " AND a.start_at <= %s"
            p.append(t1)
        cur.execute(q + " ORDER BY a.reactor, a.start_at", p)
        rows = [{"reactor": r["reactor"], "a": r["a_no"], "aStart": out_local(r["a_start"]), "aEnd": out_local(r["a_end"]),
                 "b": r["b_no"], "bStart": out_local(r["b_start"]), "bEnd": out_local(r["b_end"]), "remark": r["remark"] or ""} for r in cur.fetchall()]
    return jsonify({"rows": rows, "gapMin": ui["overlapGap"], "withCancelled": ui["overlapCancelled"]})

def refresh_area_alerts(cur):
    now = now_ist()
    cur.execute("SELECT b.equip, b.batch_no, b.start_at, e.interval_min FROM col_batches b JOIN col_equipment e ON e.name=b.equip "
                "WHERE b.status='Running' AND e.active AND e.interval_min > 0")
    for c in cur.fetchall():
        cur.execute("SELECT max(at) AS m FROM col_readings WHERE equip=%s AND batch_no=%s", (c["equip"], c["batch_no"]))
        m = cur.fetchone()["m"] or c["start_at"]
        if now >= m + timedelta(minutes=c["interval_min"]):
            raise_alert(cur, "reading_overdue", "Column %s (%s): reading overdue (every %d min)." % (c["equip"], c["batch_no"], c["interval_min"]),
                        "operator,supervisor", "Column " + c["equip"], c["equip"])
    cur.execute("SELECT * FROM flaker_grades WHERE active AND sample_hours > 0")
    for gr in cur.fetchall():
        hrs = timedelta(hours=float(gr["sample_hours"]))
        cur.execute("SELECT batch_no, at FROM flaker_entries WHERE grade=%s ORDER BY at DESC, id DESC LIMIT 1", (gr["name"],))
        le = cur.fetchone()
        if not le or now - le["at"] > hrs:
            continue                      # grade not running now
        cur.execute("SELECT min(at) AS m FROM flaker_entries WHERE batch_no=%s AND grade=%s", (le["batch_no"], gr["name"]))
        first = cur.fetchone()["m"]
        cur.execute("SELECT max(sent_at) AS m FROM samples WHERE area='Flaker' AND equip=%s AND batch_no=%s", (gr["name"], le["batch_no"]))
        ls = cur.fetchone()["m"]
        due = (ls or first) + hrs
        if now >= due:
            raise_alert(cur, "sample_due", "Flaker %s (%s): QC sample is due (was due %s)." % (gr["name"], le["batch_no"], due.astimezone(IST).strftime("%d/%m/%Y %H:%M")),
                        "operator,supervisor", le["batch_no"], gr["name"])

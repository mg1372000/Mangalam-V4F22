# SECTION: Column
# VERSION: 1.0
# OWNS: Column equipment, parameters, batches (start/end), hourly readings, log sheet.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Column'
VERSION = '1.0'

import json
import re
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ApiError,
    IST,
    PROD,
    QCOP,
    audit,
    auto_close,
    check_area,
    db,
    now_ist,
    num,
    out_local,
    parse_ts,
    raise_alert,
    require,
    shift_of,
    to_num)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'areas': ['_name', '_past', 'norm_comps', 'op_name'],
    'qc': ['sample_out'],
}

COL_DEFAULT_PARAMS = [("Feed", "FI5204", "Kg/Hr"), ("Distillate", "FI5303", "Kg/Hr"), ("Reflux", "FI5302", "Kg/Hr"), ("Residue", "FI5304", "Kg/Hr"),
                      ("Column Top Temp", "TI5301", "°C"), ("Column Bottom Temp", "TI5304", "°C"), ("Column Top Vacuum", "PIC5301", "mmHg"),
                      ("Column Bottom Vacuum", "PI5304", "mmHg"), ("Distillate Tank Level", "LIT-534/LIT-535", "%"), ("Residue Tank Level", "LI503T1", "%")]

COL_DEFAULT_COMPS = ["Acetic Acid", "Xylene", "Tricyclene", "Camphene", "Low boilers", "IFA", "IBA", "HB"]

COL_SIGN_TITLES = ["Prepared by", "Checked by", "Authorised by", "Approved by"]

def col_new_no(cur, c, at):
    """PREFIX/YY/MM/NNN – the serial restarts every month for each prefix."""
    if not (c["prefix"] or "").strip():
        raise ApiError("Admin has not set the batch prefix for column %s yet (Settings → Column)." % c["name"])
    yymm = at.astimezone(IST).strftime("%y/%m")
    key = "COL:" + c["prefix"].strip()
    cur.execute("INSERT INTO batch_serials (prefix, yymm, last_no) VALUES (%s,%s,1) "
                "ON CONFLICT (prefix, yymm) DO UPDATE SET last_no = batch_serials.last_no + 1 RETURNING last_no", (key, yymm))
    return "%s/%s/%03d" % (c["prefix"].strip(), yymm, cur.fetchone()["last_no"])

def col_params(cur, equip, active_only=True):
    cur.execute("SELECT * FROM col_params WHERE equip=%s" + (" AND active" if active_only else "") + " ORDER BY sort_no, id", (equip,))
    return [{"id": r["id"], "name": r["name"], "tag": r["tag"], "unit": r["unit"], "min": num(r["vmin"]), "max": num(r["vmax"]),
             "order": r["sort_no"], "active": r["active"]} for r in cur.fetchall()]

def col_out(r, cur=None):
    o = {"name": r["name"], "active": r["active"], "comps": r["comps"] or [], "intervalMin": r["interval_min"],
         "product": r["product"] or "", "prefix": r["prefix"] or "", "formatNo": r["format_no"] or "", "signs": r["signs"] or []}
    if cur is not None:
        o["params"] = col_params(cur, r["name"], False)
    return o

def col_batch_out(r):
    return {"id": r["id"], "no": r["batch_no"], "equip": r["equip"], "product": r["product"], "startAt": out_local(r["start_at"]),
            "endAt": out_local(r["end_at"]), "status": r["status"], "totalFeed": num(r["total_feed"]), "totalTop": num(r["total_top"]),
            "totalBottom": num(r["total_bottom"]), "checkedBy": r["checked_by"] or "", "operator": r["operator"] or r["by_user"] or ""}

def col_reading_out(r):
    return {"id": r["id"], "equip": r["equip"], "batch": r["batch_no"], "at": out_local(r["at"]), "vals": r["vals"] or {},
            "temp": num(r["temp"]), "pressure": num(r["pressure"]), "note": r["note"], "by": r["operator"] or r["by_user"], "shift": r["shift"]}

@app.route("/api/area/columns", methods=["POST"])
def area_column_save():
    """Admin: a column's product, batch prefix, reading interval, parameters, analysis components, print format and signature block."""
    require({"admin"})
    b = request.get_json() or {}
    name = _name(b.get("name"), "Column name", 30)
    product = str(b.get("product") or "").strip()[:60]
    prefix = str(b.get("prefix") or "").strip()
    if prefix and not re.fullmatch(r"[A-Za-z0-9/_-]{1,20}", prefix):
        raise ApiError("Batch prefix: up to 20 letters, digits, / - _ (for example PIBA/P).")
    comps = norm_comps(b.get("comps"))
    iv = to_num(b.get("intervalMin"), "Reading interval", allow_null=True, minimum=0)
    iv = int(iv) if iv else None
    fmt = str(b.get("formatNo") or "").strip()[:40] or "PRII037-F03-01"
    signs = []
    raw_signs = b.get("signs") if isinstance(b.get("signs"), list) else []
    for i, t in enumerate(COL_SIGN_TITLES):
        it = raw_signs[i] if i < len(raw_signs) and isinstance(raw_signs[i], dict) else {}
        signs.append({"t": t, "n": str(it.get("n") or "").strip()[:60], "d": str(it.get("d") or "").strip()[:60]})
    params, seen = [], set()
    for i, p in enumerate(b.get("params") if isinstance(b.get("params"), list) else []):
        pn = str((p or {}).get("name") or "").strip()
        if not pn:
            continue
        if len(pn) > 40:
            raise ApiError("Parameter name is up to 40 characters.")
        if pn.lower() in seen:
            raise ApiError("Parameter '%s' is repeated." % pn)
        seen.add(pn.lower())
        lo, hi = to_num(p.get("min"), pn + " minimum", allow_null=True), to_num(p.get("max"), pn + " maximum", allow_null=True)
        if lo is not None and hi is not None and lo > hi:
            raise ApiError("%s: minimum is above maximum." % pn)
        params.append({"id": p.get("id"), "name": pn, "tag": str(p.get("tag") or "").strip()[:30], "unit": str(p.get("unit") or "").strip()[:15],
                       "min": lo, "max": hi, "order": i + 1, "active": bool(p.get("active", True))})
    active = bool(b.get("active", True))
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM col_equipment WHERE name=%s", (name,))
        new = cur.fetchone() is None
        if new and not comps:
            comps = [{"n": n, "min": None, "max": None} for n in COL_DEFAULT_COMPS]
        cur.execute("INSERT INTO col_equipment (name,active,comps,interval_min,product,prefix,format_no,signs) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT (name) DO UPDATE SET active=EXCLUDED.active, comps=EXCLUDED.comps, interval_min=EXCLUDED.interval_min, "
                    "product=EXCLUDED.product, prefix=EXCLUDED.prefix, format_no=EXCLUDED.format_no, signs=EXCLUDED.signs",
                    (name, active, json.dumps(comps), iv, product, prefix, fmt, json.dumps(signs)))
        keep = []
        for p in params:
            row = None
            if p["id"]:
                cur.execute("SELECT id FROM col_params WHERE id=%s AND equip=%s", (p["id"], name))
                row = cur.fetchone()
            if not row:
                cur.execute("SELECT id FROM col_params WHERE equip=%s AND lower(name)=lower(%s)", (name, p["name"]))
                row = cur.fetchone()
            if row:
                cur.execute("UPDATE col_params SET name=%s, tag=%s, unit=%s, vmin=%s, vmax=%s, sort_no=%s, active=%s WHERE id=%s",
                            (p["name"], p["tag"], p["unit"], p["min"], p["max"], p["order"], p["active"], row["id"]))
                keep.append(row["id"])
            else:
                cur.execute("INSERT INTO col_params (equip,name,tag,unit,vmin,vmax,sort_no,active) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                            (name, p["name"], p["tag"], p["unit"], p["min"], p["max"], p["order"], p["active"]))
                keep.append(cur.fetchone()["id"])
        # a parameter removed from the list is switched off, never deleted, so old readings still print
        cur.execute("UPDATE col_params SET active=FALSE WHERE equip=%s AND NOT (id = ANY(%s))", (name, keep or [0]))
        audit(cur, "COLUMN ADDED" if new else "COLUMN UPDATED",
              "%s · %s · product %s · prefix %s · interval %s · %d parameter(s) · %d component(s) · format %s" %
              (name, "active" if active else "DISABLED", product or "-", prefix or "-", iv or "off", len(params), len(comps), fmt or "-"))
    return jsonify({"ok": True})

def _active_col_batch(cur, equip, lock=False):
    cur.execute("SELECT * FROM col_batches WHERE equip=%s AND status='Running'" + (" FOR UPDATE" if lock else ""), (equip,))
    return cur.fetchone()

@app.route("/api/area/column/batches", methods=["POST"])
def column_batch_start():
    """Start a Column batch (one running batch per column). The number is generated here: PREFIX/YY/MM/NNN."""
    u = require(PROD)
    check_area(u, "Column")
    b = request.get_json() or {}
    at = parse_ts(b.get("startAt")) or now_ist()
    _past(at)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM col_equipment WHERE name=%s FOR UPDATE", (str(b.get("equip") or ""),))
        c = cur.fetchone()
        if not c:
            raise ApiError("Select a column.")
        if not c["active"]:
            raise ApiError("Column %s is disabled by Admin." % c["name"])
        product = str(b.get("product") or "").strip()[:60] or (c["product"] or "")
        if not product:
            raise ApiError("Enter the product name.")
        ab = _active_col_batch(cur, c["name"])
        if ab:
            raise ApiError("Column %s already has a running batch (%s). End it first." % (c["name"], ab["batch_no"]), 409)
        cur.execute("SELECT max(end_at) AS m FROM col_batches WHERE equip=%s", (c["name"],))
        m = cur.fetchone()["m"]
        if m and at < m:
            raise ApiError("Start time is before the previous batch ended (%s)." % m.astimezone(IST).strftime("%d/%m/%Y %H:%M"))
        no = col_new_no(cur, c, at)
        cur.execute("INSERT INTO col_batches (batch_no,equip,product,start_at,operator,by_user) VALUES (%s,%s,%s,%s,%s,%s) RETURNING *",
                    (no, c["name"], product, at, op_name(cur, u["id"]), u["id"]))
        row = cur.fetchone()
        audit(cur, "COLUMN BATCH STARTED", "%s · column %s · %s · start %s" % (no, c["name"], product, at.astimezone(IST).strftime("%d/%m/%Y %H:%M")))
    return jsonify({"ok": True, "batch": col_batch_out(row)})

@app.route("/api/area/column/batches/<int:bid>/end", methods=["POST"])
def column_batch_end(bid):
    u = require(PROD)
    check_area(u, "Column")
    b = request.get_json() or {}
    vals = {}
    for k, lab in (("totalFeed", "Total Feed Qty"), ("totalTop", "Total Top Withdrawal Qty"), ("totalBottom", "Total Bottom Withdrawal Qty")):
        if b.get(k) in (None, ""):
            raise ApiError("Enter %s (kg)." % lab)
        vals[k] = to_num(b.get(k), lab, minimum=0)
    chk = str(b.get("checkedBy") or "").strip()[:60]
    if not chk:
        raise ApiError("Enter who checked the log (Checked by).")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM col_batches WHERE id=%s FOR UPDATE", (bid,))
        r = cur.fetchone()
        if not r:
            raise ApiError("Batch not found.", 404)
        if r["status"] != "Running":
            raise ApiError("Batch %s is already completed." % r["batch_no"], 409)
        at = parse_ts(b.get("endAt")) or now_ist()
        _past(at)
        if at < r["start_at"]:
            raise ApiError("End time is before the batch start.")
        cur.execute("UPDATE col_batches SET status='Completed', end_at=%s, total_feed=%s, total_top=%s, total_bottom=%s, checked_by=%s, end_by=%s WHERE id=%s",
                    (at, vals["totalFeed"], vals["totalTop"], vals["totalBottom"], chk, u["id"], bid))
        auto_close(cur, "reading_overdue", "Column " + r["equip"], note="Batch ended by " + u["id"])
        audit(cur, "COLUMN BATCH ENDED", "%s · column %s · feed %g kg · top %g kg · bottom %g kg · checked by %s" %
              (r["batch_no"], r["equip"], vals["totalFeed"], vals["totalTop"], vals["totalBottom"], chk))
    return jsonify({"ok": True})

@app.route("/api/area/column/readings", methods=["POST"])
def column_reading():
    u = require(PROD)
    check_area(u, "Column")
    b = request.get_json() or {}
    at = parse_ts(b.get("at")) or now_ist()
    _past(at)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM col_equipment WHERE name=%s", (str(b.get("equip") or ""),))
        c = cur.fetchone()
        if not c:
            raise ApiError("Select a column.")
        if not c["active"]:
            raise ApiError("Column %s is disabled by Admin." % c["name"])
        ab = _active_col_batch(cur, c["name"])
        if not ab:
            raise ApiError("Start a batch on column %s before entering readings." % c["name"])
        if at < ab["start_at"]:
            raise ApiError("Reading time is before the batch start (%s)." % ab["start_at"].astimezone(IST).strftime("%d/%m/%Y %H:%M"))
        params = col_params(cur, c["name"])
        raw = b.get("vals") if isinstance(b.get("vals"), dict) else {}
        vals, outs = {}, []
        for p in params:
            v = raw.get(str(p["id"]))
            if v in (None, ""):
                continue
            n = to_num(v, p["name"])
            vals[str(p["id"])] = n
            if (p["min"] is not None and n < p["min"]) or (p["max"] is not None and n > p["max"]):
                outs.append("%s %g %s is outside %s–%s" % (p["name"], n, p["unit"], "%g" % p["min"] if p["min"] is not None else "–", "%g" % p["max"] if p["max"] is not None else "–"))
        if not vals:
            raise ApiError("Enter at least one reading value.")
        cur.execute("INSERT INTO col_readings (equip,batch_no,at,vals,note,by_user,operator,shift) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                    (c["name"], ab["batch_no"], at, json.dumps(vals), str(b.get("note") or "").strip()[:500], u["id"], op_name(cur, u["id"]), shift_of(at)))
        rid = cur.fetchone()["id"]
        auto_close(cur, "reading_overdue", "Column " + c["name"], note="Reading entered by " + u["id"])
        audit(cur, "COLUMN OUT OF LIMIT" if outs else "COLUMN READING",
              "%s %s: %d value(s)%s" % (c["name"], ab["batch_no"], len(vals), (" | " + "; ".join(outs)) if outs else ""))
        if outs:
            raise_alert(cur, "param", "Column %s (%s): %s." % (c["name"], ab["batch_no"], "; ".join(outs)), "supervisor", ab["batch_no"], c["name"], rid, "high", u["id"])
    return jsonify({"ok": True, "batchNo": ab["batch_no"], "outOfLimit": bool(outs)})

@app.route("/api/area/column/log")
def column_log():
    """Everything the printed 'Log sheet of column' needs for one batch."""
    u = require(PROD | QCOP)
    check_area(u, "Column")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM col_batches WHERE id=%s", (int(request.args.get("id") or 0),))
        bt = cur.fetchone()
        if not bt:
            raise ApiError("Batch not found.", 404)
        cur.execute("SELECT * FROM col_equipment WHERE name=%s", (bt["equip"],))
        c = cur.fetchone()
        cur.execute("SELECT * FROM col_readings WHERE equip=%s AND batch_no=%s ORDER BY at, id", (bt["equip"], bt["batch_no"]))
        rd = [col_reading_out(r) for r in cur.fetchall()]
        used = {k for r in rd for k in r["vals"]}
        params = [p for p in col_params(cur, bt["equip"], False) if p["active"] or str(p["id"]) in used]
        cur.execute("SELECT * FROM samples WHERE area='Column' AND equip=%s AND batch_no=%s ORDER BY id", (bt["equip"], bt["batch_no"]))
        sm = [sample_out(r) for r in cur.fetchall()]
        legacy = any(r["temp"] is not None or r["pressure"] is not None for r in rd)
    return jsonify({"batch": col_batch_out(bt), "column": col_out(c), "params": params, "readings": rd, "samples": sm, "legacy": legacy})

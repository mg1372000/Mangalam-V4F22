# SECTION: Column log sheet
# VERSION: 1.0
# OWNS: Hourly e-log sheets of the 8 distillation columns: Admin settings with change log, hourly entries and signatures per shift,
#       daily totals and sign order, and the in-process analysis (Table 01) that reads its results from QC.
# To change this section: replace only this file (plus schema/140_clog.sql) and bump VERSION.
SECTION = 'Column log sheet'
VERSION = '1.2'

import json
import re
from datetime import date as _date, datetime, timedelta
from flask import jsonify, request

from core import app
from core import (ApiError, IST, PROD, audit, check_area, db, now_ist, out_iso, parse_ts, require, sign)

NEEDS_FROM = {
    'qc': ['snapshot_clog_spec', 'hist'],
}

UNITS = ("Kg/Hr", "°C", "mmHg", "%", "Kg", "bar")
ENTRY = {"operator", "supervisor", "admin"}

def _P(name, tag, unit):
    return {"name": name, "tag": tag, "unit": unit, "min": None, "max": None}

def _std(feed, dist, refl, resi, tt, tb, pt, pb, levels):
    out = [_P("Feed", feed, "Kg/Hr"), _P("Distillate", dist, "Kg/Hr"), _P("Reflux", refl, "Kg/Hr"), _P("Residue", resi, "Kg/Hr"),
           _P("Column Top Temp", tt, "°C"), _P("Column Bottom Temp", tb, "°C"),
           _P("Column Top Vacuum", pt, "mmHg"), _P("Column Bottom Vacuum", pb, "mmHg")]
    return out + [_P(n, t, "%") for n, t in levels]

A_COMPS = ["Low Boilers", "Alpha Pinene", "Tricyclene", "Camphene", "Beta Pinene", "Carene", "Dipentene", "Terpinene", "Terpinolene", "Others"]
IBA_COMPS = ["Acetic Acid", "Xylene", "Tricyclene", "Camphene", "Low Boilers", "IFA", "IBA", "HB"]
CAM_COMPS = ["Xylene", "Tricyclene", "Camphene", "Low Boilers", "IF", "Camphor", "IBO", "BO", "HB", "Others"]
ALL3 = {"feed": True, "top": True, "bottom": True}
SEED = [
    ("301C1", "Alpha pinene distillation", "Checked By", True, _std("FIC3101", "FIC3103", "FI3102", "FI3104", "TI3101", "TI3104", "PIC3101", "PI3104",
        [("Feed Tank Level", "LI300T1"), ("Distillate Tank Level", "LI-539"), ("Residue Tank Level", "LI-301V4")]), ALL3, A_COMPS),
    ("401C1", "Camphene distillation", "Checked By", True, _std("FIC4101", "FIC4103", "FI4102", "FI4104", "TI4101", "TI4104", "PIC4101", "PI4104",
        [("Feed Tank Level", "LI400T1"), ("Distillate Tank Level", "LIT-404F / LIT-403F"), ("Residue Tank Level", "LI-301V4")]), ALL3, [c for c in A_COMPS if c != "Beta Pinene"]),
    ("501C1", "Isobornyl Acetate", "Reviewed By", True, _std("FIC5101", "FI5103", "FI5102", "FI5104", "TI5101", "TI5104", "PIC5101", "PI5104",
        [("Feed Tank Level", "LI-500T1"), ("Distillate Tank Level", "LIT-405F")]), ALL3, IBA_COMPS),
    ("502C1", "Isobornyl Acetate", "Checked By", True, _std("FI5104", "FI5203", "FI5202", "FI5204", "TI5101", "TI5104", "PIC5101", "PI5104",
        [("Distillate Tank Level", "LIT-407F / LIT-407G")]), ALL3, IBA_COMPS),
    ("503C1", "Isobornyl Acetate", "Checked By", True, _std("FI5204", "FI5303", "FI5302", "FI5304", "TI5301", "TI5304", "PIC5301", "PI5304",
        [("Distillate Tank Level", "LIT-534 / LIT-535"), ("Residue Tank Level", "LI503T1")]), ALL3, IBA_COMPS),
    ("601C1", "Camphor", "Checked By", True, [_P("Feed", "FIC6101", "Kg/Hr"), _P("Distillate", "FI6103", "Kg/Hr"), _P("Reflux", "FI6102", "Kg/Hr"),
        _P("Column Top Temp", "FI6101", "°C"), _P("Column Bottom Temp", "TIC6104", "°C"), _P("Column Top Vacuum", "PI6101", "mmHg"),
        _P("Column Bottom Vacuum", "PI6104", "mmHg"), _P("Feed Tank Level", "LI600T1", "%"), _P("Distillate Tank Level", "LT-601T1", "%")],
        {"feed": True, "top": True, "bottom": False}, CAM_COMPS),
    ("602C1", "Camphor", "Checked By", True, [_P("Distillate", "FIC6203", "Kg/Hr"), _P("Top Temp", "TI6101", "°C"), _P("Bottom Temp", "TICDK602", "°C"),
        _P("Top Vacuum", "PIC6201", "mmHg"), _P("Bottom Vacuum", "PI6204", "mmHg"), _P("Distillate Tank Level", "LI-802T4", "%")],
        {"feed": False, "top": True, "bottom": False}, CAM_COMPS),
    ("603C1", "Camphor", "Checked By", False, [_P("Top Temp", "TI6305", "°C"), _P("Bottom Temp", "TIC6303", "°C"),
        _P("Top Vacuum", "PI6305", "mmHg"), _P("Bottom Vacuum", "PI6303", "mmHg")], {"feed": False, "top": True, "bottom": True}, CAM_COMPS),
]

def _keyed(params):
    out, seen = [], set()
    for p in params:
        k = re.sub(r"[^A-Za-z0-9]", "", p["tag"]) or "p%d" % (len(out) + 1)
        while k in seen:
            k += "x"
        seen.add(k)
        out.append(dict(p, key=k))
    return out

def clog_startup(cur):
    cur.execute("SELECT count(*) AS n FROM clog_columns")
    if cur.fetchone()["n"]:
        return
    for i, (cid, nm, rv, act, params, tot, comps) in enumerate(SEED):
        cur.execute("INSERT INTO clog_columns (id,name,reviewer,active,params,totals,comps,sort,updated_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'system')",
                    (cid, nm, rv, act, json.dumps(_keyed(params)), json.dumps(tot), json.dumps(comps), i))
    audit(cur, "COLUMN LOG", "8 column log sheets created from the plant log sheets", user="system", role="system")

def col_out(r):
    return {"id": r["id"], "name": r["name"], "reviewer": r["reviewer"], "active": r["active"], "params": r["params"], "shifts": r["shifts"],
            "totals": r["totals"], "comps": r["comps"], "sums": r.get("sums") or [], "signoff": r["signoff"], "version": r["version"],
            "updatedBy": r["updated_by"], "updatedAt": out_iso(r["updated_at"]), "equipmentName": r.get("equipment_name")}

def sum_eval(x, comps):
    """One highlighted sum of analysis components. ok: None = no specification, True = met, False = NOT met."""
    v = 0.0
    for n in x.get("parts") or []:
        try:
            v += float((comps or {}).get(n) or 0)
        except (TypeError, ValueError):
            pass
    v = round(v, 2)
    lo, hi, ok = x.get("lo"), x.get("hi"), None
    if x.get("op"):
        ok = not ((lo is not None and v < float(lo)) or (hi is not None and v > float(hi)))
    return {"value": v, "ok": ok}

def sum_spec(x):
    lo, hi, op = x.get("lo"), x.get("hi"), x.get("op")
    return "NLT %g %%" % lo if op == "NLT" else "NMT %g %%" % hi if op == "NMT" else "%g – %g %%" % (lo, hi) if op == "RANGE" else ""

def _num(v, lab):
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        raise ApiError("%s must be a number." % lab)

def clean_column(c, existing_ids, editing):
    cid = re.sub(r"\s+", "", str(c.get("id") or "")).upper()
    nm = str(c.get("name") or "").strip()
    if not cid or len(cid) > 20:
        raise ApiError("Column ID is required (up to 20 characters).")
    if not nm or len(nm) > 80:
        raise ApiError("Column name is required.")
    if not editing and cid in existing_ids:
        raise ApiError("Column ID %s already exists." % cid)
    rv = str(c.get("reviewer") or "Checked By")
    rv = rv if rv in ("Checked By", "Reviewed By") else "Checked By"
    params, tags, nms = [], set(), set()
    for i, p in enumerate(c.get("params") or [], 1):
        n, t, u = str(p.get("name") or "").strip(), str(p.get("tag") or "").strip(), str(p.get("unit") or "").strip()
        if not n or not t:
            raise ApiError("Parameter %d needs a name and a tag ID." % i)
        if t.lower() in tags:
            raise ApiError("Tag ID %s is used twice." % t)
        tags.add(t.lower())
        if u not in UNITS:
            raise ApiError("Parameter %s: choose a unit (%s)." % (n, ", ".join(UNITS)))
        lo, hi = _num(p.get("min"), n + " low limit"), _num(p.get("max"), n + " high limit")
        if lo is not None and hi is not None and lo > hi:
            raise ApiError("%s: low limit is above high limit." % n)
        k = re.sub(r"[^A-Za-z0-9]", "", str(p.get("key") or "")) or re.sub(r"[^A-Za-z0-9]", "", t) or "p%d" % i
        params.append({"key": k, "name": n[:60], "tag": t[:40], "unit": u, "min": lo, "max": hi})
    if not params:
        raise ApiError("At least one parameter is needed.")
    keys = [p["key"] for p in params]
    for i, k in enumerate(keys):
        if keys.count(k) > 1:
            params[i]["key"] = k + "_%d" % i
    shifts = []
    for s in (c.get("shifts") or ["07:00", "15:00", "23:00"])[:3]:
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(s)):
            raise ApiError("Shift start must be a time like 07:00.")
        shifts.append(str(s))
    if len(shifts) != 3:
        raise ApiError("Three shift start times are needed.")
    tt = c.get("totals") or {}
    totals = {k: bool(tt.get(k)) for k in ("feed", "top", "bottom")}
    comps, seen = [], set()
    for x in c.get("comps") or []:
        x = str(x).strip()
        if x and x.lower() not in seen and "," not in x and len(x) <= 40:
            seen.add(x.lower())
            comps.append(x)
    sums, snames = [], set()
    for i, x in enumerate(c.get("sums") or [], 1):
        sn = str(x.get("name") or "").strip()[:40]
        parts = [q for q in dict.fromkeys(str(y) for y in (x.get("parts") or [])) if q in comps]
        if not sn or not parts:
            raise ApiError("Highlighted sum %d needs a name and at least one analysis component." % i)
        if sn.lower() in snames:
            raise ApiError("Highlighted sum name '%s' is used twice." % sn)
        snames.add(sn.lower())
        op = str(x.get("op") or "").upper()
        op = op if op in ("NLT", "NMT", "RANGE") else ""
        lo, hi = _num(x.get("lo"), sn + " lower limit"), _num(x.get("hi"), sn + " upper limit")
        if op == "NLT" and lo is None or op == "NMT" and hi is None or op == "RANGE" and (lo is None or hi is None):
            raise ApiError("Highlighted sum %s: enter the specification limit." % sn)
        if op == "RANGE" and lo > hi:
            raise ApiError("%s: lower limit is above the upper limit." % sn)
        sums.append({"name": sn, "parts": parts, "op": op, "lo": lo if op in ("NLT", "RANGE") else None, "hi": hi if op in ("NMT", "RANGE") else None})
    so = c.get("signoff") or {}
    equipment_name = str(c.get("equipmentName") or "").strip()
    if len(equipment_name) > 30:
        raise ApiError("Column Master name is too long.")
    return {"id": cid, "name": nm, "reviewer": rv, "active": bool(c.get("active", True)), "params": params, "shifts": shifts, "totals": totals,
            "comps": comps, "sums": sums, "signoff": {"chk": so.get("chk") is not False, "qa": so.get("qa") is not False},
            "equipmentName": equipment_name}

@app.route("/api/clog/columns")
def clog_columns():
    u = require()
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM clog_columns ORDER BY sort, id")
        rows = [col_out(r) for r in cur.fetchall()]
        cur.execute("SELECT name FROM col_equipment ORDER BY name")
        equipment_options = [r["name"] for r in cur.fetchall()]
    if u["role"] != "admin":
        rows = [r for r in rows if r["active"]]
    return jsonify({"columns": rows, "units": list(UNITS), "equipmentOptions": equipment_options})

@app.route("/api/clog/column", methods=["POST"])
def clog_save_column():
    u = require({"admin"})
    b = request.get_json() or {}
    reason = str(b.get("reason") or "").strip()
    if not reason:
        raise ApiError("Give a reason for the change (it goes in the change log).")
    with db() as conn:
        cur = conn.cursor()
        sg = sign(cur, u, {"password": b.get("secret")}, {"admin"})
        cur.execute("SELECT id FROM clog_columns")
        ids = {r["id"] for r in cur.fetchall()}
        orig = str(b.get("originalId") or "")
        c = clean_column(b.get("column") or {}, ids - ({orig} if orig else set()), bool(orig))
        if c["equipmentName"]:
            # Lock the master row so concurrent admins cannot both pass the duplicate check.
            cur.execute("SELECT name FROM col_equipment WHERE name=%s FOR UPDATE", (c["equipmentName"],))
            if not cur.fetchone():
                raise ApiError("Selected Column Master record was not found.")
            cur.execute("SELECT id FROM clog_columns WHERE equipment_name=%s AND id<>%s", (c["equipmentName"], c["id"]))
            if cur.fetchone():
                raise ApiError("This Column Master record is already linked to another logsheet.")
        old = None
        if orig:
            cur.execute("SELECT * FROM clog_columns WHERE id=%s FOR UPDATE", (orig,))
            old = cur.fetchone()
            if not old:
                raise ApiError("Column not found.", 404)
            if orig != c["id"]:
                raise ApiError("A saved column keeps its ID. Use Duplicate to create a new one.")
        if old:
            same = (
                all(json.dumps(old[k], sort_keys=True) == json.dumps(c[k], sort_keys=True) for k in ("params", "shifts", "totals", "comps", "sums", "signoff"))
                and old["name"] == c["name"] and old["reviewer"] == c["reviewer"] and old["active"] == c["active"]
                and (old.get("equipment_name") or "") == c["equipmentName"]
            )
            if same:
                raise ApiError("No changes.")
            ver = old["version"] + 1
            old_equipment = old.get("equipment_name") or ""
            cur.execute("UPDATE clog_columns SET name=%s,reviewer=%s,active=%s,params=%s,shifts=%s,totals=%s,comps=%s,sums=%s,signoff=%s,version=%s,"
                        "updated_by=%s,updated_at=now(),equipment_name=%s WHERE id=%s",
                        (c["name"], c["reviewer"], c["active"], json.dumps(c["params"]), json.dumps(c["shifts"]), json.dumps(c["totals"]),
                         json.dumps(c["comps"]), json.dumps(c["sums"]), json.dumps(c["signoff"]), ver, sg["id"], c["equipmentName"] or None, c["id"]))
            summ = "Column %s edited (version %d)" % (c["id"], ver)
            if old_equipment != c["equipmentName"]:
                summ += " · Column Master link: %s → %s" % (old_equipment or "none", c["equipmentName"] or "none")
        else:
            ver = 1
            cur.execute("SELECT COALESCE(max(sort),0)+1 AS n FROM clog_columns")
            cur.execute("INSERT INTO clog_columns (id,name,reviewer,active,params,shifts,totals,comps,sums,signoff,sort,updated_by,equipment_name) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,"
                        "(SELECT COALESCE(max(sort),0)+1 FROM clog_columns),%s,%s)",
                        (c["id"], c["name"], c["reviewer"], c["active"], json.dumps(c["params"]), json.dumps(c["shifts"]), json.dumps(c["totals"]),
                         json.dumps(c["comps"]), json.dumps(c["sums"]), json.dumps(c["signoff"]), sg["id"], c["equipmentName"] or None))
            summ = "Column %s added" % c["id"]
        cur.execute("INSERT INTO clog_changes (column_id,version,summary,reason,by_user) VALUES (%s,%s,%s,%s,%s)", (c["id"], ver, summ, reason[:300], sg["id"]))
        audit(cur, "COLUMN LOG SETTINGS", "%s | %s" % (summ, reason[:200]))
    return jsonify({"ok": True, "id": c["id"], "version": ver})

@app.route("/api/clog/changes")
def clog_changes():
    require({"admin"})
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM clog_changes ORDER BY id DESC LIMIT 200")
        return jsonify({"changes": [{"column": r["column_id"], "version": r["version"], "summary": r["summary"], "reason": r["reason"],
                                      "by": r["by_user"], "at": out_iso(r["at"])} for r in cur.fetchall()]})

# ---------------------------------------------------------------- sheets
def _day(s):
    try:
        return _date.fromisoformat(str(s))
    except ValueError:
        raise ApiError("Choose a valid log date.")

def _col(cur, cid, need_active=True):
    cur.execute("SELECT * FROM clog_columns WHERE id=%s", (cid,))
    r = cur.fetchone()
    if not r:
        raise ApiError("Column not found.", 404)
    if need_active and not r["active"]:
        raise ApiError("Column %s is switched off by Admin." % cid)
    return r

def _sheet(cur, cid, d, lock=False):
    cur.execute("SELECT * FROM clog_sheets WHERE column_id=%s AND log_date=%s" + (" FOR UPDATE" if lock else ""), (cid, d))
    r = cur.fetchone()
    return (r["data"] if r else {}), (r["version"] if r else 0)

def _save(cur, cid, d, data):
    cur.execute("INSERT INTO clog_sheets (column_id,log_date,data,version) VALUES (%s,%s,%s,1) ON CONFLICT (column_id,log_date) "
                "DO UPDATE SET data=EXCLUDED.data, version=clog_sheets.version+1, updated_at=now()", (cid, d, json.dumps(data)))

def _samples(cur, cid, d):
    ref = "LOG/%s/%s" % (cid, d.isoformat())
    cur.execute("SELECT * FROM samples WHERE area='Column' AND batch_no=%s ORDER BY id", (ref,))
    out = []
    for r in cur.fetchall():
        comps = r["components"] or {}
        out.append({"id": r["id"], "sentAt": out_iso(r["sent_at"]), "sentBy": r["sent_by"], "remark": r["sent_remark"] or "", "ar": r["ar_no"] or "",
                    "status": r["status"], "comps": comps, "released": bool(comps) and r["status"] in ("Pending Approval", "Approved"),
                    "shift": _shift_no(r["sent_at"])})
    return out

def _shift_no(ts, starts=("07:00", "15:00", "23:00")):
    h = ts.astimezone(IST).hour
    return 0 if 7 <= h < 15 else (1 if 15 <= h < 23 else 2)

@app.route("/api/clog/sheet")
def clog_sheet():
    require()
    d = _day(request.args.get("date"))
    with db() as conn:
        cur = conn.cursor()
        c = _col(cur, str(request.args.get("column") or ""), False)
        data, ver = _sheet(cur, c["id"], d)
        return jsonify({"column": col_out(c), "date": d.isoformat(), "data": data, "version": ver, "samples": _samples(cur, c["id"], d)})

def _hours_signed(data):
    return sum(1 for s in range(3) for r in range(8) if ((data.get("hours") or {}).get("%d:%d" % (s, r)) or {}).get("sign"))

@app.route("/api/clog/entry", methods=["POST"])
def clog_entry():
    u = require(ENTRY)
    b = request.get_json() or {}
    d = _day(b.get("date"))
    with db() as conn:
        cur = conn.cursor()
        c = _col(cur, str(b.get("column") or ""))
        data, _v = _sheet(cur, c["id"], d, True)
        op = b.get("op")
        sh = int(b.get("shift", -1)) if str(b.get("shift", "")).lstrip("-").isdigit() else -1
        if sh not in (0, 1, 2):
            raise ApiError("Shift not found.")
        if (data.get("signs") or {}).get("s%d" % sh, {}).get("done"):
            raise ApiError("This shift is signed (Done By). It can no longer be changed.", 409)
        if op == "hour":
            row = int(b.get("row", -1))
            if not 0 <= row < 8:
                raise ApiError("Row not found.")
            h = data.setdefault("hours", {}).setdefault("%d:%d" % (sh, row), {})
            if h.get("sign"):
                raise ApiError("This hour is signed and locked.", 409)
            keys = {p["key"] for p in c["params"]}
            vals = h.setdefault("vals", {})
            for k, v in (b.get("vals") or {}).items():
                if k not in keys:
                    raise ApiError("Unknown parameter.")
                if v in (None, ""):
                    vals.pop(k, None)
                else:
                    vals[k] = _num(v, k)
            if "remark" in b:
                h["remark"] = str(b.get("remark") or "")[:300]
        elif op == "total":
            k = b.get("key")
            if k not in ("feed", "top", "bottom") or not c["totals"].get(k):
                raise ApiError("This column has no such total.")
            v = _num(b.get("value"), "Total")
            if v is not None and v < 0:
                raise ApiError("Total cannot be negative.")
            t = data.setdefault("totals", {}).setdefault("s%d" % sh, {})
            if v is None:
                t.pop(k, None)
            else:
                t[k] = v
        else:
            raise ApiError("Unknown entry.")
        _save(cur, c["id"], d, data)
    return jsonify({"ok": True, "data": data})

def _sb(b):
    return {"password": b.get("secret"), "signerId": b.get("signerId")}

def _sig(sg):
    return {"by": sg["id"], "name": sg.get("name") or sg["id"], "role": sg["role"], "at": now_ist().isoformat(timespec="seconds")}

@app.route("/api/clog/sign", methods=["POST"])
def clog_sign():
    u = require(ENTRY | {"qa"})
    b = request.get_json() or {}
    d = _day(b.get("date"))
    tg = str(b.get("target") or "").split(":")
    with db() as conn:
        cur = conn.cursor()
        c = _col(cur, str(b.get("column") or ""))
        data, _v = _sheet(cur, c["id"], d, True)
        so = c["signoff"]
        if tg[0] == "hour" and len(tg) == 3:
            sh, row = int(tg[1]), int(tg[2])
            if sh not in (0, 1, 2) or not 0 <= row < 8:
                raise ApiError("Row not found.")
            if (data.get("signs") or {}).get("s%d" % sh, {}).get("done"):
                raise ApiError("This shift is signed.", 409)
            h = data.setdefault("hours", {}).setdefault("%d:%d" % (sh, row), {})
            if h.get("sign"):
                raise ApiError("Already signed.", 409)
            if not h.get("vals"):
                raise ApiError("Enter at least one reading before signing the hour.", 409)
            sg = sign(cur, u, _sb(b), {"operator", "supervisor"})
            h["sign"] = _sig(sg)
            what = "hour %d:%d" % (sh + 1, row + 1)
        elif tg[0] == "shift" and len(tg) == 3 and tg[2] in ("done", "chk"):
            sh = int(tg[1])
            if sh not in (0, 1, 2):
                raise ApiError("Shift not found.")
            s = data.setdefault("signs", {}).setdefault("s%d" % sh, {})
            if s.get(tg[2]):
                raise ApiError("Already signed.", 409)
            if tg[2] == "chk":
                if not so.get("chk"):
                    raise ApiError("This column has no %s step." % c["reviewer"])
                if not s.get("done"):
                    raise ApiError("%s unlocks after Done By." % c["reviewer"], 409)
            sg = sign(cur, u, _sb(b), {"operator", "supervisor"} if tg[2] == "done" else {"supervisor"})
            s[tg[2]] = _sig(sg)
            what = "shift %d %s" % (sh + 1, tg[2])
        elif tg[0] == "day" and len(tg) == 2 and tg[1] in ("done", "chk", "qa"):
            s = data.setdefault("signs", {}).setdefault("day", {})
            if s.get(tg[1]):
                raise ApiError("Already signed.", 409)
            order = ["done"] + (["chk"] if so.get("chk") else []) + (["qa"] if so.get("qa") else [])
            if tg[1] not in order:
                raise ApiError("This column has no such sign-off step.")
            for k in order[:order.index(tg[1])]:
                if not s.get(k):
                    raise ApiError("Sign in order: Done By, %s, Reviewed By QA." % c["reviewer"], 409)
            if tg[1] == "done" and not all((data.get("signs") or {}).get("s%d" % i, {}).get("done") for i in range(3)):
                raise ApiError("All three shifts must be signed (Done By) first.", 409)
            sg = sign(cur, u, _sb(b), {"qa"} if tg[1] == "qa" else ({"supervisor"} if tg[1] == "chk" else {"operator", "supervisor"}))
            s[tg[1]] = _sig(sg)
            what = "daily %s" % tg[1]
        else:
            raise ApiError("Unknown signature target.")
        _save(cur, c["id"], d, data)
        audit(cur, "COLUMN LOG SIGN", "%s %s %s: %s signed by %s" % (c["id"], d.isoformat(), what, tg[0], sg["id"]))
    return jsonify({"ok": True, "data": data})

@app.route("/api/clog/sample", methods=["POST"])
def clog_sample():
    u = require(PROD)
    b = request.get_json() or {}
    d = _day(b.get("date"))
    with db() as conn:
        cur = conn.cursor()
        check_area(u, "Column")
        c = _col(cur, str(b.get("column") or ""))
        if not c["comps"]:
            raise ApiError("Admin has not defined the analysis components for %s yet." % c["id"])
        # Never write logsheet components back to Column Master: that would erase its QC limits.
        snap = snapshot_clog_spec(cur, c)
        ref = "LOG/%s/%s" % (c["id"], d.isoformat())
        rmk = str(b.get("remark") or "").strip()[:300]
        cur.execute("SELECT emp_name FROM app_users WHERE id=%s", (u["id"],))
        r0 = cur.fetchone()
        cur.execute("INSERT INTO samples (batch_no,sent_at,sent_by,status,sent_remark,area,equip,operator,spec_snapshot,sample_source) "
                    "VALUES (%s,now(),%s,'Sent',%s,'Column',%s,%s,%s::jsonb,'Column') RETURNING id",
                    (ref, u["id"], rmk, c["id"], (r0 and r0["emp_name"]) or u["id"], json.dumps(snap)))
        sid = cur.fetchone()["id"]
        hist(cur, sid, u["id"], "SENT", None, {"status": "Sent", "area": "Column", "equip": c["id"], "batch": ref}, rmk)
        audit(cur, "SAMPLE SENT", "Column %s log %s: sample #%s sent to QC" % (c["id"], d.isoformat(), sid))
    return jsonify({"ok": True, "id": sid})


@app.route("/api/clog/dashboard")
def clog_dashboard():
    """One card per active column for the Dashboard: status, last reading, today's totals, latest analysis."""
    require()
    d = _day(request.args.get("date") or now_ist().date().isoformat())
    cards = []
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM clog_columns WHERE active ORDER BY sort, id")
        for r in cur.fetchall():
            c = col_out(r)
            data, _v = _sheet(cur, c["id"], d)
            hours = data.get("hours") or {}
            entered = [(s, k) for s in range(3) for k in range(8) if (hours.get("%d:%d" % (s, k)) or {}).get("vals")]
            signed = _hours_signed(data)
            last = None
            for s, k in reversed(entered):
                vals = hours["%d:%d" % (s, k)]["vals"]
                if any(str(v).strip() != "" for v in vals.values()):
                    pick = c["params"]
                    items = []
                    for p in pick:
                        v = vals.get(p["key"])
                        if v in (None, ""):
                            continue
                        try:
                            f = float(v)
                            bad = (p.get("min") is not None and f < float(p["min"])) or (p.get("max") is not None and f > float(p["max"]))
                        except (TypeError, ValueError):
                            bad = False
                        items.append({"name": p["name"], "unit": p["unit"], "value": v, "bad": bad})
                    shifts = c["shifts"]
                    hh = (int(str(shifts[s])[:2]) + k) % 24
                    last = {"time": "%02d:%s" % (hh, str(shifts[s])[3:]), "items": items}
                    break
            tot = {"feed": 0.0, "top": 0.0, "bottom": 0.0}
            for s in range(3):
                t = (data.get("totals") or {}).get("s%d" % s) or {}
                for key in tot:
                    try:
                        tot[key] += float(t.get(key) or 0)
                    except (TypeError, ValueError):
                        pass
            day = (data.get("signs") or {}).get("day") or {}
            status = "Not started" if not entered else ("Day signed" if day.get("done") else "Running")
            cur.execute("SELECT * FROM samples WHERE area='Column' AND batch_no LIKE %s AND status IN ('Pending Approval','Approved') "
                        "AND components IS NOT NULL ORDER BY sent_at DESC LIMIT 1", ("LOG/%s/%%" % c["id"],))
            sm = cur.fetchone()
            an = None
            if sm and (sm["components"] or {}):
                comps = [(n, float(v)) for n, v in (sm["components"] or {}).items() if str(v).strip() != ""]
                total = round(sum(v for _n, v in comps), 2)
                comps.sort(key=lambda x: -x[1])
                an = {"ar": sm["ar_no"] or "", "at": out_iso(sm["sent_at"]), "status": sm["status"], "total": total,
                      "top": [{"name": n, "pct": v} for n, v in comps[:4]], "all": [{"name": n, "pct": v} for n, v in comps], "bad": abs(total - 100) > 2,
                      "sums": [dict(sum_eval(x, sm["components"] or {}), name=x["name"], spec=sum_spec(x)) for x in (c.get("sums") or [])]}
            cards.append({"id": c["id"], "name": c["name"], "status": status, "hoursSigned": signed, "entered": len(entered),
                          "last": last, "short": (last or {}).get("items", [])[:3], "totals": {k: round(v, 1) for k, v in tot.items() if c["totals"].get(k)}, "analysis": an})
    return jsonify({"date": d.isoformat(), "cards": cards})

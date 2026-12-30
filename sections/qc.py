# SECTION: QC
# VERSION: 1.1
# OWNS: Samples, A.R. numbers, results, approvals, sample edits and history.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'QC'
VERSION = '1.6'

import json
import re
from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ACTIVE,
    ApiError,
    PROCESS,
    PROC_NAMES,
    PROD,
    QCOP,
    QCSUP,
    _page_args,
    allowed_areas,
    allowed_procs,
    audit,
    auto_close,
    check_area,
    check_proc,
    csv_list,
    db,
    get_cfg,
    now_ist,
    num,
    out_iso,
    out_local,
    parse_ts,
    raise_alert,
    require,
    sign,
    to_num)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'areas': ['area_comps'],
    'batches': ['get_batch', 'recalc_yield'],
    'bmr': ['batch_master'],
}

PURPOSES = ("feed", "inprocess", "final")


def extra_tests(cur, proc):
    """Extra tests (such as SAT %) that Admin listed in Master Data → Master Lists → Extra tests. Area/process blank = every process."""
    cur.execute("SELECT name, unit, lo, hi FROM master_items WHERE kind='test' AND active AND (area='' OR area=%s) ORDER BY lower(name)", (proc,))
    return [{"name": r["name"], "unit": r["unit"], "lo": None if r["lo"] is None else float(r["lo"]),
             "hi": None if r["hi"] is None else float(r["hi"])} for r in cur.fetchall()]


def clean_extra(cur, proc, raw, allowed_tests=None):
    """Returns ({name: value}, any_outside_limit). Send-time snapshots may freeze the allowed tests."""
    tests = ({t["name"]: t for t in allowed_tests} if allowed_tests is not None
             else {t["name"]: t for t in extra_tests(cur, proc)})
    out, bad = {}, False
    for k, v in (raw or {}).items():
        if k not in tests:
            raise ApiError("Unknown test: %s" % str(k)[:30])
        x = to_num(v, k, allow_null=True)
        if x is None:
            continue
        out[k] = x
        t = tests[k]
        if (t["lo"] is not None and x < t["lo"]) or (t["hi"] is not None and x > t["hi"]):
            bad = True
    return out, bad


def spec_is_info(cur, bt, b):
    """In-process samples (a reaction step marked 'Info only' by Admin, or purpose 'In-process') only show the limits as a guide."""
    st = b.get("step")
    if st not in (None, ""):
        try:
            _bb, m = batch_master(cur, bt)
            return (m["data"]["steps"][int(st)].get("specMode") or "check") == "info"
        except (IndexError, ValueError, KeyError, TypeError):
            return False
    return str(b.get("purpose") or "") == "inprocess"

def sample_out(r):
    return {"id": r["id"], "sampleNo": r["sample_no"], "no": r["batch_no"], "ar": r["ar_no"] or "",
            "sentAt": out_local(r["sent_at"]), "sentBy": r["sent_by"], "receivedAt": out_local(r["received_at"]),
            "receivedBy": r["received_by"], "comps": r["components"] or {}, "total": num(r["total"]),
            "ratio": num(r["ratio"]), "totalReason": r["total_reason"] or "", "meets": r["meets"],
            "status": r["status"], "enteredBy": r["entered_by"], "enteredAt": out_iso(r["entered_at"]),
            "specInfo": r["spec_info"], "purpose": r["purpose"], "extra": r["extra"] or {},
            "remarks": r["result_remark"] or r["remarks"] or "", "sentRemark": r["sent_remark"] or "",
            "resultRemark": r["result_remark"] or r["remarks"] or "", "area": r["area"] or "", "equip": r["equip"] or "", "source": r.get("sample_source") or (r["area"] or "Reactor"),
            "sampleType": r.get("sample_type") or "", "sampleProcess": r.get("sample_process") or "", "productName": r.get("product_name") or "",
            "selectedTests": r.get("selected_tests") or {},
            "componentNames": ((r.get("spec_snapshot") or {}).get("names") or []),
            "extraNames": [x.get("name") for x in ((r.get("spec_snapshot") or {}).get("extraTests") or [])],
            "decidedBy": r["decided_by"], "decidedAt": out_iso(r["decided_at"]),
            "comment": r["decision_comment"] or "", "version": r["version"]}

def next_ar(cur, cfg):
    """Suggested A.R. number = last entered number of this month + 1 (the QC operator may overwrite it)."""
    prefix = "%s/%s/" % (cfg["arPrefix"], now_ist().strftime("%m%y"))
    cur.execute("SELECT ar_no FROM samples WHERE ar_no LIKE %s ORDER BY ar_at DESC NULLS LAST, id DESC LIMIT 1",
                (prefix.replace("%", "") + "%",))
    r = cur.fetchone()
    n = 0
    if r:
        m = re.search(r"(\d+)\s*$", r["ar_no"])
        n = int(m.group(1)) if m else 0
    return {"prefix": prefix, "next": n + 1}

@app.route("/api/samples", methods=["GET"])
def list_samples():
    """QC history, one page at a time."""
    require(PROD | QCOP)
    q, off, lim = _page_args()
    with db() as conn:
        cur = conn.cursor()
        want = request.args.get("process") or ""
        mine = allowed_procs(g.user)
        procs = [want] if want in mine else mine
        cur.execute("SELECT sm.* FROM samples sm LEFT JOIN batches bb ON bb.batch_no = sm.batch_no AND sm.sample_source='Reactor' AND sm.area='' WHERE "
                    "(bb.process = ANY(%s) OR sm.sample_source IN ('Tank','Other') OR sm.area = ANY(%s)) AND "
                    "(COALESCE(sm.batch_no,'') || ' ' || COALESCE(sm.sample_no,'') || ' ' || COALESCE(sm.ar_no,'') || ' ' || sm.status || ' ' || COALESCE(sm.product_name,'')) ILIKE %s "
                    "ORDER BY sm.id DESC OFFSET %s LIMIT %s", (procs, allowed_areas(g.user), q, off, lim + 1))
        rows = cur.fetchall()
        res = [sample_out(r) for r in rows[:lim]]
        nos = [x["no"] for x in res if x["no"] and x["source"] == "Reactor" and not x["area"]]
        st = {}
        if nos:
            cur.execute("SELECT batch_no, status, process FROM batches WHERE batch_no = ANY(%s)", (nos,))
            rows_b = cur.fetchall()
            st = {r["batch_no"]: r["status"] for r in rows_b}
            pr = {r["batch_no"]: r["process"] for r in rows_b}
        else:
            pr = {}
        for x in res:
            x["batchStatus"] = st.get(x["no"], "")
            x["process"] = pr.get(x["no"], "")
    return jsonify({"rows": res, "hasMore": len(rows) > lim})

def spec_check(cfg, comps, ratio, process=PROCESS):
    """True/False = within / outside the critical control point; None = the component was not entered."""
    if process == PROCESS:
        iba = comps.get("IBA")
        if iba is None:
            return None
        ok = float(iba) >= float(cfg["iba"])
        if ratio is not None:
            ok = ok and cfg["ratioMin"] <= ratio <= cfg["ratioMax"]
        return ok
    v = comps.get(cfg["specComp"])
    if v is None:
        return None
    return float(v) <= float(cfg["specLimit"]) if cfg["specMode"] == "max" else float(v) >= float(cfg["specLimit"])

def spec_text(cfg, process=PROCESS):
    if process == PROCESS:
        return "IBA ≥ %g%%" % cfg["iba"]
    return "%s %s %g%%" % (cfg["specComp"], "NMT" if cfg["specMode"] == "max" else "NLT", cfg["specLimit"])

def clean_comps(cfg, raw):
    names = csv_list(cfg, "qcComps")
    if not isinstance(raw, dict):
        raise ApiError("Enter the component results.")
    comps = {}
    for k in raw:
        if k not in names:
            raise ApiError("Unknown component: %s" % str(k)[:30])
    for n in names:
        val = raw.get(n)
        x = to_num(val, n, allow_null=True, minimum=0)
        if x is not None and x > 100:
            raise ApiError("%s cannot be more than 100." % n)
        comps[n] = x if x is not None else 0.0
    if not any(comps.values()):
        raise ApiError("Enter the component results.")
    total = round(sum(comps.values()), 3)
    return comps, total

def ar_check(cfg, cur, ar, sample_id):
    ar = (ar or "").strip()
    if not ar:
        raise ApiError("Enter the A.R. number.")
    if len(ar) > 40:
        raise ApiError("A.R. number is too long.")
    cur.execute("SELECT id, batch_no FROM samples WHERE ar_no=%s AND id<>%s", (ar, sample_id))
    d = cur.fetchone()
    if d:
        raise ApiError("A.R. number %s is already used (batch %s)." % (ar, d["batch_no"]), 409)
    warn = ""
    try:
        if not re.search(cfg["arRegex"], ar):
            warn = "A.R. number does not match the usual pattern (%s)." % cfg["arRegex"]
    except re.error:
        pass
    return ar, warn

def get_sample(cur, sid, lock=True):
    cur.execute("SELECT * FROM samples WHERE id=%s" + (" FOR UPDATE" if lock else ""), (sid,))
    r = cur.fetchone()
    if not r:
        raise ApiError("Sample not found.", 404)
    return r

def hist(cur, sid, user, action, before, after, reason=""):
    cur.execute("INSERT INTO sample_history (sample_id,user_id,action,before,after,reason) VALUES (%s,%s,%s,%s,%s,%s)",
                (sid, user, action, json.dumps(before) if before is not None else None,
                 json.dumps(after) if after is not None else None, reason))

def reactor_sample_options(cur, bt):
    """Sample choices come from the frozen BMR steps that explicitly instruct sampling."""
    _row, master = batch_master(cur, bt)
    steps = (master or {}).get("data", {}).get("steps", [])
    out = []
    for index, step in enumerate(steps):
        text = str(step.get("text") or "").strip()
        if re.search(r"\bsampl(?:e|ing)\b", text, re.I):
            clean = re.sub(r"^\d+\.\s*", "", text)
            out.append({"step": index, "label": "Step %d — %s" % (index + 1, clean[:110])})
    return out


@app.route("/api/samples/options")
def sample_options():
    u = require(PROD)
    source = str(request.args.get("source") or "")
    out = {"source": source, "sampleTypes": [], "tanks": [], "components": [], "extraTests": []}
    with db() as conn:
        cur = conn.cursor()
        if source == "Reactor":
            no = str(request.args.get("batchNo") or "").strip()
            if no:
                bt = get_batch(cur, no, lock=False)
                check_proc(u, bt["process"])
                out["sampleTypes"] = reactor_sample_options(cur, bt)
        elif source == "Column":
            out["sampleTypes"] = [{"value": x, "label": x} for x in ("Top", "Feed", "Reflux", "Bottom")]
        elif source in ("Tank", "Other", "Flaker"):
            cur.execute("SELECT mi.equipment_id, mi.name, mi.material_name, mat.density "
                        "FROM master_items mi LEFT JOIN master_items mat ON mat.kind='material' AND mat.name=mi.material_name "
                        "WHERE mi.kind='equip' AND mi.equipment_type='Tank' AND mi.active AND mi.equipment_id IS NOT NULL "
                        "ORDER BY mi.name")
            out["tanks"] = [{"id": r["equipment_id"], "name": r["name"], "product": r["material_name"] or "",
                             "density": float(r["density"]) if r["density"] is not None else None} for r in cur.fetchall()]
            cur.execute("SELECT name, lo, hi FROM master_items WHERE kind='qc' AND active ORDER BY lower(name)")
            out["components"] = [{"name": r["name"], "lo": float(r["lo"]) if r["lo"] is not None else None,
                                  "hi": float(r["hi"]) if r["hi"] is not None else None} for r in cur.fetchall()]
            cur.execute("SELECT name, unit, lo, hi FROM master_items WHERE kind='test' AND active ORDER BY lower(name)")
            out["extraTests"] = [{"name": r["name"], "unit": r["unit"],
                                  "lo": float(r["lo"]) if r["lo"] is not None else None,
                                  "hi": float(r["hi"]) if r["hi"] is not None else None} for r in cur.fetchall()]
    return jsonify(out)


def process_spec_snapshot(cur, bt):
    """Freeze the process QC settings at the time the production sample is sent."""
    cfg = dict(get_cfg(cur, bt["process"]))
    return {"area": "", "cfg": cfg, "names": csv_list(cfg, "qcComps"), "limits": None}


def snapshot_area_spec(cur, area, equip):
    """Freeze equipment-specific component names and limits when an area sample is sent."""
    names, limits = area_comps(cur, area, equip)
    cfg = dict(get_cfg(cur))
    cfg["qcComps"] = ",".join(names)
    return {"area": area, "cfg": cfg, "names": names, "limits": limits}


def snapshot_clog_spec(cur, column):
    """Freeze Column Log components, retaining matching Column Master limits without editing that master."""
    names = list(column.get("comps") or [])
    equip = column.get("equipment_name") or column.get("id")
    limits = {}
    cur.execute("SELECT comps FROM col_equipment WHERE name=%s", (equip,))
    master = cur.fetchone()
    if master:
        for item in (master["comps"] or []):
            if item.get("n") in names:
                limits[item["n"]] = {"min": item.get("min"), "max": item.get("max")}
    if not names:
        raise ApiError("Admin has not defined the analysis components for %s yet." % column.get("id"))
    cfg = dict(get_cfg(cur))
    cfg["qcComps"] = ",".join(names)
    cur.execute("SELECT sums FROM clog_columns WHERE id=%s", (column.get("id"),))
    sum_row = cur.fetchone()
    return {"area": "Column", "cfg": cfg, "names": names, "limits": limits,
            "sums": (sum_row["sums"] if sum_row else []) or []}


def sctx(cur, s):
    """Use the immutable send-time QC specification; legacy rows fall back to current settings."""
    snap = s.get("spec_snapshot")
    if isinstance(snap, dict) and snap.get("cfg"):
        cfg = dict(snap["cfg"])
        if s["area"]:
            names = list(snap.get("names") or csv_list(cfg, "qcComps"))
            cfg["qcComps"] = ",".join(names)
            return {"area": s["area"], "cfg": cfg, "proc": s["area"], "bt": None,
                    "limits": snap.get("limits") or {}, "names": names, "extraTests": snap.get("extraTests")}
        bt = get_batch(cur, s["batch_no"], lock=False)
        return {"area": "", "cfg": cfg, "proc": bt["process"], "bt": bt, "limits": None,
                "names": snap.get("names"), "extraTests": snap.get("extraTests")}
    if s["area"]:
        names, limits = area_comps(cur, s["area"], s["equip"])
        cfg = dict(get_cfg(cur))
        cfg["qcComps"] = ",".join(names)
        return {"area": s["area"], "cfg": cfg, "proc": s["area"], "bt": None, "limits": limits, "names": names, "extraTests": None}
    bt = get_batch(cur, s["batch_no"], lock=False)
    return {"area": "", "cfg": get_cfg(cur, bt["process"]), "proc": bt["process"], "bt": bt, "limits": None, "names": None, "extraTests": None}

def column_sum_alerts(cur, s, comps, by):
    """Highlighted sums of a Column (e.g. Alpha + Beta + T+C, NLT 90 %): if a released result does not meet the specification,
    raise an alert for QC and the supervisors (it shows on the Dashboard and the bell, and the Column card turns red)."""
    parts = str(s["batch_no"] or "").split("/")
    if s["area"] != "Column" or len(parts) < 3 or parts[0] != "LOG":
        return
    auto_close(cur, "col_sum", s["batch_no"], s["id"], "Result entered again")
    snap = s.get("spec_snapshot") or {}
    sums = snap.get("sums")
    if sums is None:
        cur.execute("SELECT sums FROM clog_columns WHERE id=%s", (parts[1],))
        r = cur.fetchone()
        sums = (r["sums"] if r else None) or []
    for x in sums:
        v = round(sum(float(comps.get(n) or 0) for n in x["parts"]), 2)
        lo, hi = x.get("lo"), x.get("hi")
        if not x.get("op") or not ((lo is not None and v < float(lo)) or (hi is not None and v > float(hi))):
            continue
        spec = "NLT %g %%" % lo if x["op"] == "NLT" else "NMT %g %%" % hi if x["op"] == "NMT" else "%g - %g %%" % (lo, hi)
        raise_alert(cur, "col_sum", "Column %s: %s = %g %% is outside the specification (%s). Sample A.R. %s." % (parts[1], x["name"], v, spec, s["ar_no"] or "-"),
                    "qc,qc_supervisor,supervisor", s["batch_no"], parts[1], s["id"], "high", by)

def area_meets(comps, limits):
    """None = no limits set by Admin; False = a result is outside a limit; True = all limits met.
    A component left at 0 (not tested) is not checked against its minimum."""
    chk = False
    for n, lim in (limits or {}).items():
        lo, hi = lim.get("min"), lim.get("max")
        if lo is None and hi is None:
            continue
        chk = True
        v = float(comps.get(n) or 0)
        if lim.get("required") and v <= 0:
            return False
        if hi is not None and v > float(hi):
            return False
        if lo is not None and v > 0 and v < float(lo):
            return False
    return True if chk else None

@app.route("/api/batches/<path:no>/samples", methods=["POST"])
def send_sample(no):
    """The production operator records that a sample was sent to QC (time). Active batches only."""
    u = require(PROD)
    b = request.get_json() or {}
    with db() as conn:
        cur = conn.cursor()
        bt = get_batch(cur, no)   # locked: a batch-number correction cannot run at the same time
        check_proc(u, bt["process"])
        if bt["status"] not in ACTIVE:
            raise ApiError("Samples can be sent only for an active batch (Running, Hold or Completed). This batch is %s." % bt["status"])
        sent = parse_ts(b.get("sentAt")) or now_ist()
        if sent > now_ist() + timedelta(minutes=1):
            raise ApiError("Sample sent time cannot be in the future.")
        rmk = str(b.get("remark") or "").strip()[:500]
        purpose = str(b.get("purpose") or "")
        purpose = purpose if purpose in PURPOSES else ""
        info = spec_is_info(cur, bt, b)
        snap = process_spec_snapshot(cur, bt)
        sample_type = str(b.get("sampleType") or "").strip()
        step = b.get("step")
        if step not in (None, ""):
            try:
                step = int(step)
            except (TypeError, ValueError):
                raise ApiError("Select a valid BMR sampling step.")
            options = reactor_sample_options(cur, bt)
            chosen = next((x for x in options if x["step"] == step), None)
            if not chosen:
                raise ApiError("This sample type is not in the selected batch's BMR sampling instructions.")
            if sample_type and sample_type != chosen["label"]:
                raise ApiError("This sample type is not in the selected batch's BMR sampling instructions.")
            sample_type = chosen["label"]
            snap["sampleStep"] = step
        elif sample_type:
            raise ApiError("Select the sample type from the BMR sampling instructions.")
        else:
            sample_type = "Sample"
        cur.execute("INSERT INTO samples (batch_no,sample_type,sent_at,sent_by,status,sent_remark,purpose,spec_info,spec_snapshot,sample_source,product_name,sample_process) "
                    "VALUES (%s,%s,%s,%s,'Sent',%s,%s,%s,%s::jsonb,'Reactor',%s,%s) RETURNING id",
                    (no, sample_type, sent, u["id"], rmk, purpose or ("inprocess" if info else ""), info, json.dumps(snap),
                     bt.get("product") or "", bt["process"]))
        sid = cur.fetchone()["id"]
        hist(cur, sid, u["id"], "SENT", None, {"status": "Sent", "batch": no, "purpose": purpose or ("inprocess" if info else "")}, rmk)
        auto_close(cur, "sample_due", no, note="Sample sent by " + u["id"])
        audit(cur, "SAMPLE SENT", "%s: sample #%s sent to QC%s" % (no, sid, (" | remark: " + rmk) if rmk else ""))
    return jsonify({"ok": True, "id": sid})

@app.route("/api/samples/send", methods=["POST"])
def send_unified_sample():
    """Send a Tank or Other sample. Its component/test selection is frozen at send time."""
    u = require(PROD)
    b = request.get_json() or {}
    source = str(b.get("source") or "")
    if source not in ("Tank", "Other"):
        raise ApiError("This endpoint accepts Tank or Other samples only.")
    sent = parse_ts(b.get("sentAt")) or now_ist()
    if sent > now_ist() + timedelta(minutes=1):
        raise ApiError("Sample sent time cannot be in the future.")
    sample_type = str(b.get("sampleType") or "").strip()
    if not sample_type or len(sample_type) > 80:
        raise ApiError("Enter the sample type.")
    remark = str(b.get("remark") or "").strip()[:500]
    batch_no = str(b.get("batchNo") or "").strip()[:80] or None
    equip, product = "", ""
    with db() as conn:
        cur = conn.cursor()
        if source == "Tank":
            equipment_id = str(b.get("equipmentId") or "").strip()
            cur.execute("SELECT mi.name, mi.equipment_id, mi.material_name, mi.active, mat.name AS linked_product "
                        "FROM master_items mi LEFT JOIN master_items mat ON mat.kind='material' AND mat.name=mi.material_name "
                        "WHERE mi.kind='equip' AND mi.equipment_type='Tank' AND mi.equipment_id=%s", (equipment_id,))
            tank = cur.fetchone()
            if not tank or not tank["active"]:
                raise ApiError("Select an active Tank from Master Lists.")
            equip = tank["name"]
            product = tank["linked_product"] or ""
            batch_no = None
        else:
            if not batch_no:
                raise ApiError("Enter the batch number for an Other sample.")
        cur.execute("SELECT name, unit, lo, hi FROM master_items WHERE kind='qc' AND active ORDER BY lower(name)")
        components = cur.fetchall()
        selected = b.get("components")
        if not isinstance(selected, list) or not selected:
            raise ApiError("Select at least one QC component.")
        comp_map = {r["name"]: r for r in components}
        if any(n not in comp_map for n in selected) or len(set(selected)) != len(selected):
            raise ApiError("One or more selected QC components are no longer active. Refresh and select again.")
        limits = {n: {"min": num(comp_map[n]["lo"]), "max": num(comp_map[n]["hi"])} for n in selected}
        cur.execute("SELECT name, unit, lo, hi FROM master_items WHERE kind='test' AND active ORDER BY lower(name)")
        tests = cur.fetchall()
        test_map = {r["name"]: r for r in tests}
        selected_extra = b.get("extraTests") or []
        if not isinstance(selected_extra, list) or any(n not in test_map for n in selected_extra) or len(set(selected_extra)) != len(selected_extra):
            raise ApiError("One or more selected Extra tests are no longer active. Refresh and select again.")
        extra_snapshot = [{"name": n, "unit": test_map[n]["unit"], "lo": num(test_map[n]["lo"]), "hi": num(test_map[n]["hi"])} for n in selected_extra]
        cfg = dict(get_cfg(cur))
        cfg["qcComps"] = ",".join(selected)
        snap = {"area": source, "cfg": cfg, "names": selected, "limits": limits, "extraTests": extra_snapshot}
        cur.execute("INSERT INTO samples (batch_no,sample_type,sent_at,sent_by,status,sent_remark,area,equip,operator,spec_snapshot,sample_source,product_name,selected_tests) "
                    "VALUES (%s,%s,%s,%s,'Sent',%s,%s,%s,%s,%s::jsonb,%s,%s,%s::jsonb) RETURNING id",
                    (batch_no, sample_type, sent, u["id"], remark, source, equip, u["id"], json.dumps(snap), source, product,
                     json.dumps({"components": selected, "extra": selected_extra})))
        sid = cur.fetchone()["id"]
        hist(cur, sid, u["id"], "SENT", None, {"status": "Sent", "source": source, "equipment": equip, "batch": batch_no,
             "sampleType": sample_type, "product": product, "components": selected, "extraTests": selected_extra}, remark)
        audit(cur, "SAMPLE SENT", "%s%s%s: sample #%s sent to QC%s" %
              (source, (" " + equip) if equip else "", (" " + batch_no) if batch_no else "", sid, (" | remark: " + remark) if remark else ""))
    return jsonify({"ok": True, "id": sid, "batchNo": batch_no or ""})


@app.route("/api/samples/<int:sid>/receive", methods=["POST"])
def receive_sample(sid):
    """QC Operator: A.R. number (suggested = last entered + 1, always editable), received time and receiver."""
    u = require(QCOP)
    b = request.get_json() or {}
    with db() as conn:
        cur = conn.cursor()
        cfg = get_cfg(cur)
        s = get_sample(cur, sid)
        if s["status"] != "Sent":
            raise ApiError("This sample is already received.")
        ar, warn = ar_check(cfg, cur, b.get("ar"), sid)
        rec = parse_ts(b.get("receivedAt")) or now_ist()
        cur.execute("UPDATE samples SET ar_no=%s, ar_at=now(), received_at=%s, received_by=%s, status='Received' WHERE id=%s",
                    (ar, rec, u["id"], sid))
        hist(cur, sid, u["id"], "RECEIVED", {"status": "Sent", "ar": s["ar_no"] or ""},
             {"status": "Received", "ar": ar}, "")
        audit(cur, "SAMPLE RECEIVED", "%s: sample #%s A.R. %s" % (s["batch_no"], sid, ar))
    return jsonify({"ok": True, "warning": warn})

@app.route("/api/samples/<int:sid>/result", methods=["POST"])
def sample_result(sid):
    """QC Operator: all component results. Saves for QC Supervisor approval."""
    u = require(QCOP)
    b = request.get_json() or {}
    with db() as conn:
        cur = conn.cursor()
        s = get_sample(cur, sid)
        cx = sctx(cur, s)
        proc, cfg = cx["proc"], cx["cfg"]
        if s["status"] not in ("Received", "Pending Approval", "Rejected"):
            raise ApiError("Receive the sample first." if s["status"] == "Sent" else "Result is already approved. Ask the QC Supervisor to modify it.")
        if s["status"] == "Pending Approval" and u["role"] == "qc":
            raise ApiError("Result already submitted. The QC Supervisor can modify it.", 403)
        comps, total = clean_comps(cfg, b.get("comps"))
        reason = str(b.get("totalReason") or "").strip()
        if abs(total - 100) > float(cfg["totalTol"]) and not reason:
            raise ApiError("Total is %g%%. It must be 100 ± %g%% — otherwise write the reason." % (total, cfg["totalTol"]))
        ratio = None if cx["area"] else to_num(b.get("ratio"), "Ratio", allow_null=True, minimum=0)
        meets = area_meets(comps, cx["limits"]) if cx["area"] else spec_check(cfg, comps, ratio, proc)
        extra, xbad = clean_extra(cur, proc, b.get("extra"), cx.get("extraTests"))
        if s["spec_info"]:
            meets = None
        elif xbad:
            meets = False
        rmk = str(b.get("remark") if b.get("remark") is not None else (b.get("remarks") or "")).strip()[:500]
        cur.execute("UPDATE samples SET components=%s, total=%s, ratio=%s, total_reason=%s, meets=%s, "
                    "status='Pending Approval', entered_by=%s, entered_at=now(), remarks=%s, result_remark=%s, extra=%s, version=version+1 WHERE id=%s",
                    (json.dumps(comps), total, ratio, reason, meets, u["id"], rmk, rmk, json.dumps(extra), sid))
        hist(cur, sid, u["id"], "RESULT ENTERED", {"status": s["status"], "components": s["components"] or {}},
             {"status": "Pending Approval", "components": comps, "total": total, "meets": meets}, reason)
        if cx["area"]:
            audit(cur, "QC RESULT", "%s %s %s: sample #%s A.R. %s · total %g%% · %s%s" %
                  (cx["area"], s["equip"], s["batch_no"], sid, s["ar_no"], total,
                   "within limits" if meets else "OUT OF LIMITS" if meets is False else "no limits set", (" | remark: " + rmk) if rmk else ""))
            column_sum_alerts(cur, s, comps, u["id"])
            if meets is False:
                raise_alert(cur, "qc_oos", "%s %s (%s): sample A.R. %s is OUT OF LIMITS." % (cx["area"], s["equip"], s["batch_no"], s["ar_no"]),
                            "qc_supervisor", None if s["area"] in ("Tank", "Other") else s["batch_no"], s["equip"], sid, "high", u["id"])
        else:
            sc = "IBA" if proc == PROCESS else cfg["specComp"]
            audit(cur, "QC RESULT", "%s: sample #%s A.R. %s · %s %g%% · total %g%% · %s%s" %
                  (s["batch_no"], sid, s["ar_no"], sc, comps.get(sc, 0), total, "meets limits" if meets else "OUT OF SPEC" if meets is False else "no " + sc,
                   (" | remark: " + rmk) if rmk else ""))
            if meets is False:
                raise_alert(cur, "qc_oos", "%s: sample A.R. %s is OUT OF SPECIFICATION (%s %g%%, limit %s)." %
                            (s["batch_no"], s["ar_no"], sc, comps.get(sc, 0), spec_text(cfg, proc)),
                            "qc_supervisor", None if s["area"] in ("Tank", "Other") else s["batch_no"], None, sid, "high", u["id"])
            recalc_yield(cur, cfg, s["batch_no"])
    return jsonify({"ok": True, "meets": meets})

def alert_batch(s):
    """Batch number stored on a sample's alerts (Tank/Other alerts have none; they are matched by sample id)."""
    return None if s["area"] in ("Tank", "Other") else s["batch_no"]

def cfg_for_sample(cur, s):
    return sctx(cur, s)["cfg"]

def approve_core(cur, cfg, u, s, comment):
    cur.execute("UPDATE samples SET status='Approved', decided_by=%s, decided_at=now(), decision_comment=%s WHERE id=%s",
                (u["id"], comment, s["id"]))
    auto_close(cur, "qc_oos", alert_batch(s), s["id"], "Decision by " + u["id"])
    hist(cur, s["id"], u["id"], "APPROVED", {"status": s["status"]},
         {"status": "Approved", "decidedBy": u["id"]}, comment)
    audit(cur, "QC APPROVED", "%s%s: sample #%s A.R. %s%s" % ((s["area"] + " " + s["equip"] + " ") if s["area"] else "", s["batch_no"], s["id"], s["ar_no"], (" | " + comment) if comment else ""))
    if not s["area"]:
        recalc_yield(cur, cfg, s["batch_no"], audit_it=True)

@app.route("/api/samples/<int:sid>/decision", methods=["POST"])
def sample_decision(sid):
    u = require(QCSUP)
    b = request.get_json() or {}
    d, comment = b.get("decision"), str(b.get("comment") or "").strip()
    if d not in ("Approved", "Rejected"):
        raise ApiError("Invalid decision.")
    with db() as conn:
        cur = conn.cursor()
        s = get_sample(cur, sid)
        cfg = cfg_for_sample(cur, s)
        if s["status"] != "Pending Approval":
            raise ApiError("Only a result waiting for approval can be decided.")
        u = sign(cur, u, b, QCSUP)
        if d == "Approved":
            if s["meets"] is False and not comment:
                raise ApiError("This result is out of specification. Write a comment to approve it.")
            approve_core(cur, cfg, u, s, comment)
        else:
            if not comment:
                raise ApiError("Write the reason for rejecting (retest needed).")
            cur.execute("UPDATE samples SET status='Rejected', decided_by=%s, decided_at=now(), decision_comment=%s WHERE id=%s",
                        (u["id"], comment, sid))
            auto_close(cur, "qc_oos", alert_batch(s), sid, "Rejected by " + u["id"])
            hist(cur, sid, u["id"], "REJECTED", {"status": s["status"]},
                 {"status": "Rejected", "decidedBy": u["id"]}, comment)
            audit(cur, "QC REJECTED", "%s%s: sample #%s A.R. %s | %s" % ((s["area"] + " " + s["equip"] + " ") if s["area"] else "", s["batch_no"], sid, s["ar_no"], comment))
            if not s["area"]:
                recalc_yield(cur, cfg, s["batch_no"])
    return jsonify({"ok": True})

@app.route("/api/samples/approve-all", methods=["POST"])
def approve_all():
    """One click: approves every pending result that is within specification. Red (out-of-spec) results are left out."""
    u = require(QCSUP)
    b = request.get_json() or {}
    with db() as conn:
        cur = conn.cursor()
        cfg = get_cfg(cur)
        u = sign(cur, u, b, QCSUP)
        process = str(b.get("process") or "")
        if process not in PROC_NAMES:
            raise ApiError("Select one process before using bulk approval.")
        q = ("SELECT sm.* FROM samples sm JOIN batches bb ON bb.batch_no=sm.batch_no AND sm.sample_source='Reactor' AND sm.area='' "
             "WHERE sm.status='Pending Approval' AND (sm.meets IS TRUE OR sm.spec_info) AND bb.process=%s")
        p = [process]
        if b.get("batch"):
            q += " AND sm.batch_no=%s"
            p.append(b["batch"])
        cur.execute(q + " ORDER BY sm.id FOR UPDATE OF sm", p)
        rows = cur.fetchall()
        for s in rows:
            approve_core(cur, cfg_for_sample(cur, s), u, s, "Approve-all")
        left_q = ("SELECT count(*) AS n FROM samples sm JOIN batches bb ON bb.batch_no=sm.batch_no AND sm.sample_source='Reactor' AND sm.area='' "
                  "WHERE sm.status='Pending Approval' AND sm.meets IS NOT TRUE AND NOT sm.spec_info AND bb.process=%s")
        left_p = [process]
        if b.get("batch"):
            left_q += " AND sm.batch_no=%s"
            left_p.append(b["batch"])
        cur.execute(left_q, left_p)
        left = cur.fetchone()["n"]
        audit(cur, "QC APPROVE ALL", "%d approved, %d left for individual review" % (len(rows), left))
    return jsonify({"ok": True, "approved": len(rows), "left": left})

@app.route("/api/samples/<int:sid>/edit", methods=["POST"])
def sample_edit(sid):
    """QC Supervisor modifies a result (with a reason) and re-approves it. After release only Admin may do this."""
    u = require(QCSUP)
    b = request.get_json() or {}
    reason = str(b.get("reason") or "").strip()
    if not reason:
        raise ApiError("Write the reason for the change.")
    with db() as conn:
        cur = conn.cursor()
        s = get_sample(cur, sid)
        cx = sctx(cur, s)
        bt, proc, cfg = cx["bt"], cx["proc"], cx["cfg"]
        if s["status"] not in ("Approved", "Pending Approval"):
            raise ApiError("Only entered results can be modified.")
        if bt is not None and bt["status"] == "Released" and u["role"] != "admin":
            raise ApiError("Batch is released. Only Admin can correct this result.", 403)
        u = sign(cur, u, b, QCSUP)
        comps, total = clean_comps(cfg, b.get("comps"))
        treason = str(b.get("totalReason") or "").strip()
        if abs(total - 100) > float(cfg["totalTol"]) and not treason:
            raise ApiError("Total is %g%%. It must be 100 ± %g%% — otherwise write the reason." % (total, cfg["totalTol"]))
        ratio = None if cx["area"] else to_num(b.get("ratio"), "Ratio", allow_null=True, minimum=0)
        meets = area_meets(comps, cx["limits"]) if cx["area"] else spec_check(cfg, comps, ratio, proc)
        extra, xbad = clean_extra(cur, proc, b.get("extra"), cx.get("extraTests")) if "extra" in b else (s["extra"] or {}, False)
        if s["spec_info"]:
            meets = None
        elif xbad:
            meets = False
        was_approved = s["status"] == "Approved"
        ar = s["ar_no"]
        ar_changed = bool(b.get("ar")) and b["ar"] != s["ar_no"]
        if ar_changed:
            ar, _ = ar_check(cfg, cur, b["ar"], sid)
        cur.execute("UPDATE samples SET ar_no=%s, ar_at=CASE WHEN %s THEN now() ELSE ar_at END, components=%s, total=%s, ratio=%s, "
                    "total_reason=%s, meets=%s, status='Approved', decided_by=%s, decided_at=now(), decision_comment=%s, extra=%s, "
                    "version=version+1 WHERE id=%s",
                    (ar, ar_changed, json.dumps(comps), total, ratio, treason, meets, u["id"], "Modified: " + reason, json.dumps(extra), sid))
        hist(cur, sid, u["id"], "MODIFIED", {"status": s["status"], "components": s["components"] or {}, "ar": s["ar_no"]},
             {"status": "Approved", "components": comps, "ar": ar, "meets": meets}, reason)
        audit(cur, "QC RESULT MODIFIED", "%s: sample #%s A.R. %s | %s" % (s["batch_no"], sid, ar, reason))
        auto_close(cur, "qc_oos", alert_batch(s), sid, "Modified and re-approved by " + u["id"])
        column_sum_alerts(cur, s, comps, u["id"])
        if meets is False:
            sc = "IBA" if proc == PROCESS else cfg.get("specComp", "")
            raise_alert(cur, "qc_oos", ("%s: sample A.R. %s is OUT OF SPECIFICATION after modification (%s %g%%)." %
                        (s["batch_no"], ar, sc, comps.get(sc, 0))) if not cx["area"] else
                        ("%s %s (%s): sample A.R. %s is OUT OF LIMITS after modification." % (cx["area"], s["equip"], s["batch_no"], ar)),
                        "qc_supervisor", None if s["area"] in ("Tank", "Other") else s["batch_no"], None, sid, "high", u["id"])
        if was_approved:
            raise_alert(cur, "result_modified", "%s: approved result of sample A.R. %s was modified by %s. Reason: %s" %
                        (s["batch_no"], ar, u["id"], reason), "supervisor,qc_supervisor", None if s["area"] in ("Tank", "Other") else s["batch_no"], None, sid, "warning", u["id"])
        if not cx["area"]:
            recalc_yield(cur, cfg, s["batch_no"], audit_it=True)
    return jsonify({"ok": True, "meets": meets})

@app.route("/api/samples/<int:sid>/history")
def sample_history(sid):
    u = require(PROD | QCOP)
    with db() as conn:
        cur = conn.cursor()
        s = get_sample(cur, sid, lock=False)
        if s.get("area") in ("Column", "Flaker"):
            check_area(u, s["area"])
        elif s.get("sample_source") == "Reactor" and s.get("batch_no"):
            bt = get_batch(cur, s["batch_no"], lock=False)
            check_proc(u, bt["process"])
        cur.execute("SELECT * FROM sample_history WHERE sample_id=%s ORDER BY id", (sid,))
        return jsonify({"history": [{"at": out_iso(r["at"]), "user": r["user_id"], "action": r["action"],
                                     "before": r["before"], "after": r["after"], "reason": r["reason"] or ""}
                                    for r in cur.fetchall()]})

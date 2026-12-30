# SECTION: Shift handover
# VERSION: 1.0
# OWNS: Shift handover submit and accept/reject.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Shift handover'
VERSION = '1.0'

import json
from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ALL_ACCESS,
    AREAS,
    ApiError,
    PROCESS,
    PROC_NAMES,
    roster_ids,
    roster_key,
    audit,
    check_area,
    check_proc,
    db,
    get_cfg,
    next_shift,
    now_ist,
    num,
    out_iso,
    out_local,
    raise_alert,
    require,
    shift_of,
    sign)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'areas': ['area_snapshot'],
    'dashboard': ['reactor_stats'],
}

MAX_INCOMING = 3
PLANT = "Plant"                      # process name used by the supervisor's whole-plant handover

def handover_out(r):
    inc = r.get("incomings") or [r["incoming"]]
    return {"id": r["id"], "process": r["process"], "kind": r.get("kind") or "operator", "outgoing": r["outgoing"], "incoming": r["incoming"], "incomings": inc,
            "shiftFrom": r["shift_from"], "shiftTo": r["shift_to"], "submittedAt": out_iso(r["submitted_at"]),
            "remarks": r["remarks"] or "", "snapshot": r["snapshot"] or {}, "status": r["status"],
            "decidedBy": r["decided_by"], "decidedAt": out_iso(r["decided_at"]), "rejectReason": r["reject_reason"] or ""}

def _incomings(b):
    raw = b.get("incomings")
    if raw is None:
        raw = [b.get("incoming")]
    if not isinstance(raw, list):
        raise ApiError("Choose the incoming person.")
    ids = []
    for x in raw:
        x = str(x or "").strip()
        if x and x not in ids:
            ids.append(x)
    if not ids:
        raise ApiError("Choose the incoming person.")
    if len(ids) > MAX_INCOMING:
        raise ApiError("Choose at most %d people." % MAX_INCOMING)
    return ids

def _reactor_rows(cur, cfg, P, row_rem, now):
    rows = []
    for r in reactor_stats(cur, cfg, P):
        row = {"reactor": r["reactor"], "status": r["status"], "no": r["activeBatch"], "lastTemp": None, "lastAt": "",
               "samplesPending": 0, "vacantSince": r["vacantSince"], "vacantMin": None, "note": r["manualNote"],
               "remark": str(row_rem.get(r["reactor"]) or "").strip()[:300]}
        if r["vacantSince"] and r["status"] == "Available":
            row["vacantMin"] = int((now - datetime.fromisoformat(r["vacantSince"])).total_seconds() // 60)
        if r["activeBatch"]:
            cur.execute("SELECT temp, param2, at FROM temperature_readings WHERE batch_no=%s ORDER BY at DESC, id DESC LIMIT 1", (r["activeBatch"],))
            lt = cur.fetchone()
            if lt:
                row["lastTemp"], row["lastAt"], row["lastP2"] = num(lt["temp"]), out_local(lt["at"]), num(lt["param2"])
            cur.execute("SELECT count(*) AS n FROM samples WHERE batch_no=%s AND area='' AND status IN ('Sent','Received','Pending Approval')", (r["activeBatch"],))
            row["samplesPending"] = cur.fetchone()["n"]
        rows.append(row)
    return rows

def _open_alerts(cur, P):
    cur.execute("SELECT count(*) AS n FROM alerts a JOIN batches b ON b.batch_no = a.batch_no "
                "WHERE a.status='Open' AND a.kind IN ('param','sample_due','reading_overdue') AND b.process=%s", (P,))
    return cur.fetchone()["n"]

def _sub(row_rem, prefix):
    return {k.split("|", 1)[1]: v for k, v in row_rem.items() if isinstance(k, str) and k.startswith(prefix + "|")}

def _plant_snapshot(cur, row_rem, now):
    """Whole plant: every reactor of every process, Column and Flaker, status of each equipment with an editable remark, plus operators on duty."""
    procs = []
    for p in PROC_NAMES:
        cfg = get_cfg(cur, p)
        procs.append({"process": p, "pLabel": cfg["pLabel"], "pUnit": cfg["pUnit"], "rows": _reactor_rows(cur, cfg, p, _sub(row_rem, p), now), "openAlerts": _open_alerts(cur, p)})
    areas = []
    for a in AREAS:
        sn = area_snapshot(cur, a, _sub(row_rem, a))
        sn["area"] = a
        areas.append(sn)
    return {"plant": True, "processes": procs, "areas": areas, "roster": roster_ids(cur, "prod"), "shiftKey": roster_key()}

@app.route("/api/handovers", methods=["POST"])
def handover_submit():
    u = require({"operator", "supervisor", "admin"})
    b = request.get_json() or {}
    remarks = str(b.get("remarks") or "").strip()
    row_rem = b.get("rowRemarks") if isinstance(b.get("rowRemarks"), dict) else {}
    PROCESS_ = b.get("process") or PROCESS
    plant = PROCESS_ == PLANT
    ids = _incomings(b)
    if plant:
        if u["role"] not in ("supervisor", "admin"):
            raise ApiError("Only a Shift Supervisor hands over the whole plant.", 403)
    else:
        if u["role"] not in ("operator", "admin"):
            raise ApiError("Operators hand over their own section.", 403)
        if PROCESS_ not in ALL_ACCESS:
            raise ApiError("Unknown process.")
        if PROCESS_ in AREAS:
            check_area(u, PROCESS_)
        else:
            check_proc(u, PROCESS_)
    with db() as conn:
        cur = conn.cursor()
        for incoming in ids:
            cur.execute("SELECT role, active, processes FROM app_users WHERE id=%s", (incoming,))
            t = cur.fetchone()
            if plant:
                if not t or not t["active"] or t["role"] != "supervisor":
                    raise ApiError("%s is not an active Shift Supervisor." % incoming)
            else:
                if not t or not t["active"] or t["role"] != "operator":
                    raise ApiError("Choose the incoming Production Operator(s).")
                acc = [x for x in (t["processes"] or "").split(",") if x in ALL_ACCESS]
                if acc and PROCESS_ not in acc:          # empty access list = all sections
                    raise ApiError("%s is not assigned to %s. Choose an operator assigned to this section." % (incoming, PROCESS_))
            if incoming == u["id"]:
                raise ApiError("The incoming person must be a different person.")
        cur.execute("SELECT 1 FROM handovers WHERE process=%s AND status='Pending'", (PROCESS_,))
        if cur.fetchone():
            raise ApiError("A handover for %s is already waiting for acceptance. Cancel it first if nobody is coming." % PROCESS_, 409)
        now = now_ist()
        cur_shift = shift_of(now)
        if plant:
            snap = _plant_snapshot(cur, row_rem, now)
        elif PROCESS_ in AREAS:
            snap = area_snapshot(cur, PROCESS_, row_rem)
        else:
            cfg = get_cfg(cur, PROCESS_)
            snap = {"reactors": _reactor_rows(cur, cfg, PROCESS_, row_rem, now), "openAlerts": _open_alerts(cur, PROCESS_), "pLabel": cfg["pLabel"], "pUnit": cfg["pUnit"]}
        cur.execute("INSERT INTO handovers (process,kind,outgoing,incoming,incomings,shift_from,shift_to,remarks,snapshot) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
                    (PROCESS_, "supervisor" if plant else "operator", u["id"], ids[0], json.dumps(ids), cur_shift, next_shift(cur_shift), remarks, json.dumps(snap)))
        hid = cur.fetchone()["id"]
        audit(cur, "HANDOVER SUBMITTED", "#%s [%s] %s → %s (shift %s → %s)%s" % (hid, PROCESS_, u["id"], ", ".join(ids), cur_shift, next_shift(cur_shift),
                                                                              (" | " + remarks) if remarks else ""))
    return jsonify({"ok": True, "id": hid})

@app.route("/api/handovers/<int:hid>/decision", methods=["POST"])
def handover_decision(hid):
    u = require({"operator", "supervisor", "admin"})
    b = request.get_json() or {}
    d, reason = b.get("decision"), str(b.get("reason") or "").strip()
    if d not in ("Confirmed", "Rejected"):
        raise ApiError("Invalid decision.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM handovers WHERE id=%s FOR UPDATE", (hid,))
        h = cur.fetchone()
        if not h:
            raise ApiError("Handover not found.", 404)
        if h["status"] != "Pending":
            who = (" by " + h["decided_by"]) if h["decided_by"] and h["status"] == "Confirmed" else ""
            raise ApiError("This handover is already %s%s. A decision is final." % (h["status"].lower(), who))
        inc = h["incomings"] or [h["incoming"]]
        if d == "Rejected" and not reason:
            raise ApiError("Write the reason for declining.")
        if d == "Confirmed":
            u = sign(cur, u, b)          # the incoming person may sign with their own MPIN at another person's screen
        if u["id"] not in inc and u["role"] != "admin":
            raise ApiError("Only the incoming person (%s) can accept or decline." % ", ".join(inc), 403)
        if d == "Confirmed":
            cur.execute("UPDATE handovers SET status='Confirmed', incoming=%s, decided_by=%s, decided_at=now() WHERE id=%s", (u["id"], u["id"], hid))
            audit(cur, "HANDOVER CONFIRMED", "#%s %s → %s (took charge; asked: %s)" % (hid, h["outgoing"], u["id"], ", ".join(inc)))
            return jsonify({"ok": True})
        left = [x for x in inc if x != u["id"]]
        if left:
            cur.execute("UPDATE handovers SET incomings=%s, incoming=%s WHERE id=%s", (json.dumps(left), left[0], hid))
            audit(cur, "HANDOVER DECLINED", "#%s %s declined (still waiting for: %s) | %s" % (hid, u["id"], ", ".join(left), reason))
            return jsonify({"ok": True, "stillPending": True})
        cur.execute("UPDATE handovers SET status='Rejected', decided_by=%s, decided_at=now(), reject_reason=%s WHERE id=%s", (u["id"], reason, hid))
        audit(cur, "HANDOVER REJECTED", "#%s %s → %s | %s" % (hid, h["outgoing"], u["id"], reason))
        raise_alert(cur, "handover_rejected", "Handover #%s from %s was REJECTED by %s: %s" % (hid, h["outgoing"], u["id"], reason), "supervisor", None, None, hid, "high", u["id"])
    return jsonify({"ok": True})

@app.route("/api/handovers/<int:hid>/cancel", methods=["POST"])
def handover_cancel(hid):
    """The sender withdraws a handover nobody has accepted yet (for example the reliever did not come) and stays in charge."""
    u = require({"operator", "supervisor", "admin"})
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM handovers WHERE id=%s FOR UPDATE", (hid,))
        h = cur.fetchone()
        if not h:
            raise ApiError("Handover not found.", 404)
        if h["status"] != "Pending":
            raise ApiError("This handover is already %s." % h["status"].lower())
        if u["id"] != h["outgoing"] and u["role"] != "admin":
            raise ApiError("Only the person who sent it can cancel it.", 403)
        cur.execute("UPDATE handovers SET status='Cancelled', decided_by=%s, decided_at=now() WHERE id=%s", (u["id"], hid))
        audit(cur, "HANDOVER CANCELLED", "#%s [%s] %s withdrew it" % (hid, h["process"], u["id"]))
    return jsonify({"ok": True})

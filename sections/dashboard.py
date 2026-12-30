# SECTION: Dashboard
# VERSION: 1.0
# OWNS: Dashboard state, change polling (/api/ping), reactor stats, search, alert closing.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Dashboard'
VERSION = '1.1'

from datetime import datetime, timedelta, timezone
import json
import pdefs
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ACTIVE,
    ALL_ACCESS,
    AREAS,
    ApiError,
    PROCESS,
    PROC_NAMES,
    PROD,
    RECENT_PER_PROCESS,
    SUP,
    alert_out,
    allowed_areas,
    allowed_procs,
    audit,
    csv_list,
    db,
    get_all_cfg,
    get_cfg,
    maybe_refresh_alerts,
    now_ist,
    num,
    out_iso,
    require,
    shift_of)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'batches': ['fetch_batches', 'transfer_pool'],
    'handover': ['handover_out'],
    'users': ['users_list'],
    'roster': ['roster_state'],
    'e1': ['ui_settings'],
    'qc': ['next_ar', 'sample_out', 'extra_tests'],
}

def reactor_stats(cur, cfg, process=PROCESS):
    """Status, vacant time and utilisation for each reactor."""
    now = now_ist()
    window = timedelta(days=30)
    w0 = now - window
    cur.execute("SELECT reactor, status, note, by_user, at FROM reactor_status")
    manual = {r["reactor"]: r for r in cur.fetchall()}
    cur.execute("SELECT batch_no, reactor, status, start_at, end_at, vacant_from FROM batches "
                "WHERE process=%s AND (status <> 'Cancelled' OR vacant_from IS NOT NULL) ORDER BY start_at", (process,))
    rows = cur.fetchall()
    out = []
    for rc in csv_list(cfg, "reactors"):
        bs = [b for b in rows if b["reactor"] == rc and b["start_at"]]
        active = next((b for b in bs if b["status"] in ACTIVE), None)
        m = manual.get(rc)
        if active:
            status = {"Running": "Running", "Hold": "Hold", "Completed": "Awaiting verification"}[active["status"]]
        elif m and m["status"] != "Available":
            status = m["status"]
        else:
            status = "Available"
        vacant_total = 0.0
        for i, b in enumerate(bs):
            if b["vacant_from"]:
                nxt = bs[i + 1]["start_at"] if i + 1 < len(bs) else None
                end = nxt or (now if not active else None)
                if end and end > b["vacant_from"]:
                    vacant_total += (end - b["vacant_from"]).total_seconds() / 3600
        last = next((b for b in reversed(bs) if b["vacant_from"]), None)
        vacant_since = last["vacant_from"] if (last and not active and bs and bs[-1] is last) else None
        occ = 0.0
        for b in bs:
            s = max(b["start_at"], w0)
            e = min(b["vacant_from"] or (now if b["status"] in ACTIVE else b["end_at"] or b["start_at"]), now)
            if e > s:
                occ += (e - s).total_seconds()
        cycles = [(b["end_at"] - b["start_at"]).total_seconds() / 3600 for b in bs if b["end_at"] and b["status"] != "Cancelled"]
        out.append({"process": process, "reactor": rc, "status": status, "manualNote": (m["note"] if m else "") or "",
                    "activeBatch": active["batch_no"] if active else "",
                    "vacantSince": out_iso(vacant_since), "vacantTotalH": round(vacant_total, 1),
                    "batches": len([b for b in bs if b["status"] != "Cancelled"]),
                    "avgCycleH": round(sum(cycles) / len(cycles), 1) if cycles else None,
                    "utilPct": round(100 * occ / window.total_seconds(), 1)})
    return out

def change_token(cur):
    cur.execute("SELECT (SELECT COALESCE(max(id),0) FROM audit_log) a, (SELECT COALESCE(max(id),0) FROM alerts) b, "
                "(SELECT count(*) FROM alerts WHERE status='Open') c, (SELECT COALESCE(max(id),0) FROM samples) d, "
                "(SELECT COALESCE(max(id),0) FROM col_readings) e, (SELECT COALESCE(max(id),0) FROM flaker_entries) f, "
                "(SELECT COALESCE(max(id),0) FROM handovers) h")
    r = cur.fetchone()
    return "%s-%s-%s-%s-%s-%s-%s" % (r["a"], r["b"], r["c"], r["d"], r["e"], r["f"], r["h"])

@app.route("/api/ping")
def ping():
    require()
    with db() as conn:
        cur = conn.cursor()
        maybe_refresh_alerts(cur, get_cfg(cur))
        return jsonify({"token": change_token(cur)})

@app.route("/api/state")
def state():
    u = require()
    with db() as conn:
        cur = conn.cursor()
        cfgs = get_all_cfg(cur)
        cfg = cfgs[PROCESS]
        mine = allowed_procs(u)
        maybe_refresh_alerts(cur, cfg, force=True)
        cur.execute("SELECT batch_no FROM batches WHERE process = ANY(%s) AND status IN ('Running','Hold','Completed','Verified') "
                    "UNION SELECT batch_no FROM (SELECT batch_no, row_number() OVER (PARTITION BY process ORDER BY created_at DESC, batch_no DESC) rn "
                    "FROM batches WHERE process = ANY(%s)) t WHERE rn <= %s", (mine, mine, RECENT_PER_PROCESS))
        nos = [r["batch_no"] for r in cur.fetchall()]
        batches = fetch_batches(cur, nos=nos, full_all=False)
        visible_areas = allowed_areas(u)
        if u["role"] in (PROD | {"qc", "qc_supervisor"}):
            cur.execute("SELECT sm.* FROM samples sm LEFT JOIN batches bb ON bb.batch_no=sm.batch_no "
                        "WHERE (sm.area='' AND sm.batch_no=ANY(%s)) OR sm.area=ANY(%s) OR sm.sample_source IN ('Tank','Other') ORDER BY sm.id",
                        (nos, visible_areas))
        else:
            cur.execute("SELECT sm.* FROM samples sm LEFT JOIN batches bb ON bb.batch_no=sm.batch_no "
                        "WHERE (sm.area='' AND sm.batch_no=ANY(%s)) OR sm.area=ANY(%s) OR sm.sample_source IN ('Tank','Other') ORDER BY sm.id", (nos, visible_areas))
        samples = [sample_out(r) for r in cur.fetchall()]
        cur.execute("SELECT * FROM (SELECT * FROM material_transactions ORDER BY at DESC, id DESC LIMIT 100) t ORDER BY at, id")
        mats = [{"name": r["name"], "type": r["type"], "qty": num(r["qty"]), "batch": r["batch_no"] or "",
                 "lot": r["lot"] or "", "user": r["by_user"], "at": out_iso(r["at"]), "auto": r["auto"]}
                for r in cur.fetchall()]
        cur.execute("SELECT name, SUM(CASE WHEN type IN ('Receipt','Return','Adjustment (+)') THEN qty ELSE -qty END) AS bal "
                    "FROM material_transactions GROUP BY name ORDER BY name")
        matbal = [{"name": r["name"], "bal": num(r["bal"])} for r in cur.fetchall()]
        cur.execute("SELECT value FROM app_settings WHERE key='ledger.materials'")
        _r = cur.fetchone()
        ledger_mats = None
        if _r:
            try:
                ledger_mats = [str(x) for x in json.loads(_r["value"])]
            except (ValueError, TypeError):
                ledger_mats = None
        if ledger_mats is not None:       # the Admin chose which materials the ledger shows (one list for the plant)
            have = {m["name"] for m in matbal}
            matbal = [m for m in matbal if m["name"] in ledger_mats] + [{"name": n, "bal": 0} for n in ledger_mats if n not in have]
            matbal.sort(key=lambda m: m["name"].lower())
            mats = [m for m in mats if m["name"] in ledger_mats]
        cur.execute("SELECT a.*, b.process AS proc FROM alerts a LEFT JOIN batches b ON b.batch_no = a.batch_no "
                    "WHERE a.status='Open' OR a.closed_at > now() - interval '1 day' ORDER BY a.id DESC LIMIT 200")
        alerts = []
        for r in cur.fetchall():
            if not (u["role"] == "admin" or u["role"] in (r["roles"] or "").split(",")):
                continue
            if r["proc"] and r["proc"] not in mine:
                continue
            a = alert_out(r)
            a["process"] = r["proc"] or ""
            alerts.append(a)
        cur.execute("SELECT * FROM handovers WHERE process = ANY(%s) ORDER BY id DESC LIMIT 40", (mine + allowed_areas(u) + (["Plant"] if u["role"] in ("supervisor", "admin") else []),))
        hand = [handover_out(r) for r in cur.fetchall()] if u["role"] in PROD else []
        cur.execute("SELECT id, reactor, process, payload, updated_at FROM drafts WHERE owner=%s ORDER BY updated_at DESC", (u["id"],))
        drafts = [{"id": r["id"], "reactor": r["reactor"] or "", "process": r["process"], "payload": r["payload"],
                   "updatedAt": out_iso(r["updated_at"])} for r in cur.fetchall()]
        cur.execute("SELECT id, processes FROM app_users WHERE role='operator' AND active ORDER BY id")
        operators = [{"id": r["id"], "procs": [x for x in (r["processes"] or "").split(",") if x in ALL_ACCESS]} for r in cur.fetchall()]
        cur.execute("SELECT id FROM app_users WHERE role='supervisor' AND active ORDER BY id")
        supervisors = [r["id"] for r in cur.fetchall()]
        reactors = []
        for p in mine:
            reactors += reactor_stats(cur, cfgs[p], p)
        st = {"cfg": cfg, "cfgs": {p: cfgs[p] for p in mine}, "procs": mine, "allProcs": PROC_NAMES, "areas": allowed_areas(u), "allAreas": AREAS,
              "pdef": {p: pdefs.PDEF[p] for p in PROC_NAMES}, "batches": batches, "samples": samples, "materials": mats,
              "matBal": matbal, "ledgerMats": ledger_mats, "alerts": alerts, "handovers": hand, "drafts": drafts, "operators": [o["id"] for o in operators],
              "operatorProcs": {o["id"]: o["procs"] for o in operators}, "roster": roster_state(cur), "ui": ui_settings(cur), "tests": {p: extra_tests(cur, p) for p in PROC_NAMES}, "supervisors": supervisors, "reactors": reactors, "pool": transfer_pool(cur) if "Saponification" in mine or "Dehydrogenation" in mine else [],
              "arNext": next_ar(cur, cfg), "token": change_token(cur),
              "serverNow": out_iso(now_ist()), "shift": shift_of(now_ist()), "users": [],
              "me": {"id": u["id"], "role": u["role"], "mustChange": u["mustChange"], "procs": mine, "viewOnly": u.get("viewOnly") or []}}
        if u["role"] == "admin":
            st["users"] = users_list(cur)
    return jsonify(st)

@app.route("/api/search")
def search():
    """Global search: batch number, reactor, A.R. number. Only processes the user may see."""
    require()
    q = request.args.get("q", "").strip()
    if len(q) < 2:
        return jsonify({"rows": []})
    like = "%" + q.replace("%", "").replace("_", "") + "%"
    mine = allowed_procs(g.user)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT batch_no, process, reactor, status, NULL AS ar FROM batches WHERE process = ANY(%s) AND (batch_no ILIKE %s OR reactor ILIKE %s) "
                    "UNION ALL SELECT b.batch_no, b.process, b.reactor, b.status, sm.ar_no FROM samples sm JOIN batches b ON b.batch_no = sm.batch_no "
                    "WHERE b.process = ANY(%s) AND sm.ar_no ILIKE %s ORDER BY 1 DESC LIMIT 20", (mine, like, like, mine, like))
        rows = [{"no": r["batch_no"], "process": r["process"], "reactor": r["reactor"], "status": r["status"], "ar": r["ar"] or ""}
                for r in cur.fetchall()]
    return jsonify({"rows": rows})

@app.route("/api/alerts/<int:aid>/close", methods=["POST"])
def alert_close(aid):
    u = require()
    note = str((request.get_json() or {}).get("note") or "").strip()
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM alerts WHERE id=%s FOR UPDATE", (aid,))
        a = cur.fetchone()
        if not a:
            raise ApiError("Alert not found.", 404)
        if u["role"] != "admin" and u["role"] not in (a["roles"] or "").split(","):
            raise ApiError("Not permitted for your role.", 403)
        if a["kind"] == "param" and u["role"] not in SUP:
            raise ApiError("Only the Production Supervisor can close a parameter alert.", 403)
        if a["status"] != "Open":
            raise ApiError("Alert is already closed.")
        if not note:
            raise ApiError("Write a closing note.")
        cur.execute("UPDATE alerts SET status='Closed', closed_by=%s, closed_at=now(), close_note=%s WHERE id=%s", (u["id"], note, aid))
        audit(cur, "ALERT CLOSED", "#%s %s | %s" % (aid, a["message"][:120], note))
    return jsonify({"ok": True})

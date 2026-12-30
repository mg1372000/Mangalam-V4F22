# SECTION: Batches (BMR)
# VERSION: 1.1
# OWNS: Batch lifecycle: drafts, Start Batch, edit, readings, consumption, yield, hold/complete/verify/release, overlap rule, reactor status.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Batches (BMR)'
VERSION = '1.1'

import json
import re
from decimal import Decimal
import pdefs
from psycopg.errors import UniqueViolation
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ACTIVE,
    ApiError,
    BATCH_MAP,
    CONS_ITEMS,
    FULLSET,
    POOL_STATUS,
    PROCESS,
    PROC_NAMES,
    PROD,
    QCOP,
    SUP,
    req_seen,
    _page_args,
    allowed_procs,
    audit,
    auto_close,
    check_proc,
    csv_list,
    db,
    get_all_cfg,
    get_cfg,
    now_ist,
    num,
    out_iso,
    out_local,
    parse_ts,
    process_of_reactor,
    raise_alert,
    require,
    shift_of,
    sign,
    to_num)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'areas': ['op_name'],
    'qc': ['sample_out'],
}

def batch_out(r, readings, cons, light=False):
    o = {"no": r["batch_no"], "process": r["process"]}
    for jk, col, kind in BATCH_MAP:
        v = r[col]
        if kind == "ts":
            o[jk] = out_local(v)
        elif kind == "txt":
            o[jk] = v if v is not None else ""
        elif kind == "numnull":
            o[jk] = num(v)
        else:
            o[jk] = num(v) if v is not None else 0
    o["endAt"] = out_local(r["end_at"])
    o["quantity"] = num(r["quantity"])
    o["status"] = r["status"]
    o["holdReason"] = r["hold_reason"] or ""
    o["cancelReason"] = r["cancel_reason"] or ""
    o["completedBy"] = r["completed_by"]
    o["completedAt"] = out_iso(r["completed_at"])
    o["vacantFrom"] = out_iso(r["vacant_from"])
    o["approval"] = r["approval"]
    o["approvedBy"] = r["approved_by"]
    o["approvedAt"] = out_iso(r["approved_at"])
    o["approvalNote"] = r["approval_note"] or ""
    o["release"] = ({"decision": r["release_decision"], "reason": r["release_reason"] or "",
                     "by": r["release_by"], "at": out_iso(r["release_at"])} if r["release_decision"] == "Released" else None)
    o["yield"] = num(r["yield_pct"])
    o["yieldE"] = num(r["yield_e"])
    o["yieldG"] = num(r["yield_g"])
    o["yieldApproved"] = r["yield_approved"]
    o["createdBy"] = r["created_by"]
    o["createdAt"] = out_iso(r["created_at"])
    o["checklistDone"] = r["checklist_done"]
    o["readings"] = readings
    o["consumption"] = cons
    o["light"] = light
    o["inputs"] = r["inputs"] or {}
    o["overlapRemark"] = r.get("overlap_remark") or ""
    o["version"] = r["version"]
    o["sources"] = []
    o["transferred"] = 0
    return o

def fetch_batches(cur, only=None, nos=None, full_all=True):
    """Batches with readings and consumption. With full_all=False only batches still in play carry their details;
    finished ones are sent as a summary and the page asks for the rest when one is opened."""
    if only:
        cur.execute("SELECT * FROM batches WHERE batch_no=%s", (only,))
    elif nos is not None:
        cur.execute("SELECT * FROM batches WHERE batch_no = ANY(%s) ORDER BY created_at, batch_no", (list(nos),))
    else:
        cur.execute("SELECT * FROM batches ORDER BY created_at, batch_no")
    rows = cur.fetchall()
    full = [r["batch_no"] for r in rows if full_all or r["status"] in FULLSET]
    rd, cs, srcs, taken = {}, {}, {}, {}
    if rows:
        allno = [r["batch_no"] for r in rows]
        cur.execute("SELECT batch_no, src_batch, kg FROM batch_sources WHERE batch_no = ANY(%s) ORDER BY id", (allno,))
        for r in cur.fetchall():
            srcs.setdefault(r["batch_no"], []).append({"src": r["src_batch"], "kg": num(r["kg"])})
        cur.execute("SELECT s.src_batch, sum(s.kg) AS kg FROM batch_sources s JOIN batches d ON d.batch_no = s.batch_no "
                    "WHERE s.src_batch = ANY(%s) AND d.status <> 'Cancelled' GROUP BY s.src_batch", (allno,))
        taken = {r["src_batch"]: num(r["kg"]) for r in cur.fetchall()}
    if full:
        cur.execute("SELECT * FROM temperature_readings WHERE batch_no = ANY(%s) ORDER BY at, id", (full,))
        for r in cur.fetchall():
            rd.setdefault(r["batch_no"], []).append(
                {"id": r["id"], "at": out_local(r["at"]), "temp": num(r["temp"]), "p2": num(r["param2"]), "note": r["note"] or "", "by": r["by_user"]})
        cur.execute("SELECT * FROM batch_consumption WHERE batch_no = ANY(%s) ORDER BY item", (full,))
        for r in cur.fetchall():
            cs.setdefault(r["batch_no"], []).append(
                {"item": r["item"], "min": num(r["plan_min"]), "max": num(r["plan_max"]), "actual": num(r["actual"]),
                 "flagged": r["flagged"], "by": r["confirmed_by"], "at": out_iso(r["confirmed_at"])})
    fs = set(full)
    res = []
    for r in rows:
        o = batch_out(r, rd.get(r["batch_no"], []), cs.get(r["batch_no"], []), light=r["batch_no"] not in fs)
        o["sources"] = srcs.get(r["batch_no"], [])
        o["transferred"] = taken.get(r["batch_no"], 0)
        res.append(o)
    return res

def transfer_taken_map(cur, batch_nos):
    """Aggregate downstream consumption for a set of source batches in one query."""
    if not batch_nos:
        return {}
    cur.execute("SELECT s.src_batch, COALESCE(sum(s.kg),0) AS kg FROM batch_sources s "
                "JOIN batches d ON d.batch_no = s.batch_no "
                "WHERE s.src_batch = ANY(%s) AND d.status <> 'Cancelled' GROUP BY s.src_batch", (list(batch_nos),))
    return {r["src_batch"]: float(r["kg"]) for r in cur.fetchall()}


def transfer_pool(cur):
    """Saponification (R-501) batches whose material has not been fully taken into R-601: 'awaiting transfer'."""
    cur.execute("SELECT b.batch_no, b.reactor, b.status, b.final_qty, b.quantity, b.components_last FROM ("
                "SELECT bt.*, (SELECT components FROM samples sm WHERE sm.batch_no = bt.batch_no AND sm.area='' AND sm.status IN ('Pending Approval','Approved') "
                "ORDER BY COALESCE(sm.sent_at, sm.created_at) DESC, sm.id DESC LIMIT 1) AS components_last FROM batches bt "
                "WHERE bt.process='Saponification' AND bt.status = ANY(%s)) b ORDER BY b.created_at", (list(POOL_STATUS),))
    rows = cur.fetchall()
    taken_by_source = transfer_taken_map(cur, [r["batch_no"] for r in rows])
    out = []
    for r in rows:
        qty = r["final_qty"] if r["final_qty"] is not None else r["quantity"]
        if not qty:
            continue
        taken = taken_by_source.get(r["batch_no"], 0.0)
        left = float(qty) - taken
        if left > 0.005:
            out.append({"no": r["batch_no"], "reactor": r["reactor"], "status": r["status"], "made": num(qty),
                        "taken": round(taken, 2), "left": round(left, 2)})
    return out

@app.route("/api/batch-detail")
def batch_detail_api():
    require()
    no = request.args.get("no", "")
    with db() as conn:
        cur = conn.cursor()
        bt0 = get_batch(cur, no, lock=False)
        check_proc(g.user, bt0["process"])
        cur.execute("SELECT * FROM samples WHERE batch_no=%s AND area='' ORDER BY id", (no,))
        smp = [sample_out(r) for r in cur.fetchall()]
        return jsonify({"batch": fetch_batches(cur, no)[0], "samples": smp})

@app.route("/api/batches", methods=["GET"])
def list_batches():
    """Batch history, one page at a time (Reports)."""
    require()
    q, off, lim = _page_args()
    mine = allowed_procs(g.user)
    want = request.args.get("process") or ""
    if want:
        if want not in mine:
            raise ApiError("Not permitted for your assignment.", 403)
        mine = [want]
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM (SELECT batch_no, process, reactor, batch_size, status, reaction_start, reaction_end, quantity, final_qty, "
                    "yield_pct, yield_approved, vacant_from, start_at, created_at, "
                    "LEAD(start_at) OVER (PARTITION BY reactor ORDER BY start_at) AS nxt FROM batches) t "
                    "WHERE process = ANY(%s) AND (batch_no || ' ' || reactor || ' ' || status) ILIKE %s ORDER BY created_at DESC OFFSET %s LIMIT %s",
                    (mine, q, off, lim + 1))
        rows = cur.fetchall()
    out = []
    for r in rows[:lim]:
        rh = ((r["reaction_end"] - r["reaction_start"]).total_seconds() / 3600) if r["reaction_start"] and r["reaction_end"] else None
        idle = ((r["nxt"] - r["vacant_from"]).total_seconds() / 3600) if r["vacant_from"] and r["nxt"] and r["nxt"] > r["vacant_from"] else None
        out.append({"no": r["batch_no"], "process": r["process"], "reactor": r["reactor"], "batchSize": num(r["batch_size"]), "status": r["status"],
                    "reactionH": round(rh, 2) if rh is not None else None,
                    "quantity": num(r["final_qty"] if r["final_qty"] is not None else r["quantity"]),
                    "yield": num(r["yield_pct"]), "yieldApproved": r["yield_approved"],
                    "idleH": round(idle, 1) if idle is not None else None, "startAt": out_local(r["start_at"])})
    return jsonify({"rows": out, "hasMore": len(rows) > lim})

def clean_inputs(process, raw):
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    for f in pdefs.PDEF[process]["inputs"]:
        out[f["k"]] = to_num(raw.get(f["k"]), f["label"], minimum=0)
        if f["kind"] == "pct" and out[f["k"]] > 100:
            raise ApiError("%s cannot be more than 100." % f["label"])
    return out

def clean_sources(raw):
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise ApiError("Source batches must be a list.")
    out, seen = [], set()
    for it in raw:
        src = str((it or {}).get("src") or "").strip()
        kg = to_num((it or {}).get("kg"), "Quantity taken from %s" % src, minimum=0)
        if not src and not kg:
            continue
        if not src:
            raise ApiError("Select the R-501 batch for every source line.")
        if kg <= 0:
            raise ApiError("Enter the kg taken from %s." % src)
        if src in seen:
            raise ApiError("Batch %s is listed twice; combine the kg in one line." % src)
        seen.add(src)
        out.append({"src": src, "kg": kg})
    return out

def check_sources(cur, srcs, dest_no=None):
    """Each source must be a Saponification batch that is completed/verified/released, and the kg taken across all
    R-601 batches may not exceed the quantity that batch manufactured. Source rows are locked while checking."""
    for it in srcs:
        cur.execute("SELECT batch_no, process, status, final_qty, quantity FROM batches WHERE batch_no=%s FOR UPDATE", (it["src"],))
        b = cur.fetchone()
        if not b or b["process"] != "Saponification":
            raise ApiError("%s is not a Saponification (R-501) batch." % it["src"])
        if b["status"] not in POOL_STATUS:
            raise ApiError("Batch %s is %s; only completed, verified or released R-501 batches can be transferred." % (it["src"], b["status"]))
        qty = b["final_qty"] if b["final_qty"] is not None else b["quantity"]
        if not qty:
            raise ApiError("Quantity manufactured is not entered for %s yet." % it["src"])
        cur.execute("SELECT COALESCE(sum(s.kg),0) AS kg FROM batch_sources s JOIN batches d ON d.batch_no = s.batch_no "
                    "WHERE s.src_batch=%s AND d.status <> 'Cancelled' AND s.batch_no <> %s", (it["src"], dest_no or ""))
        taken = float(cur.fetchone()["kg"])
        left = float(qty) - taken
        if it["kg"] > left + 1e-6:
            raise ApiError("%s has only %g kg left to transfer (made %g kg, %g kg already taken)." % (it["src"], round(left, 2), float(qty), round(taken, 2)))

def validate_batch(cfg, b, process=PROCESS, need_start=True, src_total=None, who="", keep=None):
    v = {}
    for jk, col, kind in BATCH_MAP:
        raw = b.get(jk)
        if kind == "ts":
            v[col] = parse_ts(raw)
        elif kind == "txt":
            v[col] = str(raw).strip() if raw not in (None,) else ""
        elif kind == "numnull":
            v[col] = to_num(raw, jk, allow_null=True, minimum=0)
        else:
            v[col] = to_num(raw, jk, minimum=0)
    # Operator = the logged-in user's name and Shift = from the start time; neither is typed on the form
    v["operator"] = (keep["operator"] if keep and keep["operator"] else who) or ""
    v["shift"] = shift_of(v["start_at"]) if v.get("start_at") else (keep["shift"] if keep else shift_of(now_ist()))
    pd = pdefs.PDEF[process]
    if process == PROCESS:
        # Batch size = Fresh AA + Recovered AA + Pure Camphene (calculated, not typed)
        v["batch_size"] = round(v["fresh_aa"] + v["rec_aa"] + v["camphene"], 2)
        v["inputs"] = "{}"
        msg = pd["sizeMsg"]
    else:
        for col in ("fresh_aa", "fresh_purity", "rec_aa", "rec_purity", "rec_tc", "camphene", "cam_purity", "cat_qty", "topup"):
            v[col] = 0.0
        inp = clean_inputs(process, b.get("inp"))
        v["inputs"] = json.dumps(inp)
        if pd["sources"]:
            v["batch_size"] = round(float(src_total or 0), 2)
        else:
            v["batch_size"] = round(sum(inp[f["k"]] for f in pd["inputs"] if f["size"]), 2)
        msg = pd["sizeMsg"]
    reactor = v["reactor"]
    if reactor not in csv_list(cfg, "reactors"):
        raise ApiError("Select a valid reactor.")
    size = v["batch_size"]
    # F2: a batch starts with reactor and time only. The size builds up from the quantities typed inside the steps, so it may be
    # zero or partial while the batch runs; the BMR range is enforced when the batch is started with quantities and again at completion.
    if keep is None and size:
        mx = cfg["mMax"] if (reactor == cfg["mReactor"] and cfg["mMax"]) else cfg["maxBatch"]
        if (cfg["minBatch"] and size < cfg["minBatch"]) or (mx and size > mx):
            raise ApiError("BMR batch size for %s is %s-%s kg." % (reactor, cfg["minBatch"], mx or "no upper limit"))
    if need_start and not v["start_at"]:
        raise ApiError("Enter batch start date & time.")
    if v["tank"] and csv_list(cfg, "tanks") and v["tank"] not in csv_list(cfg, "tanks"):
        raise ApiError("Select a valid receiving tank.")
    for a, z in (("reaction_start", "reaction_end"), ("settle_start", "settle_end")):
        if v[a] and v[z] and v[z] < v[a]:
            raise ApiError("End time cannot be before its start time.")
    qty = None
    if v["initial_level"] is not None and v["final_level"] is not None:
        qty = (v["final_level"] - v["initial_level"]) * float(cfg["tankCal"]) * float(cfg["density"])
        if qty < 0:
            raise ApiError("Final tank level is below initial level.")
    v["quantity"] = qty
    return v

WORKFLOW_NOW = "reactor-only-1"      # persisted on every batch created by Start Batch; older batches keep NULL
COLS = [c for _, c, _ in BATCH_MAP] + ["quantity", "inputs"]

def get_batch(cur, no, lock=True):
    cur.execute("SELECT * FROM batches WHERE batch_no=%s" + (" FOR UPDATE" if lock else ""), (no,))
    r = cur.fetchone()
    if not r:
        raise ApiError("Batch not found.", 404)
    return r

def reactor_blocked(cur, reactor):
    cur.execute("SELECT status FROM reactor_status WHERE reactor=%s", (reactor,))
    m = cur.fetchone()
    if m and m["status"] not in ("Available",):
        raise ApiError("Reactor %s is marked %s. Set it to Available before starting a batch." % (reactor, m["status"]), 409)

def overlap_gate(cur, reactor, start, end, exclude, remark):
    """Two batches in the same reactor must not overlap in time (cancelled batches ignored; end = start of the next is fine).
    Returns the clashing batches when the operator gave a remark; with no remark the action is refused."""
    cur.execute("SELECT batch_no, start_at, end_at, status FROM batches WHERE reactor=%s AND status<>'Cancelled' AND batch_no<>%s "
                "AND start_at < COALESCE(%s::timestamptz,'infinity'::timestamptz) AND COALESCE(end_at,'infinity'::timestamptz) > %s::timestamptz "
                "ORDER BY start_at", (reactor, exclude or "", end, start))
    cl = cur.fetchall()
    if not cl:
        return []
    items = [{"no": c["batch_no"], "start": out_local(c["start_at"]), "end": out_local(c["end_at"]), "status": c["status"]} for c in cl]
    if not str(remark or "").strip():
        txt = "; ".join("%s (%s → %s)" % (c["no"], c["start"].replace("T", " "), c["end"].replace("T", " ") if c["end"] else "still open") for c in items)
        raise ApiError("This time overlaps another batch in %s: %s. Write the reason (remark) to continue, or correct the time." % (reactor, txt),
                       409, {"overlap": True, "clashes": items})
    return items

def overlap_record(cur, u, no, reactor, clashes, remark):
    if not clashes:
        return
    remark = str(remark).strip()[:500]
    cur.execute("UPDATE batches SET overlap_remark = CASE WHEN overlap_remark='' THEN %s ELSE overlap_remark || ' | ' || %s END WHERE batch_no=%s",
                (remark, remark, no))
    names = ", ".join(c["no"] for c in clashes)
    audit(cur, "BATCH OVERLAP ALLOWED", "%s · %s overlaps %s | remark: %s" % (no, reactor, names, remark))
    raise_alert(cur, "overlap", "%s (%s) overlaps %s. Operator remark: %s" % (no, reactor, names, remark), "supervisor", no, reactor, None, "high", u["id"])

def sync_consumption(cur, no, uid):
    """Actual quantities come straight from what the operator typed in the BMR; there is no separate confirmation step.
    The Admin range is still checked and shown red."""
    bt = get_batch(cur, no, lock=False)
    cfg = get_cfg(cur, bt["process"])
    plan = cons_plan(cfg)
    inp = bt["inputs"] or {}
    if bt["process"] == PROCESS:
        vals = {"Fresh Acetic Acid": bt["fresh_aa"], "Recovered Acetic Acid": bt["rec_aa"], "Pure Camphene": bt["camphene"],
                "Top-up Camphene": bt["topup"], "Catalyst": bt["cat_qty"]}
    else:
        vals = {f["label"]: inp.get(f["k"]) for f in pdefs.PDEF[bt["process"]]["inputs"] if f["cons"]}
    cur.execute("DELETE FROM material_transactions WHERE auto AND batch_no=%s", (no,))
    flagged = []
    for name in cons_items(bt["process"]):
        act = float(vals.get(name) or 0)
        rng = plan.get(name)
        lo, hi = (rng[0], rng[1]) if isinstance(rng, list) and len(rng) == 2 and rng[0] is not None and rng[1] is not None else (None, None)
        fl = lo is not None and (act < float(lo) or act > float(hi))
        cur.execute("INSERT INTO batch_consumption (batch_no,item,planned,actual,flagged,confirmed_by,plan_min,plan_max) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT (batch_no,item) DO UPDATE SET planned=EXCLUDED.planned, actual=EXCLUDED.actual, "
                    "flagged=EXCLUDED.flagged, confirmed_by=EXCLUDED.confirmed_by, confirmed_at=now(), "
                    "plan_min=EXCLUDED.plan_min, plan_max=EXCLUDED.plan_max",
                    (no, name, hi if hi is not None else 0, act, fl, uid, lo, hi))
        if act > 0:
            led = (bt["catalyst"] or "Catalyst") if name == "Catalyst" else name
            cur.execute("INSERT INTO material_transactions (name,type,qty,batch_no,lot,by_user,auto) "
                        "VALUES (%s,'Consumption',%s,%s,%s,%s,TRUE)", (led, act, no, bt["lot_ref"] or "", uid))
        if fl:
            flagged.append("%s %g outside %g–%g" % (name, act, float(lo), float(hi)))
    return flagged

@app.route("/api/drafts", methods=["POST"])
def save_draft():
    u = require(PROD)
    b = request.get_json() or {}
    payload = b.get("payload")
    if not isinstance(payload, dict):
        raise ApiError("Draft data missing.")
    if len(json.dumps(payload)) > 20000:
        raise ApiError("Draft too large.")
    with db() as conn:
        cur = conn.cursor()
        reactor = str(payload.get("reactor") or "")[:30]
        process = b.get("process") or PROCESS
        if process not in PROC_NAMES:
            raise ApiError("Unknown process.")
        check_proc(u, process)
        if b.get("id"):
            cur.execute("UPDATE drafts SET payload=%s, reactor=%s, process=%s, updated_at=now() WHERE id=%s AND owner=%s RETURNING id",
                        (json.dumps(payload), reactor, process, b["id"], u["id"]))
            row = cur.fetchone()
            if not row:
                raise ApiError("Draft not found (you can edit only your own drafts).", 404)
            did = row["id"]
        else:
            cur.execute("INSERT INTO drafts (owner, reactor, payload, process) VALUES (%s,%s,%s,%s) RETURNING id",
                        (u["id"], reactor, json.dumps(payload), process))
            did = cur.fetchone()["id"]
            audit(cur, "DRAFT SAVED", "Draft #%s %s" % (did, reactor))
    return jsonify({"ok": True, "id": did})

@app.route("/api/drafts/<int:did>", methods=["DELETE"])
def delete_draft(did):
    u = require(PROD)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM drafts WHERE id=%s AND owner=%s", (did, u["id"]))
        if cur.rowcount == 0:
            raise ApiError("Draft not found (you can delete only your own drafts).", 404)
        audit(cur, "DRAFT DELETED", "Draft #%s" % did)
    return jsonify({"ok": True})

@app.route("/api/drafts/<int:did>/start", methods=["POST"])
def start_batch(did):
    """Start Batch: the batch number is generated now (drafts never reserve numbers)."""
    u = require(PROD)
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM drafts WHERE id=%s AND owner=%s FOR UPDATE", (did, u["id"]))
        d = cur.fetchone()
        if not d:
            raise ApiError("Draft not found (you can start only your own drafts).", 404)
        process = d["process"]
        check_proc(u, process)
        cfg = get_cfg(cur, process)
        p = d["payload"] or {}
        if p.get("checklistDone") is not True:
            raise ApiError("Complete all pre-start checklist items.")
        if not str(p.get("startAt") or "").strip():
            p["startAt"] = now_ist().strftime("%Y-%m-%dT%H:%M")
        srcs = clean_sources(p.get("sources")) if pdefs.PDEF[process]["sources"] else []
        check_sources(cur, srcs)
        who_id = u["id"]
        if str(p.get("operatorId") or "").strip():
            cur.execute("SELECT id FROM app_users WHERE id=%s AND active AND role IN ('operator','supervisor')", (str(p["operatorId"]).strip(),))
            if not cur.fetchone():
                raise ApiError("Choose the operator from the list of active operators.")
            who_id = str(p["operatorId"]).strip()
        v = validate_batch(cfg, p, process, src_total=sum(x["kg"] for x in srcs), who=op_name(cur, who_id))
        reactor = v["reactor"]
        reactor_blocked(cur, reactor)
        cur.execute("SELECT batch_no, status FROM batches WHERE reactor=%s AND status IN ('Running','Hold','Completed')", (reactor,))
        busy = cur.fetchone()
        if busy:
            raise ApiError("Reactor %s is occupied by batch %s (%s). It becomes free after the Production Supervisor verifies it." %
                           (reactor, busy["batch_no"], busy["status"]), 409)
        bd = request.get_json(silent=True) or {}
        ov_rmk = str(bd.get("overlapRemark") or "").strip()
        clashes = overlap_gate(cur, reactor, v["start_at"], None, None, ov_rmk)
        now = now_ist()
        yymm = now.strftime("%y/%m")
        prefix = cfg["prefix"]
        try:
            cur.execute("INSERT INTO batch_serials (prefix, yymm, last_no) VALUES (%s,%s,1) "
                        "ON CONFLICT (prefix, yymm) DO UPDATE SET last_no = batch_serials.last_no + 1 "
                        "RETURNING last_no", (prefix, yymm))
            no = "%s/%s/%03d" % (prefix, yymm, cur.fetchone()["last_no"])
            cur.execute("INSERT INTO batches (batch_no," + ",".join(COLS) + ",checklist_done,created_by,status,process) VALUES (%s,"
                        + ",".join(["%s"] * len(COLS)) + ",TRUE,%s,'Running',%s)", [no] + [v[c] for c in COLS] + [u["id"], process])
            for it in srcs:
                cur.execute("INSERT INTO batch_sources (batch_no, src_batch, kg, by_user) VALUES (%s,%s,%s,%s)", (no, it["src"], it["kg"], u["id"]))
        except UniqueViolation:
            conn.rollback()
            raise ApiError("This reactor already has an active batch.", 409)
        cur.execute("UPDATE batches SET workflow=%s WHERE batch_no=%s", (WORKFLOW_NOW, no))
        cur.execute("DELETE FROM drafts WHERE id=%s", (did,))
        audit(cur, "BATCH STARTED", "%s · %s · %s kg (from draft #%s)" % (no, reactor, "%g" % v["batch_size"], did))
        overlap_record(cur, u, no, reactor, clashes, ov_rmk)
        sync_consumption(cur, no, u["id"])
        saved = fetch_batches(cur, no)[0]
    return jsonify({"batch": saved})

@app.route("/api/batches", methods=["POST"])
def save_batch():
    """Edit an existing batch (new batches are created only through Start Batch)."""
    u = require(PROD)
    return _save_batch(u, request.get_json() or {})

TIME_KEYS = ("reactionStart", "reactionEnd", "settleStart", "settleEnd")

def _save_batch(u, b, corrected=False, after=None):
    """corrected=True only from the BMR patch route after reason + MPIN were verified for changes of recorded times;
    after(cur) runs in the same transaction (used to write the numbered correction + audit atomically with the change)."""
    no = str(b.get("no") or "").strip()
    if not no:
        raise ApiError("Create a draft and use Start Batch to begin a new batch.")
    with db() as conn:
        cur = conn.cursor()
        existing = get_batch(cur, no)
        process = existing["process"]
        check_proc(u, process)
        cfg = get_cfg(cur, process)
        if b.get("version") is not None and int(b["version"]) != existing["version"]:
            raise ApiError("Batch %s was changed by someone else after you opened it. Your entries are still on screen; "
                           "reload the batch, compare and save again." % no, 409)
        st = existing["status"]
        if st in ("Running", "Hold"):
            pass
        elif st == "Completed" and u["role"] in SUP:
            pass
        elif u["role"] != "admin":
            raise ApiError("Batch is %s and locked. Only Admin can modify it." % st, 403)
        srcs = None
        if pdefs.PDEF[process]["sources"]:
            srcs = clean_sources(b.get("sources")) if b.get("sources") is not None else None
            if srcs is None:
                cur.execute("SELECT src_batch AS src, kg FROM batch_sources WHERE batch_no=%s", (no,))
                srcs = [{"src": r["src"], "kg": float(r["kg"])} for r in cur.fetchall()]
            check_sources(cur, srcs or [], no)
        v = validate_batch(cfg, b, process, src_total=sum(x["kg"] for x in srcs) if srcs else None, who=op_name(cur, u["id"]), keep=existing)
        if v["reactor"] != existing["reactor"]:
            raise ApiError("Reactor cannot be changed on a started batch.")
        ov_rmk = str(b.get("overlapRemark") or "").strip()
        clashes = []
        if v["start_at"] != existing["start_at"]:
            clashes = overlap_gate(cur, existing["reactor"], v["start_at"], existing["end_at"], no, ov_rmk)
        changes = []
        for jk, col, kind in BATCH_MAP:
            old, new = existing[col], v[col]
            if kind == "ts":
                o_s, n_s = out_local(old), out_local(new)
            else:
                o_s = "" if old is None else (("%g" % float(old)) if isinstance(old, Decimal) else str(old))
                n_s = "" if new is None else (("%g" % new) if isinstance(new, float) else str(new))
            if o_s != n_s:
                if jk in TIME_KEYS and o_s and not corrected:
                    raise ApiError("%s is already recorded. Changing it needs a correction with reason and MPIN (BMR page)." % jk, 409)
                changes.append("%s: '%s' → '%s'" % (jk, o_s[:60], n_s[:60]))
        old_in, new_in = existing["inputs"] or {}, json.loads(v["inputs"])
        for k_ in sorted(set(old_in) | set(new_in)):
            if float(old_in.get(k_) or 0) != float(new_in.get(k_) or 0):
                changes.append("%s: '%g' → '%g'" % (k_, float(old_in.get(k_) or 0), float(new_in.get(k_) or 0)))
        if srcs is not None:
            cur.execute("SELECT src_batch AS src, kg FROM batch_sources WHERE batch_no=%s ORDER BY src_batch", (no,))
            was = {r["src"]: float(r["kg"]) for r in cur.fetchall()}
            now_ = {x["src"]: x["kg"] for x in srcs}
            if was != now_:
                changes.append("sources: %s → %s" % (was, now_))
                cur.execute("DELETE FROM batch_sources WHERE batch_no=%s", (no,))
                for it in srcs:
                    cur.execute("INSERT INTO batch_sources (batch_no, src_batch, kg, by_user) VALUES (%s,%s,%s,%s)", (no, it["src"], it["kg"], u["id"]))
        sets = ", ".join("%s=%%s" % c for c in COLS) + ", updated_at=now(), version=version+1"
        cur.execute("UPDATE batches SET " + sets + " WHERE batch_no=%s", [v[c] for c in COLS] + [no])
        audit(cur, "BATCH UPDATED", "%s · %s%s" % (no, v["reactor"], (" | " + "; ".join(changes)) if changes else " | no field changes"))
        overlap_record(cur, u, no, existing["reactor"], clashes, ov_rmk)
        sync_consumption(cur, no, u["id"])
        if changes:
            recalc_yield(cur, cfg, no)
        if after:
            after(cur)
        saved = fetch_batches(cur, no)[0]
    return jsonify({"batch": saved})

@app.route("/api/batches/<path:no>/readings", methods=["POST"])
def add_reading(no):
    u = require(PROD)
    b = request.get_json() or {}
    if b.get("temp") in (None, ""):
        raise ApiError("Enter temperature.")
    temp = to_num(b.get("temp"), "Temperature")
    at = parse_ts(b.get("at")) or now_ist()
    with db() as conn:
        cur = conn.cursor()
        bt = get_batch(cur, no)
        check_proc(u, bt["process"])
        cfg = get_cfg(cur, bt["process"])
        if bt["status"] not in ("Running", "Hold"):
            raise ApiError("Readings can be added only while the batch is Running or on Hold.")
        if req_seen(cur, b.get("rid"), no, "temperature-reading"):
            return jsonify({"ok": True, "outOfRange": False, "duplicate": True})     # already saved earlier; only the reply was lost
        use_p2 = bool(cfg["pLabel"])
        p2 = None
        if use_p2:
            if b.get("p2") in (None, ""):
                raise ApiError("Enter %s (%s)." % (cfg["pLabel"], cfg["pUnit"]))
            p2 = to_num(b.get("p2"), cfg["pLabel"])
        cur.execute("INSERT INTO temperature_readings (batch_no, at, temp, param2, note, by_user) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
                    (no, at, temp, p2, str(b.get("note") or "")[:500], u["id"]))
        rid = cur.fetchone()["id"]
        auto_close(cur, "reading_overdue", no)
        bad_t = temp < cfg["tempMin"] or temp > cfg["tempMax"]
        bad_p = bool(use_p2 and cfg["pMax"] and (p2 < cfg["pMin"] or p2 > cfg["pMax"]))
        bad = bad_t or bad_p
        parts = []
        if bad_t:
            parts.append("temperature %g °C is outside %g–%g °C" % (temp, cfg["tempMin"], cfg["tempMax"]))
        if bad_p:
            parts.append("%s %g %s is outside %g–%g %s" % (cfg["pLabel"].lower(), p2, cfg["pUnit"], cfg["pMin"], cfg["pMax"], cfg["pUnit"]))
        audit(cur, "TEMP DEVIATION" if bad else "READING",
              "%s: %g°C (limit %s-%s)%s%s" % (no, temp, cfg["tempMin"], cfg["tempMax"],
                                             (" | %s %g %s (limit %s-%s)" % (cfg["pLabel"], p2, cfg["pUnit"], cfg["pMin"], cfg["pMax"])) if use_p2 else "",
                                             (" | OUT OF RANGE: " + "; ".join(parts)) if bad else ""))
        if bad:
            raise_alert(cur, "param", "%s (%s): %s." % (no, bt["reactor"], " and ".join(parts)),
                        "supervisor", no, bt["reactor"], rid, "high", u["id"])
    return jsonify({"ok": True, "outOfRange": bad})

def last_sample(cur, no):
    cur.execute("SELECT * FROM samples WHERE batch_no=%s AND area='' ORDER BY COALESCE(sent_at, created_at) DESC, id DESC LIMIT 1", (no,))
    return cur.fetchone()

def last_sample_ok(cur, no):
    """The last QC sample must be approved and within the BMR limits."""
    s = last_sample(cur, no)
    if not s:
        return False, "No QC sample has been taken."
    if s["status"] != "Approved":
        return False, "The last QC sample (A.R. %s) is '%s', not approved." % (s["ar_no"] or "not entered", s["status"])
    if not s["meets"]:
        return False, "The last QC sample is outside the BMR limits."
    return True, ""

def _f(x):
    return float(x or 0)

def _yield_est(cur, bt, comps, D):
    E = _f(comps.get("Camphene")) + _f(comps.get("Tricyclene"))
    G = _f(comps.get("IBA"))
    C = (_f(bt["rec_aa"]) * _f(bt["rec_tc"]) + _f(bt["camphene"]) * _f(bt["cam_purity"])) / 100
    if not D or not C:
        return None, None, None, "Enter the product quantity (D) and the T+C purity of the feed."
    den = C - D * E / 100
    if den <= 0:
        return None, None, None, "Unreacted T+C exceeds the T+C charged; check the values."
    return round((D * G / 100) / den * 100, 2), E, G, "D=%g, C=%g" % (D, C)

ISO_FEED_SUM = ("Alpha Pinene", "Beta Pinene", "Tricyclene", "Camphene")

def _yield_iso(cur, bt, comps, D):
    """A = batch size, B = % of (a+b+T+C) in the FIRST sample (feed), C = A*B/100, D = quantity manufactured,
    E = % of T+C in the LAST sample, F = D*E/100, Yield = F/C*100."""
    inp = bt["inputs"] or {}
    A = _f(bt["batch_size"])
    cur.execute("SELECT components FROM samples WHERE batch_no=%s AND area='' AND status IN ('Pending Approval','Approved') "
                "ORDER BY COALESCE(sent_at, created_at) ASC, id ASC LIMIT 1", (bt["batch_no"],))
    first = cur.fetchone()
    B = sum(_f((first["components"] or {}).get(k)) for k in ISO_FEED_SUM) if first else 0.0
    if not B:
        B = _f(inp.get("feedPct"))              # older batches: % typed at start
    E = _f(comps.get("Tricyclene")) + _f(comps.get("Camphene"))
    if not D or not A or not B:
        return None, None, None, "Needs the quantity manufactured (D), the charged quantity (A) and the first (feed) QC sample for B."
    C = A * B / 100
    F = D * E / 100
    return round(F / C * 100, 2), B, E, "A=%g, B=%g, C=%g, D=%g, E=%g, F=%g" % (A, B, C, D, E, F)

def _yield_sap(cur, bt, comps, D):
    inp = bt["inputs"] or {}
    C, Dp = _f(inp.get("iba")), _f(inp.get("feedPct"))
    B = _f(comps.get("IBO"))
    if not D or not C or not Dp:
        return None, None, None, "Enter the product quantity (A), the IBA charged (C) and the IBA % in feed (D)."
    return round((D * B) / (C * Dp) * 100, 2), Dp, B, "A=%g, C=%g" % (D, C)

def _yield_deh(cur, bt, comps, D):
    cur.execute("SELECT src_batch, kg FROM batch_sources WHERE batch_no=%s", (bt["batch_no"],))
    srcs = cur.fetchall()
    if not srcs:
        return None, None, None, "Add the R-501 source batch(es)."
    tot, acc = 0.0, 0.0
    for sr in srcs:
        cur.execute("SELECT components FROM samples WHERE batch_no=%s AND area='' AND status IN ('Pending Approval','Approved') "
                    "ORDER BY COALESCE(sent_at, created_at) DESC, id DESC LIMIT 1", (sr["src_batch"],))
        f = cur.fetchone()
        if not f:
            return None, None, None, "Source batch %s has no QC result yet." % sr["src_batch"]
        c = f["components"] or {}
        x = _f(c.get("Xylene"))
        if x >= 100:
            return None, None, None, "Xylene % of %s must be below 100." % sr["src_batch"]
        a = (_f(c.get("IBO")) + _f(c.get("Camphor"))) / (100 - x) * 100
        acc += a * _f(sr["kg"])
        tot += _f(sr["kg"])
    A = acc / tot if tot else 0
    xf = _f(comps.get("Xylene"))
    if xf >= 100 or not A:
        return None, None, None, "Check the xylene % and the source batch results."
    B = _f(comps.get("Camphor")) / (100 - xf) * 100
    return round(B / A * 100, 2), A, B, "kg-weighted over %d source batch(es)" % len(srcs)

_YIELD_FN = {"Esterification": _yield_est, "Isomerisation": _yield_iso, "Saponification": _yield_sap, "Dehydrogenation": _yield_deh}

def _yield_cfg(cur, bt):
    """F11: the yield settings of the master this batch uses (method, formula parts, precision, automatic calculation)."""
    cur.execute("SELECT COALESCE(b.master_snapshot, m.data) AS data FROM bmr_masters m "
                "JOIN batch_bmr b ON b.master_id = m.id WHERE b.batch_no=%s", (bt["batch_no"],))
    r = cur.fetchone()
    if not r:
        cur.execute("SELECT data FROM bmr_masters WHERE process=%s ORDER BY version DESC LIMIT 1", (bt["process"],))
        r = cur.fetchone()
    return ((r or {}).get("data") or {}).get("yieldCfg") or {}

def recalc_yield(cur, cfg, no, audit_it=False):
    """BMR yield (formula of the batch's process) from the LAST sample that has results.
    The yield is 'provisional' until that sample is approved."""
    bt = get_batch(cur, no, lock=False)
    cur.execute("SELECT * FROM samples WHERE batch_no=%s AND area='' AND status IN ('Pending Approval','Approved') "
                "ORDER BY COALESCE(sent_at, created_at) DESC, id DESC LIMIT 1", (no,))
    fs = cur.fetchone()
    clear = "UPDATE batches SET yield_pct=NULL, yield_e=NULL, yield_g=NULL, yield_approved=NULL WHERE batch_no=%s"
    if not fs:
        cur.execute(clear, (no,))
        return None, "No QC result yet."
    D = bt["final_qty"] if bt["final_qty"] else bt["quantity"]
    D = float(D) if D else None
    yc = _yield_cfg(cur, bt)
    if yc.get("auto") is False and not audit_it:
        return None, "Automatic yield calculation is switched off for this BMR."
    y, e, g_, note = _YIELD_FN[bt["process"]](cur, bt, fs["components"] or {}, D)
    if y is not None and yc.get("method") == "custom":
        A = _f(bt["batch_size"])
        bc = yc.get("bComps") or list(ISO_FEED_SUM)
        cur.execute("SELECT components FROM samples WHERE batch_no=%s AND area='' AND status IN ('Pending Approval','Approved') "
                    "ORDER BY COALESCE(sent_at, created_at) ASC, id ASC LIMIT 1", (no,))
        f0 = cur.fetchone()
        B = sum(_f((f0["components"] or {}).get(k)) for k in bc) if f0 else 0.0
        if not B:
            B = _f((bt["inputs"] or {}).get("feedPct"))
        E = sum(_f((fs["components"] or {}).get(k)) for k in (yc.get("eComps") or ["Tricyclene", "Camphene"]))
        num = {"actual": D, "batch": A, "prod": (D or 0) * E / 100}.get(yc.get("num"), D)
        den = {"feed": A * B / 100, "batch": A, "actual": D}.get(yc.get("den"), A * B / 100)
        if not num or not den:
            cur.execute(clear, (no,))
            return None, "Custom formula needs the quantities (batch size, feed composition, quantity manufactured)."
        y = round(num / den * float(yc.get("mult") or 100), int(yc.get("precision", 2)))
        note += "; custom formula %s / %s x %g" % (yc.get("num"), yc.get("den"), float(yc.get("mult") or 100))
    elif y is not None and "precision" in yc:
        y = round(y, int(yc["precision"]))
    if y is None:
        cur.execute(clear, (no,))
        return None, note
    cur.execute("UPDATE batches SET yield_pct=%s, yield_e=%s, yield_g=%s, yield_approved=%s, updated_at=now() WHERE batch_no=%s",
                (y, round(e, 3), round(g_, 3), fs["status"] == "Approved", no))
    if audit_it:
        audit(cur, "YIELD CALCULATED", "%s: %s%% from sample A.R. %s (%s) (%s; BMR limit %s-%s)" %
              (no, y, fs["ar_no"], fs["status"], note, cfg["yieldMin"], cfg["yieldMax"] or "no upper limit"))
    return y, ""

@app.route("/api/batches/<path:no>/yield", methods=["POST"])
def yield_now(no):
    require(PROD | QCOP)
    with db() as conn:
        cur = conn.cursor()
        bt0 = get_batch(cur, no)
        cfg = get_cfg(cur, bt0["process"])
        y, why = recalc_yield(cur, cfg, no, audit_it=True)
        if y is None:
            raise ApiError(why)
    return jsonify({"ok": True, "yield": y})

@app.route("/api/batches/<path:no>/action", methods=["POST"])
def batch_action(no):
    u = require(PROD)
    b = request.get_json() or {}
    act, reason = b.get("action"), str(b.get("reason") or "").strip()
    with db() as conn:
        cur = conn.cursor()
        bt = get_batch(cur, no)
        check_proc(u, bt["process"])
        cfg = get_cfg(cur, bt["process"])
        st = bt["status"]
        if bt["version"] is not None and b.get("version") is not None and int(b["version"]) != bt["version"]:
            raise ApiError("Batch %s was changed by someone else after you opened it. Reload it and try again." % no, 409)
        if act == "complete":
            if st != "Running":
                raise ApiError("Only a Running batch can be completed.")
            if not bt["reaction_start"]:
                raise ApiError("Enter the reaction start time before completing.")
            if not bt["tank"] and csv_list(cfg, "tanks"):
                raise ApiError("Select the receiving tank before completing.")
            sz = float(bt["batch_size"] or 0)
            mx = cfg["mMax"] if (bt["reactor"] == cfg["mReactor"] and cfg["mMax"]) else cfg["maxBatch"]
            if not sz:
                raise ApiError("Batch size is zero. Enter the charge quantities in the steps before completing.")
            if (cfg["minBatch"] and sz < cfg["minBatch"]) or (mx and sz > mx):
                raise ApiError("BMR batch size for %s is %s-%s kg (this batch: %g kg)." % (bt["reactor"], cfg["minBatch"], mx or "no upper limit", sz))
            end = parse_ts(b.get("endAt")) or now_ist()
            if end < bt["start_at"]:
                raise ApiError("End time cannot be before the start time.")
            ov_rmk = str(b.get("overlapRemark") or "").strip()
            clashes = overlap_gate(cur, bt["reactor"], bt["start_at"], end, no, ov_rmk)
            cur.execute("UPDATE batches SET status='Completed', end_at=%s, completed_at=now(), completed_by=%s, "
                        "approval='Pending', updated_at=now(), version=version+1 WHERE batch_no=%s", (end, u["id"], no))
            auto_close(cur, "sample_due", no, note="Batch completed")
            auto_close(cur, "reading_overdue", no, note="Batch completed")
            audit(cur, "BATCH COMPLETED", no)
            overlap_record(cur, u, no, bt["reactor"], clashes, ov_rmk)
            sync_consumption(cur, no, u["id"])
        elif act == "hold":
            require(SUP)
            if st != "Running":
                raise ApiError("Only a Running batch can be put on Hold.")
            if not reason:
                raise ApiError("Reason is mandatory for Hold.")
            cur.execute("UPDATE batches SET status='Hold', hold_reason=%s, updated_at=now(), version=version+1 WHERE batch_no=%s", (reason, no))
            audit(cur, "BATCH HOLD", "%s: %s" % (no, reason))
        elif act == "resume":
            if st != "Hold":
                raise ApiError("Only a batch on Hold can be resumed.")
            cur.execute("UPDATE batches SET status='Running', updated_at=now(), version=version+1 WHERE batch_no=%s", (no,))
            audit(cur, "BATCH RESUMED", "%s%s" % (no, (": " + reason) if reason else ""))
        elif act == "cancel":
            require(SUP)
            if st not in ACTIVE:
                raise ApiError("Only an active batch can be cancelled.")
            if not reason:
                raise ApiError("Reason is mandatory for Cancel.")
            u = sign(cur, u, b, SUP)
            cur.execute("UPDATE batches SET status='Cancelled', cancel_reason=%s, end_at=COALESCE(end_at, now()), "
                        "vacant_from=now(), updated_at=now(), version=version+1 WHERE batch_no=%s", (reason, no))
            for k in ("sample_due", "reading_overdue", "param"):
                auto_close(cur, k, no, note="Batch cancelled")
            audit(cur, "BATCH CANCELLED", "%s: %s" % (no, reason))
        elif act == "verify":
            require(SUP)
            if st != "Completed":
                raise ApiError("Only a Completed batch can be verified.")
            if not bt["reaction_start"] or not bt["start_at"]:
                raise ApiError("Cannot verify: batch timeline incomplete.")
            u = sign(cur, u, b, SUP)
            if int(cfg["verifyNeedsFinalQc"]):
                ok_, why_ = last_sample_ok(cur, no)
                if not ok_:
                    raise ApiError("Verification needs the last QC sample approved and within limits first (Admin setting). " + why_)
            cur.execute("UPDATE batches SET status='Verified', approval='Approved', approved_by=%s, approved_at=now(), "
                        "approval_note=%s, vacant_from=now(), updated_at=now(), version=version+1 WHERE batch_no=%s", (u["id"], reason, no))
            audit(cur, "SUPERVISOR VERIFIED", "%s: reactor %s is now vacant%s" % (no, bt["reactor"], (" | " + reason) if reason else ""))
        elif act == "return":
            require(SUP)
            if st != "Completed":
                raise ApiError("Only a Completed batch can be returned to the operator.")
            if not reason:
                raise ApiError("Enter a note for returning.")
            cur.execute("UPDATE batches SET status='Running', end_at=NULL, completed_at=NULL, completed_by=NULL, "
                        "approval='Returned', approval_note=%s, updated_at=now(), version=version+1 WHERE batch_no=%s", (reason, no))
            audit(cur, "SUPERVISOR RETURNED", "%s: %s" % (no, reason))
        else:
            raise ApiError("Unknown action.")
        saved = fetch_batches(cur, no)[0]
    return jsonify({"batch": saved})

@app.route("/api/batches/<path:no>/release", methods=["POST"])
def release(no):
    """Final Batch Release by the Production Supervisor. Conditions come from Admin settings."""
    u = require(SUP)
    b = request.get_json() or {}
    with db() as conn:
        cur = conn.cursor()
        bt = get_batch(cur, no)
        cfg = get_cfg(cur, bt["process"])
        needs = set(csv_list(cfg, "releaseConditions"))
        if bt["status"] == "Released":
            raise ApiError("Batch is already released.")
        if bt["status"] not in ("Verified", "Completed"):
            raise ApiError("Batch must be completed first (status is %s)." % bt["status"])
        if "verified" in needs and bt["status"] != "Verified":
            raise ApiError("Release needs the Production Supervisor verification first.")
        if "finalqc" in needs:
            ok_, why_ = last_sample_ok(cur, no)
            if not ok_:
                raise ApiError("Release needs the last QC sample approved and within limits. " + why_)
        if "yield" in needs:
            y = bt["yield_pct"]
            if y is None:
                raise ApiError("Release needs the yield to be calculated.")
            if not bt["yield_approved"]:
                raise ApiError("The yield is provisional; the last QC sample must be approved first.")
            if float(y) < cfg["yieldMin"] or (cfg["yieldMax"] and float(y) > cfg["yieldMax"]):
                raise ApiError("Yield %s%% is outside the BMR limit %s–%s%%." % (y, cfg["yieldMin"], cfg["yieldMax"] or "no upper limit"))
        u = sign(cur, u, b, SUP)
        cur.execute("UPDATE batches SET status='Released', release_decision='Released', release_reason=%s, release_by=%s, "
                    "release_at=now(), updated_at=now(), version=version+1 WHERE batch_no=%s", (str(b.get("reason") or ""), u["id"], no))
        audit(cur, "BATCH RELEASED", no)
        saved = fetch_batches(cur, no)[0]
    return jsonify({"batch": saved})

def cons_items(process):
    """Materials the operator confirms for a batch (names are the BMR bill-of-material lines)."""
    if process == PROCESS:
        return CONS_ITEMS
    return [f["label"] for f in pdefs.PDEF[process]["inputs"] if f["cons"]]

def cons_plan(cfg):
    try:
        p = json.loads(cfg.get("consumptionPlan") or "{}")
    except ValueError:
        p = {}
    return p if isinstance(p, dict) else {}

@app.route("/api/reactors/<rc>/status", methods=["POST"])
def reactor_set_status(rc):
    u = require(PROD)
    b = request.get_json() or {}
    st, note = b.get("status"), str(b.get("note") or "").strip()
    with db() as conn:
        cur = conn.cursor()
        cfgs = get_all_cfg(cur)
        proc = process_of_reactor(cfgs, rc)
        if not proc:
            raise ApiError("Unknown reactor.", 404)
        check_proc(u, proc)
        cfg = cfgs[proc]
        if st not in csv_list(cfg, "reactorStatuses") or st in ("Running", "Hold"):
            raise ApiError("Choose Available, Breakdown, Maintenance or another configured status.")
        cur.execute("SELECT 1 FROM batches WHERE reactor=%s AND status IN ('Running','Hold','Completed')", (rc,))
        if cur.fetchone():
            raise ApiError("Reactor has an active batch; its status follows the batch.")
        if st != "Available" and not note:
            raise ApiError("Enter a reason/remark (e.g. breakdown details).")
        cur.execute("INSERT INTO reactor_status (reactor,status,note,by_user) VALUES (%s,%s,%s,%s) "
                    "ON CONFLICT (reactor) DO UPDATE SET status=EXCLUDED.status, note=EXCLUDED.note, by_user=EXCLUDED.by_user, at=now()",
                    (rc, st, note, u["id"]))
        audit(cur, "REACTOR STATUS", "%s → %s%s" % (rc, st, (": " + note) if note else ""))
    return jsonify({"ok": True})

# Approved Admin-controlled correction of an already-started batch number.
def _batch_number_edit_enabled(cur):
    cur.execute("SELECT value FROM app_settings WHERE key='batch_number.edit_enabled'")
    row = cur.fetchone()
    return bool(row and str(row["value"]).lower() in ("1", "true", "yes", "on"))


@app.route("/api/batch-number-edit-setting", methods=["GET", "PUT"])
def batch_number_edit_setting():
    u = require()
    with db() as conn:
        cur = conn.cursor()
        if request.method == "PUT":
            if u["role"] != "admin":
                raise ApiError("Only Admin can change the batch-number editing setting.", 403)
            b = request.get_json() or {}
            enabled = b.get("enabled")
            if not isinstance(enabled, bool):
                raise ApiError("Enabled must be true or false.")
            reason = str(b.get("reason") or "").strip()
            if not reason:
                raise ApiError("Reason is required for the audit trail.")
            cur.execute(
                "INSERT INTO app_settings (key,value,updated_by) VALUES ('batch_number.edit_enabled',%s,%s) "
                "ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value,updated_by=EXCLUDED.updated_by,updated_at=now()",
                ("true" if enabled else "false", u["id"]),
            )
            audit(cur, "BATCH NUMBER EDIT SETTING", "Batch-number editing %s. Reason: %s" %
                  ("enabled" if enabled else "disabled", reason))
        return jsonify({"enabled": _batch_number_edit_enabled(cur)})


@app.route("/api/batches/<path:no>/number", methods=["POST"])
def correct_batch_number(no):
    u = require({"operator", "supervisor", "manager"})
    b = request.get_json() or {}
    new_no = str(b.get("newBatchNo") or "").strip()
    reason = str(b.get("reason") or "").strip()
    # The number is shown inside page buttons, so only safe characters are accepted.
    if len(new_no) > 80 or not re.fullmatch(r"[A-Za-z0-9/_. -]+", new_no):
        raise ApiError("Enter a valid new batch number (1–80 characters: letters, numbers, space and / _ . - only).")
    if not reason or len(reason) > 300:
        raise ApiError("Enter a reason (maximum 300 characters).")
    if new_no == no:
        raise ApiError("The new batch number is the same as the current number.")
    with db() as conn:
        cur = conn.cursor()
        if not _batch_number_edit_enabled(cur):
            raise ApiError("Batch-number editing is disabled by Admin.", 403)
        cur.execute("SELECT * FROM batches WHERE batch_no=%s FOR UPDATE", (no,))
        bt = cur.fetchone()
        if not bt:
            raise ApiError("Batch not found.", 404)
        if u["role"] == "operator":
            check_proc(u, bt["process"])
        if bt["status"] in ("Released", "Cancelled"):
            raise ApiError("The batch number is locked: this batch is %s." % bt["status"], 409)
        # Serialize corrections targeting the same new number; the primary key remains the final guard.
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("batch-number:" + new_no,))
        cur.execute("SELECT 1 FROM batches WHERE batch_no=%s", (new_no,))
        if cur.fetchone():
            raise ApiError("Batch number %s already exists." % new_no, 409)
        cur.execute("SELECT 1 FROM batch_bmr WHERE batch_no=%s", (new_no,))
        if cur.fetchone():
            raise ApiError("A BMR record already uses batch number %s." % new_no, 409)
        # A six-digit MPIN is required; the acting/signer identity and reason are written to the append-only audit trail.
        sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")},
                  {"operator", "supervisor", "manager"})
        cur.execute("UPDATE batches SET batch_no=%s,updated_at=now(),version=version+1 WHERE batch_no=%s",
                    (new_no, no))
        # These tables intentionally have no FK to batches; update their live references in this transaction.
        for table in ("samples", "batch_bmr", "request_ids", "material_transactions", "alerts"):
            cur.execute("UPDATE " + table + " SET batch_no=%s WHERE batch_no=%s", (new_no, no))
        audit(cur, "BATCH NUMBER CORRECTION",
              "Batch number changed from %s to %s by %s (signed by %s, %s). Reason: %s" %
              (no, new_no, u["id"], sg["id"], sg["role"], reason))
    return jsonify({"ok": True, "oldBatchNo": no, "newBatchNo": new_no})

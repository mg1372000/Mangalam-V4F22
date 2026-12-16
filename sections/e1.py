# SECTION: Stage E1 options
# VERSION: 1.0
# OWNS: Admin UI options (what the reactor window shows, notification sound, overlap-check rules), reactor idle/utilisation report with filters.
# To change this section: replace only this file (plus static/js/95_e1_views.js) and bump VERSION.
SECTION = 'Stage E1 options'
VERSION = '1.0'

import json
from datetime import timedelta
from flask import jsonify, request
from core import app, ApiError, ACTIVE, audit, csv_list, db, get_all_cfg, now_ist, out_iso, out_local, parse_ts, require, PROC_NAMES, PROD, QCOP

NEEDS_FROM = {}

UI_DEFAULTS = {"reactorView": "summary,steps,samples,bmr,vacant", "notifSound": "on", "notifVol": "60", "overlapGap": "0", "overlapCancelled": "0", "viewGroups": "[]", "highlight": "[]"}
VIEW_PARTS = ("summary", "steps", "samples", "bmr", "vacant")


def ui_settings(cur):
    cur.execute("SELECT key, value FROM app_settings WHERE key LIKE 'ui.%'")
    got = {r["key"][3:]: r["value"] for r in cur.fetchall()}
    out = {k: got.get(k, v) for k, v in UI_DEFAULTS.items()}
    return {"reactorView": [x for x in out["reactorView"].split(",") if x in VIEW_PARTS], "notifSound": out["notifSound"] == "on",
            "notifVol": max(0, min(100, int(float(out["notifVol"] or 0)))), "overlapGap": max(0, int(float(out["overlapGap"] or 0))),
            "overlapCancelled": out["overlapCancelled"] == "1", "viewGroups": _jl(out["viewGroups"]), "highlight": _jl(out["highlight"])}


def _jl(t):
    try:
        v = json.loads(t or "[]")
    except ValueError:
        v = []
    return v if isinstance(v, list) else []


@app.route("/api/ui-settings", methods=["GET"])
def ui_get():
    require()
    with db() as conn:
        return jsonify(ui_settings(conn.cursor()))


@app.route("/api/ui-settings", methods=["POST"])
def ui_set():
    u = require({"admin"})
    b = request.get_json(silent=True) or {}
    new = {}
    if "reactorView" in b:
        v = [x for x in (b["reactorView"] or []) if x in VIEW_PARTS]
        new["reactorView"] = ",".join(v)
    if "notifSound" in b:
        new["notifSound"] = "on" if b["notifSound"] else "off"
    if "notifVol" in b:
        try:
            vol = int(float(b["notifVol"]))
        except (TypeError, ValueError):
            raise ApiError("Volume must be a number from 0 to 100.")
        if not 0 <= vol <= 100:
            raise ApiError("Volume must be from 0 to 100.")
        new["notifVol"] = str(vol)
    if "overlapGap" in b:
        try:
            g = int(float(b["overlapGap"]))
        except (TypeError, ValueError):
            raise ApiError("Minimum gap must be a number of minutes.")
        if not 0 <= g <= 1440:
            raise ApiError("Minimum gap must be 0 to 1440 minutes.")
        new["overlapGap"] = str(g)
    if "overlapCancelled" in b:
        new["overlapCancelled"] = "1" if b["overlapCancelled"] else "0"
    if "viewGroups" in b:
        gs = []
        for g in b["viewGroups"] or []:
            nm = str(g.get("name") or "").strip()[:40]
            parts = [str(x).strip()[:40] for x in (g.get("parts") or []) if str(x).strip()]
            if not nm or len(set(parts)) < 2:
                raise ApiError("A view group needs a name and at least two different components.")
            gs.append({"name": nm, "parts": list(dict.fromkeys(parts))})
        new["viewGroups"] = json.dumps(gs)
    if "highlight" in b:
        new["highlight"] = json.dumps([str(x).strip()[:40] for x in (b["highlight"] or []) if str(x).strip()])
    with db() as conn:
        cur = conn.cursor()
        for k, v in new.items():
            cur.execute("INSERT INTO app_settings (key,value,updated_by) VALUES (%s,%s,%s) ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_by=EXCLUDED.updated_by, updated_at=now()",
                        ("ui." + k, v, u["id"]))
        if new:
            audit(cur, "UI SETTINGS", "; ".join("%s=%s" % kv for kv in new.items()))
        return jsonify(ui_settings(cur))


@app.route("/api/reactor-report")
def reactor_report():
    """Reactor idle time and utilisation for any process and any time window (default: last 30 days)."""
    require(PROD | QCOP | {"manager", "qa"})
    proc = request.args.get("process") or ""
    now = now_ist()
    t1 = parse_ts(request.args.get("to")) or now
    t0 = parse_ts(request.args.get("from")) or (t1 - timedelta(days=30))
    if t0 >= t1:
        raise ApiError("'From' must be before 'To'.")
    if proc and proc not in PROC_NAMES:
        raise ApiError("Unknown process.")
    try:
        page, size = max(1, int(request.args.get("page", 1))), min(200, max(1, int(request.args.get("size", 10))))
    except ValueError:
        raise ApiError("Bad page.")
    span = (t1 - t0).total_seconds()
    with db() as conn:
        cur = conn.cursor()
        cfgs = get_all_cfg(cur)
        rows = []
        for p in ([proc] if proc else PROC_NAMES):
            cur.execute("SELECT batch_no, reactor, status, start_at, end_at, vacant_from FROM batches WHERE process=%s AND status<>'Cancelled' AND start_at IS NOT NULL ORDER BY start_at", (p,))
            bs = cur.fetchall()
            for rc in csv_list(cfgs[p], "reactors"):
                mine = [b for b in bs if b["reactor"] == rc]
                occ, vac, n, cyc = 0.0, 0.0, 0, []
                for i, b in enumerate(mine):
                    end_occ = b["vacant_from"] or (now if b["status"] in ACTIVE else b["end_at"] or b["start_at"])
                    s_, e_ = max(b["start_at"], t0), min(end_occ, t1)
                    if e_ > s_:
                        occ += (e_ - s_).total_seconds()
                    if b["start_at"] < t1 and (b["end_at"] or now) > t0:
                        n += 1
                    if b["end_at"]:
                        cyc.append((b["end_at"] - b["start_at"]).total_seconds() / 3600)
                    if b["vacant_from"]:
                        nxt = mine[i + 1]["start_at"] if i + 1 < len(mine) else now
                        s2, e2 = max(b["vacant_from"], t0), min(nxt, t1)
                        if e2 > s2:
                            vac += (e2 - s2).total_seconds() / 3600
                rows.append({"process": p, "reactor": rc, "batches": n, "idleH": round(vac, 1), "utilPct": round(100 * occ / span, 1),
                             "avgCycleH": round(sum(cyc) / len(cyc), 1) if cyc else None})
    total = len(rows)
    pages = max(1, -(-total // size))
    page = min(page, pages)
    return jsonify({"rows": rows[(page - 1) * size: page * size], "total": total, "page": page, "pages": pages, "from": out_iso(t0), "to": out_iso(t1)})

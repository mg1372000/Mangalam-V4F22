# SECTION: Admin
# VERSION: 1.0
# OWNS: Admin settings: BMR/CAM limits, configuration save, materials.
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'Admin'
VERSION = '1.0'

import json
import re
import pdefs
from flask import Flask, jsonify, request, send_from_directory, g, Response

from core import app
from core import (
    ApiError,
    DEFAULT_CFG,
    LONG_TEXT,
    MAT_TYPES,
    NUM_KEYS,
    OPTIONAL_TEXT,
    PROCESS,
    PROC_NAMES,
    PROD,
    RELEASE_OPTIONS,
    TEXT_KEYS,
    audit,
    csv_list,
    db,
    get_all_cfg,
    pkey,
    require,
    to_num)


# Names this section uses from other sections. app.py links them after all sections are loaded (avoids circular imports).
# If you start using a function from another section here, add it to this list.
NEEDS_FROM = {
    'batches': ['cons_items', 'get_batch'],
    'masterlists': ['names_ok', 'names_ok_new'],
}

def ledger_selection(cur):
    """Materials the Admin ticked for the Raw Material Ledger (one list for the whole plant). None = nothing chosen yet, all are shown."""
    cur.execute("SELECT value FROM app_settings WHERE key='ledger.materials'")
    r = cur.fetchone()
    if not r:
        return None
    try:
        v = json.loads(r["value"])
        return [str(x) for x in v] if isinstance(v, list) else None
    except ValueError:
        return None


@app.route("/api/ledger-materials", methods=["GET", "POST"])
def ledger_materials():
    u = require()
    with db() as conn:
        cur = conn.cursor()
        if request.method == "POST":
            if u["role"] != "admin":
                raise ApiError("Only the Admin chooses the ledger materials.", 403)
            names = (request.get_json(silent=True) or {}).get("names")
            if not isinstance(names, list):
                raise ApiError("Send the list of materials.")
            cur.execute("SELECT name FROM master_items WHERE kind='material' AND active")
            ok = {r["name"] for r in cur.fetchall()}
            bad = [n for n in names if n not in ok]
            if bad:
                raise ApiError("Not in the material master list: " + ", ".join(bad[:5]))
            names = list(dict.fromkeys(names))
            cur.execute("INSERT INTO app_settings (key,value,updated_by) VALUES ('ledger.materials',%s,%s) ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_by=EXCLUDED.updated_by, updated_at=now()",
                        (json.dumps(names), u["id"]))
            audit(cur, "LEDGER MATERIALS", "Raw Material Ledger shows %d material(s): %s" % (len(names), ", ".join(names)[:300]))
        sel = ledger_selection(cur)
        cur.execute("SELECT name FROM master_items WHERE kind='material' AND active ORDER BY lower(name)")
        return jsonify({"selected": sel, "all": [r["name"] for r in cur.fetchall()]})


@app.route("/api/materials", methods=["POST"])
def save_material():
    u = require(PROD)
    b = request.get_json() or {}
    qty = to_num(b.get("qty"), "Quantity")
    if qty <= 0:
        raise ApiError("Enter quantity > 0.")
    if b.get("type") not in MAT_TYPES:
        raise ApiError("Invalid transaction type.")
    if not b.get("name"):
        raise ApiError("Select material.")
    with db() as conn:
        cur = conn.cursor()
        names_ok(cur, "material", [b["name"]], "Material")
        sel = ledger_selection(cur)
        if sel is not None and b["name"] not in sel:
            raise ApiError("'%s' is not on the Raw Material Ledger list. The Admin can add it in Master Data." % b["name"])
        if b.get("batch"):
            get_batch(cur, b["batch"], lock=False)
        cur.execute("INSERT INTO material_transactions (name,type,qty,batch_no,lot,by_user) VALUES (%s,%s,%s,%s,%s,%s)",
                    (b["name"], b["type"], qty, b.get("batch") or None, b.get("lot") or "", b.get("user") or u["id"]))
        audit(cur, "MATERIAL", "%s %g kg %s%s" % (b["type"], qty, b["name"], (" against " + b["batch"]) if b.get("batch") else ""))
    return jsonify({"ok": True})

def apply_cfg(cur, u, process, new, reason, restore=False, no_change_ok=False):
    """Validates and saves process settings (used by Admin Settings and by the BMR master editor). Returns True if something changed."""
    est = process == PROCESS
    pd = pdefs.PDEF[process]
    cfgs = get_all_cfg(cur)
    cur_cfg = cfgs[process]
    n = dict(cur_cfg)
    for k, val in new.items():
        if k in NUM_KEYS:
            x = to_num(val, k, minimum=0)
            n[k] = int(x) if x == int(x) else x
        elif k in TEXT_KEYS:
            sv = str(val)
            if k not in OPTIONAL_TEXT and not sv.strip():
                raise ApiError("Required: " + k)
            n[k] = sv if k in LONG_TEXT else sv.strip()
    n["prefix"] = "".join(c for c in n["prefix"] if c.isalnum() or c in ("-", "/"))
    if not n["prefix"]:
        raise ApiError("Prefix must contain letters/digits.")
    for p2 in PROC_NAMES:
        if p2 != process and cfgs[p2]["prefix"] == n["prefix"]:
            raise ApiError("Prefix %s is already used by %s." % (n["prefix"], p2))
    rlist = csv_list(n, "reactors")
    if not rlist or len(set(rlist)) != len(rlist):
        raise ApiError("Reactor list must be non-empty with no repeats.")
    for p2 in PROC_NAMES:
        if p2 != process and set(rlist) & set(csv_list(cfgs[p2], "reactors")):
            raise ApiError("A reactor in this list already belongs to %s." % p2)
    if n["mReactor"] and n["mReactor"] not in rlist:
        raise ApiError("Restricted-size reactor must be in the reactor list.")
    if n["maxBatch"] or n["minBatch"] or n["mMax"]:
        if n["maxBatch"] and n["minBatch"] >= n["maxBatch"]:
            raise ApiError("Check batch size limits (min < max).")
        if n["mMax"] and (n["mMax"] < n["minBatch"] or (n["maxBatch"] and n["mMax"] > n["maxBatch"])):
            raise ApiError("Check batch size limits (restricted max within range).")
    if n["tempMin"] >= n["tempMax"]:
        raise ApiError("Temperature min must be below max.")
    if n["pMax"] and n["pMin"] >= n["pMax"]:
        raise ApiError("%s min must be below max." % (n["pLabel"] or "Second parameter"))
    if pd["pLabel"] and not n["pLabel"].strip():
        raise ApiError("This process records %s; the parameter name cannot be empty." % pd["pLabel"])
    if est and n["ratioMin"] >= n["ratioMax"]:
        raise ApiError("Ratio min must be below max.")
    if n["yieldMax"] and n["yieldMin"] >= n["yieldMax"]:
        raise ApiError("Yield min must be below max.")
    if n["sessionMin"] < 1:
        raise ApiError("Auto logout must be ≥ 1 minute.")
    try:
        re.compile(n["arRegex"])
    except re.error:
        raise ApiError("A.R. pattern is not a valid expression.")
    comps = [c.strip() for c in n["qcComps"].split(",") if c.strip()]
    if len(set(comps)) != len(comps):
        raise ApiError("QC component names must be unique.")
    for need in pd["need"]:
        if need not in comps:
            raise ApiError("QC components must include %s (used for specification and yield)." % need)
    if not est:
        if n["specComp"] not in comps:
            raise ApiError("The control-point component %s must be one of the QC components." % n["specComp"])
        if n["specMode"] not in ("min", "max"):
            raise ApiError("Control point type must be min (NLT) or max (NMT).")
    names_ok_new(cur, "equip", rlist + csv_list(n, "tanks") + ([n["mReactor"]] if n["mReactor"] else []),
                 csv_list(cur_cfg, "reactors") + csv_list(cur_cfg, "tanks") + [cur_cfg["mReactor"]], "Equipment")
    names_ok_new(cur, "material", csv_list(n, "catalysts"), csv_list(cur_cfg, "catalysts"), "Material")
    names_ok_new(cur, "qc", comps, csv_list(cur_cfg, "qcComps"), "QC component")
    rel = {c.strip() for c in n["releaseConditions"].split(",") if c.strip()}
    if not rel <= RELEASE_OPTIONS:
        raise ApiError("Release conditions may contain only: verified, finalqc, yield.")
    n["releaseConditions"] = ",".join(sorted(rel, key=["verified", "finalqc", "yield"].index))
    sts = [c.strip() for c in n["reactorStatuses"].split(",") if c.strip()]
    for need in ("Available", "Running", "Hold"):
        if need not in sts:
            raise ApiError("Reactor statuses must include Available, Running and Hold.")
    n["arPrefix"] = "".join(c for c in n["arPrefix"] if c.isalnum() or c in ("-", "/"))
    if not n["arPrefix"]:
        raise ApiError("A.R. prefix must contain letters/digits.")
    for k in ("defFreshPurity", "defRecPurity", "defRecTC", "defCamPurity"):
        if n[k] > 100:
            raise ApiError("Default purity cannot be more than 100%.")
    try:
        plan = json.loads(n["consumptionPlan"])
        assert isinstance(plan, dict) and set(plan) <= set(cons_items(process))
        for k, v in plan.items():
            if v is not None:
                assert isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) and x >= 0 for x in v) and v[0] <= v[1]
    except (ValueError, AssertionError):
        raise ApiError("Allowed consumption: each material needs a minimum and maximum (minimum not above maximum), or leave it blank.")
    if n["verifyNeedsFinalQc"] not in (0, 1):
        raise ApiError("Verify needs Final QC must be 0 or 1.")
    changes = []
    for k in DEFAULT_CFG:
        if str(cur_cfg[k]) != str(n[k]):
            changes.append("%s: %s → %s" % (k, str(cur_cfg[k])[:40], str(n[k])[:40]))
            cur.execute("INSERT INTO app_settings (key,value,updated_by) VALUES (%s,%s,%s) "
                        "ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_by=EXCLUDED.updated_by, updated_at=now()",
                        (pkey(process, k), str(n[k]), u["id"]))
    if not changes:
        if no_change_ok:
            return False
        raise ApiError("No changes.")
    audit(cur, "CONFIG RESTORED" if restore else "CONFIG CHANGED", "[%s] " % process + "; ".join(changes) + " | Reason: " + reason)
    return True

@app.route("/api/config", methods=["PUT"])
def save_config():
    u = require({"admin"})
    b = request.get_json() or {}
    new, reason = b.get("cfg") or {}, str(b.get("reason") or "").strip()
    process = b.get("process") or PROCESS
    if process not in PROC_NAMES:
        raise ApiError("Unknown process.")
    if not reason:
        raise ApiError("Reason is required for the audit trail.")
    with db() as conn:
        apply_cfg(conn.cursor(), u, process, new, reason, restore=bool(b.get("restore")))
    return jsonify({"ok": True})

@app.route("/api/mpin-signing-settings", methods=["GET", "PUT"])
def mpin_signing_settings():
    """Admin-only, plant-wide post-logout MPIN grace period for the same browser."""
    u = require({"admin"})
    with db() as conn:
        cur = conn.cursor()
        if request.method == "PUT":
            b = request.get_json() or {}
            raw = b.get("graceMinutes")
            try:
                minutes = int(raw)
            except (TypeError, ValueError):
                raise ApiError("MPIN grace period must be a whole number of minutes.")
            if str(raw).strip() != str(minutes) or not 0 <= minutes <= 60:
                raise ApiError("MPIN grace period must be between 0 and 60 whole minutes.")
            reason = str(b.get("reason") or "").strip()
            if not reason:
                raise ApiError("Reason is required for the audit trail.")
            cur.execute(
                "INSERT INTO app_settings (key,value,updated_by) VALUES ('mpin.grace_minutes',%s,%s) "
                "ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_by=EXCLUDED.updated_by, updated_at=now()",
                (str(minutes), u["id"]),
            )
            audit(cur, "MPIN GRACE CONFIG", "Same-browser post-logout signing window set to %d minute(s). Reason: %s" % (minutes, reason))
        cur.execute("SELECT value FROM app_settings WHERE key='mpin.grace_minutes'")
        row = cur.fetchone()
        try:
            minutes = max(0, min(60, int(row["value"]))) if row else 10
        except (TypeError, ValueError, KeyError):
            minutes = 10
    return jsonify({"graceMinutes": minutes})

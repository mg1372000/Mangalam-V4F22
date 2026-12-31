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


# ---------------------------------------------------------------------------
# MTCMS training policy administration.
# V4F22 stores versioned policy configuration and emits new-joiner events;
# MTCMS remains authoritative for programme assignments and qualification.
import datetime as _dt

_MTCMS_POLICY_TARGETS = {"company", "department", "sub_department", "designation", "shift"}
_MTCMS_OPERATION = re.compile(r"^[a-z][a-z0-9_.-]{2,119}$")
_MTCMS_RESOURCE = {"reactor", "column", "flaker", "batch", "sample", "qc", "bmr"}

def _policy_json_object(value, label):
    if not isinstance(value, dict):
        raise ApiError("%s must be an object." % label)
    return value

def _clean_policy(applicability, settings, rules):
    applicability = _policy_json_object(applicability, "Applicability")
    unknown = set(applicability) - _MTCMS_POLICY_TARGETS
    if unknown:
        raise ApiError("Unknown applicability field(s): " + ", ".join(sorted(unknown)))
    clean_targets = {}
    for key, values in applicability.items():
        if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() or len(v) > 100 for v in values):
            raise ApiError("%s must be a list of non-empty names." % key)
        if key in {"sub_department", "shift"} and values:
            raise ApiError("%s targeting is unavailable until the employee source provides this field." % key.replace("_", " ").title())
        clean_targets[key] = list(dict.fromkeys(v.strip() for v in values))
    settings = _policy_json_object(settings, "Settings")
    allowed_settings = {"new_joiners", "pass_mark", "max_attempts", "department_approval",
                        "qa_approval", "validity_days", "reminders_days", "restrict_until_cleared"}
    if set(settings) - allowed_settings:
        raise ApiError("Unknown training setting(s).")
    defaults = {"new_joiners": True, "pass_mark": 70, "max_attempts": 3,
                "department_approval": True, "qa_approval": False,
                "validity_days": 365, "reminders_days": [30, 15, 7],
                "restrict_until_cleared": True}
    defaults.update(settings)
    if not isinstance(defaults["new_joiners"], bool) or not isinstance(defaults["department_approval"], bool) or not isinstance(defaults["qa_approval"], bool) or not isinstance(defaults["restrict_until_cleared"], bool):
        raise ApiError("Boolean training settings must be true or false.")
    if isinstance(defaults["pass_mark"], bool) or not isinstance(defaults["pass_mark"], (int, float)) or not 0 <= defaults["pass_mark"] <= 100:
        raise ApiError("Pass mark must be between 0 and 100.")
    if isinstance(defaults["max_attempts"], bool) or not isinstance(defaults["max_attempts"], int) or not 1 <= defaults["max_attempts"] <= 20:
        raise ApiError("Maximum attempts must be between 1 and 20.")
    if isinstance(defaults["validity_days"], bool) or not isinstance(defaults["validity_days"], int) or not 1 <= defaults["validity_days"] <= 3650:
        raise ApiError("Validity must be between 1 and 3650 days.")
    reminders = defaults["reminders_days"]
    if not isinstance(reminders, list) or any(isinstance(x, bool) or not isinstance(x, int) or not 0 <= x <= 365 for x in reminders):
        raise ApiError("Reminder days must be a list of whole numbers from 0 to 365.")
    defaults["reminders_days"] = sorted(set(reminders), reverse=True)
    if not isinstance(rules, list) or len(rules) > 200:
        raise ApiError("Rules must be a list (maximum 200).")
    clean_rules, seen = [], set()
    for rule in rules:
        if not isinstance(rule, dict):
            raise ApiError("Each operation rule must be an object.")
        op = str(rule.get("operation") or "").strip()
        resource = str(rule.get("resource_type") or "").strip().lower()
        programme = str(rule.get("training_programme_id") or "").strip()
        mandatory = rule.get("mandatory", True)
        if not _MTCMS_OPERATION.fullmatch(op) or resource not in _MTCMS_RESOURCE or not programme or len(programme) > 120:
            raise ApiError("Each rule needs a valid operation, resource type and MTCMS training programme ID.")
        if not isinstance(mandatory, bool):
            raise ApiError("Rule mandatory must be true or false.")
        key = (op, resource)
        if key in seen:
            raise ApiError("Duplicate operation/resource rule: %s / %s." % key)
        seen.add(key)
        clean_rules.append({"operation": op, "resource_type": resource,
                            "training_programme_id": programme, "mandatory": mandatory})
    return clean_targets, defaults, clean_rules

def _policy_out(cur, policy_id):
    cur.execute("SELECT id, name, status, effective_at, created_at, created_by, reason, applicability, settings FROM mtcms_training_policies WHERE id=%s", (policy_id,))
    p = cur.fetchone()
    if not p:
        return None
    cur.execute("SELECT operation, resource_type, training_programme_id, mandatory FROM mtcms_training_policy_rules WHERE policy_id=%s ORDER BY operation, resource_type", (policy_id,))
    return {"id": p["id"], "name": p["name"], "status": p["status"],
            "effectiveAt": p["effective_at"].isoformat() if p["effective_at"] else None,
            "createdAt": p["created_at"].isoformat() if p["created_at"] else None,
            "createdBy": p["created_by"], "reason": p["reason"],
            "applicability": p["applicability"], "settings": p["settings"],
            "rules": [{"operation": r["operation"], "resource_type": r["resource_type"],
                       "training_programme_id": r["training_programme_id"], "mandatory": r["mandatory"]}
                      for r in cur.fetchall()]}

@app.route("/api/mtcms/policies", methods=["GET"])
def mtcms_policies_get():
    require({"admin"})
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id FROM mtcms_training_policies ORDER BY id DESC")
        return jsonify({"policies": [_policy_out(cur, r["id"]) for r in cur.fetchall()]})

@app.route("/api/mtcms/policies", methods=["POST"])
def mtcms_policy_create():
    u = require({"admin"})
    b = request.get_json() or {}
    name = str(b.get("name") or "").strip()[:120]
    reason = str(b.get("reason") or "").strip()[:500]
    if not name or not reason:
        raise ApiError("Policy name and change reason are required.")
    applicability, settings, rules = _clean_policy(b.get("applicability", {}), b.get("settings", {}), b.get("rules", []))
    with db() as conn:
        cur = conn.cursor()
        cur.execute("INSERT INTO mtcms_training_policies (name,status,created_by,reason,applicability,settings) VALUES (%s,'draft',%s,%s,%s::jsonb,%s::jsonb) RETURNING id",
                    (name, u["id"], reason, json.dumps(applicability), json.dumps(settings)))
        pid = cur.fetchone()["id"]
        for r in rules:
            cur.execute("INSERT INTO mtcms_training_policy_rules (policy_id,operation,resource_type,training_programme_id,mandatory) VALUES (%s,%s,%s,%s,%s)",
                        (pid, r["operation"], r["resource_type"], r["training_programme_id"], r["mandatory"]))
        audit(cur, "MTCMS POLICY DRAFT", "Created policy #%s (%s): %s" % (pid, name, reason))
        return jsonify({"ok": True, "policy": _policy_out(cur, pid)}), 201

@app.route("/api/mtcms/policies/<int:policy_id>", methods=["PUT"])
def mtcms_policy_update(policy_id):
    u = require({"admin"})
    b = request.get_json() or {}
    name = str(b.get("name") or "").strip()[:120]
    reason = str(b.get("reason") or "").strip()[:500]
    if not name or not reason:
        raise ApiError("Policy name and change reason are required.")
    applicability, settings, rules = _clean_policy(b.get("applicability", {}), b.get("settings", {}), b.get("rules", []))
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT status FROM mtcms_training_policies WHERE id=%s FOR UPDATE", (policy_id,))
        p = cur.fetchone()
        if not p:
            raise ApiError("Policy not found.", 404)
        if p["status"] != "draft":
            raise ApiError("Only draft policies can be edited. Create a new version instead.", 409)
        cur.execute("UPDATE mtcms_training_policies SET name=%s,reason=%s,applicability=%s::jsonb,settings=%s::jsonb WHERE id=%s",
                    (name, reason, json.dumps(applicability), json.dumps(settings), policy_id))
        cur.execute("DELETE FROM mtcms_training_policy_rules WHERE policy_id=%s", (policy_id,))
        for r in rules:
            cur.execute("INSERT INTO mtcms_training_policy_rules (policy_id,operation,resource_type,training_programme_id,mandatory) VALUES (%s,%s,%s,%s,%s)",
                        (policy_id, r["operation"], r["resource_type"], r["training_programme_id"], r["mandatory"]))
        audit(cur, "MTCMS POLICY EDITED", "Draft #%s updated: %s" % (policy_id, reason))
        return jsonify({"ok": True, "policy": _policy_out(cur, policy_id)})

@app.route("/api/mtcms/policies/<int:policy_id>/activate", methods=["POST"])
def mtcms_policy_activate(policy_id):
    u = require({"admin"})
    reason = str((request.get_json() or {}).get("reason") or "").strip()[:500]
    if not reason:
        raise ApiError("Activation reason is required.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT status FROM mtcms_training_policies WHERE id=%s FOR UPDATE", (policy_id,))
        p = cur.fetchone()
        if not p:
            raise ApiError("Policy not found.", 404)
        if p["status"] != "draft":
            raise ApiError("Only a draft policy can be activated.", 409)
        cur.execute("UPDATE mtcms_training_policies SET status='superseded' WHERE status='active'")
        cur.execute("UPDATE mtcms_training_policies SET status='active',effective_at=now(),activation_reason=%s WHERE id=%s",
                    (reason, policy_id))
        audit(cur, "MTCMS POLICY ACTIVATED", "Policy #%s is active. Reason: %s. Existing employees require reassessment by MTCMS." % (policy_id, reason))
        return jsonify({"ok": True, "policy": _policy_out(cur, policy_id)})


# MTCMS service outbox API. Configure MTCMS_OUTBOX_TOKEN as a secret shared
# only with the MTCMS integration worker. Events are claimed in short batches.
import hmac as _hmac

def _require_mtcms_worker():
    expected = (os.getenv("MTCMS_OUTBOX_TOKEN") or "").strip()
    supplied = request.headers.get("Authorization", "")
    supplied = supplied[7:].strip() if supplied.startswith("Bearer ") else ""
    if not expected or not supplied or not _hmac.compare_digest(expected, supplied):
        raise ApiError("MTCMS service authentication required.", 401)

@app.route("/api/integrations/mtcms/outbox", methods=["GET"])
def mtcms_outbox_claim():
    _require_mtcms_worker()
    try:
        limit = min(100, max(1, int(request.args.get("limit", "25"))))
    except ValueError:
        raise ApiError("Invalid outbox limit.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, employee_id, policy_id, payload FROM mtcms_policy_outbox "
                    "WHERE state IN ('pending','failed') OR (state='processing' AND claimed_at < now() - interval '5 minutes') ORDER BY id LIMIT %s FOR UPDATE SKIP LOCKED", (limit,))
        rows = cur.fetchall()
        for row in rows:
            cur.execute("UPDATE mtcms_policy_outbox SET state='processing',claimed_at=now(),last_error=NULL WHERE id=%s", (row["id"],))
        return jsonify({"events": [{"id": r["id"], "employee_id": r["employee_id"],
                                    "policy_id": r["policy_id"], "payload": r["payload"]} for r in rows]})

@app.route("/api/integrations/mtcms/outbox/<int:event_id>/ack", methods=["POST"])
def mtcms_outbox_ack(event_id):
    _require_mtcms_worker()
    body = request.get_json() or {}
    success = body.get("success")
    if not isinstance(success, bool):
        raise ApiError("success must be true or false.")
    error = str(body.get("error") or "").strip()[:500]
    with db() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE mtcms_policy_outbox SET state=%s,delivered_at=CASE WHEN %s THEN now() ELSE NULL END,claimed_at=NULL,last_error=%s "
                    "WHERE id=%s AND state='processing'",
                    ("delivered" if success else "failed", success, None if success else (error or "MTCMS delivery failed"), event_id))
        if cur.rowcount != 1:
            raise ApiError("Outbox event not found or not currently processing.", 404)
        return jsonify({"ok": True})

# SECTION: Master lists
# VERSION: 1.0
# OWNS: Shared lists of QC components, equipment and materials; picking rules; rename that shows the new name everywhere.
# To change this section: replace only this file (plus schema/120_master_lists.sql and static/js/90_master_data.js) and bump VERSION.
SECTION = 'Master lists'
VERSION = '1.4'

import json
import pdefs
from flask import jsonify, request
from core import app, ApiError, audit, db, require, csv_list, get_all_cfg, pkey, PROC_NAMES, cache_clear, CONS_ITEMS

NEEDS_FROM = {}

COL_DEFAULTS = ["Acetic Acid", "Xylene", "Tricyclene", "Camphene", "Low boilers", "IFA", "IBA", "HB"]   # = DEFAULT list of a new Column
KINDS = {"qc": "QC component", "equip": "Equipment", "material": "Material", "test": "Extra test"}

# Approved canonical QC component master (aliases remain untouched in historical/configured data).
QC_CANONICAL_COMPONENTS = (
    "Acetic Acid (Acid)",
    "Alpha Pinene fixed",
    "Beta Pinene",
    "Borneol (BO)",
    "Camphene (Camphene fixed)",
    "Camphor (Camphor fixed)",
    "Carene",
    "Dipentene",
    "High Boilers (HB)",
    "Isoborneol (IBO)",
    "Isobornyl Acetate (IBA)",
    "Isobornyl Formate (IFA)",
    "Isofenchol (IFA-OL, IF-ol)",
    "Isofenchone (IF-One)",
    "Low Boilers",
    "Others",
    "Terpinene",
    "Terpinolene",
    "Tricyclene (Tricyclene fixed)",
    "Xylene fixed",
)
CSV_KEYS = {"qc": ["qcComps"], "equip": ["reactors", "mReactor", "tanks"], "material": ["catalysts"], "test": []}
SINGLE_KEYS = {"qc": ["specComp"], "equip": [], "material": [], "test": []}


def _norm(s):
    return " ".join(str(s or "").lower().split())


def _csv(s):
    return [x.strip() for x in str(s or "").split(",") if x.strip()]


def _scan(cur):
    """Every name that is already in use: {kind: {name: set(where)}}. Used for the first fill of the lists, usage counts and checks."""
    out = {k: {} for k in KINDS}

    def add(kind, name, where):
        name = str(name or "").strip()
        if name:
            out[kind].setdefault(name, set()).add(where)
    cfgs = get_all_cfg(cur)
    for p in PROC_NAMES:
        for kind, keys in CSV_KEYS.items():
            for k in keys:
                for n in _csv(cfgs[p].get(k)):
                    add(kind, n, "Settings · " + p)
        add("qc", cfgs[p].get("specComp"), "Settings · " + p)
        try:
            for it in (pdefs.PDEF[p].get("need") or []):
                add("qc", it, "Settings · " + p)
        except Exception:
            pass
    cur.execute("SELECT process, data FROM bmr_masters")
    for r in cur.fetchall():
        d, p = r["data"] or {}, "BMR · " + r["process"]
        c = d.get("cfg") or {}
        for kind, keys in CSV_KEYS.items():
            for k in keys:
                for n in _csv(c.get(k)):
                    add(kind, n, p)
        add("qc", c.get("specComp"), p)
        for gr in d.get("equipment") or []:
            for it in gr.get("items") or []:
                add("equip", it, p)
        for ln in d.get("bom") or []:
            add("material", ln.get("name"), p)
    cur.execute("SELECT comps FROM col_equipment")
    for r in cur.fetchall():
        for c in r["comps"] or []:
            add("qc", c.get("n"), "Column setup")
    cur.execute("SELECT comps FROM flaker_grades")
    for r in cur.fetchall():
        for c in r["comps"] or []:
            add("qc", c.get("n"), "Flaker setup")
    cur.execute("SELECT value FROM app_settings WHERE key='flakerComps'")
    r = cur.fetchone()
    if r:
        try:
            for c in json.loads(r["value"] or "[]"):
                add("qc", c.get("n"), "Flaker setup")
        except ValueError:
            pass
    cur.execute("SELECT DISTINCT jsonb_object_keys(components) AS k FROM samples")
    for r in cur.fetchall():
        add("qc", r["k"], "QC samples")
    cur.execute("SELECT DISTINCT reactor AS n FROM batches UNION SELECT DISTINCT tank FROM batches UNION SELECT reactor FROM reactor_status")
    for r in cur.fetchall():
        add("equip", r["n"], "Batches")
    cur.execute("SELECT DISTINCT jsonb_object_keys(extra) AS k FROM samples")
    for r in cur.fetchall():
        add("test", r["k"], "QC samples")
    cur.execute("SELECT DISTINCT name FROM material_transactions")
    for r in cur.fetchall():
        add("material", r["name"], "Raw material ledger")
    return out


def _locked_names(cur):
    """Names a formula or a fixed BMR line depends on: they can be listed and picked but not renamed."""
    qc, mat = set(), set(CONS_ITEMS)
    for p in PROC_NAMES:
        pd = pdefs.PDEF[p]
        qc.update(pd.get("need") or [])
        mat.update(f["label"] for f in pd["inputs"] if f.get("cons"))
    cfgs = get_all_cfg(cur)
    for p in PROC_NAMES:
        if cfgs[p].get("specComp"):
            qc.add(cfgs[p]["specComp"])
    return {"qc": qc, "equip": set(), "material": mat, "test": set()}


def migrate_names(cur, by="system"):
    """Puts every name already in use into the lists (nothing is lost). Returns (added, near-duplicate groups)."""
    found, lock = _scan(cur), None
    lock = _locked_names(cur)
    # The approved 20-name canonical list is available globally. Existing aliases and
    # historical result keys are deliberately retained; no sample JSON is rewritten.
    for n in QC_CANONICAL_COMPONENTS:
        found["qc"].setdefault(n, set())
    for n in COL_DEFAULTS:                          # the standard Column components are always available in the list
        found["qc"].setdefault(n, set())
    added = 0
    for kind, names in found.items():
        cur.execute("SELECT name FROM master_items WHERE kind=%s", (kind,))
        have = {r["name"] for r in cur.fetchall()}
        have_n = {_norm(x) for x in have}
        for n in sorted(names):
            if n in have or _norm(n) in have_n:
                continue
            cur.execute("INSERT INTO master_items (kind,name,locked,created_by) VALUES (%s,%s,%s,%s)", (kind, n, n in lock[kind], by))
            have.add(n)
            have_n.add(_norm(n))
            added += 1
        cur.execute("UPDATE master_items SET locked=TRUE WHERE kind=%s AND name = ANY(%s) AND NOT locked", (kind, list(lock[kind])))
    return added, _dupes(found)


def _dupes(found):
    """Names that differ only by capital letters / spaces or look alike: shown to the Admin to confirm (merge by renaming)."""
    groups = []
    for kind, names in found.items():
        by = {}
        for n in names:
            by.setdefault(_norm(n).replace(" ", "").replace("-", ""), []).append(n)
        for k, lst in by.items():
            if len(lst) > 1:
                groups.append({"kind": kind, "names": sorted(lst)})
    return groups


def _row(r, uses):
    return {"name": r["name"], "unit": r["unit"], "lo": None if r["lo"] is None else float(r["lo"]),
            "hi": None if r["hi"] is None else float(r["hi"]), "tag": r["tag"], "area": r["area"], "active": r["active"],
            "locked": r["locked"], "uses": sorted(uses.get(r["name"], [])),
            "density": None if r.get("density") is None else float(r["density"]),
            "equipment_id": r.get("equipment_id") or "", "equipment_type": r.get("equipment_type") or "",
            "moc": r.get("moc") or "", "material_name": r.get("material_name") or "",
            "capacity_l": None if r.get("capacity_l") is None else float(r["capacity_l"]),
            "last_calibration_date": str(r.get("last_calibration_date") or "")[:10],
            "next_calibration_due": str(r.get("next_calibration_due") or "")[:10] }


def lists_out(cur):
    found = _scan(cur)
    out = {}
    for kind in KINDS:
        cur.execute("SELECT * FROM master_items WHERE kind=%s ORDER BY lower(name)", (kind,))
        out[kind] = [_row(r, found[kind]) for r in cur.fetchall()]
    material_density = {r["name"]: r["density"] for r in out["material"]}
    for equipment in out["equip"]:
        equipment["density"] = material_density.get(equipment.get("material_name"))
    names = {k: {r["name"] for r in v} for k, v in out.items()}
    # names in use that are not in the list (should not happen after the first fill)
    out["unlisted"] = [{"kind": k, "name": n} for k in KINDS for n in sorted(found[k]) if n not in names[k]]
    out["dupes"] = _dupes(found)
    return out


@app.route("/api/masterlists")
def ml_get():
    require()
    with db() as conn:
        return jsonify(lists_out(conn.cursor()))


@app.route("/api/masterlists/rescan", methods=["POST"])
def ml_rescan():
    u = require({"admin"})
    with db() as conn:
        cur = conn.cursor()
        added, dupes = migrate_names(cur, u["id"])
        if added:
            audit(cur, "MASTER LIST FILLED", "%d existing name(s) added to the master lists" % added)
        return jsonify({"added": added, "dupes": dupes})


def _clean(kind, b):
    if kind not in KINDS:
        raise ApiError("Unknown list.", 404)
    name = str(b.get("name") or "").strip()
    if not name or len(name) > 60 or "," in name or "|" in name:
        raise ApiError("%s name is required (up to 60 characters, no commas)." % KINDS[kind])
    lo, hi = b.get("lo"), b.get("hi")
    try:
        lo = None if lo in (None, "") else float(lo)
        hi = None if hi in (None, "") else float(hi)
    except (TypeError, ValueError):
        raise ApiError("Limits must be numbers.")
    if kind in ("qc", "test"):
        if kind == "qc":
            for x in (lo, hi):
                if x is not None and not 0 <= x <= 100:
                    raise ApiError("QC limits are percentages between 0 and 100.")
        if lo is not None and hi is not None and lo > hi:
            raise ApiError("Minimum is above maximum.")
    else:
        lo = hi = None
    density = capacity = None
    if kind == "material":
        try:
            density = None if b.get("density") in (None, "") else float(b.get("density"))
        except (TypeError, ValueError):
            raise ApiError("Material density must be a number in kg/L.")
        if density is not None and density <= 0:
            raise ApiError("Material density must be greater than zero.")
    equipment_id = str(b.get("equipment_id") or "").strip()[:60]
    equipment_type = str(b.get("equipment_type") or "").strip()[:40]
    material_name = str(b.get("material_name") or "").strip()[:100]
    if kind == "equip":
        if not equipment_id:
            raise ApiError("Equipment ID is required.")
        if equipment_type not in ("Reactor", "Tank", "Filter", "Vessel", "Pump", "Condenser", "Heat Exchanger", "Dryer", "Flaker", "Other"):
            raise ApiError("Select a valid Equipment Type.")
        if equipment_type == "Tank" and not material_name:
            raise ApiError("Select the Material assigned to this Tank.")
        try:
            capacity = None if b.get("capacity_l") in (None, "") else float(b.get("capacity_l"))
        except (TypeError, ValueError):
            raise ApiError("Equipment capacity must be a number in litres.")
        if capacity is not None and capacity <= 0:
            raise ApiError("Equipment capacity must be greater than zero.")
    last_cal = b.get("last_calibration_date") or None
    next_cal = b.get("next_calibration_due") or None
    for value in (last_cal, next_cal):
        if value:
            try:
                from datetime import date
                date.fromisoformat(str(value))
            except (TypeError, ValueError):
                raise ApiError("Calibration dates must be valid YYYY-MM-DD dates.")
    if last_cal and next_cal and str(next_cal) < str(last_cal):
        raise ApiError("Next calibration due date cannot be before the last calibration date.")
    return {"name": name, "unit": str(b.get("unit") or "").strip()[:20], "lo": lo, "hi": hi,
            "tag": str(b.get("tag") or "").strip()[:30], "area": str(b.get("area") or "").strip()[:40],
            "density": density, "equipment_id": equipment_id, "equipment_type": equipment_type,
            "moc": str(b.get("moc") or "").strip()[:80], "material_name": material_name, "capacity_l": capacity,
            "last_calibration_date": last_cal, "next_calibration_due": next_cal}


def _validate_master_links(cur, kind, d, current_name=None):
    if kind != "equip":
        return
    if d["material_name"]:
        cur.execute("SELECT 1 FROM master_items WHERE kind='material' AND name=%s AND active", (d["material_name"],))
        if not cur.fetchone():
            raise ApiError("Select an active Material from Master Lists.")
    if d["equipment_id"]:
        cur.execute("SELECT 1 FROM master_items WHERE kind='equip' AND equipment_id=%s AND name<>COALESCE(%s,'')", (d["equipment_id"], current_name or ""))
        if cur.fetchone():
            raise ApiError("Equipment ID already exists. Enter a unique Equipment ID.", 409)


@app.route("/api/masterlists/<kind>", methods=["POST"])
def ml_add(kind):
    u = require({"admin"})
    d = _clean(kind, request.get_json(silent=True) or {})
    with db() as conn:
        cur = conn.cursor()
        _validate_master_links(cur, kind, d)
        cur.execute("SELECT name FROM master_items WHERE kind=%s AND lower(name)=lower(%s)", (kind, d["name"]))
        if cur.fetchone():
            raise ApiError("%s '%s' is already in the list." % (KINDS[kind], d["name"]), 409)
        cur.execute("INSERT INTO master_items (kind,name,unit,lo,hi,tag,area,created_by,density,equipment_id,equipment_type,moc,material_name,capacity_l,last_calibration_date,next_calibration_due) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (kind, d["name"], d["unit"], d["lo"], d["hi"], d["tag"], d["area"], u["id"], d["density"], d["equipment_id"] or None, d["equipment_type"] or None, d["moc"] or None, d["material_name"] or None, d["capacity_l"], d["last_calibration_date"], d["next_calibration_due"]))
        audit(cur, "MASTER LIST ADD", "%s: %s" % (KINDS[kind], d["name"]))
    return jsonify({"ok": True})


def names_ok(cur, kind, names, what):
    """Used by every save that picks names (BMR settings, Column, Flaker): only active names of the list are allowed."""
    cur.execute("SELECT name FROM master_items WHERE kind=%s AND active", (kind,))
    ok = {r["name"] for r in cur.fetchall()}
    for n in names:
        if n and n not in ok:
            raise ApiError("%s '%s' is not in the Master List. Ask Admin to add it under Master Data → Master Lists." % (what, n))


def names_ok_new(cur, kind, names, current, what):
    """Like names_ok, but a name that is already saved in this place is allowed to stay (it is only checked when newly picked)."""
    keep = set(current)
    names_ok(cur, kind, [n for n in names if n not in keep], what)


def _sample_jsonb_rename_conflicts(cur, kind, old, new):
    """Count sample rows where both keys exist; a rename must never overwrite either value."""
    if kind == "qc":
        cur.execute("SELECT COUNT(*) AS n FROM samples WHERE components ? %s AND components ? %s", (old, new))
    elif kind == "test":
        cur.execute("SELECT COUNT(*) AS n FROM samples WHERE extra ? %s AND extra ? %s", (old, new))
    else:
        return 0
    return cur.fetchone()["n"]


def _cascade(cur, kind, old, new):
    """Replaces names everywhere without overwriting an existing sample result key."""
    conflicts = _sample_jsonb_rename_conflicts(cur, kind, old, new)
    if conflicts:
        field = "components" if kind == "qc" else "extra"
        raise ApiError("Cannot rename '%s' to '%s': %d sample(s) already contain both keys in %s. Resolve those records first; no values were changed." %
                       (old, new, conflicts, field), 409)
    n = 0

    def csv_swap(s):
        lst = [x.strip() for x in str(s).split(",")]
        return ",".join(new if x == old else x for x in lst)
    for p in PROC_NAMES:
        for k in CSV_KEYS[kind]:
            cur.execute("SELECT value FROM app_settings WHERE key=%s", (pkey(p, k),))
            r = cur.fetchone()
            if r and old in [x.strip() for x in r["value"].split(",")]:
                cur.execute("UPDATE app_settings SET value=%s WHERE key=%s", (csv_swap(r["value"]), pkey(p, k)))
                n += 1
        for k in SINGLE_KEYS[kind]:
            cur.execute("UPDATE app_settings SET value=%s WHERE key=%s AND value=%s", (new, pkey(p, k), old))
            n += cur.rowcount
    cur.execute("SELECT id, data FROM bmr_masters")
    for r in cur.fetchall():
        d, ch = r["data"], False
        c = d.get("cfg") or {}
        for k in CSV_KEYS[kind]:
            if k in c and old in _csv(c[k]):
                c[k] = csv_swap(c[k])
                ch = True
        for k in SINGLE_KEYS[kind]:
            if c.get(k) == old:
                c[k] = new
                ch = True
        if kind == "equip":
            for gr in d.get("equipment") or []:
                if old in (gr.get("items") or []):
                    gr["items"] = [new if x == old else x for x in gr["items"]]
                    ch = True
        if kind == "material":
            for ln in d.get("bom") or []:
                if ln.get("name") == old:
                    ln["name"] = new
                    ch = True
        if ch:
            cur.execute("UPDATE bmr_masters SET data=%s WHERE id=%s", (json.dumps(d), r["id"]))
            n += 1
    if kind == "qc":
        cur.execute("UPDATE samples SET components = (components - %s) || jsonb_build_object(%s::text, components -> %s) WHERE components ? %s",
                    (old, new, old, old))
        n += cur.rowcount
        for tbl in ("col_equipment", "flaker_grades"):
            cur.execute("SELECT name, comps FROM %s" % tbl)
            for r in cur.fetchall():
                lst = r["comps"] or []
                if any(c.get("n") == old for c in lst):
                    for c in lst:
                        if c.get("n") == old:
                            c["n"] = new
                    cur.execute("UPDATE %s SET comps=%%s WHERE name=%%s" % tbl, (json.dumps(lst), r["name"]))
                    n += 1
        cur.execute("SELECT value FROM app_settings WHERE key='flakerComps'")
        r = cur.fetchone()
        if r:
            try:
                lst = json.loads(r["value"] or "[]")
            except ValueError:
                lst = []
            if any(c.get("n") == old for c in lst):
                for c in lst:
                    if c.get("n") == old:
                        c["n"] = new
                cur.execute("UPDATE app_settings SET value=%s WHERE key='flakerComps'", (json.dumps(lst),))
                n += 1
    elif kind == "equip":
        for tbl, col in (("batches", "reactor"), ("batches", "tank"), ("reactor_status", "reactor"), ("drafts", "reactor")):
            cur.execute("UPDATE %s SET %s=%%s WHERE %s=%%s" % (tbl, col, col), (new, old))
            n += cur.rowcount
        cur.execute("SELECT batch_no, data FROM batch_bmr")
        for r in cur.fetchall():
            eq = (r["data"] or {}).get("equipment")
            if isinstance(eq, dict) and any(old in (v or []) for v in eq.values()):
                r["data"]["equipment"] = {k: [new if x == old else x for x in (v or [])] for k, v in eq.items()}
                cur.execute("UPDATE batch_bmr SET data=%s WHERE batch_no=%s", (json.dumps(r["data"]), r["batch_no"]))
                n += 1
    elif kind == "test":
        cur.execute("UPDATE samples SET extra = (extra - %s) || jsonb_build_object(%s::text, extra -> %s) WHERE extra ? %s", (old, new, old, old))
        n += cur.rowcount
    else:
        cur.execute("UPDATE material_transactions SET name=%s WHERE name=%s", (new, old))
        n += cur.rowcount
        cur.execute("UPDATE master_items SET material_name=%s WHERE kind='equip' AND material_name=%s", (new, old))
        n += cur.rowcount
    cache_clear()
    return n


@app.route("/api/masterlists/<kind>/<path:name>", methods=["PUT"])
def ml_edit(kind, name):
    u = require({"admin"})
    b = request.get_json(silent=True) or {}
    d = _clean(kind, b)
    reason = str(b.get("reason") or "").strip()
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM master_items WHERE kind=%s AND name=%s FOR UPDATE", (kind, name))
        r = cur.fetchone()
        if not r:
            raise ApiError("Not found.", 404)
        _validate_master_links(cur, kind, d, name)   # runs its own queries, so only after the row is read
        renamed = d["name"] != name
        moved = 0
        if renamed:
            if r["locked"]:
                raise ApiError("'%s' is used by a formula or a fixed BMR line, so its name cannot be changed." % name)
            if not reason:
                raise ApiError("Enter a reason for the rename (kept in the audit trail).")
            cur.execute("SELECT 1 FROM master_items WHERE kind=%s AND lower(name)=lower(%s) AND name<>%s", (kind, d["name"], name))
            if cur.fetchone():
                raise ApiError("'%s' already exists in this list." % d["name"], 409)
            cur.execute("UPDATE master_items SET name=%s WHERE kind=%s AND name=%s", (d["name"], kind, name))
            moved = _cascade(cur, kind, name, d["name"])
        cur.execute("UPDATE master_items SET unit=%s, lo=%s, hi=%s, tag=%s, area=%s, density=%s, equipment_id=%s, equipment_type=%s, moc=%s, material_name=%s, capacity_l=%s, last_calibration_date=%s, next_calibration_due=%s WHERE kind=%s AND name=%s",
                    (d["unit"], d["lo"], d["hi"], d["tag"], d["area"], d["density"], d["equipment_id"] or None, d["equipment_type"] or None, d["moc"] or None, d["material_name"] or None, d["capacity_l"], d["last_calibration_date"], d["next_calibration_due"], kind, d["name"]))
        bits = []
        if renamed:
            bits.append("renamed '%s' → '%s' (%d place(s) updated) | Reason: %s" % (name, d["name"], moved, reason))
        f = lambda x: None if x is None else float(x)
        if (kind == "material" and r.get("density") != d["density"]) or (kind == "equip" and (r.get("equipment_id") or "", r.get("equipment_type") or "", r.get("moc") or "", r.get("material_name") or "", r.get("capacity_l"), str(r.get("last_calibration_date") or "")[:10], str(r.get("next_calibration_due") or "")[:10]) != (d["equipment_id"], d["equipment_type"], d["moc"], d["material_name"], d["capacity_l"], d["last_calibration_date"] or "", d["next_calibration_due"] or "")):
            bits.append("equipment/material details updated")
        if (r["unit"], f(r["lo"]), f(r["hi"]), r["tag"], r["area"]) != (d["unit"], d["lo"], d["hi"], d["tag"], d["area"]):
            bits.append("details: unit=%s limits=%s–%s tag=%s area=%s" % (d["unit"], d["lo"], d["hi"], d["tag"], d["area"]))
        if not bits:
            return jsonify({"ok": True, "moved": 0})
        audit(cur, "MASTER LIST EDIT", "%s: %s" % (KINDS[kind], "; ".join(bits)))
    return jsonify({"ok": True, "moved": moved})


@app.route("/api/masterlists/<kind>/<path:name>/active", methods=["POST"])
def ml_active(kind, name):
    u = require({"admin"})
    on = bool((request.get_json(silent=True) or {}).get("active"))
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT locked FROM master_items WHERE kind=%s AND name=%s", (kind, name))
        r = cur.fetchone()
        if not r:
            raise ApiError("Not found.", 404)
        if r["locked"] and not on:
            raise ApiError("'%s' is used by a formula or a fixed BMR line and cannot be switched off." % name)
        cur.execute("UPDATE master_items SET active=%s WHERE kind=%s AND name=%s", (on, kind, name))
        audit(cur, "MASTER LIST " + ("ON" if on else "OFF"), "%s: %s" % (KINDS[kind], name))
    return jsonify({"ok": True})


# Automatic document-name rewrites are disabled. The old rules collapsed distinct
# components (T+C and IF-ol/IF-One) and could rewrite historical QC result keys.
# Canonical names are seeded by migrate_names(); legacy aliases remain readable.
DOC_RENAMES = []


def doc_renames(cur):
    """No-op compatibility hook retained for startup.py; never rewrites QC history."""
    return 0

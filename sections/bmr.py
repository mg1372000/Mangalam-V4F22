# SECTION: BMR master
# VERSION: 1.0
# OWNS: Versioned BMR masters (header, equipment, checklist, BOM, steps, log tables, limits, signature slots), Admin editing,
#       new process by copy, and the per-batch BMR record (equipment choice, BOM A.R./signatures, step signatures, log rows,
#       breakdowns, deviations, sign-off).
# To change this section: replace only this file (plus its page/schema file listed in SECTIONS.md) and bump VERSION.
SECTION = 'BMR master'
VERSION = '1.0'

import copy
from decimal import Decimal
from datetime import datetime
import json
import re
from flask import Flask, jsonify, request, g
from werkzeug.security import check_password_hash

import pdefs
from core import app
from core import (
    ApiError, AREAS, PROD, PROC_NAMES, PROCESS, ALL_ACCESS, DEFAULT_CFG,
    audit, cache_clear, csv_list, db, get_all_cfg, get_cfg, now_ist, out_iso, pkey, req_seen, require, sign, to_num)

NEEDS_FROM = {
    'admin': ['apply_cfg'],
    'masterlists': ['names_ok'],
    'batches': ['get_batch', 'cons_items', '_YIELD_FN', '_save_batch', 'fetch_batches'],
}

ROLE_CHOICES = ["operator", "supervisor", "qc", "qc_supervisor", "qa", "manager"]
ENTRY_ROLES = {"operator", "supervisor", "qc", "qc_supervisor", "manager", "admin"}

# Settings the master editor controls (all other settings stay in Admin Settings)
CFG_KEYS = ["product", "prefix", "reactors", "mReactor", "tanks", "catalysts", "minBatch", "maxBatch", "mMax", "tempMin", "tempMax",
            "pLabel", "pUnit", "pMin", "pMax", "qcFirst", "qcRepeat", "settle", "readingInterval", "qcComps",
            "yieldMin", "yieldMax", "tankCal", "density", "specComp", "specMode", "specLimit", "topup"]
EST_EXTRA = ["iba", "ratioMin", "ratioMax", "mwAA", "mwTC"]

BREAKDOWNS = ["Process Delay", "RM Shortage", "Power Failure", "Air Failure", "Nitrogen Failure", "Thermic Fluid Failure",
              "Steam Failure", "Cooling water failure", "Chilled Water failure", "Equipment Failure", "Manpower", "Other"]

# Names/tanks printed in the supplied eBMR sample of Isomerisation (BMR-CAM-20-01); nothing else is invented.
ISO_BOM = {"Distilled Alpha Pinene": ("Distilled Alpha Pinene", "T-539"),
           "Alpha Pinene for TiO2 slurry": ("Distilled Alpha Pinene (For TiO2 Slurry preparation)", "T-539"),
           "TiO2 Fresh (top-up)": ("Titanium Dioxide (Fresh) (For Top-up)", "V-301"),
           "TiO2 Spent (top-up)": ("Titanium Dioxide (Spent) (For Top-up)", "V-301"),
           "TiO2 Fresh (fresh charging)": ("Titanium Dioxide (Fresh) (For Fresh charging)", "V-301"),
           "TiO2 Spent (fresh charging)": ("Titanium Dioxide (Spent) (For Fresh charging)", "V-301")}

def _csv(s):
    return [x.strip() for x in str(s or "").split(",") if x.strip()]

def _step_list(text):
    out = []
    for ln in str(text or "").split("\n"):
        ln = ln.strip()
        if ln:
            out.append({"text": re.sub(r"^\d+\.\s*", "", ln), "note": ""})
    return out

# ---------------------------------------------------------------- process registry (custom processes made by copy)
def register_process(name, code, copy_of):
    """Adds a copied process to the in-memory registries (same list/dict objects the other sections imported)."""
    if name in PROC_NAMES:
        return
    pdefs.PROC_CODE[name] = code
    pdefs.PDEF[name] = copy.deepcopy(pdefs.PDEF[copy_of])
    pdefs.PROC_OVR[name] = copy.deepcopy(pdefs.PROC_OVR[copy_of])
    _YIELD_FN[name] = _YIELD_FN[copy_of]
    PROC_NAMES.append(name)
    ALL_ACCESS.append(name)
    PDEF_SRC[name] = copy_of

PDEF_SRC = {}   # copied process -> process it was copied from (its approved yield formula and batch form)

def load_custom_processes(cur):
    cur.execute("SELECT name, code, copy_of FROM bmr_processes ORDER BY created_at")
    for r in cur.fetchall():
        register_process(r["name"], r["code"], r["copy_of"])

# ---------------------------------------------------------------- master seed / read
def seed_master(process, cfg):
    pd = pdefs.PDEF[process]
    src = PDEF_SRC.get(process, process)
    est = src == PROCESS
    bn = str(cfg.get("bmrNo", ""))
    m = re.match(r"^(.*)-(\d+)$", bn)
    plan = {}
    try:
        plan = json.loads(cfg.get("consumptionPlan") or "{}")
    except ValueError:
        pass
    bom = []
    items = ([f["label"] for f in pd["inputs"] if f["cons"]] if not est else list(plan.keys()))
    for i, lab in enumerate(items, 1):
        rng = plan.get(lab)
        nm, tank = ISO_BOM.get(lab, (lab, "")) if src == "Isomerisation" else (lab, "")
        bom.append({"key": "b%d" % i, "name": nm, "uom": "Kg", "tank": tank, "link": lab,
                    "min": rng[0] if rng else None, "max": rng[1] if rng else None})
    equip = [{"name": "Reactors", "items": csv_list(cfg, "reactors")}, {"name": "Tanks (feed / receiver)", "items": csv_list(cfg, "tanks")}]
    if src == "Isomerisation":
        equip[1]["items"] = ["T-539"] + [t for t in csv_list(cfg, "tanks") if t != "T-539"]
        equip.append({"name": "Sparkler filters", "items": ["SF-301F", "SF-302F"]})
    tables = []
    if src == "Isomerisation":
        tables.append({"id": "t2", "name": "Table No. 02 — Standard TiO2 Catalyst Loading Matrix", "kind": "reference",
                       "columns": [{"label": "Alpha Pinene + Beta Pinene % in Reaction Mass", "unit": ""},
                                   {"label": "Fresh TiO2 Catalyst Charging", "unit": "Kg"}, {"label": "Spent TiO2 Catalyst Charging", "unit": "Kg"}],
                       "rows": [["> 50%", "3", "4"], ["40% to 50%", "2", "4"], ["30% to 40%", "1", "2"], ["20% to 30%", "0.5", "1"]]})
        tables.append({"id": "t3", "name": "Table No. 03 — TiO2 Consumption Log", "kind": "log",
                       "columns": [{"label": "Date", "unit": ""}, {"label": "Charging Time", "unit": ""}, {"label": "Alpha Pinene %", "unit": "%"},
                                   {"label": "TiO2 Fresh Qty", "unit": "Kg"}, {"label": "TiO2 Spent Qty", "unit": "Kg"},
                                   {"label": "Alpha Pinene Qty", "unit": "Kg"}, {"label": "Batch / A.R. No.", "unit": ""}],
                       "signCol": "Operator Sign"})
    tables.append({"id": "readings", "name": "Reaction parameters log", "kind": "readings", "system": True})
    tables.append({"id": "samples", "name": "In-process analysis data (QC)", "kind": "samples", "system": True})
    cfgd = {k: cfg.get(k) for k in CFG_KEYS + (EST_EXTRA if est else [])}
    return {
        "header": {"bmrNo": m.group(1) if m else bn, "revision": m.group(2) if m else "", "title": "%s BMR" % pd.get("title", process),
                   "product": cfg.get("product", ""), "formatNo": "", "effective": "", "notes": ""},
        "cfg": cfgd,
        "equipment": equip,
        "checklist": [x.strip() for x in str(cfg.get("checklist", "")).split("\n") if x.strip()],
        "bom": bom,
        "steps": _step_list(cfg.get("steps", "")),
        "tables": tables,
        "breakdown": list(BREAKDOWNS),
        "deviationLog": True,
        "signatures": [{"key": "mgr", "label": "Production Manager final sign-off", "role": "manager"},
                       {"key": "qa", "label": "Reviewed By (Quality Assurance)", "role": "qa"}],
        "stepSigns": [{"key": "op", "label": "Operator", "role": "operator"}, {"key": "sup", "label": "Supervisor", "role": "supervisor"}],
        "bomSigns": [{"key": "weighed", "label": "Weighed By", "role": "operator"}, {"key": "checked", "label": "Checked By", "role": "supervisor"}],
    }

def latest_master(cur, process):
    cur.execute("SELECT * FROM bmr_masters WHERE process=%s ORDER BY version DESC LIMIT 1", (process,))
    return cur.fetchone()

def master_out(r, full=True):
    o = {"id": r["id"], "process": r["process"], "version": r["version"], "reason": r["reason"], "createdBy": r["created_by"],
         "signedBy": r["signed_by"], "createdAt": out_iso(r["created_at"])}
    o["bmrNo"] = (r["data"].get("header", {}).get("bmrNo", "") + ("-" + r["data"]["header"]["revision"] if r["data"].get("header", {}).get("revision") else ""))
    if full:
        o["data"] = r["data"]
    return o

def ensure_masters(cur):
    cfgs = get_all_cfg(cur)
    for p in PROC_NAMES:
        if not latest_master(cur, p):
            cur.execute("INSERT INTO bmr_masters (process, version, data, reason) VALUES (%s,1,%s,'Initial master from the current settings')",
                        (p, json.dumps(seed_master(p, cfgs[p]))))

def load_doc_masters(cur):
    """Once per process: if the master is still the automatic first version (never edited by an Admin), add version 2 built from the
    latest approved BMR document (bmr_docs.py) and align the engine settings to it. Admin-edited masters are never touched."""
    import bmr_docs
    for p, dd in bmr_docs.DOCS.items():
        if p not in PROC_NAMES:
            continue
        cur.execute("SELECT 1 FROM bmr_masters WHERE process=%s AND reason LIKE 'Loaded from BMR document%%'", (p,))
        old = latest_master(cur, p)
        if cur.fetchone() or not old or old["version"] != 1 or old["created_by"] != "system":
            continue
        m = copy.deepcopy(old["data"])
        m["header"].update(dd["header"])
        m["equipment"], m["checklist"], m["steps"] = dd["equipment"], dd["checklist"], dd["steps"]
        keep = [t for t in m["tables"] if t["kind"] in ("readings", "samples")]
        m["tables"] = list(dd["tables"]) + keep
        m["stepSigns"], m["bomSigns"], m["signatures"] = dd["signs"]["stepSigns"], dd["signs"]["bomSigns"], bmr_docs.FINAL
        for r in m["bom"]:
            if r["link"] in dd.get("bomRanges", {}):
                r["min"], r["max"] = dd["bomRanges"][r["link"]]
            if r["link"] in dd.get("bomNames", {}):
                r["name"] = dd["bomNames"][r["link"]]
        m["bom"] = [dict(x, key="bf%d" % i) for i, x in enumerate(dd.get("extraBomFirst", []))] + m["bom"] + [dict(x, key="bx%d" % i) for i, x in enumerate(dd.get("extraBom", []))]
        m["cfg"].update(dd.get("cfg", {}))
        if p == "Dehydrogenation" and m["cfg"].get("topup"):
            m["cfg"]["topup"] = m["cfg"]["topup"].replace("20–30%: fresh 10 / spent 20", "20–30%: fresh 10 / spent 25")
        links = link_labels(p, cur)
        m = clean_master(m, p, None, links)
        sysu = {"id": "system", "role": "admin"}
        apply_cfg(cur, sysu, p, derive_cfg(m, p, links), "BMR master v2: loaded from %s-%s" % (m["header"]["bmrNo"], m["header"]["revision"]), no_change_ok=True)
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,2,%s,%s,'system','system')",
                    (p, json.dumps(m), "Loaded from BMR document %s-%s (Format %s)" % (m["header"]["bmrNo"], m["header"]["revision"], m["header"]["formatNo"])))
        audit(cur, "BMR MASTER", "[%s] version 2 loaded from BMR document %s-%s" % (p, m["header"]["bmrNo"], m["header"]["revision"]), user="system", role="system")
    cache_clear()

def upgrade_c2(cur):
    """Stage C2: the automatic masters (never edited by an Admin) get step entry fields, 'send sample' steps and the QA + Production Manager
    final sign-off. Admin-edited masters are never touched (the Admin can add fields in the BMR Master editor)."""
    import bmr_docs
    for p in PROC_NAMES:
        old = latest_master(cur, p)
        if not old or old["created_by"] != "system" or not str(old["reason"] or "").startswith("Loaded from BMR document"):
            continue
        m = copy.deepcopy(old["data"])
        if any([f for f in st.get("fields", []) if not f.get("auto")] or st.get("kind") == "sample" for st in m["steps"]):
            continue
        for i, st in enumerate(m["steps"]):
            st.update(bmr_docs.step_plan(p, i, st["text"]))
        m["signatures"] = list(bmr_docs.FINAL)
        m = clean_master(m, p, None, link_labels(p, cur))
        v = old["version"] + 1
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,%s,%s,%s,'system','system')",
                    (p, v, json.dumps(m), "Stage C2: step entry fields, sample steps, final sign-off QA + Production Manager"))
        audit(cur, "BMR MASTER", "[%s] version %d: step entry fields and final sign-off layout" % (p, v), user="system", role="system")
    cache_clear()


def upgrade_d1(cur):
    """Stage D1: Saponification washes record SAT % as a value with the limit NMT 0.02 (red when above), and 'Others' (as in Table 03 of the document)
    is a QC component. Only masters made by the system are changed (as a new version); an Admin-edited master is never touched."""
    import bmr_docs
    for p in PROC_NAMES:
        if PDEF_SRC.get(p, p) != "Saponification":
            continue
        old = latest_master(cur, p)
        if not old or old["created_by"] != "system":
            continue
        m = copy.deepcopy(old["data"])
        ch = False
        for st in m["steps"]:
            if "SAT %" in st["text"] and not any(f["key"] == "sat" for f in st.get("fields") or []):
                st.setdefault("fields", []).append(dict(bmr_docs.SAT_FIELD))
                ch = True
        qc = _csv(m["cfg"].get("qcComps"))
        if qc and "Others" not in qc:
            m["cfg"]["qcComps"] = ",".join(qc + ["Others"])
            ch = True
        if not ch:
            continue
        cur_qc = _csv(get_all_cfg(cur)[p].get("qcComps"))
        if "Others" not in cur_qc:
            cur.execute("INSERT INTO app_settings (key,value,updated_by) VALUES (%s,%s,'system') ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_by='system', updated_at=now()",
                        (pkey(p, "qcComps"), ",".join(cur_qc + ["Others"])))
        m = clean_master(m, p, None, link_labels(p, cur))
        v = old["version"] + 1
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,%s,%s,%s,'system','system')",
                    (p, v, json.dumps(m), "Stage D1: SAT % as a value (NMT 0.02) in the washes; QC component Others"))
        audit(cur, "BMR MASTER", "[%s] version %d: SAT %% value field and QC component Others" % (p, v), user="system", role="system")
        cache_clear()


def upgrade_e2(cur):
    """Stage E2 (smart BMR, Isomerisation): the reactor is taken from the batch, the quantity is a field with limits inside the sentence,
    sparkler filter and receiving tank are dropdowns, and the charged quantity fills the Alpha Pinene BOM line. Only a master made by the system is changed (as a new version)."""
    import bmr_docs
    old = latest_master(cur, "Isomerisation")
    if not old or old["created_by"] != "system":
        return
    m = copy.deepcopy(old["data"])
    ch = False
    for i, txt in bmr_docs.ISO_SMART.items():
        if i < len(m["steps"]) and "{" not in m["steps"][i]["text"]:
            m["steps"][i]["text"] = txt
            if i == 2:
                m["steps"][i]["note"] = ""
                m["steps"][i]["fields"] = [f for f in m["steps"][i].get("fields", []) if f.get("key") != "qty"]
            ch = True
    ap = [r["key"] for r in m["bom"] if "alpha pinene" in r["name"].lower()]
    if ap and len(m["steps"]) > 2:
        for f in m["steps"][2].get("fields", []):
            if f.get("auto") and f["key"] == "q1" and not f.get("link"):
                f["link"] = ap[0]
                ch = True
    if not ch:
        return
    m = clean_master(m, "Isomerisation", None, link_labels("Isomerisation", cur))
    v = old["version"] + 1
    cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES ('Isomerisation',%s,%s,%s,'system','system')",
                (v, json.dumps(m), "Smart BMR: reactor from the batch, quantity inside the sentence, sparkler filter and tank dropdowns"))
    audit(cur, "BMR MASTER", "[Isomerisation] version %d: smart step text" % v, user="system", role="system")
    cache_clear()


F3 = {
 "Esterification": {
  1: ([("Charge 1000\u20133000 Kg of fresh Acetic acid from T-406F / T-406G to Acid Load Cell DR-401F and then transfer it to the reactor R-401 H/I/J/K/L/M", "Charge {qty:1000-3000 kg} of fresh Acetic acid from {choice:T-406F|T-406G} to Acid Load Cell DR-401F and then transfer it to the reactor {reactor}")], "Fresh Acetic Acid"),
  2: ([("charge 3000\u20135500 Kg of recovered Acetic acid from T-405F to the reactor", "charge {qty:3000-5500 kg} of recovered Acetic acid from T-405F to the reactor {reactor}")], "Recovered Acetic Acid"),
  3: ([("Charge 4000\u20136000 Kg of pure Camphene from T-403F / T-404F", "Charge {qty:4000-6000 kg} of pure Camphene from {choice:T-403F|T-404F}")], "Pure Camphene"),
  4: ([("Charge a suitable quantity* of Tulsion T66 / Indion 142 / Indion 140 catalyst", "Charge {qty:1-70 kg} of {choice:Tulsion T66|Indion 142|Indion 140} catalyst")], "Catalyst (Indion 142 / Indion 140 / Tulsion T66)"),
  9: ([("top up pure Camphene from T-403F / T-404F", "top up pure Camphene {qty:0-6000 kg} from {choice:T-403F|T-404F}")], "Pure Camphene (Top-up)"),
  11: ([("filter F-405F / F-405G by pump to tank T-401F / T-402F", "filter {choice:F-405F|F-405G} by pump to tank {choice:T-401F|T-402F}")], None)},
 "Saponification": {
  0: ([("reactor R-501 H/I/J/K/L/M", "reactor {reactor}")], None),
  1: ([("T-534 / T-535 / T-503T2", "{choice:T-534|T-535|T-503T2}")], None),
  2: ([("3150 \u00b1 50 Kg caustic soda lye from T-536 / T-536A", "{qty:3100-3200 kg} caustic soda lye from {choice:T-536|T-536A}"), ("charge into reactor 501 H/I/J/K/L", "charge into reactor {reactor}")], "Caustic Soda Lye"),
  3: ([("7000 Kg Pure Isobornyl Acetate from tank T-534 / T-535 / T-503T2 to reactor R-501 H/I/J/K/L/M", "{qty:kg} Pure Isobornyl Acetate (standard 7000 kg) from tank {choice:T-534|T-535|T-503T2} to reactor {reactor}")], "Pure Isobornyl Acetate (IBA)"),
  4: ([("500 to 1000 Kg Fresh / Recovered Xylene from T-537 / 601T1 / T-302F / T-541", "{qty:500-1000 kg} Fresh / Recovered Xylene from {choice:T-537|601T1|T-302F|T-541}")], None),
  9: ([("2300 \u00b1 200 Kg Xylene (fresh / recovered) from tank T-537 / 601T1 / T-302F / T-541", "{qty:2100-2500 kg} Xylene (fresh / recovered) from tank {choice:T-537|601T1|T-302F|T-541}")], None),
  10: ([("4000 Kg Process water (water used for IBO washing) from T-532 to the reactor", "{qty:kg} Process water (standard 4000 kg, water used for IBO washing) from T-532 to the reactor {reactor}")], "Process Water"),
  17: ([("3000 \u00b1 500 Kg Purified Water", "{qty:2500-3500 kg} Purified Water")], "Purified Water"),
  22: ([("1500 \u00b1 500 Kg Purified Water into the reactor", "{qty:1000-2000 kg} Purified Water into the reactor {reactor}")], "Purified Water \u2013 extra (if required)"),
  25: ([("T-531 / T-532", "{choice:T-531|T-532}")], None),
  27: ([("CR-I / J / K / P", "{choice:CR-I|CR-J|CR-K|CR-P}")], None),
  28: ([("1000 \u00b1 500 Kg Fresh Xylene or IBO ML from T-601T1 / T-541", "{qty:500-1500 kg} Fresh Xylene or IBO ML from {choice:T-601T1|T-541}")], None),
  29: ([("CR-I / J / K / P", "{choice:CR-I|CR-J|CR-K|CR-P}")], None),
  30: ([("CR-I / J / K / P", "{choice:CR-I|CR-J|CR-K|CR-P}")], None),
  32: ([("R-601 G/H/I/J/K/L", "{choice:R-601G|R-601H|R-601I|R-601J|R-601K|R-601L}")], None)},
 "Dehydrogenation": {
  0: ([("surrounding the reactor and", "surrounding the reactor {reactor} and")], None),
  1: ([("8000\u201312000 Kg from R-501 H/I/J/K/L/M to R-601 G/H/I/J/K/L", "from the R-501 batches listed in the source table to the reactor {reactor}")], None),
  3: ([("charge 100 Kg Xylene in catalyst charging reactor V-601", "charge {qty:kg} Xylene (standard 100 kg) in catalyst charging vessel V-601")], None),
  13: ([("HF-601C / HF-601D", "{choice:HF-601C|HF-601D}")], None),
  14: ([("CC-600C / CC-600D to T-602F / T-603F", "{choice:CC-600C|CC-600D} to {choice:T-602F|T-603F}")], None),
  15: ([("clarity.", "clarity. Filtrate: {choice:Clear|Not clear}")], None)}}
F3_AR = {"Esterification": [1, 2, 3, 4], "Saponification": [2, 3, 10, 17, 22]}

def upgrade_f3(cur):
    """Stage F3: smart step text (reactor, quantity with limits, dropdowns) for Esterification, Saponification and Dehydrogenation, taken from the
    approved screens. A quantity is linked to its BOM line, so it is typed once; the A.R. is needed before a charge is signed. System masters only."""
    for proc, edits in F3.items():
        old = latest_master(cur, proc)
        if not old or old["created_by"] != "system":
            continue
        m = copy.deepcopy(old["data"])
        ch = False
        for i, (pairs, bomname) in edits.items():
            if i >= len(m["steps"]):
                continue
            st = m["steps"][i]
            if "{" in st["text"]:
                continue
            txt = st["text"]
            for a, b in pairs:
                if a in txt:
                    txt = txt.replace(a, b, 1)
            if txt == st["text"]:
                continue
            st["text"] = txt
            st["fields"] = [f for f in st.get("fields", []) if f.get("key") != "qty"]
            if bomname:
                bk = [r["key"] for r in m["bom"] if r["name"] == bomname]
                if bk:
                    for f in st["fields"]:
                        if f.get("auto") and f["key"] == "q1":
                            f["link"] = bk[0]
                    st["_link"] = bk[0]
            if i in F3_AR.get(proc, []) and bomname:
                st["arReq"] = True
            ch = True
        if not ch:
            continue
        for st in m["steps"]:
            lk = st.pop("_link", None)
            if lk:
                st.setdefault("_pending", lk)
        m = _f3_links(m)
        m = clean_master(m, proc, None, link_labels(proc, cur))
        v = old["version"] + 1
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,%s,%s,%s,'system','system')",
                    (proc, v, json.dumps(m), "Stage F3: smart step text (reactor, quantities with limits, dropdowns)"))
        audit(cur, "BMR MASTER", "[%s] version %d: stage F3 smart step text" % (proc, v), user="system", role="system")
    cache_clear()

def _f3_links(m):
    """Auto fields are rebuilt from the markers by clean_master, which keeps a link only for a field that already carries one.
    Here the first quantity field of a step is given the BOM key noted in _pending."""
    for st in m["steps"]:
        lk = st.pop("_pending", None)
        if lk:
            marks = _marker_fields(st["text"], {})
            q1 = next((f for f in marks if f["key"] == "q1"), None)
            if q1:
                st["fields"] = [f for f in st.get("fields", []) if not f.get("auto")]
                st["fields"] = marks + st["fields"]
                for f in st["fields"]:
                    if f.get("auto") and f["key"] == "q1":
                        f["link"] = lk
    return m

F2_COND = {"Esterification": [8, 9], "Saponification": list(range(14, 17)) + list(range(22, 33)), "Dehydrogenation": [7, 8, 9]}
F2_AR = {"Isomerisation": [2]}
F2_AFTER = {"Isomerisation": {"t3": 4, "t2": 7}, "Saponification": {"tA": 13, "tB": 20, "tC": 25, "tD": 32}, "Dehydrogenation": {"t3": 3, "t2": 6}}

def upgrade_f2(cur):
    """Stage F2: steps are signed in order, conditional steps can be signed N/A, the A.R. is needed before a charge is signed, and the
    catalyst / level tables sit under the step they belong to. Only masters made by the system are changed (as a new system version)."""
    for proc in ("Esterification", "Isomerisation", "Saponification", "Dehydrogenation"):
        old = latest_master(cur, proc)
        if not old or old["created_by"] != "system":
            continue
        m = copy.deepcopy(old["data"])
        ch = False
        if not m.get("strictOrder"):
            m["strictOrder"] = True
            ch = True
        n = len(m["steps"])
        for i in F2_COND.get(proc, []):
            if i < n and not m["steps"][i].get("cond"):
                m["steps"][i]["cond"] = True
                ch = True
        for i in F2_AR.get(proc, []):
            if i < n and not m["steps"][i].get("arReq"):
                m["steps"][i]["arReq"] = True
                ch = True
        for t in m.get("tables", []):
            a = F2_AFTER.get(proc, {}).get(t.get("id"))
            if a is not None and a < n and t.get("afterStep") in (None, "") and t.get("kind") in ("reference", "log"):
                t["afterStep"] = a
                ch = True
        if not ch:
            continue
        m = clean_master(m, proc, None, link_labels(proc, cur))
        v = old["version"] + 1
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,%s,%s,%s,'system','system')",
                    (proc, v, json.dumps(m), "Stage F2: steps in order, N/A on conditional steps, A.R. before signing, tables under their steps"))
        audit(cur, "BMR MASTER", "[%s] version %d: stage F2 rules and table placement" % (proc, v), user="system", role="system")
    cache_clear()


def bmr_startup(cur):
    load_custom_processes(cur)
    cache_clear()
    ensure_masters(cur)
    load_doc_masters(cur)
    upgrade_c2(cur)
    upgrade_d1(cur)
    upgrade_e2(cur)
    upgrade_f2(cur)
    upgrade_f3(cur)
    upgrade_f5(cur)
    upgrade_f6(cur)
    upgrade_f8(cur)
    upgrade_f9_order(cur)
    upgrade_f11_sections(cur)
    upgrade_f22_deh(cur)
    upgrade_f23_sap3(cur)

# ---------------------------------------------------------------- F5
F5_BASIC = {
 "Isomerisation": "• Moisture content of Alpha Pinene should be below 1 %. If above 1 %, drain water from the bottom of the storage tank T-539 and re-sample.\n• Maintain reaction temperature 140 ± 10 °C under vacuum 540 ± 30 mmHg.\n• Alpha Pinene in the reaction mass should be NMT 1.0 % before cooling.\n• Tank calibration 420 litre per %, density of crude Camphene 0.85.",
 "Esterification": "• Reaction temperature 45 ± 10 °C. Maintain it with the chilling inlet and outlet valves.\n• Acceptance of the in-process sample: IBA minimum 55.0 %; AA/T+C ratio 1.3 to 1.5.\n• Catalyst: when replacing used catalyst with new catalyst charge 70 kg; for top-up charge 1–5 kg.\n• Tank T-401F / T-402F calibration factor 712 litre per %, density of crude IBA 0.98.",
 "Saponification": "• Follow GMP throughout. Report any deviation immediately to the in-charge production.\n• Flammable solvent (Xylene) is used. Wear helmet, mask and eye goggles where necessary.\n• Table 01: reaction temperature 160 ± 10 °C, reaction pressure 3.5 – 4 kg/cm².\n• Critical control point: IBA % at the end of reaction NMT 1.0 %.\n• Equipment: reactor R-501 H / I / J / K / L / M, load cell DR-504, tanks T-531 to T-541.",
 "Dehydrogenation": "• Reaction temperature 194 ± 4 °C, pressure 0.1–0.5 kg/cm². Record every 2 hours.\n• Acceptance: IBO content below 5 % (NMT 5 %). Sample after 6–8 hours, then every 6 hours.\n• Xylene in the batch should not be less than 30 %. Xylene to be charged = Batch size × (30 − % xylene in batch) ÷ (100 − 30).\n• Catalyst (copper oxide): fresh 20 ± 10 kg or spent 100 ± 20 kg at start. Top-up as per the loading matrix (Table 2).\n• Equipment: reactor R-601 G / H / I / J / K / L, catalyst vessel V-601, Harbow filter HF-601C / D, carbon column CC-600C / D."
}


def upgrade_f5(cur):
    """Stage F5: the 'Basic instruction' text of each process (from the approved screens) is kept in the BMR header notes. System masters only."""
    for proc, txt in F5_BASIC.items():
        old = latest_master(cur, proc)
        if not old or old["created_by"] != "system" or (old["data"].get("header") or {}).get("notes"):
            continue
        m = copy.deepcopy(old["data"])
        m["header"]["notes"] = txt
        m = clean_master(m, proc, None, link_labels(proc, cur))
        v = old["version"] + 1
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,%s,%s,%s,'system','system')",
                    (proc, v, json.dumps(m), "Stage F5: basic instruction text"))
        audit(cur, "BMR MASTER", "[%s] version %d: stage F5 basic instruction" % (proc, v), user="system", role="system")



def _bom_locked(md, d, rowkey):
    """A bill-of-material quantity is locked once the operator has signed a step whose entry box is linked to that line."""
    if not md.get("stepSigns"):
        return False
    op = md["stepSigns"][0]["key"]
    for i, st in enumerate(md["steps"]):
        if any(f.get("link") == rowkey for f in st.get("fields", [])) and ((d.get("steps") or {}).get(str(i)) or {}).get(op):
            return True
    return False


# ---------------------------------------------------------------- F6
# Instruction text of the approved screens (Isomerisation, Esterification). {rx} = reactor, {q:..}/{qty} = the quantity box of that step, {s:..}/{sf}/{tk} = its drop-downs.
F6_TEXT = {
 "Isomerisation": [
  "Ensure the area surrounding the reactor and its outer side are clean and the status label of the reactor is updated with sign and date.",
  "Send a feed sample from tank T-539 to QC for purity and moisture content of Alpha Pinene.",
  "After verification of the purity of Alpha Pinene, charge {qty} distilled Alpha Pinene from T-539 to the reactor {rx}.",
  "Start the agitator, open the steam inlet and outlet valves of the reactor and raise the temperature to 140 ± 10 °C under vacuum 540 ± 30 mmHg.",
  "Charge 20–50 kg Alpha Pinene in catalyst charging vessel V-301. Open the TiO2 charging valve and add 2–22 kg TiO2 slowly through the hopper.",
  "Start the agitator of vessel V-301 and transfer the slurry to the reactor {rx} through nitrogen pressure.",
  "Maintain the reaction temperature 140 ± 10 °C under vacuum 540 ± 30 mmHg for 8 hrs. Record the parameters every 2 hrs.",
  "After 8 hours send the sample to QC for Alpha Pinene content (NMT 1.0 %). If not below 1.0 % top up the catalyst as per the loading matrix and sample again every 2 hours.",
  "After Alpha Pinene is below 1.0 %, open the cooling water valves and cool the reaction mass to 100 ± 10 °C.",
  "Close the vacuum valve, stop the agitator and allow the catalyst to settle for at least 30 min.",
  "Open the bottom valve of reactor {rx} and pass the reaction mass through Sparkler Filter {sf} to tank {tk}; when the transfer is complete flush the sparkler filter with nitrogen."
 ],
 "Esterification": [
  "Ensure the area surrounding the reactor and its outer side are clean and the status label of the reactor is updated with sign and date.",
  "Charge {q:fa} of fresh Acetic acid from {s:acid} to Acid Load Cell DR-401F and then transfer it to the reactor {rx}.",
  "Start the agitator and charge {q:ra} of recovered Acetic acid from T-405F to the reactor {rx}.",
  "Charge {q:pc} of pure Camphene from {s:camph} and maintain the temperature at 45 ± 10 °C.",
  "Charge a suitable quantity of catalyst to the reactor containing acetic acid.",
  "Continue the reaction at 45 ± 10 °C and note the temperature. Maintain the temperature by using the chilling inlet and outlet valves.",
  "After 4 hours of reaction withdraw an in-process sample and send it to QC for IBA content, and calculate the AA/T+C ratio.",
  "IBA content should be minimum 55 %.",
  "If IBA is not within specification continue the reaction and send an in-process sample to QC every 4 hours. If the AA/T+C ratio is outside the range, calculate the pure Camphene top-up from the actual AA and T+C in the batch and continue the reaction.",
  "If required, as per the above calculation, top up pure Camphene {q:top} from {s:camph} and continue the reaction at 45 ± 10 °C.",
  "After achieving the IBA result, stop the agitator and allow the material to settle for 1 hour.",
  "After settling, open the side transfer valve and pass the reaction mass through SS mesh filter {s:filt} by pump to tank {s:tank} and note the level."
 ]
}
F6_KEEP = {"Esterification": [4]}      # step 5 keeps its catalyst boxes
F6_PLACE = {"Isomerisation": {"readings": 6, "samples": 7}, "Esterification": {"readings": 5, "samples": 6}, "Dehydrogenation": {"readings": 5, "samples": 6}}


def _f6_text(old_text, new_text):
    """Put the approved wording in, keeping the markers of the old text (same order). None when they do not fit."""
    qs = re.findall(r"\{qty[^{}]*\}", old_text)
    cs = re.findall(r"\{choice[^{}]*\}", old_text)
    nq = re.findall(r"\{(?:q:[^{}]*|qty)\}", new_text)
    nc = re.findall(r"\{(?:s:[^{}]*|sf|tk)\}", new_text)
    if len(nq) != len(qs) or len(nc) != len(cs):
        return None
    t = new_text.replace("{rx}", "{reactor}")
    for a, b in zip(nq, qs):
        t = t.replace(a, b, 1)
    for a, b in zip(nc, cs):
        t = t.replace(a, b, 1)
    return t


def upgrade_f6(cur):
    """Stage F6: the BMR as on the approved screens, for every process, once: instruction wording, no signatures on the bill of material,
    readings and sample tables under their steps. Older versions stay in the history."""
    for proc in ("Isomerisation", "Esterification", "Saponification", "Dehydrogenation"):
        old = latest_master(cur, proc)
        if not old or (old["data"].get("f6")):
            continue
        m = copy.deepcopy(old["data"])
        n = len(m["steps"])
        for i, nt in enumerate(F6_TEXT.get(proc, [])):
            if i >= n or i in F6_KEEP.get(proc, []):
                continue
            st = m["steps"][i]
            t = _f6_text(st["text"], nt)
            if t is None:
                continue
            st["text"] = t
            if not any(f.get("link") or f.get("auto") for f in st.get("fields", [])) and st.get("kind") != "sample":
                st["fields"] = []
            if st.get("kind") != "sample" or True:
                st["note"] = ""
        m["bomSigns"] = []
        for t in m.get("tables", []):
            a = F6_PLACE.get(proc, {}).get(t.get("kind"))
            if a is not None and a < n:
                t["afterStep"] = a
        m["f6"] = True
        m = clean_master(m, proc, None, link_labels(proc, cur))
        m["f6"] = True
        v = old["version"] + 1
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,%s,%s,%s,'system','system')",
                    (proc, v, json.dumps(m), "Stage F6: BMR as the approved screens"))
        audit(cur, "BMR MASTER", "[%s] version %d: stage F6 BMR as the approved screens" % (proc, v), user="system", role="system")


# ---------------------------------------------------------------- F8
# Step lists of Saponification and Dehydrogenation as on the approved screens. ins = instruction row (nothing to sign, e.g. "if ... follow step ...").
F8_STEPS = {
"Saponification": [
{
"t": "Ensure the area surrounding reactor {reactor} and its outer side are clean, manhole is closed, vent valve is open and the reactor status label is updated with sign and date. Note the reactor load cell initial reading in Table D.",
"cond": False,
"ins": False
},
{
"t": "Send feed sample from tank {choice:T-534|T-535|T-503T2} to QC for purity of distilled Isobornyl Acetate and record the result in Table 03.",
"cond": False,
"ins": False
},
{
"t": "Transfer {qty:3100-3200 kg} caustic soda lye from {choice:T-536|T-536A}.",
"cond": False,
"ins": False
},
{
"t": "After verification of general checks, charge {qty:kg} pure Isobornyl Acetate from tank {choice:T-534|T-535|T-503T2} to reactor {reactor}.",
"cond": False,
"ins": False
},
{
"t": "Charge {qty:500-1000 kg} of fresh / recovered Xylene from {choice:T-537|601T1|T-302F|T-541} and close all valves.",
"cond": False,
"ins": False
},
{
"t": "Start stirring, open steam supply and heat the reaction mass to 130 ± 5 °C. At this temperature stop heating and close the steam valves. Temp. {qty:125-135 °C}",
"cond": False,
"ins": False
},
{
"t": "After heating is stopped the pressure rises gradually to 3.5 – 4 kg/cm² and the temperature reaches 160 ± 10 °C. Pressure {qty:3.5-4 kg/cm²} Temp. {qty:150-170 °C}",
"cond": False,
"ins": False
},
{
"t": "Maintain pressure and temperature for 4 – 6 hours as per Table 01 and record the details in Table 02 every 1 hour.",
"cond": False,
"ins": False
},
{
"t": "After the reaction time, apply cooling water to the reactor jacket by opening the CWS valve and the trap by-pass valve (near CWR line) to avoid water hammering. Cool the reaction mass up to 100 ± 5 °C and reduce the pressure down to 1 kg/cm². Enter the temperature reached: {qty:95-105 °C}",
"cond": False,
"ins": False
},
{
"t": "After the temperature decreases add {qty:2100-2500 kg} Xylene (fresh / recovered) from tank {choice:T-537|601T1|T-302F|T-541}.",
"cond": False,
"ins": False
},
{
"t": "Add {qty:kg} of process water (water used for IBO washing) from T-532 to the reactor and note the reactor load cell initial reading in Table A.",
"cond": False,
"ins": False
},
{
"t": "After pressure becomes zero, stop the stirring and allow the reaction mass to settle for 60 minutes.",
"cond": False,
"ins": False
},
{
"t": "Withdraw a sample and send it to QC for IBA content, NMT 1 %. Result {qty:0-1 %}",
"cond": False,
"ins": False
},
{
"t": "Separate the first Sodium Acetate liquor cutting into R-500A, start bottom transfer of R-500A to T-531 and note the reactor load cell final reading in Table A.",
"cond": False,
"ins": False
},
{
"t": "If IBA content is greater than 1 % in the sample follow steps 15 to 17, otherwise follow step 18 onwards.",
"cond": False,
"ins": True
},
{
"t": "If IBA is greater than 1 %, add 50 kg of caustic lye for every 1 % of IBA present. Qty {qty:kg}",
"cond": True,
"ins": False
},
{
"t": "Open the steam circulation, heat the reaction mass to reflux at 100 ± 5 °C and continue reflux for 2 hours. Temp. {qty:95-105 °C}",
"cond": True,
"ins": False
},
{
"t": "Withdraw a sample and send it to QC for IBA content, NMT 1 %. Result {qty:0-1 %}",
"cond": True,
"ins": False
},
{
"t": "After achieving the result as per specification, charge {qty:2500-3500 kg} Purified Water and note the reactor load cell initial reading in Table B.",
"cond": False,
"ins": False
},
{
"t": "Start stirring for 30 minutes.",
"cond": False,
"ins": False
},
{
"t": "Settle for 60 minutes.",
"cond": False,
"ins": False
},
{
"t": "Separate the second Sodium Acetate liquor cutting into T-532 and the emulsion cut into R-500A. Note the reactor load cell final reading in Table B (1st wash).",
"cond": False,
"ins": False
},
{
"t": "Withdraw a sample and send it to QC for SAT %, NMT 0.02 %. Result {qty:0-0.02 %}",
"cond": False,
"ins": False
},
{
"t": "If the SAT % does not comply with the specification proceed to step 23, otherwise go to step 30.",
"cond": False,
"ins": True
},
{
"t": "Again charge {qty:1000-2000 kg} Purified Water in reactor {reactor} and note the reactor load cell initial reading in Table C.",
"cond": True,
"ins": False
},
{
"t": "Start stirring and stir the material for 30 minutes at 95 ± 5 °C. Temp. {qty:90-100 °C}",
"cond": True,
"ins": False
},
{
"t": "Settle the reaction mass for 30 minutes.",
"cond": True,
"ins": False
},
{
"t": "Separate the second washing into {choice:T-531|T-532} and note the reactor load cell final reading in Table C (2nd wash).",
"cond": True,
"ins": False
},
{
"t": "Withdraw a sample and send it to QC for SAT %, NMT 0.02 %. Result {qty:0-0.02 %}",
"cond": True,
"ins": False
},
{
"t": "If the reaction mass is to be transferred to {choice:CR-I|CR-J|CR-K|CR-P}, check and record the Xylene content. It should be above 40 % before transfer. Xylene {qty:40-100 %}",
"cond": True,
"ins": False
},
{
"t": "If the Xylene content is below 30 %, add {qty:500-1500 kg} fresh Xylene or IBO ML from {choice:T-601T1|T-541}.",
"cond": True,
"ins": False
},
{
"t": "After completion of washing, transfer the reaction mass to {choice:CR-I|CR-J|CR-K|CR-P}. Temp. {qty:°C}",
"cond": True,
"ins": False
},
{
"t": "OR, if the reaction mass is not transferred to {choice:CR-I|CR-J|CR-K|CR-P}, follow steps 31 to 33.",
"cond": False,
"ins": True
},
{
"t": "Start dewatering by heating the reaction mass to 130 ± 5 °C. Temp. {qty:125-135 °C}",
"cond": True,
"ins": False
},
{
"t": "During dewatering remove the water from the reflux vessel to the water separator and note the reactor load cell final reading in Table D.",
"cond": True,
"ins": False
},
{
"t": "After dewatering transfer the reaction mass to {choice:R-601G|R-601H|R-601I|R-601J|R-601K|R-601L}.",
"cond": True,
"ins": False
}
],
"Dehydrogenation": [
{
"t": "Ensure the area surrounding the reactor {reactor} and its outer side are clean and the status label of the reactor is updated with sign and date.",
"cond": False,
"ins": False
},
{
"t": "Transfer dewatered material from the R-501 batches below to the reactor {reactor} by applying 1.5 kg nitrogen pressure from the nitrogen line.",
"cond": False,
"ins": False
},
{
"t": "Open HTO circulation, raise the temperature of the reaction mass to 190–198 °C and observe the xylene reflux. Give the set point 175–185 °C to the top withdrawal collection control valve; once the temperature is achieved the valve should be closed. Temp. {qty:190-198 °C}",
"cond": False,
"ins": False
},
{
"t": "After achieving 190–198 °C charge {qty:100-100 kg} Xylene in catalyst charging vessel V-601 and start the agitator. Charge 20 ± 10 kg fresh copper oxide catalyst OR 100 ± 20 kg spent copper oxide catalyst in V-601 through the charging hopper to prepare the catalyst slurry. Temp. {qty:190-198 °C}",
"cond": False,
"ins": False
},
{
"t": "Charge the prepared copper oxide catalyst slurry in the reactor {reactor} through the transfer line and flush the line with xylene followed by N2. Ensure V-601 is completely empty by the load cell reading.",
"cond": False,
"ins": False
},
{
"t": "Stir the reaction mass for 6–8 hrs at temperature 194 ± 4 °C and pressure 0.1–0.5 kg/cm². Record in the table every 2 hrs.",
"cond": False,
"ins": False
},
{
"t": "Send a sample to QC for IBO content. It should be below 5 %.",
"cond": False,
"ins": False
},
{
"t": "If IBO is not below 5 % follow step 8 (fresh catalyst) OR step 9 (spent catalyst) as per Table 2, stir at 194 ± 4 °C and pressure 0.2–0.5 kg/cm² and sample every 6 hours (step 10) until IBO is NMT 5 %, then go to step 11.",
"cond": False,
"ins": True
},
{
"t": "Top up catalyst as per Table 2: charge 100 kg Xylene in V-601, start the agitator, charge 20 ± 10 kg fresh copper oxide catalyst in V-601 through the charging hopper to prepare the slurry. Record the quantity in the copper oxide table.",
"cond": True,
"ins": False
},
{
"t": "Top up catalyst as per Table 2 (OR option): charge 100 kg Xylene in V-601, start the agitator, charge 30 ± 20 kg spent copper oxide catalyst in V-601 through the charging hopper. Record the quantity in the copper oxide table.",
"cond": True,
"ins": False
},
{
"t": "Send a sample to QC for IBO content. It should be below 5 %. If not complying stir at 190 ± 5 °C and pressure 0.1–0.5 kg/cm² and sample every 6 hours until IBO is NMT 5 %.",
"cond": True,
"ins": False
},
{
"t": "After the IBO content complies with the specification stop the HTO heating and open CTO circulation, cool the reaction mass to 95–100 °C and collect a sample by opening the sampling point near the bottom valve for GC. Temp. {qty:95-100 °C}",
"cond": False,
"ins": False
},
{
"t": "Xylene % should not be less than 30 %.",
"cond": False,
"ins": False
},
{
"t": "After compliance with the xylene percent stop the agitator and settle the reaction mass for 1 hr.",
"cond": False,
"ins": False
},
{
"t": "Close all reactor valves, open the nitrogen valve and raise the pressure until the reaction mass filters through Harbow Filter {choice:HF-601C|HF-601D} and is collected in T-601F.",
"cond": False,
"ins": False
},
{
"t": "Again filter the reaction mass from T-601F through Carbon Column {choice:CC-600C|CC-600D} to {choice:T-602F|T-603F}.",
"cond": False,
"ins": False
},
{
"t": "During circulation visually check the filtrate for clarity. Filtrate: {choice:Clear|Not clear}",
"cond": False,
"ins": False
}
]
}


def upgrade_f8(cur):
    """Stage F8: Saponification (36 rows) and Dehydrogenation (17 rows) as on the approved screens: wording, drop-downs and limits in the text,
    conditional steps, and the instruction rows. Linked BOM quantities, A.R. rules and table positions are carried over. Older versions stay in the history."""
    for proc, new in F8_STEPS.items():
        old = latest_master(cur, proc)
        if not old or old["data"].get("f8"):
            continue
        m = copy.deepcopy(old["data"])
        olds = [x for x in m["steps"]]
        if len([n for n in new if not n["ins"]]) != len(olds):
            continue                                   # a master edited to another shape is left alone
        steps, pos, k = [], {}, 0
        for n in new:
            if n["ins"]:
                steps.append({"text": n["t"], "note": "", "kind": "text", "fields": [], "ins": True, "timing": "none"})
                continue
            o = olds[k]
            pos[k] = len(steps)
            st = {"text": n["t"], "note": "", "kind": o.get("kind", "text"), "fields": []}
            if o.get("timing") in ("at", "none"):
                st["timing"] = o["timing"]
            if n["cond"]:
                st["cond"] = True
            if o.get("arReq"):
                st["arReq"] = True
            lk = next((f_["link"] for f_ in o.get("fields", []) if f_.get("link")), None)
            if lk:
                st["_pending"] = lk
            steps.append(st)
            k += 1
        m["steps"] = steps
        for t in m.get("tables", []):
            if t.get("afterStep") not in (None, "") and int(t["afterStep"]) in pos:
                t["afterStep"] = pos[int(t["afterStep"])]
        m = _f3_links(m)
        m["f8"] = True
        m = clean_master(m, proc, None, link_labels(proc, cur))
        m["f8"] = True
        v = old["version"] + 1
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,%s,%s,%s,'system','system')",
                    (proc, v, json.dumps(m), "Stage F8: step list as the approved screen"))
        audit(cur, "BMR MASTER", "[%s] version %d: stage F8 step list as the approved screen" % (proc, v), user="system", role="system")


# ---------------------------------------------------------------- validation of a master and sync to the engine settings

def _s(v, lab, req=False, mx=300):
    v = str(v if v is not None else "").strip()
    if req and not v:
        raise ApiError("Required: " + lab)
    return v[:mx]

def _numnull(v, lab):
    if v in (None, ""):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ApiError("%s must be a number." % lab)
    if x < 0:
        raise ApiError("%s cannot be negative." % lab)
    return int(x) if x == int(x) else x

STEP_KINDS = ("text", "sample")
MARKER = re.compile(r"\{(reactor|choice|qty|sum)(?::([^{}]*))?\}")
QTY = re.compile(r"^\s*(?:(-?\d+(?:\.\d+)?)\s*[-\u2013]\s*(-?\d+(?:\.\d+)?)\s*)?([A-Za-z%\u00b0/][^{}]*)?$")   # range is optional: {qty:kg}

def _marker_fields(text, old_link=None):
    """Smart step text. {reactor} = the batch reactor; {choice:A|B} = dropdown; {qty:10000-12000 kg} = number with limits;
    {sum:Comp1+Comp2|first} / |last = sum of QC components of the batch's first / last approved sample. Entry fields are made from the markers."""
    out, nq, nc = [], 0, 0
    for m in MARKER.finditer(text or ""):
        kind, arg = m.group(1), (m.group(2) or "").strip()
        if kind == "reactor":
            if arg:
                raise ApiError("{reactor} takes no value.")
        elif kind == "choice":
            opts = [o.strip()[:60] for o in arg.split("|") if o.strip()]
            if len(opts) < 2:
                raise ApiError("A dropdown needs at least two options, like {choice:SF-301F|SF-302F}.")
            nc += 1
            k = "c%d" % nc
            out.append({"key": k, "label": "Choice %d" % nc, "unit": "", "type": "select", "min": None, "max": None, "link": (old_link or {}).get(k, ""), "options": opts[:12], "auto": True})
        elif kind == "qty":
            q = QTY.match(arg)
            if not q:
                raise ApiError("A quantity looks like {qty:10000-12000 kg}.")
            lo, hi = (float(q.group(1)), float(q.group(2))) if q.group(1) is not None else (None, None)
            if lo is not None and lo > hi:
                raise ApiError("Quantity marker '%s': min is above max." % arg)
            nq += 1
            k = "q%d" % nq
            out.append({"key": k, "label": "Quantity %d" % nq, "unit": (q.group(3) or "").strip()[:20], "type": "number", "min": lo, "max": hi, "link": (old_link or {}).get(k, ""), "auto": True})
        else:
            comps, _, mode = arg.partition("|")
            if mode.strip() not in ("", "first", "last") or len([c for c in comps.split("+") if c.strip()]) < 1:
                raise ApiError("A sum looks like {sum:Tricyclene+Camphene|last} (or |first).")
    return out

def _clean_step(x):
    """Step = instruction text + note + optional entry fields (key, label, unit, min, max, type number/text/select, options, link) + kind (text | sample)."""
    st = {"text": _s(x.get("text"), "step text", True, 1500), "note": _s(x.get("note"), "step note", mx=800),
          "kind": x.get("kind") if x.get("kind") in STEP_KINDS else "text", "fields": []}
    if x.get("timing") in ("at", "none", "date", "time"):  # default is From / To; F9: date only, time only
        st["timing"] = x["timing"]
    try:                                                  # F9: this step can be signed only after step N (number as printed)
        if x.get("after") not in (None, "") and 1 <= int(x["after"]) <= 300:
            st["after"] = int(x["after"])
    except (TypeError, ValueError):
        pass
    if x.get("specMode") == "info":                       # default is pass / fail against the limits
        st["specMode"] = "info"
    if x.get("ins"):                                      # F8: instruction row, nothing to sign or record
        st["ins"] = True
    if x.get("signMode") == "op" and not x.get("ins"):    # F11: operator signs, no supervisor check
        st["signMode"] = "op"
    try:                                                  # F11: section (phase) number the step belongs to
        if x.get("sec") not in (None, ""):
            st["sec"] = max(0, min(30, int(x["sec"])))
    except (TypeError, ValueError):
        pass
    if x.get("cond"):                                     # F2: a conditional step may be signed N/A
        st["cond"] = True
    if x.get("arReq"):                                    # F2: the A.R. / batch number of the linked BOM line is needed before the operator signs
        st["arReq"] = True
    seen = set()
    st["fields"] = []
    old_link = {f.get("key"): str(f.get("link") or "")[:30] for f in (x.get("fields") or []) if f.get("auto")}
    for fa in _marker_fields(st["text"], old_link):
        seen.add(fa["key"])
        st["fields"].append(fa)
    for f in [f for f in (x.get("fields") or []) if not f.get("auto")][:8]:
        k = re.sub(r"[^A-Za-z0-9_]", "", str(f.get("key") or ""))[:30]
        if not k or k in seen:
            raise ApiError("Step field keys must be unique letters/digits.")
        seen.add(k)
        t = f.get("type") if f.get("type") in ("number", "text", "select") else "number"
        o = {"key": k, "label": _s(f.get("label"), "field label", True, 80), "unit": _s(f.get("unit"), "unit", mx=20), "type": t,
             "min": _num_or_none(f.get("min")), "max": _num_or_none(f.get("max")), "link": str(f.get("link") or "")[:30]}
        if t == "select":
            o["options"] = [str(z)[:60] for z in (f.get("options") or [])][:12]
        if o["min"] is not None and o["max"] is not None and o["min"] > o["max"]:
            raise ApiError("Step field '%s': min is above max." % o["label"])
        st["fields"].append(o)
    return st

def _num_or_none(v):
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        raise ApiError("Step field limits must be numbers.")

def clean_master(d, process, cfg_cur, links):
    """Returns a cleaned copy of the master data or raises ApiError. Nothing is invented: only what the Admin typed is kept."""
    if not isinstance(d, dict):
        raise ApiError("Master data is missing.")
    h = d.get("header") or {}
    out = {"header": {k: _s(h.get(k), k, mx=2000 if k == "notes" else 200) for k in ("bmrNo", "revision", "title", "product", "formatNo", "effective", "notes")}}
    if not out["header"]["bmrNo"]:
        raise ApiError("BMR number is required.")
    c = d.get("cfg") or {}
    out["cfg"] = {k: c.get(k) for k in c if k in CFG_KEYS + EST_EXTRA}
    if d.get("strictOrder"):                              # F2: step N can be signed by the operator only after steps 1..N-1
        out["strictOrder"] = True
    out["equipment"] = []
    for gr in d.get("equipment") or []:
        nm = _s(gr.get("name"), "equipment group name", True)
        its = [str(x).strip() for x in (gr.get("items") or []) if str(x).strip()]
        if len(set(its)) != len(its):
            raise ApiError("Equipment group '%s' has a repeated item." % nm)
        out["equipment"].append({"name": nm, "items": its})
    out["checklist"] = [_s(x, "checklist item", True, 500) for x in d.get("checklist") or [] if str(x).strip()]
    out["bom"], keys = [], set()
    for i, r in enumerate(d.get("bom") or [], 1):
        k = _s(r.get("key"), "BOM key") or "b%d" % i
        if k in keys:
            k = "b%d_%d" % (i, len(keys))
        keys.add(k)
        lk = _s(r.get("link"), "link")
        if lk and lk not in links:
            raise ApiError("BOM line '%s' is linked to an unknown batch-form input." % r.get("name"))
        mn, mx = _numnull(r.get("min"), "BOM minimum"), _numnull(r.get("max"), "BOM maximum")
        if (mn is None) != (mx is None) or (mn is not None and mn > mx):
            raise ApiError("BOM line '%s': give both a minimum and a maximum (minimum not above maximum), or leave both blank." % r.get("name"))
        out["bom"].append({"key": k, "name": _s(r.get("name"), "BOM material name", True), "uom": _s(r.get("uom"), "uom", mx=20) or "Kg",
                           "tank": _s(r.get("tank"), "tank", mx=60), "link": lk, "min": mn, "max": mx})
    if len({r["link"] for r in out["bom"] if r["link"]}) != len([r for r in out["bom"] if r["link"]]):
        raise ApiError("Two BOM lines are linked to the same batch-form input.")
    out["steps"] = [_clean_step(x) for x in d.get("steps") or []]
    bkeys = {x["key"] for x in out["bom"]}
    for st in out["steps"]:
        for f in st["fields"]:
            if f["link"] and f["link"] not in bkeys:
                raise ApiError("Step field '%s' is linked to a BOM line that does not exist." % f["label"])
    secs = [{"name": _s(x.get("name"), "section name", True, 80)} for x in (d.get("sections") or [])[:30] if isinstance(x, dict)]
    if secs:
        last = -1
        for st in out["steps"]:
            if st.get("sec") is None or st["sec"] >= len(secs):
                st["sec"] = max(last, 0) if st.get("sec") is None else len(secs) - 1   # a step without a section joins the one before it
            if st["sec"] < last:
                raise ApiError("Steps must follow the order of the sections.")
            last = st["sec"]
        out["sections"] = secs
    else:
        for st in out["steps"]:
            st.pop("sec", None)
    out["lists"] = []
    for x in (d.get("lists") or [])[:20]:
        nm = _s(x.get("name"), "list name", mx=60)
        op_ = [str(z).strip()[:60] for z in (x.get("options") or []) if str(z).strip()][:30]
        if nm and op_:
            out["lists"].append({"name": nm, "options": op_})
    yc = d.get("yieldCfg") or {}
    if yc:
        y = {"method": "custom" if yc.get("method") == "custom" else "standard",
             "auto": str(yc.get("auto")).lower() != "false",
             "precision": max(0, min(3, int(yc.get("precision", 2) if str(yc.get("precision", 2)).lstrip("-").isdigit() else 2))),
             "num": yc.get("num") if yc.get("num") in ("actual", "batch", "prod") else "actual",
             "den": yc.get("den") if yc.get("den") in ("feed", "batch", "actual") else "feed",
             "mult": _numnull(yc.get("mult"), "formula multiplier") if yc.get("mult") not in (None, "") else 100.0}
        for k in ("bComps", "eComps"):                    # F12: components added up for B (feed sample) and E (last sample)
            y[k] = [str(z).strip()[:40] for z in (yc.get(k) or []) if str(z).strip()][:12]
        for k in ("min", "max"):
            y[k] = _numnull(yc.get(k), "yield limit")
        if y["min"] is not None and y["max"] is not None and y["min"] > y["max"]:
            raise ApiError("Yield limit: minimum is above maximum.")
        if y["mult"] in (None, 0):
            raise ApiError("Formula multiplier must be a number other than 0.")
        out["yieldCfg"] = y
    out["tables"], tids = [], set()
    for i, t in enumerate(d.get("tables") or [], 1):
        kind = t.get("kind")
        if kind not in ("reference", "log", "readings", "samples"):
            raise ApiError("Unknown table type.")
        tid = re.sub(r"[^A-Za-z0-9_]", "", str(t.get("id") or "")) or "t%d" % (i + 100)
        if tid in tids:
            tid = tid + "_%d" % i
        tids.add(tid)
        nt = {"id": tid, "name": _s(t.get("name"), "table name", True), "kind": kind}
        if kind in ("reference", "log", "readings", "samples") and t.get("afterStep") not in (None, ""):
            try:
                a = int(t["afterStep"])
            except (TypeError, ValueError):
                raise ApiError("'Show after step' must be a step number.")
            if not 0 <= a < len(out["steps"]):
                raise ApiError("Table '%s': that step does not exist." % nt["name"])
            nt["afterStep"] = a
        if kind in ("reference", "log"):
            cols = [{"label": _s(x.get("label"), "column name", True, 80), "unit": _s(x.get("unit"), "unit", mx=20)} for x in t.get("columns") or []]
            if not cols:
                raise ApiError("Table '%s' needs at least one column." % nt["name"])
            nt["columns"] = cols
            if kind == "reference":
                nt["rows"] = [[str(v)[:120] for v in (r + [""] * len(cols))[:len(cols)]] for r in (t.get("rows") or []) if isinstance(r, list)]
            else:
                nt["signCol"] = _s(t.get("signCol"), "signature column", mx=60)
        else:
            nt["system"] = True
        out["tables"].append(nt)
    out["breakdown"] = [_s(x, "breakdown category", True, 80) for x in d.get("breakdown") or [] if str(x).strip()]
    out["deviationLog"] = bool(d.get("deviationLog", True))
    if d.get("f6"):
        out["f6"] = True
    if d.get("f8"):
        out["f8"] = True
    for grp, lab in (("signatures", "sign-off"), ("stepSigns", "step"), ("bomSigns", "BOM")):
        sl, ks = [], set()
        for i, x in enumerate(d.get(grp) or [], 1):
            role = x.get("role")
            if role not in ROLE_CHOICES:
                raise ApiError("A %s signature needs a role: %s." % (lab, ", ".join(ROLE_CHOICES)))
            k = re.sub(r"[^A-Za-z0-9_]", "", str(x.get("key") or "")) or "s%d" % i
            if k in ks:
                k += "_%d" % i
            ks.add(k)
            sl.append({"key": k, "label": _s(x.get("label"), "signature label", True, 100), "role": role})
        out[grp] = sl
    if not out["signatures"]:
        raise ApiError("At least one final sign-off slot is needed.")
    return out

def derive_cfg(m, process, links):
    """The settings the engine reads, taken from the master."""
    c = dict(m["cfg"])
    h = m["header"]
    c["bmrNo"] = h["bmrNo"] + ("-" + h["revision"] if h["revision"] else "")
    if h["product"]:
        c["product"] = h["product"]
    c["steps"] = "\n".join("%d. %s" % (i, s["text"]) for i, s in enumerate(m["steps"], 1))
    c["checklist"] = "\n".join(m["checklist"])
    plan = {}
    for r in m["bom"]:
        if r["link"]:
            plan[r["link"]] = None if r["min"] is None else [r["min"], r["max"]]
    # materials without a BOM line stay without a range (as before)
    for lab in links:
        plan.setdefault(lab, None)
    c["consumptionPlan"] = json.dumps(plan)
    return c

def link_labels(process, cur):
    src = PDEF_SRC.get(process, process)
    if src == PROCESS:
        return [lab for lab in cons_items(PROCESS)]
    return [f["label"] for f in pdefs.PDEF[process]["inputs"] if f["cons"]]

# ---------------------------------------------------------------- API: masters
@app.route("/api/bmr/masters")
def bmr_masters():
    require()
    with db() as conn:
        cur = conn.cursor()
        procs = [p for p in PROC_NAMES]
        out = {}
        for p in procs:
            r = latest_master(cur, p)
            out[p] = master_out(r) if r else None
        info = {p: {"copyOf": PDEF_SRC.get(p, ""), "code": pdefs.PROC_CODE[p], "inputs": [f["label"] for f in pdefs.PDEF[p]["inputs"] if f["cons"]] if PDEF_SRC.get(p, p) != PROCESS else list(cons_items(PROCESS))} for p in procs}
    return jsonify({"masters": out, "info": info, "roles": ROLE_CHOICES, "cfgKeys": CFG_KEYS, "estKeys": EST_EXTRA})

@app.route("/api/bmr/versions")
def bmr_versions():
    require()
    p = request.args.get("process", "")
    if p not in PROC_NAMES:
        raise ApiError("Unknown process.")
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM bmr_masters WHERE process=%s ORDER BY version DESC", (p,))
        return jsonify({"versions": [master_out(r, False) for r in cur.fetchall()]})

@app.route("/api/bmr/master/<int:mid>")
def bmr_master_one(mid):
    require()
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM bmr_masters WHERE id=%s", (mid,))
        r = cur.fetchone()
        if not r:
            raise ApiError("Master version not found.", 404)
        return jsonify({"master": master_out(r)})

@app.route("/api/bmr/master", methods=["POST"])
def bmr_master_save():
    u = require({"admin"})
    b = request.get_json() or {}
    process, reason = b.get("process"), str(b.get("reason") or "").strip()
    if process not in PROC_NAMES:
        raise ApiError("Unknown process.")
    if not reason:
        raise ApiError("Reason is required for the audit trail.")
    with db() as conn:
        cur = conn.cursor()
        sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, {"admin"})
        links = link_labels(process, cur)
        m = clean_master(b.get("data"), process, None, links)
        # Serialize master saves per process so concurrent Admin saves cannot allocate
        # the same next version. This lock is transaction-scoped and requires no schema change.
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("bmr-master:" + process,))
        old = latest_master(cur, process)
        if old and json.dumps(old["data"], sort_keys=True) == json.dumps(m, sort_keys=True):
            raise ApiError("No changes.")
        ver = (old["version"] + 1) if old else 1
        if old:
            # Freeze every existing batch against its current master before publishing
            # the next version. Historical master rows are never overwritten or deleted.
            _snapshot_process_batches(cur, process)
        apply_cfg(cur, u, process, derive_cfg(m, process, links),
                  "BMR master v%d: %s" % (ver, reason), no_change_ok=True)
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) "
                    "VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
                    (process, ver, json.dumps(m), reason, u["id"], sg["id"]))
        mid = cur.fetchone()["id"]
        audit(cur, "BMR MASTER", "[%s] new version %d (BMR %s-%s) e-signed by %s | Reason: %s" % (
            process, ver, m["header"]["bmrNo"], m["header"]["revision"], sg["id"], reason))
        cache_clear()
    return jsonify({"ok": True, "version": ver, "id": mid})

@app.route("/api/bmr/process", methods=["POST"])
def bmr_process_new():
    u = require({"admin"})
    b = request.get_json() or {}
    name, code, src = _s(b.get("name"), "process name", True, 40), re.sub(r"[^A-Za-z0-9]", "", str(b.get("code") or "")).upper()[:6], b.get("copyOf")
    prefix = re.sub(r"[^A-Za-z0-9/-]", "", str(b.get("prefix") or ""))
    reactors = _csv(b.get("reactors"))
    reason = str(b.get("reason") or "").strip()
    if src not in PROC_NAMES or src == PROCESS or src in PDEF_SRC:
        raise ApiError("Copy one of Isomerisation, Saponification or Dehydrogenation (Esterification has its own special form and cannot be copied).")
    if not code or not prefix or not reactors or not reason:
        raise ApiError("Name, short code, batch prefix, reactor list and reason are required.")
    if name in PROC_NAMES or name in AREAS or code in pdefs.PROC_CODE.values():
        raise ApiError("This name or code is already used.")
    with db() as conn:
        cur = conn.cursor()
        sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, {"admin"})
        names_ok(cur, "equip", reactors, "Reactor")
        cfgs = get_all_cfg(cur)
        for p in PROC_NAMES:
            if cfgs[p]["prefix"] == prefix:
                raise ApiError("Prefix %s is already used by %s." % (prefix, p))
            if set(reactors) & set(csv_list(cfgs[p], "reactors")):
                raise ApiError("A reactor in this list already belongs to %s." % p)
        cur.execute("INSERT INTO bmr_processes (name, code, copy_of, created_by) VALUES (%s,%s,%s,%s)", (name, code, src, u["id"]))
        register_process(name, code, src)
        cache_clear()
        # new process starts from the source settings with the new prefix / reactors / BMR number
        base = dict(get_all_cfg(cur)[src])
        for k in ("prefix",):
            base[k] = prefix
        base["reactors"] = ",".join(reactors)
        base["mReactor"] = ""
        if b.get("bmrNo"):
            base["bmrNo"] = _s(b.get("bmrNo"), "bmrNo")
        for k, v in base.items():
            if k in DEFAULT_CFG:
                cur.execute("INSERT INTO app_settings (key,value,updated_by) VALUES (%s,%s,%s) ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value",
                            (code + "." + k, str(v), u["id"]))
        cache_clear()
        cfgs = get_all_cfg(cur)
        m = seed_master(name, cfgs[name])
        cur.execute("SELECT data FROM bmr_masters WHERE process=%s ORDER BY version DESC LIMIT 1", (src,))
        sm = cur.fetchone()
        if sm:   # copy the whole master content (equipment, BOM, steps, tables, signatures) from the source
            m = copy.deepcopy(sm["data"])
            m["header"].update({"bmrNo": base["bmrNo"].rsplit("-", 1)[0] if "-" in base["bmrNo"] else base["bmrNo"],
                                "revision": base["bmrNo"].rsplit("-", 1)[1] if "-" in base["bmrNo"] else ""})
            m["cfg"]["prefix"], m["cfg"]["reactors"], m["cfg"]["mReactor"] = prefix, ",".join(reactors), ""
            m["equipment"] = [dict(g_, items=list(reactors)) if g_["name"] in ("Reactors", "Reactor") else g_ for g_ in m["equipment"]]
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,1,%s,%s,%s,%s)",
                    (name, json.dumps(m), "Created as a copy of %s: %s" % (src, reason), u["id"], u["id"]))
        audit(cur, "BMR PROCESS ADDED", "%s (%s) copied from %s; prefix %s; reactors %s | Reason: %s" % (name, code, src, prefix, ",".join(reactors), reason))
    return jsonify({"ok": True, "process": name})

# ---------------------------------------------------------------- per-batch record
def _snapshot_process_batches(cur, process):
    """Pin every existing batch to the exact master data it was using before a new master version is published."""
    # Prevent a new batch being inserted between the batch inventory and the master update.
    cur.execute("LOCK TABLE batches, batch_bmr IN SHARE ROW EXCLUSIVE MODE")
    cur.execute("SELECT b.batch_no, b.created_at FROM batches b LEFT JOIN batch_bmr bb ON bb.batch_no=b.batch_no "
                "WHERE b.process=%s AND bb.batch_no IS NULL FOR UPDATE OF b", (process,))
    missing = cur.fetchall()
    for bt in missing:
        cur.execute("SELECT id, data FROM bmr_masters WHERE process=%s AND created_at <= %s ORDER BY version DESC LIMIT 1",
                    (process, bt["created_at"]))
        master = cur.fetchone()
        if not master:
            cur.execute("SELECT id, data FROM bmr_masters WHERE process=%s ORDER BY version ASC LIMIT 1", (process,))
            master = cur.fetchone()
        if master:
            cur.execute("INSERT INTO batch_bmr (batch_no, master_id, master_snapshot) VALUES (%s,%s,%s) "
                        "ON CONFLICT (batch_no) DO NOTHING",
                        (bt["batch_no"], master["id"], json.dumps(master["data"])))
    # Existing links may have been created lazily. Freeze their current master content too.
    cur.execute("UPDATE batch_bmr bb SET master_snapshot=mm.data FROM bmr_masters mm, batches bt "
                "WHERE bt.batch_no=bb.batch_no AND bb.master_id=mm.id "
                "AND bt.process=%s AND bb.master_snapshot IS NULL", (process,))


def batch_master(cur, bt):
    """Return the per-batch frozen master snapshot, not a subsequently edited active master."""
    cur.execute("SELECT * FROM batch_bmr WHERE batch_no=%s", (bt["batch_no"],))
    r = cur.fetchone()
    if r:
        cur.execute("SELECT * FROM bmr_masters WHERE id=%s", (r["master_id"],))
        m = cur.fetchone()
        if m and r.get("master_snapshot") is not None:
            m = dict(m)
            m["data"] = r["master_snapshot"]
        elif m:
            # Compatibility for legacy rows: pin their current master on first read.
            cur.execute("UPDATE batch_bmr SET master_snapshot=%s WHERE batch_no=%s AND master_snapshot IS NULL",
                        (json.dumps(m["data"]), bt["batch_no"]))
        return r, m
    cur.execute("SELECT * FROM bmr_masters WHERE process=%s AND created_at <= %s ORDER BY version DESC LIMIT 1",
                (bt["process"], bt["created_at"]))
    m = cur.fetchone()
    if not m:
        cur.execute("SELECT * FROM bmr_masters WHERE process=%s ORDER BY version ASC LIMIT 1", (bt["process"],))
        m = cur.fetchone()
    if not m:
        raise ApiError("BMR master not found for this batch.", 500)
    cur.execute("INSERT INTO batch_bmr (batch_no, master_id, master_snapshot) VALUES (%s,%s,%s) "
                "ON CONFLICT DO NOTHING", (bt["batch_no"], m["id"], json.dumps(m["data"])))
    cur.execute("SELECT * FROM batch_bmr WHERE batch_no=%s", (bt["batch_no"],))
    saved = cur.fetchone()
    if saved.get("master_snapshot") is not None:
        m = dict(m)
        m["data"] = saved["master_snapshot"]
    return saved, m

def _batch_access(cur, no, write=False, roles=None):
    u = require()
    cur.execute("SELECT * FROM batches WHERE batch_no=%s", (no,))
    bt = cur.fetchone()
    if not bt:
        raise ApiError("Batch not found.", 404)
    if write:
        if u["role"] == "operator" and u.get("procs") and bt["process"] not in u["procs"]:
            raise ApiError("This process is not assigned to you. You can view its BMR but not change it.", 403)
        if u["role"] not in (roles or ENTRY_ROLES):
            raise ApiError("Not permitted for your role.", 403)
        if bt["release_decision"] or bt["status"] == "Cancelled":
            raise ApiError("This batch is closed; its BMR can no longer be changed.", 409)
    return u, bt

def _deh_ctx(cur, bt):
    """Dehydrogenation: last QC result of every R-501 source batch (IBO, Camphor, Xylene, A.R.), shown beside the source rows."""
    out = {}
    cur.execute("SELECT src_batch FROM batch_sources WHERE batch_no=%s", (bt["batch_no"],))
    for sr in cur.fetchall():
        cur.execute("SELECT components, ar_no, status FROM samples WHERE batch_no=%s AND area='' AND status IN ('Pending Approval','Approved') "
                    "ORDER BY COALESCE(sent_at, created_at) DESC, id DESC LIMIT 1", (sr["src_batch"],))
        f = cur.fetchone()
        if f:
            c = f["components"] or {}
            out[sr["src_batch"]] = {"ibo": c.get("IBO"), "cam": c.get("Camphor"), "xy": c.get("Xylene"), "ar": f["ar_no"] or "", "status": f["status"]}
    return {"srcQc": out}

def _out(cur, bt):
    r, m = batch_master(cur, bt)
    o = {"batch": bt["batch_no"], "process": bt["process"], "workflow": bt.get("workflow"), "master": master_out(m), "extra": r["data"]}
    if bt["process"] == "Dehydrogenation":
        o["deh"] = _deh_ctx(cur, bt)
    return o

@app.route("/api/bmr/batch/<path:no>")
def bmr_batch_get(no):
    with db() as conn:
        cur = conn.cursor()
        u, bt = _batch_access(cur, no)
        return jsonify(_out(cur, bt))

def _save(cur, no, data):
    cur.execute("UPDATE batch_bmr SET data=%s, updated_at=now() WHERE batch_no=%s", (json.dumps(data), no))

def _locked_bt(cur, no):
    cur.execute("SELECT * FROM batches WHERE batch_no=%s FOR UPDATE", (no,))
    return cur.fetchone()

_DT = re.compile(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d)(?::00(?:\.0{1,6})?)?")

def _time(v, label, part=False):
    """A recorded time in one written form only (plant local time, no zone or other suffix), so that comparing text compares time.
    part=True also accepts a date alone or a time alone (BMR steps that ask for just one of them)."""
    s = str(v or "").strip()
    if not s:
        return ""
    m = _DT.fullmatch(s)
    out, fmt = (m.group(1) + "T" + m.group(2), "%Y-%m-%dT%H:%M") if m else (s, None)
    if not m and part:
        fmt = "%Y-%m-%d" if re.fullmatch(r"\d{4}-\d\d-\d\d", s) else "%H:%M" if re.fullmatch(r"\d\d:\d\d", s) else None
    try:
        datetime.strptime(out, fmt)
    except (TypeError, ValueError):
        raise ApiError("%s: invalid date/time '%s'." % (label, s[:40]))
    return out

def _same(cur, other, zero=False):
    """Is a stored value the one the sender was looking at? Numbers compare as numbers; zero=True treats 0 and an empty box alike."""
    if isinstance(cur, list):
        rows = lambda v: [tuple(str((x or {}).get(k) or "") for k in ("type", "start", "end", "remark")) for x in v]
        return isinstance(other, list) and rows(cur) == rows(other)
    empty = lambda v: v is None or v == "" or (zero and v in (0, "0"))
    if empty(cur) or empty(other):
        return empty(cur) and empty(other)
    if isinstance(cur, (int, float, Decimal)):
        try:
            return float(other) == float(cur)
        except (TypeError, ValueError):
            return False
    text = lambda v: _DT.sub(r"\1T\2", str(v).replace("\r\n", "\n").strip())
    return text(cur) == text(other)

def _refuse_stale(label, cur, new, bases, zero=False):
    """bases = the value(s) the sender saw before changing this entry (None: the caller does not say). A different value written
    meanwhile is never replaced; the sender has to look at it and enter theirs again."""
    if bases is None or _same(cur, new, zero) or any(_same(cur, x, zero) for x in bases):
        return
    now = "%d line(s)" % len(cur) if isinstance(cur, list) else ("empty" if cur in (None, "") else str(cur)[:200])
    raise ApiError("%s was changed by another entry (now: %s). Your value was not saved; check it and enter it again." % (label, now), 409, {"conflict": True})

@app.route("/api/bmr/batch/<path:no>/entry", methods=["POST"])
def bmr_batch_entry(no):
    """op = equipment | bomAr | logAdd | logStrike | breakdowns | deviationAdd | deviationStrike"""
    b = request.get_json() or {}
    op = b.get("op")
    with db() as conn:
        cur = conn.cursor()
        u, bt = _batch_access(cur, no, write=True)
        bt = _locked_bt(cur, no)
        r, m = batch_master(cur, bt)
        d, md = r["data"], m["data"]
        sg = None
        bases = b.get("base") if isinstance(b.get("base"), list) else None
        if bases is None and b.get("retry"):
            bases = [[] if op == "breakdowns" else ""]
        if op in ("logAdd", "deviationAdd") and req_seen(cur, b.get("rid"), no, op):
            return jsonify(_out(cur, bt))          # already saved earlier; only the reply was lost
        if op == "equipment":
            sel, sent, old_eq = {}, b.get("selected") or {}, d.get("equipment") or {}
            if not isinstance(sent, dict):
                raise ApiError("Invalid equipment selection.")
            new_wf = bool(bt.get("workflow"))
            rx_group = next((g_["name"] for g_ in md["equipment"] if re.search("reactor", g_["name"], re.I)), None)   # same rule as the page
            for gr in md["equipment"]:
                is_rx = gr["name"] == rx_group
                had = list(old_eq.get(gr["name"]) or [])
                if gr["name"] not in sent:      # not part of this request: what the batch already recorded stays as it is
                    if gr["name"] in old_eq:
                        sel[gr["name"]] = old_eq[gr["name"]]
                    continue
                raw_w = sent.get(gr["name"]) or []
                if not isinstance(raw_w, list):
                    raise ApiError("Invalid equipment selection.")
                want = [x for x in raw_w if x in gr["items"]]
                had_in = [x for x in had if x in gr["items"]]       # items removed from the master since are ignored in the comparison
                if want == had_in and had != had_in:
                    want = had                                      # unchanged: keep the historical record exactly as it was
                if is_rx:
                    if want != [bt["reactor"]] and not (want == [] and not had):
                        raise ApiError("The reactor of this batch is %s; a different reactor cannot be recorded." % bt["reactor"], 409)
                elif want != had and (new_wf or had):
                    # new workflow: only the reactor is selected. Older batches: what they already recorded is protected.
                    raise ApiError("%s cannot be changed here. %s" % (gr["name"], "Only the reactor is recorded for this batch." if new_wf else "This batch already has it recorded; it is kept as it is."), 409)
                sel[gr["name"]] = want
            changed = {k: (old_eq.get(k), v) for k, v in sel.items() if list(old_eq.get(k) or []) != list(v)}
            d["equipment"] = sel
            what = "Equipment: " + "; ".join("%s=%s" % (k, ",".join(v)) for k, v in sel.items())
            if changed and old_eq:
                what += " | was: " + "; ".join("%s=%s" % (k, ",".join(o or [])) for k, (o, n_) in changed.items())
        elif op == "bomAr":
            row = next((x for x in md["bom"] if x["key"] == b.get("key")), None)
            if not row:
                raise ApiError("BOM line not found.")
            cell = d.setdefault("bom", {}).setdefault(row["key"], {})
            newar = _s(b.get("ar"), "A.R. / batch no.", mx=60)
            _refuse_stale("A.R. / batch no. of %s" % row["name"], cell.get("ar"), newar, bases)
            if cell.get("ar") and cell["ar"] != newar:      # changing an entered value = numbered strike-through correction
                rs = _s(b.get("reason"), "reason", True, 300)
                sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, ENTRY_ROLES)
                n = _corr(d, "BOM %s A.R. no. %s → %s" % (row["name"], cell["ar"], newar), rs, sg, {"bom": row["key"], "field": "A.R. no. (" + row["name"] + ")", "key": "ar", "old": cell["ar"], "new": newar, "unit": ""})
                cell.setdefault("arHist", []).append({"value": cell["ar"], "corr": n})
            cell["ar"] = newar
            what = "BOM %s A.R./Batch no. %s" % (row["name"], newar)
        elif op == "logAdd":
            t = next((x for x in md["tables"] if x["id"] == b.get("table") and x["kind"] == "log"), None)
            if not t:
                raise ApiError("Log table not found.")
            vals = [str(x)[:120] for x in (b.get("values") or [])]
            vals = (vals + [""] * len(t["columns"]))[:len(t["columns"])]
            if not any(vals):
                raise ApiError("Enter at least one value.")
            rows = d.setdefault("logs", {}).setdefault(t["id"], [])
            rows.append({"values": vals, "by": u["id"], "at": now_ist().isoformat(), "sign": None})
            what = "%s row %d" % (t["name"], len(rows))
        elif op == "dehSet" and bt["process"] == "Dehydrogenation":
            k = b.get("key")
            if k not in ("xyAr", "xylKg", "xylAr"):
                raise ApiError("Unknown field.")
            val = _s(b.get("value"), "value", True, 60)
            if k == "xylKg":
                try:
                    if float(val) < 0:
                        raise ValueError
                except ValueError:
                    raise ApiError("Enter the quantity in kg.")
            old = (d.setdefault("deh", {}).get(k) or {}).get("value")
            _refuse_stale("This entry", old, val, bases)
            if old not in (None, "", val):
                rs = _s(b.get("reason"), "reason", True, 300)
                sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, ENTRY_ROLES)
                _corr(d, "Dehydrogenation %s %s → %s" % (k, old, val), rs, sg, {"key": k, "old": old, "new": val, "field": k})
            d["deh"][k] = {"value": val, "by": u["id"], "at": now_ist().isoformat()}
            what = "Dehydrogenation %s = %s" % (k, val)
        elif op == "logCorrect":
            t = next((x for x in md["tables"] if x["id"] == b.get("table") and x["kind"] == "log"), None)
            rows = d.get("logs", {}).get(b.get("table"), [])
            i, j = int(b.get("index", -1)), int(b.get("col", -1))
            if not t or not 0 <= i < len(rows) or rows[i].get("struck") or not 0 <= j < len(t["columns"]):
                raise ApiError("Table cell not found.")
            nv = str(b.get("value", ""))[:120].strip()
            old = (rows[i]["values"] + [""] * len(t["columns"]))[j]
            if nv == str(old):
                raise ApiError("The corrected value is the same as the entered one.")
            rs = _s(b.get("reason"), "reason", True, 300)
            sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, ENTRY_ROLES)
            cl = t["columns"][j]
            _corr(d, "%s row %d %s %s → %s" % (t["name"], i + 1, cl["label"], old, nv), rs, sg,
                  {"table": t["id"], "row": i, "col": j, "key": "c%d" % j, "field": "%s – row %d, %s" % (t["name"], i + 1, cl["label"]), "old": old, "new": nv, "unit": cl.get("unit", "")})
            vals = (rows[i]["values"] + [""] * len(t["columns"]))[:len(t["columns"])]
            vals[j] = nv
            rows[i]["values"] = vals
            what = "%s row %d %s corrected %s → %s: %s" % (t["name"], i + 1, cl["label"], old, nv, rs)
        elif op == "readingCorrect":
            key = b.get("key")
            if key not in ("temp", "p2"):
                raise ApiError("Choose temperature or the second parameter.")
            nv = to_num(b.get("value"), "Value")
            cur.execute("SELECT * FROM temperature_readings WHERE id=%s AND batch_no=%s", (b.get("id"), no))
            rd = cur.fetchone()
            if not rd:
                raise ApiError("Reading not found.")
            col = "temp" if key == "temp" else "param2"
            old = float(rd[col]) if rd[col] is not None else None
            if old is not None and abs(old - nv) < 1e-9:
                raise ApiError("The corrected value is the same as the entered one.")
            rs = _s(b.get("reason"), "reason", True, 300)
            sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, ENTRY_ROLES)
            cfg = get_cfg(cur, bt["process"])
            lab = "Temp (°C)" if key == "temp" else "%s (%s)" % (cfg["pLabel"], cfg["pUnit"])
            cur.execute("SELECT count(*) AS n FROM temperature_readings WHERE batch_no=%s AND (at,id) <= (%s,%s)", (no, rd["at"], rd["id"]))
            n_row = cur.fetchone()["n"]
            _corr(d, "Reading %d %s %s → %s" % (n_row, lab, old, nv), rs, sg,
                  {"table": "readings", "row": rd["id"], "key": key, "field": "Reading %d – %s" % (n_row, lab), "old": old, "new": nv, "unit": ""})
            cur.execute("UPDATE temperature_readings SET " + col + "=%s WHERE id=%s", (nv, rd["id"]))
            what = "Reading %d %s corrected %s → %s: %s" % (n_row, lab, old, nv, rs)
        elif op == "logStrike":
            rows = d.get("logs", {}).get(b.get("table"), [])
            i = int(b.get("index", -1))
            rs = _s(b.get("reason"), "reason", True, 300)
            if not 0 <= i < len(rows) or rows[i].get("struck"):
                raise ApiError("Row not found.")
            sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, ENTRY_ROLES)
            n = _corr(d, "%s row %d struck through" % (b.get("table"), i + 1), rs, sg)
            rows[i].update({"struck": True, "strikeReason": rs, "strikeBy": sg["id"], "strikeAt": now_ist().isoformat(), "corr": n})
            what = "%s row %d struck through: %s" % (b.get("table"), i + 1, rs)
        elif op == "breakdowns":
            out = []
            for x in b.get("rows") or []:
                if x.get("type") not in md["breakdown"]:
                    raise ApiError("Unknown breakdown category.")
                s_, e_ = x.get("start") or "", x.get("end") or ""
                hrs = 0.0
                if s_ and e_:
                    from core import parse_ts
                    hrs = round((parse_ts(e_) - parse_ts(s_)).total_seconds() / 3600, 2)
                    if hrs < 0:
                        raise ApiError("Breakdown end is before its start.")
                out.append({"type": x["type"], "start": s_, "end": e_, "hrs": hrs, "remark": _s(x.get("remark"), "remark", mx=300)})
            _refuse_stale("The breakdown list", d.get("breakdowns") or [], out, bases)
            d["breakdowns"] = out
            what = "Breakdown report: %d line(s), %.2f h" % (len(out), sum(o["hrs"] for o in out))
        elif op == "deviationAdd":
            if not md.get("deviationLog"):
                raise ApiError("Deviation log is off for this BMR.")
            dv = d.setdefault("deviations", [])
            dv.append({"no": _s(b.get("no"), "deviation no.", mx=60), "desc": _s(b.get("desc"), "description", True, 600), "by": u["id"], "at": now_ist().isoformat()})
            what = "Deviation %s" % dv[-1]["no"]
        elif op == "deviationStrike":
            dv, i = d.get("deviations", []), int(b.get("index", -1))
            rs = _s(b.get("reason"), "reason", True, 300)
            if not 0 <= i < len(dv) or dv[i].get("struck"):
                raise ApiError("Deviation not found.")
            sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, ENTRY_ROLES)
            n = _corr(d, "Deviation %s struck through" % (dv[i].get("no") or i + 1), rs, sg)
            dv[i].update({"struck": True, "strikeReason": rs, "strikeBy": sg["id"], "corr": n})
            what = "Deviation %d struck through: %s" % (i + 1, rs)
        elif op in ("stepVal", "stepTime"):
            i = int(b.get("index", -1))
            if not 0 <= i < len(md["steps"]):
                raise ApiError("Step not found.")
            stp, sx = md["steps"][i], d.setdefault("steps", {}).setdefault(str(i), {})
            if op == "stepVal":
                f = next((z for z in stp.get("fields", []) if z["key"] == b.get("key")), None)
                if not f:
                    raise ApiError("Field not found in this step.")
                raw = b.get("value")
                if f["type"] == "number":
                    try:
                        val = "" if raw in (None, "") else float(raw)
                    except (TypeError, ValueError):
                        raise ApiError("%s must be a number." % f["label"])
                    if val != "" and val < 0:
                        raise ApiError("%s cannot be negative." % f["label"])
                else:
                    val = _s(raw, f["label"], mx=120)
                    if f["type"] == "select" and val and val not in f.get("options", []):
                        raise ApiError("Choose one of the listed options.")
                vals = sx.setdefault("vals", {})
                old = vals.get(f["key"], "")
                _refuse_stale("Step %d %s" % (_sn(md, i), f["label"]), old, val, bases)
                signed = any(sx.get(sl["key"]) for sl in md["stepSigns"])
                if old not in ("", None) and old != val and signed:
                    rs = _s(b.get("reason"), "reason", True, 300)
                    sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, ENTRY_ROLES)
                    n = _corr(d, "Step %d %s %s \u2192 %s" % (_sn(md, i), f["label"], old, val), rs, sg, {"step": i, "field": f["label"], "key": f["key"], "old": old, "new": val, "unit": f.get("unit", "")})
                    sx.setdefault("hist", []).append({"key": f["key"], "value": old, "corr": n})
                vals[f["key"]] = val
                flag = (f["type"] == "number" and val != "" and ((f["min"] is not None and val < f["min"]) or (f["max"] is not None and val > f["max"])))
                what = "Step %d %s = %s%s" % (_sn(md, i), f["label"], val, " (OUT OF RANGE)" if flag else "")
            else:
                key = b.get("key")
                if key not in ("date", "from", "to"):
                    raise ApiError("Unknown step time field.")
                val = _time(_s(b.get("value"), "time", mx=30), "Step %d %s" % (_sn(md, i), key), part=True)
                old = sx.get(key, "")
                _refuse_stale("Step %d %s" % (_sn(md, i), key), old, val, bases)
                if old and _DT.sub(r"\1T\2", old) != val:      # a recorded time is never overwritten silently: signed or not, it needs a correction (reason + MPIN)
                    rs = _s(b.get("reason"), "reason", True, 300)
                    sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, ENTRY_ROLES)
                    n = _corr(d, "Step %d %s %s \u2192 %s" % (_sn(md, i), key, old, val), rs, sg, {"step": i, "field": {"date": "Date", "from": "From", "to": "To"}[key], "key": key, "old": old, "new": val, "unit": ""})
                    sx.setdefault("hist", []).append({"key": key, "value": old, "corr": n})
                sx[key] = val
                what = "Step %d %s = %s" % (_sn(md, i), key, val)
        elif op == "nowNote":
            nid = str(b.get("id") or "")
            mm = re.match(r"^e2([ft])(\d+)$", nid)
            if mm:
                if int(mm.group(2)) >= len(md["steps"]):
                    raise ApiError("Step not found.")
                where = "step %d %s" % (_sn(md, int(mm.group(2))), "From" if mm.group(1) == "f" else "To")
            elif re.match(r"^e2d_(reactionStart|reactionEnd|settleStart|settleEnd)$", nid):
                where = nid[4:]
            else:
                raise ApiError("This box does not keep a Now note.")
            ts = now_ist()
            d.setdefault("nowNotes", {})[nid] = {"text": "Noted " + ts.strftime("%d/%m/%Y %H:%M"), "by": u["id"], "at": ts.isoformat()}
            what = "Now pressed at %s: %s" % (where, d["nowNotes"][nid]["text"])
        else:
            raise ApiError("Unknown BMR entry.")
        _save(cur, no, d)
        audit(cur, "BMR ENTRY", "[%s] %s" % (no, what))
        out = _out(cur, bt)
    return jsonify(out)

EST_FIELD = {"Fresh Acetic Acid": "freshAA", "Recovered Acetic Acid": "recAA", "Pure Camphene": "camphene", "Top-up Camphene": "topup", "Catalyst": "catQty"}

@app.route("/api/bmr/batch/<path:no>/patch", methods=["POST"])
def bmr_batch_patch(no):
    """Auto-save of the BMR form: changes one or more batch fields (times, tank levels, remarks, charge quantities) without a Save button.
    Charge quantities already signed (Weighed By / Checked By) can only be changed through a numbered correction with reason and MPIN."""
    b = request.get_json() or {}
    fields, inp = dict(b.get("fields") or {}), dict(b.get("inp") or {})
    with db() as conn:
        cur = conn.cursor()
        u, bt = _batch_access(cur, no, write=True)
        ex = fetch_batches(cur, no)[0]
        process = bt["process"]
        r, m = batch_master(cur, bt)
        d, md = r["data"], m["data"]
        lab2key = {}
        for row in md["bom"]:
            if row["link"]:
                lab2key[row["link"]] = row
        if process == PROCESS:
            key2lab = {v: k for k, v in EST_FIELD.items()}
        else:
            key2lab = {f["k"]: f["label"] for f in pdefs.PDEF[process]["inputs"]}
        need, changes, tchanges = False, [], []
        for k in ("reactionStart", "reactionEnd", "settleStart", "settleEnd"):
            if k in fields:
                fields[k] = _time(fields[k], k)
        for k, v in list(fields.items()) + list(inp.items()):
            if k not in key2lab:
                continue
            oldv = float((ex["inputs"] or {}).get(k) or 0) if process != PROCESS else float(ex.get(k) or 0)
            try:
                newv = float(v or 0)
            except (TypeError, ValueError):
                raise ApiError("%s must be a number." % key2lab[k])
            row = lab2key.get(key2lab[k])
            cell = (d.get("bom") or {}).get(row["key"], {}) if row else {}
            if row and oldv != newv and oldv > 0 and (any(cell.get(sl["key"]) for sl in md["bomSigns"]) or _bom_locked(md, d, row["key"])):
                need = True
                changes.append((row, oldv, newv))
        for k in ("reactionStart", "reactionEnd", "settleStart", "settleEnd"):
            if k in fields:
                oldt, newt = ex.get(k) or "", fields[k]
                if oldt and oldt != newt:
                    need = True
                    tchanges.append((k, oldt, newt))
        sg = None
        rid = str(b.get("rid") or "").strip()[:80]
        if rid and (tchanges or changes):
            cur.execute("SELECT 1 FROM request_ids WHERE req_id=%s AND batch_no=%s", (rid, no))
            if cur.fetchone():                      # this correction was already stored (only the reply was lost): change nothing
                out = _out(cur, bt)
                out["batchRec"] = ex
                out["duplicate"] = True
                return jsonify(out)
        seen = b.get("base") if isinstance(b.get("base"), dict) else {}
        for group, values in (("fields", fields), ("inp", inp)):
            for k, v in values.items():
                bases = seen.get(k) if isinstance(seen.get(k), list) else ([""] if b.get("retry") else None)
                if bases is not None:
                    cur_v = (ex.get("inputs") or {}).get(k) if group == "inp" else ex.get(k)
                    _refuse_stale(key2lab.get(k) or k, cur_v, v, bases, zero=group == "inp" or k in key2lab)
        if b.get("sources") is not None:
            bases = seen.get("sources") if isinstance(seen.get("sources"), list) else ([[]] if b.get("retry") else None)
            if bases is not None:
                lines = lambda v: sorted((str((x or {}).get("src") or "").strip(), float((x or {}).get("kg") or 0)) for x in v or [])
                cur.execute("SELECT src_batch AS src, kg FROM batch_sources WHERE batch_no=%s", (no,))
                stored = lines(cur.fetchall())
                if stored != lines(b["sources"]) and all(stored != lines(x) for x in bases):
                    raise ApiError("The R-501 source lines were changed by another entry. Your change was not saved; check them and enter it again.", 409, {"conflict": True})
        if tchanges:
            # Cycle-time correction (Batches page): Operator / Supervisor / Admin only; locked (completed/on-hold-released) batch: Admin only
            if u["role"] not in PROD:
                raise ApiError("Your role may not correct recorded cycle times.", 403)
            if bt["status"] not in ("Running", "Hold") and u["role"] != "admin":
                raise ApiError("Batch is %s and locked. Only Admin can correct its cycle times." % bt["status"], 403)
        if need:
            rs = _s(b.get("reason"), "reason", True, 300)
            sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")}, PROD if tchanges else ENTRY_ROLES)
            if tchanges and bt["status"] not in ("Running", "Hold") and sg["role"] != "admin":
                raise ApiError("Batch is %s and locked. Only Admin can correct its cycle times." % bt["status"], 403)
        from core import BATCH_MAP
        rec = {jk: ex.get(jk) for jk, _c, _k in BATCH_MAP}
        rec["inp"] = dict(ex.get("inputs") or {})
        for k, v in fields.items():
            if k not in rec or k in ("reactor", "operator", "shift", "batchSize"):
                raise ApiError("Field '%s' cannot be changed here." % k)
            rec[k] = v
        for k, v in inp.items():
            rec["inp"][k] = v
        rec["no"], rec["version"] = no, ex["version"]
        if b.get("sources") is not None:
            rec["sources"] = b["sources"]
    def after(cur):
        bt = _locked_bt(cur, no)
        r, m = batch_master(cur, bt)
        d, md = r["data"], m["data"]
        for row, oldv, newv in changes:
            n = _corr(d, "BOM %s used qty %g \u2192 %g" % (row["name"], oldv, newv), rs, sg, {"bom": row["key"], "field": row["name"], "key": row["key"], "old": oldv, "new": newv, "unit": row.get("unit", "")})
            d.setdefault("bom", {}).setdefault(row["key"], {}).setdefault("usedHist", []).append({"value": oldv, "corr": n})
        TL = {"reactionStart": "Reaction start", "reactionEnd": "Reaction end", "settleStart": "Settling start", "settleEnd": "Settling end"}
        for k, oldt, newt in tchanges:
            _corr(d, "%s %s \u2192 %s" % (TL[k], oldt, newt or "(cleared)"), rs, sg, {"field": TL[k], "key": k, "old": oldt, "new": newt, "unit": ""})
            audit(cur, "BMR CORRECTION", "[%s] %s %s -> %s" % (no, TL[k], oldt, newt or "(cleared)"))
        if changes or tchanges:
            if req_seen(cur, rid, no, "patch"):
                raise ApiError("This correction was already saved. Reload the batch.", 409)
            _save(cur, no, d)
    resp = _save_batch(u, rec, corrected=bool(tchanges), after=after)   # the time guard stays on unless a correction was signed
    with db() as conn:
        cur = conn.cursor()
        bt = _locked_bt(cur, no)
        out = _out(cur, bt)
    out["batchRec"] = resp.get_json()["batch"]
    return jsonify(out)

def _sig(sg, u):
    o = {"by": sg["id"], "name": sg["name"], "role": sg["role"], "at": now_ist().isoformat()}
    if sg["id"] != u["id"]:
        o["via"] = u["id"]          # typed at another person's screen
    return o

CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"

def _corr(d, what, reason, sg, meta=None):
    """Numbered correction (①, ②, …) kept at the bottom of the BMR with who signed and when; the wrong entry stays visible, struck through."""
    cs = d.setdefault("corrections", [])
    n = len(cs) + 1
    cs.append({"no": n, "mark": CIRC[n - 1] if n <= len(CIRC) else "(%d)" % n, "what": what, "reason": reason, "by": sg["id"], "name": sg["name"], "at": now_ist().isoformat(),
               "status": "Effective", "signed": True})
    if meta:
        cs[-1].update(meta)
    return n

def _role_ok(slot_role, user_role):
    return user_role == "admin" or slot_role == user_role or (slot_role == "qc" and user_role == "qc_supervisor") or \
        (slot_role == "operator" and user_role == "supervisor")

@app.route("/api/bmr/batch/<path:no>/sign-all", methods=["POST"])
def bmr_sign_all(no):
    """One signature (MPIN) for everything waiting for the signer's role: every step slot and BOM slot whose earlier slots are already signed."""
    b = request.get_json() or {}
    with db() as conn:
        cur = conn.cursor()
        u, bt = _batch_access(cur, no, write=True, roles=ENTRY_ROLES | {"qa"})
        bt = _locked_bt(cur, no)
        r, m = batch_master(cur, bt)
        d, md = r["data"], m["data"]
        sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")})
        n = 0

        def go(store, slots):
            nonlocal n
            for ix, sl in enumerate(slots):
                if ix and not store.get(sl["key"]) and all(store.get(z["key"]) for z in slots[:ix]) and _role_ok(sl["role"], sg["role"]):
                    store[sl["key"]] = _sig(sg, u)
                    n += 1
        for i in range(len(md["steps"])):
            if not md["steps"][i].get("ins") and (md["steps"][i].get("fields") or md["stepSigns"]):
                go(d.setdefault("steps", {}).setdefault(str(i), {}), md["stepSigns"][:1] if md["steps"][i].get("signMode") == "op" else md["stepSigns"])
        for ln in md["bom"]:
            go(d.setdefault("bom", {}).setdefault(ln["key"], {}), md["bomSigns"])
        if not n:
            raise ApiError("Nothing is waiting for your signature.")
        _save(cur, no, d)
        audit(cur, "BMR SIGN", "[%s] %d signature(s) given in one go by %s (%s)" % (no, n, sg["id"], sg["role"]))
        out = _out(cur, bt)
    return jsonify(out)


def _sn(md, i):
    """Row number as printed: instruction rows (ins) are not numbered."""
    return sum(1 for z in md["steps"][:i + 1] if not z.get("ins"))


def _step_rules(md, d, i, slot_key, na):
    """F2: rules for the first (operator) signature of a step. Steps are signed in order when the master says so; a conditional step
    may be signed N/A; a step flagged arReq needs the A.R. / batch number of every BOM line linked from it."""
    steps = md["steps"]
    op_slot = md["stepSigns"][0]["key"] if md.get("stepSigns") else None
    st = steps[i]
    if st.get("ins"):
        raise ApiError("Step %d is an instruction row; there is nothing to sign." % (_sn(md, i)))
    if na and not st.get("cond"):
        raise ApiError("N/A can only be used on a conditional step.")
    if slot_key != op_slot:
        return
    if st.get("after"):
        n = int(st["after"])
        j = next((k for k in range(len(steps)) if not steps[k].get("ins") and _sn(md, k) == n), None)
        if j is not None and j != i and not (d.get("steps", {}).get(str(j), {}) or {}).get(op_slot):
            raise ApiError("Step %d can be signed only after step %d is signed." % (_sn(md, i), n), 409)
    if md.get("strictOrder"):
        for j in range(i):
            if not steps[j].get("ins") and not (d.get("steps", {}).get(str(j), {}) or {}).get(op_slot):
                raise ApiError("Step %d must be signed first (steps are signed in order)." % (_sn(md, j)), 409)
    if st.get("arReq") and not na:
        for f in st.get("fields") or []:
            if f.get("link") and not str((d.get("bom", {}).get(f["link"], {}) or {}).get("ar") or "").strip():
                raise ApiError("Enter the A.R. / batch number before signing step %d." % (_sn(md, i)), 409)

@app.route("/api/bmr/batch/<path:no>/sign", methods=["POST"])
def bmr_batch_sign(no):
    """target = bom:<key>:<slot> | step:<index>:<slot> | log:<table>:<index> | final:<slot>"""
    b = request.get_json() or {}
    tg = str(b.get("target") or "").split(":")
    with db() as conn:
        cur = conn.cursor()
        u, bt = _batch_access(cur, no, write=True, roles=ENTRY_ROLES | {"qa"})
        bt = _locked_bt(cur, no)
        r, m = batch_master(cur, bt)
        d, md = r["data"], m["data"]
        sg = sign(cur, u, {"password": b.get("secret"), "signerId": b.get("signerId")})
        slot, store, label = None, None, ""
        if tg[0] == "bom" and len(tg) == 3:
            slot = next((x for x in md["bomSigns"] if x["key"] == tg[2]), None)
            if not next((x for x in md["bom"] if x["key"] == tg[1]), None):
                raise ApiError("BOM line not found.")
            store, key = d.setdefault("bom", {}).setdefault(tg[1], {}), tg[2]
            label = "BOM %s %s" % (tg[1], tg[2])
        elif tg[0] == "step" and len(tg) == 3:
            slot = next((x for x in md["stepSigns"] if x["key"] == tg[2]), None)
            if not 0 <= int(tg[1]) < len(md["steps"]):
                raise ApiError("Step not found.")
            store, key = d.setdefault("steps", {}).setdefault(tg[1], {}), tg[2]
            label = "Step %d %s" % (int(tg[1]) + 1, tg[2])
            if md["steps"][int(tg[1])].get("signMode") == "op" and md["stepSigns"] and tg[2] != md["stepSigns"][0]["key"]:
                raise ApiError("Step %d is signed by the operator only." % _sn(md, int(tg[1])))
        elif tg[0] == "log" and len(tg) == 3:
            rows = d.get("logs", {}).get(tg[1], [])
            if not 0 <= int(tg[2]) < len(rows) or rows[int(tg[2])].get("struck"):
                raise ApiError("Row not found.")
            slot = {"role": "operator", "label": "Row sign"}
            store, key = rows[int(tg[2])], "sign"
            label = "%s row %d" % (tg[1], int(tg[2]) + 1)
        elif tg[0] in ("src", "rd") and len(tg) == 2 and bt["process"] == "Dehydrogenation":
            slot = {"role": "operator", "label": "Row sign"}
            if tg[0] == "src":
                cur.execute("SELECT count(*) AS n FROM batch_sources WHERE batch_no=%s", (no,))
                if not tg[1].isdigit() or int(tg[1]) >= cur.fetchone()["n"]:
                    raise ApiError("This source batch row does not exist.")
            else:
                cur.execute("SELECT 1 FROM temperature_readings WHERE id=%s AND batch_no=%s", (tg[1] if tg[1].isdigit() else -1, no))
                if not cur.fetchone():
                    raise ApiError("This reading does not exist.")
            store, key = d.setdefault("deh", {}).setdefault("sign_" + tg[0], {}), tg[1]
            label = "%s row %s" % ("Source batch" if tg[0] == "src" else "Reading", tg[1])
        elif tg[0] == "final" and len(tg) == 2:
            slot = next((x for x in md["signatures"] if x["key"] == tg[1]), None)
            store, key = d.setdefault("final", {}), tg[1]
            label = "Final sign-off " + (slot["label"] if slot else "")
        if not slot:
            raise ApiError("Signature slot not found.")
        if not _role_ok(slot["role"], sg["role"]):
            raise ApiError("This slot is signed by the %s role (signer %s is %s)." % (slot["role"], sg["id"], sg["role"]), 403)
        if tg[0] == "final" and key == "qa" and any(x["key"] == "mgr" for x in md["signatures"]) and not store.get("mgr"):
            raise ApiError("Final sign-off order: the Production Manager signs first, then QA.", 409)
        if store.get(key):
            raise ApiError("Already signed. A signed entry can only be corrected by a strike-through (later stage).", 409)
        na = bool(b.get("na"))
        if tg[0] == "step" and bt["process"] == "Dehydrogenation" and int(tg[1]) == 3 and tg[2] == md["stepSigns"][0]["key"] and not na \
                and not (d.get("deh") or {}).get("xyAr", {}).get("value"):
            raise ApiError("Enter the A.R. / batch no. of the Xylene before the operator signs step 4.", 409)
        if tg[0] == "step":
            _step_rules(md, d, int(tg[1]), tg[2], na)
        elif na:
            raise ApiError("N/A can only be used on a conditional step.")
        store[key] = _sig(sg, u)
        if na:
            store[key]["na"] = True
        if tg[0] == "step":                                   # one signature: the BOM lines linked to this step are signed with it
            for f in md["steps"][int(tg[1])].get("fields") or []:
                if f.get("link"):
                    bs = next((x for x in md["bomSigns"] if x["key"] == tg[2]), None) or next((x for x in md["bomSigns"] if x["role"] == slot["role"]), None)
                    if bs:
                        d.setdefault("bom", {}).setdefault(f["link"], {}).setdefault(bs["key"], store[key])
        _save(cur, no, d)
        audit(cur, "BMR SIGN", "[%s] %s signed by %s%s" % (no, label, sg["id"], (" (entered by %s)" % u["id"]) if sg["id"] != u["id"] else ""))
        out = _out(cur, bt)
    return jsonify(out)


def upgrade_f9_order(cur):
    """Final sign-off order: Production Manager first, then QA. Only the order of the two slots changes (same keys, same labels);
    a new system version is added for each master where QA still comes first. Older versions stay in the history."""
    for proc in PROC_NAMES:
        old = latest_master(cur, proc)
        if not old:
            continue
        m = old["data"]
        sg = m.get("signatures") or []
        keys = [x.get("key") for x in sg]
        if "mgr" not in keys or "qa" not in keys or keys.index("mgr") < keys.index("qa"):
            continue
        sg.sort(key=lambda x: 0 if x.get("key") == "mgr" else 1 if x.get("key") == "qa" else 2)
        m["signatures"] = sg
        v = old["version"] + 1
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,%s,%s,%s,'system','system')",
                    (proc, v, json.dumps(m), "Final sign-off order: Production Manager first, then QA"))
        audit(cur, "BMR MASTER", "[%s] version %d: final sign-off order Production Manager, then QA" % (proc, v), user="system", role="system")


F22_T3 = {"columns": [{"label": "Date & time", "unit": ""}, {"label": "Type (Fresh / Spent)", "unit": ""}, {"label": "A.R. / batch no.", "unit": ""},
                       {"label": "CuO", "unit": "kg"}, {"label": "Xylene", "unit": "kg"}], "name": "Copper oxide catalyst (start charge and top-ups)", "signCol": "Operator sign"}

def upgrade_f22_deh(cur):
    """Stage F22: Dehydrogenation as in the approved draft: IBO NMT 5 %, pressure 0.1-0.5, Xylene to charge = batch x (30 - x) / (100 - 30),
    and one copper oxide table (date and time, type, A.R. / batch no., CuO kg, xylene kg, operator sign) for the start charge and every top-up."""
    old = latest_master(cur, "Dehydrogenation")
    if not old:
        return
    m = old["data"]
    t3 = next((t for t in m.get("tables", []) if t.get("id") == "t3"), None)
    ch = False
    if t3 and t3["columns"][0]["label"] != "Date & time":
        t3.update(copy.deepcopy(F22_T3))
        ch = True
    c = m.setdefault("cfg", {})
    for k, o, n in (("specLimit", 2.0, 5.0), ("pMin", 0, 0.1), ("tempMax", 195, 198)):
        if c.get(k) is not None and float(c[k]) == o:
            c[k] = n
            ch = True
    if c.get("topup") and "÷ (100 − 30)" not in c["topup"] and "Xylene to charge" in c["topup"]:
        c["topup"] = re.sub(r"Xylene to charge = [^\n]*", "Xylene to charge = Batch size × (30 − Xylene % in batch) ÷ (100 − 30).", c["topup"])
        ch = True
    if not ch:
        return
    links = link_labels("Dehydrogenation", cur)
    m = clean_master(m, "Dehydrogenation", None, links)
    v = old["version"] + 1
    apply_cfg(cur, {"id": "system", "role": "admin"}, "Dehydrogenation", derive_cfg(m, "Dehydrogenation", links), "Stage F22: Dehydrogenation as in the approved draft", no_change_ok=True)
    cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES ('Dehydrogenation',%s,%s,%s,'system','system')",
                (v, json.dumps(m), "Stage F22: IBO NMT 5 %, pressure 0.1-0.5, one copper oxide table, xylene formula"))
    audit(cur, "BMR MASTER", "[Dehydrogenation] version %d: IBO NMT 5 %%, copper oxide table, xylene formula" % v, user="system", role="system")

F11_SEC = {"Esterification": [("Charging", 0, 4), ("Reaction", 5, 9), ("Settling and transfer", 10, 11)],
           "Isomerisation": [("Charging", 0, 5), ("Reaction", 6, 7), ("Cooling", 8, 9), ("Transfer", 10, 10)],
           "Saponification": [("Charging", 0, 4), ("Reaction", 5, 7), ("Cooling and sampling", 8, 12), ("Ist wash", 13, 21), ("IInd sodium wash", 22, 28), ("Transfer and dewatering", 29, 35)],
           "Dehydrogenation": [("Charging", 0, 4), ("Reaction and sampling", 5, 10), ("Cooling and xylene check", 11, 13), ("Filtration", 14, 16)]}

def upgrade_f11_sections(cur):
    """Stage F11: the sections (phases) of the approved screens become part of the master so the Admin can edit them. Same steps, same tabs."""
    for proc, secs in F11_SEC.items():
        old = latest_master(cur, proc)
        if not old:
            continue
        m = old["data"]
        if m.get("sections") or secs[-1][2] != len(m["steps"]) - 1:
            continue
        m["sections"] = [{"name": n} for n, a, b in secs]
        for k, (n, a, b) in enumerate(secs):
            for i in range(a, b + 1):
                m["steps"][i]["sec"] = k
        v = old["version"] + 1
        cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES (%s,%s,%s,%s,'system','system')",
                    (proc, v, json.dumps(m), "Stage F11: sections kept in the master"))
        audit(cur, "BMR MASTER", "[%s] version %d: sections kept in the master" % (proc, v), user="system", role="system")


F23_SAP3_OLD = "Transfer {qty:3100-3200 kg} caustic soda lye from {choice:T-536|T-536A}."
F23_SAP3_NEW = ("Transfer {qty:3100-3200 kg} caustic soda lye from {choice:T-536|T-536A} and charge it into reactor {reactor}. "
                "For R-501 H/I/J/K/L transfer it through load cell DR-504. For R-501M transfer it through the flow meter.")

def upgrade_f23_sap3(cur):
    """Stage F23 (requested by Production, 16 Dec 2026): Saponification step 3 again carries the original BMR wording: load cell DR-504 for
    R-501 H/I/J/K/L and the flow meter for R-501M (the quantity 3150 +/- 50 kg stays the box 3100-3200 kg). Only a master made by the system
    and still carrying the F8 wording is changed (as a new system version); an Admin-edited master is never touched (edit it in BMR Master)."""
    old = latest_master(cur, "Saponification")
    if not old or old["created_by"] != "system":
        return
    m = copy.deepcopy(old["data"])
    st = next((s for s in m["steps"] if s.get("text") == F23_SAP3_OLD), None)
    if not st:
        return
    st["text"] = F23_SAP3_NEW
    links = link_labels("Saponification", cur)
    m = clean_master(m, "Saponification", None, links)
    v = old["version"] + 1
    cur.execute("INSERT INTO bmr_masters (process, version, data, reason, created_by, signed_by) VALUES ('Saponification',%s,%s,%s,'system','system')",
                (v, json.dumps(m), "Stage F23: step 3 restored from the BMR document: load cell DR-504 and the R-501M flow-meter sentence"))
    audit(cur, "BMR MASTER", "[Saponification] version %d: step 3 restored (load cell DR-504, R-501M flow meter)" % v, user="system", role="system")
    cache_clear()

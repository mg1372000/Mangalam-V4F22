import os, sys, json
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "d2t1"), SECRET_KEY="x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
N = [0]; F = [0]
def cl(uid, pw):
    c = A.app.test_client(); r = c.post("/api/login", json={"id": uid, "password": pw}); assert r.status_code == 200, r.json
    if r.json["user"]["mustChange"]:   # a password change ends every session: sign in again
        new_pw = pw + ("A9x" if len(pw) < 6 else "9x")
        r = c.post("/api/change-password", json={"old": pw, "new": new_pw}); assert r.status_code == 200, (uid, r.json)
        r = c.post("/api/login", json={"id": uid, "password": new_pw}); assert r.status_code == 200, (uid, r.json)
    return c
def P(c, u, j=None, m="post"): r = getattr(c, m)(u, json=j if j is not None else {}); return r.status_code, r.json
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
ad = cl("admin", "admin123"); op = cl("operator", "operator123")
s, L = G(ad, "/api/masterlists")
names = lambda k: [x["name"] for x in L[k]]
ok("lists were filled from existing data", s == 200 and "Camphene" in names("qc") and "R-401H" in names("equip") and "Tulsion T66" in names("material"), {k: len(L[k]) for k in ("qc", "equip", "material")})
ok("all in-use names are listed (none missing)", L["unlisted"] == [], L["unlisted"])
ok("QC names used by formulas are locked", [x for x in L["qc"] if x["name"] == "IBA"][0]["locked"])
ok("usage is shown", any("Settings" in u or "BMR" in u for u in [x for x in L["qc"] if x["name"] == "Camphene"][0]["uses"]))
s, j = G(op, "/api/masterlists"); ok("everybody can read the lists", s == 200)
s, j = P(op, "/api/masterlists/qc", {"name": "Zed"}); ok("operator cannot add", s == 403, j)
s, j = P(ad, "/api/masterlists/qc", {"name": "Resin X", "unit": "%", "lo": 0, "hi": 1}); ok("admin adds QC component", s == 200, j)
s, j = P(ad, "/api/masterlists/qc", {"name": "others"}); ok("same name in other capitals refused", s == 409, j)
s, j = P(ad, "/api/masterlists/qc", {"name": "A,B"}); ok("comma refused", s == 400, j)
s, j = P(ad, "/api/masterlists/qc", {"name": "X", "lo": 5, "hi": 2}); ok("min above max refused", s == 400, j)
s, j = P(ad, "/api/masterlists/equip", {"name": "R-777", "equipment_id": "R-777", "equipment_type": "Reactor", "tag": "R-777", "area": "Isomerisation"}); ok("admin adds equipment", s == 200, j)
s, j = P(ad, "/api/masterlists/material", {"name": "Xylene Fresh", "unit": "kg"}); ok("admin adds material", s == 200, j)
# pick rule: only names in the list
cf = G(ad, "/api/state")[1]["cfg"] if "cfg" in G(ad, "/api/state")[1] else None
def cfgsave(proc, new, reason="t"): return P(ad, "/api/config", {"process": proc, "cfg": new, "reason": reason}, "put")
s, j = cfgsave("Esterification", {"reactors": "R-401H,R-401M,R-ZZZ"}); ok("free-typed reactor name refused", s == 400 and "Master List" in j.get("error", ""), j)
st = G(ad, "/api/state")[1]; C = st["cfgs"]["Esterification"] if "cfgs" in st else None
r0 = C["reactors"] if C else None
s, j = cfgsave("Isomerisation", {"qcComps": G(ad, "/api/state")[1]["cfgs"]["Isomerisation"]["qcComps"] + ",Nonsense"}); ok("free-typed QC component refused", s == 400, j)
s, j = cfgsave("Isomerisation", {"catalysts": "Nonexistent cat"}); ok("free-typed catalyst refused", s == 400, j)
# rename cascade
s, j = P(ad, "/api/masterlists/equip/R-777", {"name": "R-778", "equipment_id": "R-778", "equipment_type": "Reactor", "tag": "R-777", "area": "Isomerisation", "reason": ""}, "put"); ok("rename needs a reason", s == 400, j)
s, j = P(ad, "/api/masterlists/qc/IBA", {"name": "IBA2", "reason": "x"}, "put"); ok("locked name cannot be renamed", s == 400, j)
# use a QC comp in a sample key + column + flaker, then rename
P(ad, "/api/masterlists/qc", {"name": "Tmpcomp"})
s, j = P(ad, "/api/area/columns", {"name": "COLX", "active": True, "product": "p", "prefix": "CX/P", "intervalMin": 60, "formatNo": "F", "params": [], "comps": [{"n": "Tmpcomp", "min": "", "max": ""}, {"n": "Camphene", "min": 1, "max": 5}], "signs": []})
ok("column picks names from the list", s == 200, j)
s, j = P(ad, "/api/area/columns", {"name": "COLY", "active": True, "product": "p", "prefix": "CY/P", "intervalMin": 60, "formatNo": "F", "params": [], "comps": [{"n": "Typed new", "min": "", "max": ""}], "signs": []})
ok("column refuses a typed name", s == 400, j)
s, j = P(ad, "/api/masterlists/qc/Tmpcomp", {"name": "Tmp renamed", "reason": "doc alignment"}, "put"); ok("QC component renamed", s == 200 and j["moved"] >= 1, j)
cols = G(ad, "/api/area/data?area=Column")[1]["columns"]; cx = [c for c in cols if c["name"] == "COLX"][0]
ok("column now shows the new name", [c["n"] for c in cx["comps"]] == ["Tmp renamed", "Camphene"], cx["comps"])
s, L = G(ad, "/api/masterlists"); ok("list shows new name only", "Tmp renamed" in names("qc") and "Tmpcomp" not in names("qc"))
s, j = G(ad, "/api/audit?limit=20") if False else (200, None)
with A.db() as conn:
    cur = conn.cursor(); cur.execute("SELECT detail FROM audit_log WHERE action='MASTER LIST EDIT' ORDER BY id DESC LIMIT 1"); d = cur.fetchone()["detail"]
ok("audit keeps old and new name and the reason", "Tmpcomp" in d and "Tmp renamed" in d and "doc alignment" in d, d)
# equipment rename used by a process cfg
s, j = cfgsave("Isomerisation", {"tanks": "T-539,R-777"}) if False else (200, None)
cfg0 = G(ad, "/api/state")[1]["cfgs"]["Isomerisation"]
P(ad, "/api/masterlists/equip", {"name": "T-NEW", "equipment_id": "T-NEW", "equipment_type": "Tank", "material_name": "Tulsion T66"})
s, j = cfgsave("Isomerisation", {"tanks": (cfg0["tanks"] + ",T-NEW") if cfg0["tanks"] else "T-NEW"}); ok("picked equipment saved", s == 200, j)
s, j = P(ad, "/api/masterlists/equip/T-NEW", {"name": "T-NEW2", "equipment_id": "T-NEW2", "equipment_type": "Tank", "material_name": "Tulsion T66", "reason": "tag change"}, "put"); ok("equipment renamed", s == 200 and j["moved"] >= 1, j)
cfg1 = G(ad, "/api/state")[1]["cfgs"]["Isomerisation"]
ok("settings show new equipment name", "T-NEW2" in cfg1["tanks"].split(",") and "T-NEW" not in cfg1["tanks"].split(","), cfg1["tanks"])
s, j = P(ad, "/api/masterlists/equip/T-311F", {"name": "T-311G", "equipment_id": "T-311G", "equipment_type": "Tank", "material_name": "Tulsion T66", "reason": "retag"}, "put"); ok("equipment in a BMR master renamed", s == 200 and j["moved"] >= 2, j)
m = G(ad, "/api/bmr/masters")[1]["masters"]["Isomerisation"]["data"]
ok("BMR master shows new equipment name", "T-311G" in m["cfg"]["tanks"] and "T-311F" not in str(m["equipment"]), m["cfg"]["tanks"])
# switch off / on
s, j = P(ad, "/api/masterlists/equip/R-777/active", {"active": False}); ok("switch off unused item", s == 200, j)
s, j = P(ad, "/api/masterlists/qc/IBA/active", {"active": False}); ok("locked item cannot be switched off", s == 400, j)
# re-scan finds nothing new and reports duplicates
s, j = P(ad, "/api/masterlists/rescan", {}); ok("rescan adds nothing new", s == 200 and j["added"] == 0, j)
# near duplicates are reported
with A.db() as conn:
    cur = conn.cursor(); cur.execute("INSERT INTO material_transactions (name,type,qty,by_user) VALUES ('tulsion t66','Receipt',5,'admin')")
s, j = P(ad, "/api/masterlists/rescan", {}); ok("lookalike names are reported for confirmation", any(set(["Tulsion T66", "tulsion t66"]) <= set(g["names"]) for g in j["dupes"]), j)
s, j = P(ad, "/api/masterlists/material/Tulsion T66", {"name": "Tulsion T66", "reason": "", "unit": "kg"}, "put"); ok("details can change without rename", s == 200, j)
# ledger rename moves transactions
s, j = P(ad, "/api/masterlists/material/Xylene Fresh", {"name": "Xylene Fresh X", "reason": "r"}, "put"); ok("material rename ok", s == 200, j)
# ---- upgrade of an older database (names as in V4C2) ----
import copy
OLDQC = "Xylene,T+C,Low Boilers,IFA,IBA,IF-OL,IBO,Camphor,High Boilers"
with A.db() as conn:
    cur = conn.cursor()
    cur.execute("SELECT id, data FROM bmr_masters WHERE process='Saponification' ORDER BY version DESC LIMIT 1"); r = cur.fetchone(); d = r["data"]
    d["cfg"]["qcComps"] = OLDQC
    for st in d["steps"]: st["fields"] = [f for f in st.get("fields", []) if f["key"] != "sat"]
    cur.execute("UPDATE bmr_masters SET data=%s WHERE id=%s", (json.dumps(d), r["id"]))
    cur.execute("INSERT INTO app_settings (key,value,updated_by) VALUES ('ISO2.qcComps','x','t') ON CONFLICT DO NOTHING") if False else None
    code = A.pdefs.PROC_CODE["Saponification"]
    cur.execute("INSERT INTO app_settings (key,value,updated_by) VALUES (%s,%s,'t') ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value", (code + ".qcComps", OLDQC))
    cur.execute("INSERT INTO col_equipment (name, comps) VALUES ('COLOLD', %s)", (json.dumps([{"n": "T+C", "min": None, "max": None}]),))
    cur.execute("UPDATE master_items SET name='T+C' WHERE kind='qc' AND name='Tricyclene / Camphene'")
    cur.execute("UPDATE master_items SET name='IF-OL' WHERE kind='qc' AND name='IFA-OL'")
    cur.execute("DELETE FROM master_items WHERE kind='qc' AND name='Others'")
A.cache_clear()
with A.app.app_context(): A.init_database()
A.cache_clear()
with A.db() as conn:
    cur = conn.cursor()
    cfg = A.get_all_cfg(cur)["Saponification"]["qcComps"].split(",")
    ok("old database: component names are left as configured (automatic renames are off)", "T+C" in cfg and "IF-OL" in cfg, cfg)
    ok("old database: Others added to Saponification", "Others" in cfg, cfg)
    cu2 = conn.cursor(); cu2.execute("SELECT comps FROM col_equipment WHERE name='COLOLD'"); ok("old database: column setup keeps its configured name", [c["n"] for c in cu2.fetchone()["comps"]] == ["T+C"])
    cur.execute("SELECT data FROM bmr_masters WHERE process='Saponification' ORDER BY version DESC LIMIT 1"); m = cur.fetchone()["data"]
    sat = [st for st in m["steps"] if "SAT %" in st["text"] and not st.get("ins")]
    ok("old database: every SAT step has a SAT value with NMT 0.02", len(sat) == 2 and all(any(f.get("max") == 0.02 for f in st["fields"]) for st in sat), [st["fields"] for st in sat])
    ok("master cfg and settings agree on QC components", m["cfg"]["qcComps"].split(",") == cfg, m["cfg"]["qcComps"])
    ok("Fresh Xylene (if required) is a BOM line 500–1500", any(b["name"].startswith("Fresh Xylene (If required)") and b["min"] == 500 and b["max"] == 1500 for b in m["bom"]))
    cur.execute("SELECT count(*) AS n FROM bmr_masters WHERE process='Saponification'"); n1 = cur.fetchone()["n"]
with A.app.app_context(): A.init_database()
with A.db() as conn:
    cur = conn.cursor(); cur.execute("SELECT count(*) AS n FROM bmr_masters WHERE process='Saponification'"); ok("start-up upgrade is repeatable (no extra versions)", cur.fetchone()["n"] == n1)
print("TOTAL", N[0], "FAIL", F[0])

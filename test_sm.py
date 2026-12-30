import os, sys, json
os.environ.update(DB_HOST="/tmp", DB_PORT="5433", DB_USER="pgtest", DB_NAME=os.environ.get("TDB", "smt1"), SECRET_KEY="x")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mpin_patch
import app as A
from datetime import timedelta
N = [0]; F = [0]
def cl(uid, pw):
    c = A.app.test_client()
    r = c.post("/api/login", json={"id": uid, "password": pw})
    assert r.status_code == 200, r.json

    if r.json["user"]["mustChange"]:
        new_pw = pw + ("A9x" if len(pw) < 6 else "9x")
        changed = c.post(
            "/api/change-password",
            json={"old": pw, "new": new_pw},
        )
        assert changed.status_code == 200, changed.json

        r = c.post("/api/login", json={"id": uid, "password": new_pw})
        assert r.status_code == 200, r.json
        assert not r.json["user"]["mustChange"], r.json

    return c
def P(c, u, j=None, m="post"): r = getattr(c, m)(u, json=j if j is not None else {}); return r.status_code, r.json
G = lambda c, u: (lambda r: (r.status_code, r.json))(c.get(u))
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
def q(sql, *a):
    with A.db() as conn:
        cur = conn.cursor(); cur.execute(sql, a)
        return cur.fetchall() if cur.description else None
ad, op, sv, qc = cl("admin","admin123"), cl("operator","operator123"), cl("supervisor","super123"), cl("qc","qc123")
now = A.now_ist(); T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
ms = G(ad, "/api/bmr/masters")[1]["masters"]; iso = ms["Isomerisation"]["data"]
st = iso["steps"]
ok("charge step uses a quantity marker and the reactor marker", "{qty:10000-12000 kg}" in st[2]["text"] and "{reactor}" in st[2]["text"], st[2]["text"])
ok("charge step quantity field made from the marker with limits", [(f["min"], f["max"], f["unit"]) for f in st[2]["fields"] if f.get("auto")] == [(10000.0, 12000.0, "kg")], st[2]["fields"])
bom = [r for r in iso["bom"] if "alpha pinene" in r["name"].lower()]
ok("charged quantity is linked to the Alpha Pinene BOM line (entered once)", bom and any(f.get("link") == bom[0]["key"] for f in st[2]["fields"]), st[2]["fields"])
ok("transfer step has two dropdowns", [f["options"] for f in st[10]["fields"] if f.get("auto")] == [["SF-301F", "SF-302F"], ["T-310F", "T-311F"]], st[10]["fields"])
ok("steps without a box in the approved screen have no manual entry fields", not any(not f.get("auto") for f in st[3]["fields"]) and not any(not f.get("auto") for f in st[4]["fields"]))
ok("steps with samples still marked", sum(1 for s_ in st if s_["kind"] == "sample") >= 2)
# editing: markers in text
def save(txt, idx=2):
    d = json.loads(json.dumps(iso)); d["steps"][idx]["text"] = txt
    return P(ad, "/api/bmr/master", {"process": "Isomerisation", "data": d, "reason": "t", "secret": "admin1239x"})
# Pin a real batch to the current master before creating the next version.
old_master = q("SELECT id, version, data FROM bmr_masters WHERE process=%s ORDER BY version DESC LIMIT 1", "Isomerisation")[0]
s, j = P(op, "/api/drafts", {"payload": {"reactor": "R-301F", "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True, "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}, "process": "Isomerisation"})
ok("BMR history fixture batch draft created", s == 200, (s, j))
s, j = P(op, "/api/drafts/%d/start" % j["id"])
history_batch = j["batch"]["no"] if s == 200 else ""
if history_batch:
    G(op, "/api/bmr/batch/" + history_batch)  # materialize the batch's immutable master link
pinned_before = q("SELECT master_id FROM batch_bmr WHERE batch_no=%s", history_batch)[0]["master_id"] if history_batch else None
ok("batch is pinned to the current BMR master version", pinned_before == old_master["id"], (pinned_before, old_master["id"]))
G0 = G(ad, "/api/bmr/masters")[1]
for t, why in [("Charge {qty:12000-10000 kg} AP", "min above max"), ("Charge {qty:5-} AP", "bad qty"), ("Use {choice:OnlyOne}", "one option"), ("Add {sum:|last}", "empty sum"), ("Add {sum:A+B|middle}", "bad sum mode")]:
    s, j = save(t)
    ok("marker refused: " + why, s == 400, (s, j))
s, j = save("Charge {qty:10000-12000 kg} from T-539 to {reactor} via {choice:A1|B2} sum {sum:Tricyclene+Camphene|last}"); ok("valid markers saved as a new version", s == 200, (s, j))
d2 = G(ad, "/api/bmr/masters")[1]["masters"]["Isomerisation"]["data"]
f2 = d2["steps"][2]["fields"]; ok("markers made one quantity and one dropdown field", [f["key"] for f in f2 if f.get("auto")] == ["q1", "c1"], f2)
ok("link to the BOM line survives re-saving", any(f.get("link") for f in f2 if f["key"] == "q1"), f2)

new_master = q("SELECT id, version, data FROM bmr_masters WHERE process=%s ORDER BY version DESC LIMIT 1", "Isomerisation")[0]
history = G(ad, "/api/bmr/versions?process=Isomerisation")[1]["versions"]
old_after = q("SELECT id, version, data FROM bmr_masters WHERE id=%s", old_master["id"])[0]
pinned_after = q("SELECT master_id FROM batch_bmr WHERE batch_no=%s", history_batch)[0]["master_id"]
ok("new BMR edit creates the next numbered version", new_master["version"] == old_master["version"] + 1, new_master["version"])
ok("older BMR master version remains unchanged in database", old_after["version"] == old_master["version"] and old_after["data"] == old_master["data"], old_after)
ok("BMR versions API exposes both historical and current versions", {old_master["id"], new_master["id"]}.issubset({v["id"] for v in history}), [v.get("id") for v in history])
ok("existing batch remains pinned to its original master after an edit", pinned_after == pinned_before == old_master["id"], pinned_after)
print("TOTAL", N[0], "FAIL", F[0])
sys.exit(1 if F[0] else 0)

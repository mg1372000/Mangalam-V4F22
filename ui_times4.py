# Browser regression test: the four cycle-time fields on the BMR page (tab 5) and their audited correction.
# Needs the app on http://127.0.0.1:5055 with a FRESH throw-away database. Env: PGDB (default cfui), PGHOST (default 127.0.0.1), CHROME (optional).
# Needs the app on http://127.0.0.1:5055 with a FRESH throw-away database. Env: PGDB (database name, default cfui), PGHOST (default 127.0.0.1), CHROME (optional).
import os, subprocess, json
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:5055/"; DB = os.environ.get("PGDB", "cfui")
N = [0]; F = [0]; DLG = []; errs = []


def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1)
    print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:400]) if (info != "" and not c) else ""), flush=True)


def sql(q):
    return subprocess.run(["psql", "-h", os.environ.get("PGHOST", "127.0.0.1"), "-p", "5433", "-U", "pgtest", "-d", DB, "-Atqc", q], capture_output=True, text=True).stdout.strip()


def api(p, m, u, body=None):
    return p.evaluate("async([m,u,b])=>{try{return await api(m,u,b)}catch(e){return {ERROR:e.message}}}", [m, u, body])


def wait(p, ms=1200):
    p.wait_for_timeout(ms)


with sync_playwright() as pw:
    kw = {"executable_path": os.environ["CHROME"]} if os.environ.get("CHROME") else {}
    b = pw.chromium.launch(args=["--no-proxy-server"], **kw)
    p = b.new_page(viewport={"width": 1400, "height": 1000}, timezone_id="Asia/Kolkata")
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.on("dialog", lambda d: (DLG.append(d.message), d.accept()))
    p.goto(URL); p.fill("#loginUser", "admin"); p.fill("#loginPass", "admin123"); p.click("#loginGate button.btn"); wait(p)
    p.fill("#cpOld", "admin123"); p.fill("#cpNew", "admin1239x"); p.fill("#cpNew2", "admin1239x"); p.click("#modalBody button.btn"); wait(p, 1500)
    if p.locator("#loginPass").is_visible(): p.fill("#loginUser", "admin"); p.fill("#loginPass", "admin1239x"); p.click("#loginGate button.btn"); wait(p, 1500)
    if p.locator("#mpOld").count() and p.locator("#mpOld").is_visible():
        p.fill("#mpOld", "admin1239x"); p.fill("#mpNew", "482715"); p.fill("#mpNew2", "482715"); p.click("#modalBody button.btn"); wait(p)

    def start(reactor):
        body = {"reactor": reactor, "operator": "admin", "shift": "A", "startAt": "2026-12-17T06:00", "checklistDone": True,
                "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}
        d = api(p, "POST", "/api/drafts", {"payload": body, "process": "Isomerisation"})
        return api(p, "POST", "/api/drafts/%d/start" % d["id"])["batch"]["no"]

    def opn(no, tab="1"):
        p.evaluate("async()=>{await loadState()}"); p.evaluate("([n,t])=>e2Open(n,t)", [no, tab]); wait(p, 1800)

    def modal():
        return p.locator("#askModal").is_visible()

    def modal():
        return p.locator("#askModal").is_visible()

    # The live app replaces editBatch() with the e-BMR page (75_ebmr_page.js), so the classic Batches-page edit form is not reachable
    # by clicking. The test loads the ORIGINAL editBatch() from 20_dashboard_batches.js and drives that form and its saveEdit().
    p.evaluate("""async()=>{const t=await (await fetch('js/20_dashboard_batches.js')).text();
        const m=t.match(/function editBatch\\(no\\)\\{[\\s\\S]*?\\n(?=async function saveEdit)/);
        (0,eval)('window.editBatchLegacy='+m[0].replace(/^function editBatch/,'function'))}""")

    def edit(no):
        p.evaluate("async()=>{await loadState()}"); p.evaluate("n=>editBatchLegacy(n)", no); wait(p, 1500)

    def setf(**kv):
        for k, v in kv.items():
            p.evaluate("([k,v])=>{if(k==='remarks')$('remarks').value=v;else setDT(k,v)}", [k, v])

    def save():
        n = len(DLG); p.evaluate("()=>{saveEdit()}"); wait(p, 1800); return n

    def rowv(no):
        return sql("SELECT coalesce(reaction_start,''),'|',coalesce(reaction_end,''),'|',coalesce(remarks,'') FROM batches WHERE batch_no='%s'" % no).replace("|", "|")

    def col(no, c):
        return sql("SELECT coalesce(%s::text,'') FROM batches WHERE batch_no='%s'" % (c, no))

    def ncorr(no):
        return int(sql("SELECT jsonb_array_length(coalesce(data->'corrections','[]'::jsonb)) FROM batch_bmr WHERE batch_no='%s'" % no) or 0)

    def sign_ok(reason, mpin="482715"):
        if reason is not None: p.fill("#ak_reason", reason)
        p.fill("#ak_password", mpin); p.click("#akOk"); wait(p, 2200)

    TK = [("reactionStart", "Reaction start", "reaction_start"), ("reactionEnd", "Reaction end", "reaction_end"), ("settleStart", "Settling start", "settle_start"), ("settleEnd", "Settling end", "settle_end")]
    V0 = {"reactionStart": "2026-12-17T07:00", "reactionEnd": "2026-12-17T10:00", "settleStart": "2026-12-17T10:30", "settleEnd": "2026-12-17T13:30"}
    V1 = {"reactionStart": "2026-12-17T07:15", "reactionEnd": "2026-12-17T10:20", "settleStart": "2026-12-17T10:45", "settleEnd": "2026-12-17T13:50"}

    def inval(k):
        return p.evaluate("k=>{const e=document.getElementById('e2d_'+k);return e?e.value:null}", k)

    def setv(k, v, fire=True):
        p.evaluate("([k,v,f])=>{const e=document.getElementById('e2d_'+k);e.value=v;if(f)e.dispatchEvent(new Event('change',{bubbles:true}))}", [k, v, fire]); wait(p, 1200)

    def dbv(no, c):
        return col(no, c)[:16].replace(" ", "T")

    def corrs(no):
        return json.loads(sql("SELECT coalesce(data->'corrections','[]'::jsonb)::text FROM batch_bmr WHERE batch_no='%s'" % no) or "[]")

    def prog():
        return p.evaluate("()=>e2Progress()")

    a, h = start("R-301F"), start("R-301G")

    print("--- fields visible, empty (new batch)")
    opn(a, "y")
    ok("T1 all four fields rendered on the Yield and batch action tab with their labels", all(p.locator("#e2d_" + k).count() == 1 for k, _, _ in TK) and all(l in p.inner_text("#e2Times") for _, l, _ in TK), p.inner_text("#ebView")[:200])
    ok("T1b fields are empty and editable on a running batch", all(inval(k) == "" and p.locator("#e2d_" + k).is_enabled() for k, _, _ in TK))
    pct0 = prog()
    print("--- first entry of an empty time: one click, no dialog")
    for k, l, c in TK:
        setv(k, V0[k])
        ok("T2 %s: empty -> value saved without dialog" % k, not modal() and dbv(a, c) == V0[k] and len(corrs(a)) == 0, (dbv(a, c), modal()))
    opn(a, "y")
    ok("T3 recorded values display correctly after reload", all(inval(k) == V0[k] for k, _, _ in TK), [inval(k) for k, _, _ in TK])
    ok("T3b completion % unchanged by the time fields", prog() == pct0, (pct0, prog()))

    print("--- each recorded field: cancel, wrong MPIN, no reason, success")
    for n, (k, l, c) in enumerate(TK):
        opn(a, "y"); n0 = len(corrs(a)); setv(k, V1[k])
        ok("T4 %s: dialog opens showing the recorded value" % k, modal() and V0[k][11:16] in p.inner_text("#askModal"), p.inner_text("#askModal")[:200] if modal() else "no dialog")
        ok("T4b %s: asks for reason and MPIN" % k, p.locator("#ak_reason").is_visible() and p.locator("#ak_password").is_visible())
        p.click("#akNo"); wait(p, 1000)
        ok("T5 %s: cancel changes nothing (DB, history, screen)" % k, dbv(a, c) == V0[k] and len(corrs(a)) == n0 and inval(k) == V0[k], (dbv(a, c), inval(k)))
        setv(k, V1[k]); sign_ok("typo", "111333")
        ok("T6 %s: wrong MPIN changes nothing in the DB" % k, dbv(a, c) == V0[k] and len(corrs(a)) == n0, (dbv(a, c), len(corrs(a))))
        ok("T6b %s: screen does not show the unsaved value as if saved" % k, inval(k) == V0[k] or p.locator("#e2Drafts").count() > 0 or "not saved" in p.inner_text("#ebView").lower(), inval(k))
        opn(a, "y"); setv(k, V1[k]); p.fill("#ak_password", "482715"); p.click("#akOk"); wait(p, 900)
        ok("T7 %s: no reason keeps the dialog open, nothing saved" % k, modal() and dbv(a, c) == V0[k] and len(corrs(a)) == n0)
        p.click("#akNo"); wait(p, 900)
        opn(a, "y"); setv(k, V1[k]); sign_ok("correct " + k)
        cs = corrs(a)
        ok("T8 %s: valid correction saved to the right field only" % k, dbv(a, c) == V1[k] and all(dbv(a, c2) == (V1[k2] if m <= n else V0[k2]) for m, (k2, l2, c2) in enumerate(TK)), [dbv(a, c2) for _, _, c2 in TK])
        ok("T8b %s: numbered correction keeps the original value, reason and signer" % k, len(cs) == n0 + 1 and cs[-1].get("key") == k and cs[-1].get("old") == V0[k] and cs[-1].get("new") == V1[k] and cs[-1].get("reason") == "correct " + k and cs[-1].get("by") == "admin" and cs[-1].get("mark"), cs[-1:] )
        ok("T8c %s: audit row carries old and new time" % k, V0[k] in sql("SELECT detail FROM audit_log WHERE action='BMR CORRECTION' ORDER BY id DESC LIMIT 1") and V1[k] in sql("SELECT detail FROM audit_log WHERE action='BMR CORRECTION' ORDER BY id DESC LIMIT 1"))
    print("--- history, screen and print")
    opn(a, "y")
    ok("T9 screen shows all four corrected values", all(inval(k) == V1[k] for k, _, _ in TK))
    p.evaluate("()=>{document.querySelectorAll('#ebView details').forEach(d=>d.open=true)}")
    txt = p.inner_text("#ebView")
    ok("T10 correction footnotes list all four corrections with reasons", all(("correct " + k) in txt for k, _, _ in TK) and txt.count("Reaction start") >= 1, txt[-500:])
    ok("T10b completion % still unchanged", prog() == pct0, (pct0, prog()))
    pr = p.evaluate("async n=>{const d=await api('GET','/api/bmr/batch/'+encodeURIComponent(n));return ebPrintHtml(d,DB.batches.find(x=>x.no===n))}", a)
    ok("T11 printed BMR still renders and lists the corrections", len(pr) > 2000 and all(("correct " + k) in pr for k, _, _ in TK))
    print("--- historical (older, no workflow id) batch")
    sql("UPDATE batches SET workflow=NULL WHERE batch_no='%s'" % h)
    opn(h, "y"); setv("reactionStart", V0["reactionStart"]); ok("T12 older batch: fields visible and first entry works", not modal() and dbv(h, "reaction_start") == V0["reactionStart"])
    setv("reactionStart", V1["reactionStart"]); sign_ok("older batch fix")
    ok("T12b older batch: correction works and is recorded", dbv(h, "reaction_start") == V1["reactionStart"] and len(corrs(h)) == 1 and corrs(h)[0]["old"] == V0["reactionStart"])
    print("--- server-side authorisation cannot be bypassed")
    before = [dbv(a, c) for _, _, c in TK]; nc = len(corrs(a))
    r1 = p.evaluate("async n=>{try{return await api('POST','/api/batches',Object.assign({},DB.batches.find(x=>x.no===n),{reactionStart:'2026-12-17T01:01'}))}catch(e){return {ERROR:e.message}}}", a)
    r2 = p.evaluate("async n=>{try{return await api('POST','/api/bmr/batch/'+encodeURIComponent(n)+'/patch',{fields:{reactionEnd:'2026-12-17T01:02'}})}catch(e){return {ERROR:e.message}}}", a)
    r3 = p.evaluate("async n=>{try{return await api('POST','/api/bmr/batch/'+encodeURIComponent(n)+'/patch',{fields:{reactionEnd:'2026-12-17T01:02'},reason:'x',secret:'000111'})}catch(e){return {ERROR:e.message}}}", a)
    ok("T13 direct overwrite, missing reason and wrong MPIN are all refused; nothing changed", all("ERROR" in r for r in (r1, r2, r3)) and [dbv(a, c) for _, _, c in TK] == before and len(corrs(a)) == nc, (r1, r2, r3))
    ctx = pw.request.new_context(base_url=URL)
    r = ctx.post("api/login", data={"id": "qc", "password": "qc123"}); tok = r.json()["token"]; H = {"X-Session": tok}
    if r.json()["user"].get("mustChange"):
        ctx.post("api/change-password", headers=H, data={"old": "qc123", "new": "Qc-Strong-2026x"})
        r = ctx.post("api/login", data={"id": "qc", "password": "Qc-Strong-2026x"}); tok = r.json()["token"]; H = {"X-Session": tok}
    ok("T14a a QC user is signed in for the bypass attempt", r.status == 200 and r.json()["user"]["role"] == "qc", r.status)
    r = ctx.post("api/bmr/batch/%s/patch" % a, headers=H, data={"fields": {"reactionEnd": "2026-12-17T01:03"}, "reason": "bypass", "secret": "482715"})
    ok("T14 a QC user is refused by the server (403) and nothing changes", r.status == 403 and dbv(a, "reaction_end") == V1["reactionEnd"], (r.status, r.text()[:100]))
    ok("T15 no page errors", not errs, errs[:2])
    print("\n%d checks, %d failed" % (N[0], F[0]))
    b.close()
import sys; sys.exit(1 if F[0] else 0)

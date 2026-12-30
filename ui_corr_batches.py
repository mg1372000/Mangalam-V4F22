# Browser regression test: audited correction of recorded cycle times on the Batches page (edit form).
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

    a = start("R-301F")
    S1, S2, S3, E1 = "2026-12-17T07:00", "2026-12-17T07:30", "2026-12-17T08:00", "2026-12-17T10:00"

    print("--- unrecorded times stay editable in one click")
    edit(a); setf(reactionStart=S1); n = save()
    ok("U1 empty time saved with no correction dialog", not modal() and "2026-12-17 07:00" in col(a, "reaction_start") and ncorr(a) == 0, (col(a, "reaction_start"), DLG[-1:]))
    edit(a); setf(reactionEnd=E1); save()
    ok("U1b a second empty time saved the same way", "10:00" in col(a, "reaction_end") and not modal())

    print("--- recorded time: correction dialog")
    edit(a); setf(reactionStart=S2); p.evaluate("()=>{saveEdit()}"); wait(p, 1200)
    ok("U2 editing a recorded time opens the correction dialog", modal())
    txt = p.inner_text("#askModal")
    ok("U2b dialog shows the recorded and the new value", "17/12/2026 07:00" in txt and "17/12/2026 07:30" in txt, txt[:300])
    ok("U2c dialog asks for reason and MPIN", p.locator("#ak_reason").is_visible() and p.locator("#ak_password").is_visible())
    p.click("#akNo"); wait(p, 1200)
    ok("U3 cancel: nothing changed, no correction", "07:00" in col(a, "reaction_start") and ncorr(a) == 0 and not modal(), col(a, "reaction_start"))

    print("--- validation failures change nothing")
    p.evaluate("()=>{saveEdit()}"); wait(p, 1200); sign_ok("typo", "111333")
    ok("U4 wrong MPIN: error shown, value unchanged, no correction", "07:00" in col(a, "reaction_start") and ncorr(a) == 0 and any("MPIN" in m or "wrong" in m.lower() for m in DLG[-2:]), DLG[-2:])
    ok("U4b the MPIN is not shown in the error", not any("111333" in m for m in DLG))
    p.evaluate("()=>{saveEdit()}"); wait(p, 1200); p.fill("#ak_password", "482715"); p.click("#akOk"); wait(p, 1000)
    ok("U5 no reason: dialog stays open, nothing saved", modal() and ncorr(a) == 0 and "07:00" in col(a, "reaction_start"))
    p.click("#akNo"); wait(p, 800)

    print("--- successful correction")
    edit(a); setf(reactionStart=S2); p.evaluate("()=>{saveEdit()}"); wait(p, 1200); sign_ok("entered wrong time")
    ok("U6 correction saved: new value stored", "07:30" in col(a, "reaction_start") and not modal(), col(a, "reaction_start"))
    ok("U6b confirmation shown only after the server accepted", "correction saved" in (DLG[-1] if DLG else "").lower(), DLG[-1:])
    c = json.loads(sql("SELECT (data->'corrections'->-1)::text FROM batch_bmr WHERE batch_no='%s'" % a) or "{}")
    ok("U6c original value preserved with reason, signer and time", ncorr(a) == 1 and c.get("old") == S1 and c.get("new") == S2 and c.get("reason") == "entered wrong time" and c.get("by") == "admin" and c.get("at"), c)
    ok("U6d audit row written", "BMR CORRECTION" in sql("SELECT action FROM audit_log WHERE detail LIKE '%%%s%%' AND action='BMR CORRECTION'" % a))
    p.evaluate("n=>batchDetail(n)", a); wait(p, 1200)
    ok("U7 Batches page shows the corrected time", "07:30" in p.inner_text("#modal") if p.locator("#modal").count() else "07:30" in p.inner_text("body"))
    p.evaluate("n=>closeModal()", a)
    html = ""
    tabs = p.evaluate("()=>f1Tabs(false,E2.md,PROC).map(t=>t[0])") if False else None
    opn(a, "1"); tabs = p.evaluate("()=>f1Tabs(false,E2.md,E2.d.master.process||PROC).map(t=>t[0])")
    for t in tabs:
        opn(a, t); html += p.evaluate("()=>document.querySelector('#ebView').textContent")
        if "entered wrong time" in html: break
    ok("U8 BMR page lists the same correction (reason, old and new time)", "Reaction start" in html and "entered wrong time" in html and "07:00" in html and "07:30" in html, html[-300:])
    pr = p.evaluate("async n=>{const d=await api('GET','/api/bmr/batch/'+encodeURIComponent(n));return ebPrintHtml(d,DB.batches.find(x=>x.no===n))}", a)
    ok("U8b printed BMR lists the correction too", "entered wrong time" in pr and "Reaction start" in pr)

    print("--- mixed edit")
    edit(a); setf(reactionStart=S3, remarks="mixed ok"); p.evaluate("()=>{saveEdit()}"); wait(p, 1200); sign_ok("mixed edit")
    ok("U9 time corrected and the other field saved in one click", "08:00" in col(a, "reaction_start") and col(a, "remarks") == "mixed ok" and ncorr(a) == 2, (rowv(a), ncorr(a)))
    ok("U9b one correction only", ncorr(a) == 2)

    print("--- partial failure: correction saved, other fields fail")
    edit(a); setf(reactionStart=S1, remarks="should not save"); fail = [True]
    def blk(route):
        if fail[0] and route.request.method == "POST": fail[0] = False; route.abort()
        else: route.continue_()
    p.route("**/api/batches", blk); p.evaluate("()=>{saveEdit()}"); wait(p, 1200); sign_ok("partial case")
    ok("U10 correction kept, other changes reported as NOT saved", "07:00" in col(a, "reaction_start") and col(a, "remarks") == "mixed ok" and ncorr(a) == 3 and "NOT saved" in DLG[-1], (rowv(a), DLG[-1:]))
    ok("U10b typed text still on screen", p.evaluate("()=>$('remarks').value") == "should not save")
    save()
    ok("U10c Save again: no second dialog, other fields saved, still one correction", not modal() and col(a, "remarks") == "should not save" and ncorr(a) == 3, (rowv(a), ncorr(a)))
    p.unroute("**/api/batches")

    print("--- lost reply: server saved, browser saw a failure")
    edit(a); setf(reactionStart=S2); lost = [True]
    def lose(route):
        if lost[0]: lost[0] = False; route.fetch(); route.abort()
        else: route.continue_()
    p.route("**/api/bmr/batch/**/patch", lose); p.evaluate("()=>{saveEdit()}"); wait(p, 1200); sign_ok("lost reply")
    ok("U11 server saved once, page reports it was not confirmed", "07:30" in col(a, "reaction_start") and ncorr(a) == 4 and "not confirmed" in DLG[-1], (ncorr(a), DLG[-1:]))
    p.evaluate("()=>{saveEdit()}"); wait(p, 1200)
    if modal(): sign_ok("lost reply")
    ok("U12 retry creates no second correction", ncorr(a) == 4 and "07:30" in col(a, "reaction_start"), ncorr(a))
    p.unroute("**/api/bmr/batch/**/patch")

    print("--- other BMR corrections unaffected")
    opn(a, "1")
    ok("U13 BMR page opens without errors", not errs, errs[:2])
    print("\n%d checks, %d failed" % (N[0], F[0]))
    b.close()
import sys; sys.exit(1 if F[0] else 0)

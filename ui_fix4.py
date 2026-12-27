# Browser regression test for the four follow-up fixes to PR #1:
#  A recorded times are corrected (reason + MPIN), never overwritten by Now / typing
#  B unsaved entries survive tab switch + reload, with Not saved / Retry / Discard; per user; never auto-resent
#  C a reply lost after the server saved an entry cannot create a duplicate
#  D older batches keep their completion percentage and print layout; new batches use the reactor-only workflow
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
    p.fill("#cpOld", "admin123"); p.fill("#cpNew", "admin1239x"); p.fill("#cpNew2", "admin1239x"); p.click("#modalBody button.btn")
    p.wait_for_function("() => document.querySelector('#loginGate').style.display !== 'none' && document.querySelector('#loginError').textContent.includes('Please sign in again')")
    p.fill("#loginUser", "admin"); p.fill("#loginPass", "admin1239x"); p.click("#loginGate button.btn")
    p.wait_for_function("() => typeof ME !== 'undefined' && ME && ME.mustChange === false && document.querySelector('#loginGate').style.display === 'none'")
    ok("M1: password change revokes old session and re-login establishes a non-mandatory session", p.evaluate("ME.mustChange") is False)
    p.wait_for_selector("#mpOld", state="visible", timeout=5000)
    p.fill("#mpOld", "admin1239x"); p.fill("#mpNew", "482715"); p.fill("#mpNew2", "482715")
    p.click("#modalBody button.btn")
    p.wait_for_function("() => !document.querySelector('#mpOld') || !document.querySelector('#mpOld').getClientRects().length", timeout=10000)
    p.wait_for_function("() => ME && ME.mpinSet === true", timeout=5000)
    ok("M1: MPIN setup completed before correction tests", p.evaluate("ME.mpinSet") is True)

    def start(reactor):
        body = {"reactor": reactor, "operator": "admin", "shift": "A", "startAt": "2026-12-17T06:00", "checklistDone": True,
                "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}
        d = api(p, "POST", "/api/drafts", {"payload": body, "process": "Isomerisation"})
        r = api(p, "POST", "/api/drafts/%d/start" % d["id"])
        return r["batch"]["no"]

    def opn(no, tab="1"):
        p.evaluate("async()=>{await loadState()}"); p.evaluate("([n,t])=>e2Open(n,t)", [no, tab]); wait(p, 1800)

    def tab(t):
        p.evaluate("t=>{E2.tab=t;e2Draw()}", t); wait(p, 800)

    def now(id):
        p.evaluate("id=>{const b=[...document.querySelectorAll('button')].find(b=>(b.getAttribute('onclick')||'')==\"setNow('\"+id+\"')\");b.click()}", id); wait(p, 1800)

    def modal():
        return p.locator("#askModal").is_visible()

    def sign_modal(reason):
        p.fill("#ak_reason", reason); p.fill("#ak_password", "482715"); p.click("#akOk"); wait(p, 2000)

    no = start("R-301F")
    sent = api(p, "POST", "/api/batches/" + no + "/samples", {"sentAt": p.evaluate("nowLocal()"), "remark": "sample detail card test"})
    assert "ERROR" not in sent, sent
    p.evaluate("loadState()"); wait(p, 1000)
    p.click("#nav button[data-page=samples]"); wait(p, 1200)
    sample_link = p.locator("#smList button[data-sample-id='%d']" % sent["id"])
    sample_no = sql("SELECT sample_no FROM samples WHERE id=%d" % sent["id"])
    p.fill("#smFQ", str(sample_no)); wait(p, 400)
    ok("Samples search finds a sample by its Sample No.", sample_link.count() == 1 and p.locator("#smList button[data-sample-id]").count() == 1, sample_no)
    p.fill("#smFQ", ""); wait(p, 400)
    ok("sample number is a clickable link from the main Samples list", sample_link.count() == 1)
    if sample_link.count():
        sample_link.click(); wait(p, 400)
        card = p.locator("#modal").inner_text()
        ok("sample detail card shows identity, sender, status and workflow steps",
           p.locator("#modal").is_visible() and "Sent by" in card and "Received by" in card and
           "Result entered" in card and "QC approval" in card and "Sent" in card, card[:700])
        p.click("#modal button:has-text('Changes / history')"); wait(p, 500)
        ok("sample card opens the existing sample history", p.locator("#modal").is_visible() and "Changes to sample" in p.inner_text("#modal"))
        p.click("#modal button:has-text('Close')"); wait(p, 300)
    p.click("#nav button[data-page=batch]"); wait(p, 1000)
    step = lambda: (api(p, "GET", "/api/bmr/batch/" + no)["extra"].get("steps") or {}).get("0") or {}
    corr = lambda: api(p, "GET", "/api/bmr/batch/" + no)["extra"].get("corrections", [])
    rec = lambda k: sql("SELECT to_char(%s,'YYYY-MM-DD\"T\"HH24:MI') FROM batches WHERE batch_no='%s'" % (k, no))

    print("--- A recorded times / Now button")
    opn(no, "2")
    now("e2f0")
    f1 = step().get("from")
    ok("A1 Now on an EMPTY time saves with one click, no prompt", bool(f1) and not modal(), (f1, modal()))
    r_ = api(p, "POST", "/api/bmr/batch/" + no + "/entry", {"op": "stepTime", "index": 0, "key": "from", "value": "2026-12-05T08:00", "reason": "test setup", "secret": "482715"})
    f1 = step().get("from"); opn(no, "2")
    now("e2f0")
    ok("A2 Now on a RECORDED time asks for a reason + MPIN first", modal())
    p.click("#akNo"); wait(p, 1500)
    ok("A3 cancelling leaves the recorded time untouched and shown", step().get("from") == f1 and p.evaluate("document.getElementById('e2f0').value") == f1, (step().get("from"), f1))
    n0 = len(corr())
    p.evaluate("id=>{const e=document.getElementById(id);e.value='2026-12-10T08:15';e.dispatchEvent(new Event('change',{bubbles:true}))}", "e2f0"); wait(p, 1000)
    ok("A4 typing a different time over a recorded one also asks", modal())
    sign_modal("clock was wrong")
    c = corr()[-1] if len(corr()) > n0 else {}
    ok("A5 with reason + MPIN: new time saved, old kept in a numbered correction", step().get("from") == "2026-12-10T08:15" and c.get("old") == f1 and c.get("new") == "2026-12-10T08:15" and c.get("reason") == "clock was wrong", (step(), c))
    # (Reaction / settling time boxes are not drawn on any current screen; their API guard is covered in test_fix4.py.)

    print("--- B unsaved entries")
    api(p, "POST", "/api/bmr/batch/" + no + "/patch", {"fields": {"remarks": ""}})
    opn(no, "y")
    BOX = "#ebView textarea"
    p.route("**/patch", lambda r: r.abort()); p.fill(BOX, "foam at 14:20"); p.locator(BOX).evaluate("e=>e.blur()"); wait(p, 2500)
    bar = lambda: p.locator("#e2Drafts").is_visible()
    ok("B1 failed save: 'Not saved' bar with Retry and Discard", bar() and "Not saved" in p.inner_text("#e2Drafts") and p.locator("#e2Drafts button:has-text('Retry')").count() == 1 and p.locator("#e2Drafts button:has-text('Discard')").count() == 1)
    tab("1"); tab("y")
    ok("B2 after switching tabs the text is back, marked, and the bar is shown", p.locator(BOX).input_value() == "foam at 14:20" and bar())
    p.reload(); wait(p, 3000); opn(no, "y")
    ok("B3 after a page reload the entry is still there", p.locator(BOX).input_value() == "foam at 14:20" and bar(), p.locator(BOX).input_value())
    wait(p, 3500)
    ok("B4 nothing is sent again by itself", sql("SELECT coalesce(remarks,'') FROM batches WHERE batch_no='%s'" % no) == "")
    keys = p.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('mpm_e2d'))")
    ok("B5 stored only under the signed-in user and batch; no MPIN stored", len(keys) == 1 and "|admin|" in keys[0] and not any(w in p.evaluate("k=>localStorage.getItem(k)", keys[0]).lower() for w in ('"secret"', '"password"', '"mpin"')), keys)
    seen = p.evaluate("([n])=>{const me=ME;ME=Object.assign({},me,{id:'operator'});const a=e2dGet(n).length;ME=me;return a}", [no])
    ok("B6 another user on the same browser does not see it", seen == 0, seen)
    p.unroute("**/patch")
    p.locator("#e2Drafts button:has-text('Retry')").click(); wait(p, 2500)
    ok("B7 Retry (network back) saves it and clears the bar and the stored draft", sql("SELECT remarks FROM batches WHERE batch_no='%s'" % no) == "foam at 14:20" and not bar() and p.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('mpm_e2d')).length") == 0)
    p.route("**/patch", lambda r: r.abort()); p.fill(BOX, "second note"); p.locator(BOX).evaluate("e=>e.blur()"); wait(p, 2500); p.unroute("**/patch")
    p.locator("#e2Drafts button:has-text('Discard')").click(); wait(p, 1500)
    ok("B8 Discard removes it; screen shows the saved value; nothing saved", not bar() and p.locator(BOX).input_value() == "foam at 14:20" and sql("SELECT remarks FROM batches WHERE batch_no='%s'" % no) == "foam at 14:20")

    print("--- C lost reply must not create a duplicate")

    def lost(r):
        r.fetch(); r.abort()          # server saves, the reply never arrives
    rd = lambda: int(sql("SELECT count(*) FROM temperature_readings WHERE batch_no='%s'" % no))
    tab("3"); r0 = rd(); DLG.clear()
    p.fill("#rdT2", "141")
    if p.locator("#rdP22").count():
        p.fill("#rdP22", "540")
    p.route("**/readings", lost); p.click("button:has-text('Add reading')"); wait(p, 3000); p.unroute("**/readings")
    ok("C1 reply lost: server saved it once; screen says Not saved with Retry", rd() == r0 + 1 and bar() and p.locator("#rdT2").input_value() == "141", (rd() - r0, bar()))
    p.click("button:has-text('Add reading')"); wait(p, 3000)
    ok("C2 pressing Add reading again does NOT store it twice", rd() == r0 + 1, rd() - r0)
    ok("C3 and the Not saved bar is cleared", not bar())
    p.fill("#rdT2", "142")
    if p.locator("#rdP22").count():
        p.fill("#rdP22", "541")
    p.click("button:has-text('Add reading')"); wait(p, 2500)
    ok("C4 a genuinely new reading is stored", rd() == r0 + 2, rd() - r0)
    md = api(p, "GET", "/api/bmr/batch/" + no)["master"]["data"]; lt = next((t for t in md["tables"] if t["kind"] == "log"), None)
    if lt:
        tab(str(next(i for i in range(2, 9) if True)))
        # open the tab that holds this log table
        p.evaluate("id=>{for(const t of ['2','3','4','5','6','7','8']){E2.tab=t;e2Draw();if(document.getElementById('lg_'+id+'_0'))return}}", lt["id"]); wait(p, 800)
        rows = lambda: len((api(p, "GET", "/api/bmr/batch/" + no)["extra"].get("logs") or {}).get(lt["id"], []))
        l0 = rows(); p.fill("#lg_%s_0" % lt["id"], "x1")
        p.route("**/entry", lost); p.evaluate("([i,n])=>e2LogAdd(i,n)", [lt["id"], len(lt["columns"])]); wait(p, 3000); p.unroute("**/entry")
        ok("C5 log row, reply lost: saved once, bar shown", rows() == l0 + 1 and bar(), (rows() - l0, bar()))
        p.evaluate("([i,n])=>e2LogAdd(i,n)", [lt["id"], len(lt["columns"])]); wait(p, 2500)
        ok("C6 log row sent again: still one row", rows() == l0 + 1, rows() - l0)

    print("--- D older batches keep their calculation and print layout")
    leg1, leg2, leg3, newb = start("R-301G"), start("R-301H"), start("R-301I"), start("R-301J")
    sql("UPDATE batches SET workflow=NULL WHERE batch_no IN ('%s','%s','%s')" % (leg1, leg2, leg3))      # what existing batches look like after the upgrade
    eq = api(p, "GET", "/api/bmr/batch/" + leg1)["master"]["data"]["equipment"]
    items = {g["name"]: g["items"] for g in eq}; rg = next(n for n in items if "reactor" in n.lower())
    reactor_of = lambda n: sql("SELECT reactor FROM batches WHERE batch_no='%s'" % n)
    for n, extra in ((leg1, {"Tank": items["Tank"][:1], "Sparkler Filter": items["Sparkler Filter"][:1]}), (leg2, {"Tank": items["Tank"][:1]}), (leg3, {})):
        r = api(p, "POST", "/api/bmr/batch/" + n + "/entry", {"op": "equipment", "selected": dict({rg: [reactor_of(n)]}, **extra)})
        assert "ERROR" not in r, r
    api(p, "POST", "/api/bmr/batch/" + newb + "/entry", {"op": "equipment", "selected": {rg: [reactor_of(newb)]}})
    res = {}
    for k, n in (("legacy reactor+tank+filter", leg1), ("legacy reactor+tank", leg2), ("legacy reactor only", leg3), ("new reactor only", newb)):
        opn(n, "1")
        pct = p.evaluate("e2Progress()")
        # main's own formula, taken literally from the changed line: every equipment group counts
        src = p.evaluate("e2Progress.toString()"); cut = "(E2.d.workflow?md.equipment.filter(g=>/reactor/i.test(g.name)).slice(0,1):md.equipment)"
        assert cut in src, "e2Progress changed shape"
        main_pct = p.evaluate("(" + src.replace(cut, "md.equipment") + ")()")
        new_pct = p.evaluate("(" + src.replace(cut, "md.equipment.filter(g=>/reactor/i.test(g.name)).slice(0,1)") + ")()")
        html = p.evaluate("async n=>ebPrintHtml(await api('GET','/api/bmr/batch/'+n),DB.batches.find(x=>x.no===n))", n)
        rows = p.evaluate("""h=>{const d=document.createElement('div');d.innerHTML=h;return [...d.querySelectorAll('tr')].map(r=>[...r.cells].map(c=>c.textContent.trim()))}""", html)
        names = [r[0] for r in rows if r]
        res[k] = (pct, main_pct, new_pct, "Sparkler Filter" in names, "Tank" in names, p.inner_text("#ebView"))
    L = ("legacy reactor+tank+filter", "legacy reactor+tank", "legacy reactor only")
    ok("D1 older batches show exactly the completion main calculates (all equipment groups counted)", all(res[k][0] == res[k][1] for k in L), {k: res[k][:3] for k in L})
    ok("D2 ...and it differs from the new calculation where equipment was recorded (so the identifier is really used)", res[L[0]][0] != res[L[0]][2] and res[L[1]][0] != res[L[1]][2], {k: res[k][:3] for k in L})
    ok("D3 new batch uses the reactor-only calculation", res["new reactor only"][0] == res["new reactor only"][2], res["new reactor only"][:3])
    ok("D4 older batches print every equipment row, as before, even when not recorded", all(res[k][3] and res[k][4] for k in L), {k: res[k][3:5] for k in L})
    ok("D5 new batch prints only the reactor row in the equipment table", not res["new reactor only"][3] and not res["new reactor only"][4], res["new reactor only"][3:5])
    ok("D6 older batch opens and shows what was recorded, read-only", "Equipment recorded earlier" in res[L[0]][5] and items["Tank"][0] in res[L[0]][5], res[L[0]][5][:300])
    ok("D7 older batch data untouched by viewing/printing", api(p, "GET", "/api/bmr/batch/" + leg1)["extra"]["equipment"].get("Tank") == items["Tank"][:1])
    ok("D8 new batch is tagged with the workflow, older ones are not", sql("SELECT workflow FROM batches WHERE batch_no='%s'" % newb) == "reactor-only-1" and sql("SELECT coalesce(workflow,'NULL') FROM batches WHERE batch_no='%s'" % leg1) == "NULL")
    ok("no script errors", not errs, errs[:3])
    b.close()
print("\n%d checks, %d failed" % (N[0], F[0]))
raise SystemExit(1 if F[0] else 0)

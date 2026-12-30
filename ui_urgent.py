"""Browser regression tests for audit items B1, B2, B4, B5, B6 (real clicks and typing where the defect depends on it).
Needs a server on $URL with a fresh database $PGDB:  URL=http://127.0.0.1:5066/ PGDB=urgui python3 ui_urgent.py"""
import os, sys, subprocess
from playwright.sync_api import sync_playwright
URL = os.environ.get("URL", "http://127.0.0.1:5066/"); DBN = os.environ.get("PGDB", "urgui")
N = [0]; F = [0]
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1); print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""), flush=True)
def sql(s): return subprocess.run(["psql", "-h", "/tmp", "-p", "5433", "-U", "pgtest", "-d", DBN, "-Atqc", s], capture_output=True, text=True).stdout.strip()
api = "async([m,u,b])=>{try{return await api(m,u,b)}catch(e){return {ERROR:e.message}}}"
def W(p, ms=1500): p.wait_for_timeout(ms)
def run(pw_):
    br = pw_.chromium.launch(args=["--no-proxy-server"], executable_path=os.environ.get("CHROME") or None)
    p = br.new_page(viewport={"width": 1400, "height": 1000}, timezone_id="Asia/Kolkata"); errs = []; msgs = []
    p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (msgs.append(d.message), d.accept()))
    sql("insert into app_settings(key,value) values('ISO.reactors','R-301F,R-301G,R-301H,R-301I,R-301J,R-301K,R-301L,R-301M,R-301N,R-301O,R-301P,R-301Q') on conflict (key) do update set value=excluded.value")
    p.goto(URL); p.fill("#loginUser", "admin"); p.fill("#loginPass", "admin123"); p.click("#loginGate button.btn"); W(p)
    p.fill("#cpOld", "admin123"); p.fill("#cpNew", "admin1239x"); p.fill("#cpNew2", "admin1239x"); p.click("#modalBody button.btn"); W(p)
    if p.locator("#loginUser").is_visible():      # builds that end the session on a password change
        p.fill("#loginUser", "admin"); p.fill("#loginPass", "admin1239x"); p.click("#loginGate button.btn"); W(p)
    if p.locator("#mpOld").count() and p.locator("#mpOld").is_visible():
        p.fill("#mpOld", "admin1239x"); p.fill("#mpNew", "482715"); p.fill("#mpNew2", "482715"); p.click("#modalBody button.btn"); W(p)
    call = lambda m, u, b=None: p.evaluate(api, [m, u, b])
    def start(r):
        d = call("POST", "/api/drafts", {"payload": {"reactor": r, "operator": "admin", "shift": "A", "startAt": "2026-12-22T00:30", "checklistDone": True, "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}, "process": "Isomerisation"})
        return call("POST", "/api/drafts/%d/start" % d["id"], {})["batch"]["no"]
    def opn(n, t):
        p.evaluate("async()=>{closeModal(true);await loadState()}"); p.evaluate("([n,t])=>e2Open(n,t)", [n, t]); W(p, 1800)
    a, b, c, d, e, f, g, old = [start("R-301" + x) for x in "FGHIJKLM"]
    opn(a, "1")
    for t in p.evaluate("()=>f1Tabs(false,E2.md,E2.d.master.data.process||E2.d.master.process).map(t=>t[0])"):
        opn(a, t)
        if p.locator("#rdT2").count(): break
    rt = t
    remark = lambda n: sql("select coalesce(remarks,'') from batches where batch_no='%s'" % n)
    other = lambda n, v: call("POST", "/api/bmr/batch/%s/patch" % n, {"fields": {"remarks": v}})
    ta = "#ebView textarea[onchange*='remarks']"
    blur = lambda: (p.evaluate("()=>document.activeElement.blur()"), W(p, 2200))
    def once(pattern, after_server):
        st = [True]
        def h(route):
            if st[0] and route.request.method == "POST":
                st[0] = False
                if after_server: route.fetch()
                route.abort()
            else: route.continue_()
        p.route(pattern, h)

    print("--- B1")
    def reading(at):
        p.evaluate("v=>{setDT('rdAt2',v);$('rdT2').value='194';if($('rdP22'))$('rdP22').value='0.3';e2Reading()}", at); W(p, 2200)
    times = lambda: sql("select to_char(at at time zone 'Asia/Kolkata','HH24:MI') from temperature_readings where batch_no='%s' order by id" % a).split()
    once("**/readings", True); reading("2026-12-22T01:00"); opn(a, rt); reading("2026-12-22T03:00"); p.unroute("**/readings")
    ok("B1: a later reading with the same values is stored after a lost reply", times() == ["01:00", "03:00"], times())
    opn(a, rt); once("**/readings", True); reading("2026-12-22T05:00"); p.locator("#ebView button", has_text="Add reading").click(); W(p, 2500); p.unroute("**/readings")
    ok("B1: pressing Add again for the same reading does not duplicate it", times() == ["01:00", "03:00", "05:00"], times())

    print("--- B2")
    opn(b, "y"); p.focus(ta); other(b, "NEWER: nitrogen failure"); p.evaluate("async()=>{await loadState();e2Draw()}"); W(p); shown = p.input_value(ta); blur()
    ok("B2: a box that only has the cursor shows the newer value", shown == "NEWER: nitrogen failure", shown)
    ok("B2: and leaving it does not overwrite", remark(b) == "NEWER: nitrogen failure", remark(b))
    opn(c, "y"); p.click(ta); p.keyboard.type("my note"); other(c, "their note"); n = len(msgs); blur()
    ok("B2: typed text does not silently replace a remark written meanwhile", remark(c) == "their note", remark(c))
    ok("B2: the user is told, and shown the current value", len(msgs) > n and p.input_value(ta) == "their note", (msgs[n:], p.input_value(ta)))
    ok("B2: what was typed is still listed as not saved", p.locator("#e2Drafts").count() == 1 and "my note" in p.inner_text("#e2Drafts"), p.locator("#e2Drafts").count())
    opn(d, "y"); p.click(ta); p.keyboard.type("half typed"); other(d, "written by other"); p.evaluate("async()=>{await loadState();e2Draw()}"); W(p); blur()
    ok("B2: same after a redraw while typing", remark(d) == "written by other", remark(d))
    opn(e, "y"); p.fill(ta, "one"); blur(); p.fill(ta, "two"); blur(); p.fill(ta, "three"); blur()
    ok("B2: a user's own successive edits all save", remark(e) == "three", remark(e))
    p.evaluate("""()=>{const t=document.querySelector("#ebView textarea[onchange*='remarks']");for(const v of ['q1','q2','q3']){t.value=v;t.dispatchEvent(new Event('change',{bubbles:true}))}}"""); W(p, 2500)
    ok("B2: edits queued faster than replies still save the last one", remark(e) == "q3", remark(e))
    once("**/patch", True); p.fill(ta, "lost reply"); blur(); p.unroute("**/patch"); p.fill(ta, "after lost reply"); blur()
    ok("B2: editing again after a lost reply saves", remark(e) == "after lost reply", remark(e))

    print("--- B4")
    opn(f, "y"); once("**/patch", False); p.fill(ta, "OLD note"); blur(); p.unroute("**/patch")
    other(f, "LATER entry"); p.reload(); W(p, 2500); opn(f, "y")
    btn = p.locator("#e2Drafts button", has_text="Retry")
    if btn.count(): btn.first.click(); W(p, 2500)
    ok("B4: retrying an old draft does not overwrite the later entry", remark(f) == "LATER entry", remark(f))
    ok("B4: the draft is kept for the user to read, without a Retry button", "OLD note" in (p.locator("#e2Drafts").inner_text() if p.locator("#e2Drafts").count() else "") and p.locator("#e2Drafts button", has_text="Retry").count() == 0)
    opn(g, "y"); once("**/patch", False); p.fill(ta, "kept note"); blur(); p.unroute("**/patch"); p.reload(); W(p, 2500); opn(g, "y")
    p.locator("#e2Drafts button", has_text="Retry").first.click(); W(p, 2500)
    ok("B4: an ordinary retry still saves", remark(g) == "kept note" and p.locator("#e2Drafts").count() == 0, remark(g))

    print("--- B5")
    def typed(n, field, text):
        box = p.locator("#e2d_" + field).locator("xpath=..").locator(".dttxt")
        box.click(); box.press("Control+A"); box.press_sequentially(text, delay=60); p.keyboard.press("Tab"); W(p, 1800); return box
    col = lambda n: sql("select to_char(reaction_start at time zone 'Asia/Kolkata','DD/MM/YYYY HH24:MI') from batches where batch_no='%s'" % n)
    opn(g, "y"); box = typed(g, "reactionStart", "22/12/2026 05:30")
    ok("B5: a typed time on an empty box is kept", col(g) == "22/12/2026 05:30" and box.input_value() == "22/12/2026 05:30", (col(g), box.input_value()))
    p.reload(); W(p, 2500); opn(g, "y"); box = typed(g, "reactionStart", "22/12/2026 07:45")
    ok("B5: typing over a recorded time offers the typed time for correction", p.locator("#askModal").is_visible() and "07:45" in p.locator("#askModal").inner_text(), p.locator("#askModal").inner_text()[:200] if p.locator("#askModal").is_visible() else box.input_value())
    p.reload(); W(p, 2500); opn(e, "y"); box = typed(e, "reactionStart", "22/12/2026")
    ok("B5: a date typed without a time still means 00:00 on leaving the box", col(e) == "22/12/2026 00:00", col(e))

    print("--- B6")
    sql("update batches set workflow=null where batch_no='%s'" % old); opn(old, "1")
    groups = p.evaluate("()=>E2.md.equipment.filter(g=>!/reactor/i.test(g.name)&&g.items.length).map(g=>[g.name,g.items.slice(0,2)])")
    boxes = p.locator("#ebView input.e2eqp")
    ok("B6: an older running batch offers its tank / filter selection", boxes.count() > 0 and len(groups) > 0, (boxes.count(), groups))
    if boxes.count():
        for name, items in groups:
            for it in items: p.locator("#ebView input.e2eqp[data-g='%s'][value='%s']" % (name, it)).check()
            p.locator("#ebView button[data-rec='%s']" % name).click(); W(p, 2000)
        got = p.evaluate("()=>E2.d.extra.equipment||{}")
        ok("B6: the chosen items are recorded", all(sorted(got.get(n, [])) == sorted(i) for n, i in groups), got)
        ok("B6: recorded groups are read-only afterwards", p.locator("#ebView input.e2eqp").count() == 0)
    opn(a, "1"); ok("B6: new-workflow batches still show only the reactor", p.locator("#ebView input.e2eqp").count() == 0)
    print("--- review findings")
    h1, h2, h3, h4 = [start("R-301" + x) for x in "NOPQ"]
    opn(h1, "y"); p.fill(ta, "OK"); blur(); p.fill(ta, "pump failed"); blur(); other(h1, "OK"); p.fill(ta, "my later text"); blur()
    ok("R1: a value sent earlier does not count as seen", remark(h1) == "OK", remark(h1))
    held = []; opn(h2, "y"); p.route("**/patch", lambda r: held.append(r)); p.fill(ta, "first"); p.evaluate("()=>document.activeElement.blur()"); W(p, 500)
    p.click(ta); p.keyboard.press("End"); p.keyboard.type(" more"); held[0].continue_(); W(p, 2500); [r.continue_() for r in held[1:]]; p.unroute("**/patch"); W(p, 2000); blur()
    ok("R1: typing on while your own save is still running is not a conflict", remark(h2) == "first more", remark(h2))
    tank = lambda n: sql("select coalesce(tank,'') from batches where batch_no='%s'" % n)
    opn(h3, "y"); tanks = p.evaluate("()=>list('tanks')"); sel = "#ebView select[onchange*=\"'tank'\"]"
    call("POST", "/api/bmr/batch/%s/patch" % h3, {"fields": {"tank": tanks[0]}}); p.evaluate("async()=>{await loadState()}"); p.select_option(sel, tanks[1]); W(p, 2200)
    ok("R2: the tank is compared with what was on screen, not with polled data", tank(h3) == tanks[0], (tank(h3), tanks))
    ok("R2: the page then shows the stored tank", p.input_value(sel) == tanks[0], p.input_value(sel))
    opn(h4, "y"); once("**/patch", False); p.fill(ta, "STALE"); blur(); p.unroute("**/patch"); other(h4, "current")
    p.evaluate("async()=>{await loadState();e2Draw()}"); W(p); p.locator("#e2Drafts button", has_text="Retry").first.click(); W(p, 2500)
    ok("R7: after a refused retry the box shows the stored value", p.input_value(ta) == "current", p.input_value(ta))
    i = p.evaluate("()=>E2.md.steps.findIndex(s=>!s.ins&&!['none','date','time'].includes(s.timing||'range'))")
    call("POST", "/api/bmr/batch/%s/entry" % h4, {"op": "stepTime", "index": i, "key": "from", "value": "2026-12-22T01:00"})
    call("POST", "/api/bmr/batch/%s/entry" % h4, {"op": "stepTime", "index": i, "key": "from", "value": "2026-12-22T02:00", "reason": "first fix", "secret": "482715"}); opn(h4, "1")
    lab = p.evaluate("i=>{const z=f1Items(i).find(q=>q.time==='from');f1Correct(i,z.id);return z.label}", i); W(p, 800)
    p.select_option("#ak_fld", lab); p.fill("#ak_val", "22/12/2026 03:00"); p.fill("#ak_reason", "typing mistake"); p.fill("#ak_password", "482715"); p.click("#akOk"); W(p, 2500)
    got = p.evaluate("i=>E2.d.extra.steps[i].from", i)
    ok("R4: a step time typed as DD/MM/YYYY HH:MM can be corrected", got == "2026-12-22T03:00", (got, msgs[-1:]))

    print("--- R-501 source lines and the screen (the request body is inspected, nothing is stored)")
    bodies = []
    p.route("**/patch", lambda r: (bodies.append(r.request.post_data_json), r.abort()))
    opn(h4, "y")
    p.evaluate("()=>{e2b().sources=[{src:'S1',kg:4500}];e2SrcAdd();e2Src(1,'src','S2');e2Src(1,'kg','10')}"); W(p, 1500)
    ok("R3: after adding a line the lines then shown are what the save is based on", bodies and [{"src": "S1", "kg": 4500}] in bodies[-1]["base"]["sources"], bodies[-1:])
    p.evaluate("()=>e2dPut(E2.no,[])"); p.reload(); W(p, 2500); del bodies[:]
    p.evaluate("async()=>{await loadState()}"); p.evaluate("n=>{DB.batches.find(x=>x.no===n).sources=[{src:'S1',kg:1000}]}", h4)
    p.evaluate("async n=>{const l=loadState;loadState=async()=>{};await e2Open(n,'y');loadState=l}", h4); W(p, 1500)
    p.evaluate("n=>{DB.batches.find(x=>x.no===n).sources=[{src:'S1',kg:1000}];e2Draw();DB.batches.find(x=>x.no===n).sources=[{src:'S1',kg:4500}];e2Src(0,'kg','900')}", h4); W(p, 1500)
    ok("R3: an edit on a screen that is out of date is based on what was on screen", bodies and bodies[-1]["base"]["sources"][0] == [{"src": "S1", "kg": 1000}], bodies[-1:])
    p.unroute("**/patch"); msgs.clear()

    ok("no script errors", not errs, errs[:3])
    br.close()
with sync_playwright() as pw_: run(pw_)
print("\n%d checks, %d failed" % (N[0], F[0])); sys.exit(1 if F[0] else 0)

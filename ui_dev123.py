# Browser test for Development Tasks 1-3 (BMR start/edit page, BMR versions, async save + calendar icon).
# Needs the app on http://127.0.0.1:5055 with a FRESH throw-away database (see runsrv.sh), then: python3 ui_dev123.py
import os, subprocess

def _nullwf(no):
    """Make a batch look like one that existed before the reactor-only workflow (its workflow is empty), the way an upgraded database holds it."""
    subprocess.run(["psql", "-h", os.environ.get("PGHOST", "127.0.0.1"), "-p", "5433", "-U", "pgtest", "-d", os.environ.get("PGDB", "cfui"), "-qc", "UPDATE batches SET workflow=NULL WHERE batch_no='%s'" % no], capture_output=True, text=True)
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:5055/"
N = [0]; F = [0]; DLG = []; errs = []


def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1)
    print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:400]) if (info != "" and not c) else ""), flush=True)


def api(p, m, u, body=None):
    return p.evaluate("([m,u,b])=>api(m,u,b)", [m, u, body])


def wait(p, ms=1200):
    p.wait_for_timeout(ms)


def proc(p, name):
    p.click("#nav button[data-page=batch]"); wait(p, 600)
    if p.evaluate("E2.view"):
        p.evaluate("e2Back()"); wait(p, 300)
    p.click("#procTabs button:has-text('%s')" % name); wait(p, 600)


def new_form(p):
    modal_state = "() => [...document.querySelectorAll('.modalbg')].map(m => ({id:m.id,cls:m.className,display:getComputedStyle(m).display,visible:!!m.getClientRects().length,text:(m.innerText||'').slice(0,160)}))"
    print("MODALS BEFORE NEW BATCH", p.evaluate(modal_state), flush=True)
    try:
        p.wait_for_function("() => [...document.querySelectorAll('.modalbg')].every(m => !m.getClientRects().length)", timeout=15000)
    except Exception:
        print("MODAL WAIT DIAGNOSTIC", {
            "modals": p.evaluate(modal_state),
            "user": p.evaluate("() => typeof ME==='undefined'||!ME ? null : {id:ME.id,role:ME.role,mustChange:ME.mustChange,mpinSet:ME.mpinSet}"),
            "loginGate": p.evaluate("() => ({display:getComputedStyle(document.querySelector('#loginGate')).display,error:document.querySelector('#loginError')?.textContent})"),
            "modalBody": p.locator("#modalBody").inner_text() if p.locator("#modalBody").count() else "",
            "askBody": p.locator("#askBody").inner_text() if p.locator("#askBody").count() else "",
        }, flush=True)
        raise
    p.click("#ebList button:has-text('New Batch')"); wait(p, 1000)


def fill_start(p, reactor=0):
    p.locator(".f1rx").nth(reactor).click(); wait(p, 800)
    for i in range(p.locator(".f1ck input").count()):
        p.locator(".f1ck input").nth(i).check(); wait(p, 150)


def tab(p, t):
    p.evaluate("t=>{E2.tab=t;e2Draw()}", t); wait(p, 700)


def bmr(p, no):
    return api(p, "GET", "/api/bmr/batch/" + no)


BOXES = "#ebView input[name^=eq_], #ebView .e2chk"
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
    if p.locator("#mpOld").count() and p.locator("#mpOld").is_visible():
        p.fill("#mpOld", "admin1239x"); p.fill("#mpNew", "482715"); p.fill("#mpNew2", "482715"); p.click("#modalBody button.btn")
        p.wait_for_function("() => !document.querySelector('#mpOld') || !document.querySelector('#mpOld').getClientRects().length", timeout=10000)
        p.wait_for_function("() => [...document.querySelectorAll('.modalbg')].every(m => !m.getClientRects().length)", timeout=15000)
        wait(p, 800)

    print("--- Task 1: create / edit / view / resume")
    batches = {}
    for name in ("Esterification", "Isomerisation", "Saponification", "Dehydrogenation"):
        proc(p, name); new_form(p)
        t = p.inner_text("#ebView")
        ok(name + " create: reactor selection and instructions shown", "Reactor selection" in t and "Basic instruction" in t)
        ok(name + " create: no tank / equipment selection", p.locator(BOXES).count() == 0)
        fill_start(p); p.click("#e2StartBtn"); wait(p, 3000)
        no = p.evaluate("E2.no"); batches[name] = no
        ok(name + " create: batch starts with reactor only", bool(no), DLG[-3:])
        if not no:
            continue
        tab(p, "1")
        ok(name + " edit: no tank / equipment selection", p.locator(BOXES).count() == 0)
        ok(name + " edit: reactor and instructions still shown", "Reactor selection" in p.inner_text("#ebView") and "Basic instruction" in p.inner_text("#ebView"))

    no = batches["Isomerisation"]
    proc(p, "Isomerisation")
    p.evaluate("n=>e2Open(n,'1')", no); wait(p, 1500)
    html = p.evaluate("async n=>ebPrintHtml(await api('GET','/api/bmr/batch/'+n),DB.batches.find(x=>x.no===n))", no)
    eq = html.split("Manufacturing operations")[0]
    ok("print: new batch lists the reactor and no empty tank / filter rows", "Reactor" in eq and "Tank" not in eq and "Sparkler" not in eq, eq)

    # a batch from the old workflow, with tank and filter recorded
    before = bmr(p, no)["extra"]["equipment"]
    _nullwf(no)      # an older batch has no workflow identifier; the server only lets it fill equipment it never had
    api(p, "POST", "/api/bmr/batch/" + no + "/entry", {"op": "equipment", "selected": dict(before, **{"Tank": ["T-539"], "Sparkler Filter": ["SF-301F"]})})
    p.evaluate("n=>e2Open(n,'1')", no); wait(p, 1500)
    ok("history: recorded tank and filter still visible", "T-539" in p.locator("#e2EqHist").inner_text() and "SF-301F" in p.locator("#e2EqHist").inner_text())
    ok("history: they are read-only", p.locator("#e2EqHist input, #e2EqHist button").count() == 0)
    r = api(p, "POST", "/api/bmr/batch/" + no + "/entry", {"op": "equipment", "selected": {"Reactor": before["Reactor"]}})
    ok("history: a reactor-only save does not erase them", r["extra"]["equipment"].get("Tank") == ["T-539"] and r["extra"]["equipment"].get("Sparkler Filter") == ["SF-301F"], r["extra"]["equipment"])
    html = p.evaluate("async n=>ebPrintHtml(await api('GET','/api/bmr/batch/'+n),DB.batches.find(x=>x.no===n))", no)
    ok("history: recorded tank still printed", "T-539" in html.split("Manufacturing operations")[0])
    ok("tank kept where needed: receiving tank field on the yield tab", (tab(p, "y") or True) and "Receiving tank" in p.inner_text("#ebView"))

    # resume: hold the batch, resume it, then reopen it after a page reload
    no2 = batches["Saponification"]
    act = "/api/batches/" + no2.replace("/", "%2F") + "/action"
    api(p, "POST", act, {"action": "hold", "reason": "test hold"})
    api(p, "POST", act, {"action": "resume"})
    p.reload(); wait(p, 2500)
    proc(p, "Saponification")
    p.evaluate("n=>e2Open(n,'1')", no2); wait(p, 1500)
    ok("resume: held and resumed batch is Running again", p.evaluate("e2b().status") == "Running")
    ok("resume: reopened with no tank / equipment selection", p.locator(BOXES).count() == 0 and "Reactor selection" in p.inner_text("#ebView"))
    # view (read-only rendering used for closed batches)
    p.evaluate("()=>{e2b().status='Cancelled';e2Draw()}"); wait(p, 600)
    ok("view: closed batch shows no tank / equipment selection", p.locator(BOXES).count() == 0 and "closed" in p.inner_text("#ebView .ebmeta"))

    print("--- Task 2: versions")
    p.reload(); wait(p, 2500)
    proc(p, "Isomerisation"); new_form(p); p.evaluate("e2Back()"); wait(p, 400)
    old_master = api(p, "GET", "/api/bmr/masters")["masters"]["Isomerisation"]
    old_versions = api(p, "GET", "/api/bmr/versions?process=Isomerisation")["versions"]

    def save_version(note):
        d = api(p, "GET", "/api/bmr/masters")["masters"]["Isomerisation"]["data"]
        d["header"]["notes"] = note
        return api(p, "POST", "/api/bmr/master", {"process": "Isomerisation", "data": d, "reason": note, "secret": "482715"})["version"]

    v1 = save_version("Approved instruction A")
    new_form(p)
    ok("new batch uses the latest version without reloading the page", "Approved instruction A" in p.inner_text("#ebView"))
    fill_start(p, 1)
    v2 = save_version("Approved instruction B")
    count = len(api(p, "GET", "/api/state")["batches"])
    DLG.clear(); p.click("#e2StartBtn"); wait(p, 2500)
    ok("a version saved while the start page is open is shown before starting", any("newer approved version" in x for x in DLG) and "Approved instruction B" in p.inner_text("#ebView"), DLG)
    ok("and no batch was started on the superseded version", len(api(p, "GET", "/api/state")["batches"]) == count)
    fill_start(p, 1); p.click("#e2StartBtn"); wait(p, 3000)
    nb = p.evaluate("E2.no")
    ok("batch started after review is bound to the latest version", nb and bmr(p, nb)["master"]["version"] == v2)
    ok("existing batch keeps its original version", bmr(p, no)["master"]["id"] == old_master["id"])
    allv = api(p, "GET", "/api/bmr/versions?process=Isomerisation")["versions"]
    ok("every historical version is preserved", {x["id"] for x in old_versions} <= {x["id"] for x in allv} and len(allv) == len(old_versions) + 2)
    p.evaluate("showPage('bmrmaster')"); wait(p, 2000)
    p.locator("#bmrBody select").first.select_option("Isomerisation"); wait(p, 700)
    p.click("#bmrBody button:has-text('Version history')"); wait(p, 900)
    vis = p.locator("#modalBody tbody tr:visible")
    ok("version history: only the latest version in normal selection", vis.count() == 1 and str(v2) in vis.first.inner_text() and "Current" in vis.first.inner_text())
    ok("version history: it is the first row", p.locator("#modalBody tbody tr").first.locator("td").first.inner_text().startswith(str(v2)))
    p.click("#bmOldVers summary"); wait(p, 300)
    ok("version history: older versions available under Historical versions", p.locator("#modalBody tbody tr:visible").count() == len(allv))
    p.evaluate("closeModal(true)")

    print("--- Task 3A: saving")
    proc(p, "Isomerisation")
    p.evaluate("n=>e2Open(n,'2')", nb); wait(p, 1500)
    p.evaluate("window.__noReload=1")
    frm = p.locator("#e2f0").locator("xpath=..").locator(".dttxt")
    frm.fill("16/12/2026 08:15"); wait(p, 1500)
    ok("typed date/time is saved", bmr(p, nb)["extra"]["steps"]["0"].get("from") == "2026-12-16T08:15")
    ok("no full page reload on save", p.evaluate("window.__noReload") == 1)
    ok("success feedback is shown", p.locator("#e2Toast").count() == 1 and "Saved" in p.locator("#e2Toast").inner_text())
    DLG.clear()
    p.locator("#ebView button[onclick=\"setNow('e2t0')\"]").click(); wait(p, 2500)
    sx = bmr(p, nb)["extra"]
    ok("the Now button saves the time", sx["steps"]["0"].get("to"), (sx, DLG))

    op_key = p.evaluate("E2.md.stepSigns[0].key")
    api(p, "POST", "/api/bmr/batch/" + nb + "/sign", {"target": "step:0:" + op_key, "secret": "482715"})
    sig = bmr(p, nb)["extra"]["steps"]["0"][op_key]
    p.evaluate("n=>e2Open(n,'3')", nb); wait(p, 1500)
    p.fill("#rdT2", "141")
    p.evaluate("async()=>{await e2Post('entry',{op:'stepTime',index:7,key:'from',value:'2026-12-16T09:00'})}"); wait(p, 700)
    ok("a half-typed reading survives another entry being saved", p.input_value("#rdT2") == "141")
    p.fill("#rdP22", "540")
    nread = len([x for x in api(p, "GET", "/api/state")["batches"] if x["no"] == nb][0].get("readings") or [])
    p.evaluate("async()=>{await Promise.all([e2Reading(),e2Reading()])}"); wait(p, 1500)
    rows = p.evaluate("(e2b().readings||[]).length")
    ok("double submit of a reading stores one reading", rows == nread + 1, (nread, rows))
    ok("reading boxes are cleared after a successful save", p.input_value("#rdT2") == "")
    n0 = len(bmr(p, nb)["extra"].get("logs", {}).get("t3", []))
    p.evaluate("""async()=>{const b={op:'logAdd',table:'t3',values:['dup-test']};await Promise.all([e2Post('entry',b),e2Post('entry',b)])}"""); wait(p, 800)
    ok("double submit of a log row stores one row", len(bmr(p, nb)["extra"]["logs"]["t3"]) == n0 + 1)
    r = p.evaluate("async()=>await Promise.all([e2Patch({fields:{initialLevel:10}}),e2Patch({fields:{finalLevel:40}}),e2Patch({fields:{remarks:'quick'}})])")
    b_ = [x for x in api(p, "GET", "/api/state")["batches"] if x["no"] == nb][0]
    ok("three quick saves are all stored, in order", r == [True, True, True] and b_["initialLevel"] == 10 and b_["finalLevel"] == 40 and b_["remarks"] == "quick", r)
    ok("existing signature unchanged by later saves", bmr(p, nb)["extra"]["steps"]["0"][op_key] == sig)
    audit = str(api(p, "GET", "/api/audit"))
    ok("audit trail has the entries and the signature", "BMR ENTRY" in audit and "BMR SIGN" in audit, audit[:300])

    tab(p, "y")
    box = "#ebView textarea"
    p.route("**/patch", lambda route: route.abort())
    DLG.clear()
    p.fill(box, "must not be lost"); p.locator(box).dispatch_event("change"); wait(p, 1800)
    ok("failed save: clear message", any("Cannot reach the server" in x for x in DLG) and "Not saved" in p.inner_text("#e2Saved"), DLG)
    ok("failed save: typed text is still in the box", p.input_value(box) == "must not be lost")
    ok("failed save: the box is marked as not saved", p.locator(box).get_attribute("title") == "Not saved yet")
    p.unroute("**/patch")
    p.locator(box).dispatch_event("change"); wait(p, 1800)
    b_ = [x for x in api(p, "GET", "/api/state")["batches"] if x["no"] == nb][0]
    ok("failed save: retry stores it and clears the mark", b_["remarks"] == "must not be lost" and p.locator(box).get_attribute("title") != "Not saved yet")

    proc(p, "Isomerisation"); new_form(p); fill_start(p, 2)
    count = len(api(p, "GET", "/api/state")["batches"])
    p.evaluate("async()=>{await Promise.all([e2Start(),e2Start()])}"); wait(p, 3000)
    ok("double submit of Start batch creates one batch", len(api(p, "GET", "/api/state")["batches"]) == count + 1)

    print("--- Task 3B: calendar icon")
    p.evaluate("n=>e2Open(n,'2')", nb); wait(p, 1500)
    res = p.evaluate("""async()=>{for(let i=1;i<20000;i++)clearInterval(i);   // no help from the 400 ms timer
      e2Draw();await Promise.resolve();await Promise.resolve();
      const all=[...document.querySelectorAll('#ebView input[type=datetime-local]')];
      return{n:all.length,native:all.filter(i=>getComputedStyle(i).opacity!=='0').length,
        icons:all.map(i=>[...i.parentNode.querySelectorAll('button')].filter(b=>b.textContent==='📅').length)}}""")
    ok("date boxes are converted before first paint (no native calendar icon)", res["n"] > 0 and res["native"] == 0, res)
    ok("exactly one calendar button per date box", all(x == 1 for x in res["icons"]), res)
    opened = p.evaluate("""()=>{let c=0;const r=document.querySelector('#e2f0');r.showPicker=()=>{c++};r.parentNode.querySelector('button').click();return c}""")
    ok("the calendar button still opens the date picker", opened == 1)

    ok("no JavaScript errors", not errs, errs[:5])
    print("TOTAL %d FAILED %d" % (N[0], F[0]))

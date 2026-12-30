import sys, time
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:5055/"; errs = []; N = [0]; F = [0]; DLG = []
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1)
    print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
def mk(ctx):
    p = ctx.new_page(); p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept())); return p
def login(p, u, pw, newpw=None, mpin="482715"):
    p.goto(URL); p.fill("#loginUser", u); p.fill("#loginPass", pw); p.click("#loginGate button.btn"); p.wait_for_timeout(900)
    if p.locator("#cpOld").count() and p.locator("#cpOld").is_visible():
        p.fill("#cpOld", pw); p.fill("#cpNew", newpw); p.fill("#cpNew2", newpw); p.click("#modalBody button.btn"); p.wait_for_timeout(1300)
        p.wait_for_function("() => document.querySelector('#loginGate').style.display !== 'none' && document.querySelector('#loginError').textContent.includes('Please sign in again')")
        p.fill("#loginUser", u); p.fill("#loginPass", newpw); p.click("#loginGate button.btn")
        p.wait_for_function("() => typeof ME !== 'undefined' && ME && ME.mustChange === false && document.querySelector('#loginGate').style.display === 'none'")
        p.wait_for_timeout(1200)
    if p.locator("#mpOld").count() and p.locator("#mpOld").is_visible():
        p.fill("#mpOld", newpw or pw); p.fill("#mpNew", mpin); p.fill("#mpNew2", mpin); p.click("#modalBody button.btn"); p.wait_for_timeout(900)
def nav(p, page): p.click("#nav button[data-page=%s]" % page); p.wait_for_timeout(900)
def api(p, m, u, body=None): return p.evaluate("([m,u,b])=>api(m,u,b)", [m, u, body])
def sign(p, mpin="482715", who=None):
    p.wait_for_selector("#askModal:not(.hidden)")
    if who: p.select_option("#ak_signer", who)
    p.fill("#ak_password", mpin); p.click("#akOk"); p.wait_for_timeout(1000)
def tab(p, n):
    if p.locator("#ebView .ebtabs button:has-text('Yield and batch action')").count():
        if n == 3: p.locator("#ebView .ebtabs button").nth(1).click()
        elif n in (2, 4, 5): p.locator("#ebView .ebtabs button:has-text('Yield and batch action')").first.click()
        else: p.locator("#ebView .ebtabs button").nth(0).click()
    else: p.click("#ebView .ebtabs button:has-text('%s.')" % n)
    p.wait_for_timeout(500)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    ctx = b.new_context(viewport={"width": 1400, "height": 1000})
    ad = mk(ctx); login(ad, "admin", "admin123", "admin1239x")
    for uid, role in (("qa1", "qa"), ("mgr1", "manager")):
        api(ad, "POST", "/api/users", {"id": uid, "password": "Passw0rd1", "role": role, "name": uid.upper()})
    op = mk(ctx); login(op, "operator", "operator123", "operator1239x")
    sv = mk(ctx); login(sv, "supervisor", "super123", "super1239x", "725194")
    qa = mk(ctx); login(qa, "qa1", "Passw0rd1", "Passw0rd19x", "640283")
    mg = mk(ctx); login(mg, "mgr1", "Passw0rd1", "Passw0rd19x", "815926")
    nav(op, "batch")
    ok("Batch/BMR shows the list and a New Batch button, no old form", op.locator("#ebList button:has-text('New Batch')").is_visible() and not op.locator("#batchForm").is_visible())
    op.click("#procTabs button:has-text('Isomerisation')"); op.wait_for_timeout(600)
    op.click("#ebList button:has-text('New Batch')"); op.wait_for_timeout(800)
    ok("new batch opens the e-BMR header with BMR number", "BMR/CAM/20" in op.inner_text("#ebView .ebhead") and "given at Start Batch" in op.inner_text("#ebView .ebhead"), op.inner_text("#ebView .ebhead")[:200])
    ok("later tabs visible but locked before start", op.locator("#ebView .ebtabs button").count() == 6 and op.locator("#ebView .ebtabs button:disabled").count() == 5)
    ok("Start Batch disabled before checklist", op.locator("#e2StartBtn").is_disabled())
    op.screenshot(path="/tmp/c2_tab1.png")
    op.click(".f1rx:has-text('R-301F')"); op.wait_for_timeout(300)
    for i in range(4): op.locator(".f1ck input").nth(i).check(); op.wait_for_timeout(200)
    ok("Start enabled after reactor + checklist", op.locator("#e2StartBtn").is_enabled())
    op.click("#e2StartBtn"); op.wait_for_timeout(2500)
    hd = op.inner_text("#ebView .ebhead")
    ok("batch started: number CMN/II in header, tab 3 opens", "CMN/II/" in hd and "Running" in hd, hd[:300])
    no = op.locator(".ebmeta b").first.inner_text()
    ok("tab 3 shows steps", op.locator("table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").count() == 6, op.locator("table.f1t tbody tr").count())
    ok("sample step has Send Sample to QC button", op.locator("#ebView button:has-text('Send Sample to QC')").count() >= 1, op.locator("#ebView button:has-text('Send Sample to QC')").count())
    # step 3 field auto-save (index 2 qty)
    f = op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(2).locator("input[type=number]").first
    f.fill("11000"); f.dispatch_event("change"); op.wait_for_timeout(900)
    ok("step value saved automatically (Saved flash)", "Saved" in op.inner_text("#e2Saved"), op.inner_text("#e2Saved"))
    ok("step value persisted after reload", api(op, "GET", "/api/bmr/batch/" + no)["extra"]["steps"]["2"]["vals"]["q1"] == 11000)
    # out of range
    f.fill("9000"); f.dispatch_event("change"); op.wait_for_timeout(900)
    ok("out-of-range entry shows red mark", op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(2).locator(".red").count() >= 1)
    f.fill("11000"); f.dispatch_event("change"); op.wait_for_timeout(700)
    # steps are signed in order and step 3 needs its A.R. number
    op.evaluate("e2Ar(E2.md.steps[2].fields.find(f=>f.link).link,'INP/1226/009')"); op.wait_for_timeout(900)
    for k_ in (0, 1):
        op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(k_).locator("td.f1s >> nth=0 >> button").click(); sign(op); op.wait_for_timeout(500)
    # sign step 3 as operator
    op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(2).locator("td.f1s >> nth=0 >> button").click(); sign(op)
    ok("operator signed step", "operator" in op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(2).inner_text().lower() and "Sign (Operator)" not in op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(2).inner_text())
    # sign supervisor slot at operator's screen using supervisor MPIN via dropdown
    op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(2).locator("td.f1s >> nth=1 >> button").click(); sign(op, "725194", "supervisor")
    ok("supervisor signed at operator's screen via dropdown, shown as entered by operator", "supervisor" in op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(2).inner_text() and "entered by operator" in op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(2).inner_text(), op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(2).inner_text()[:300])
    # cancelling the correction changes nothing and does not ask a second time
    _old = f.input_value(); f.fill("11400"); f.blur(); op.wait_for_selector("#askModal:not(.hidden) #ak_reason"); op.wait_for_timeout(500)
    op.locator("#askModal button:has-text('Cancel')").click(); op.wait_for_timeout(1200)
    ok("cancelled correction keeps the old value and closes the dialog", f.input_value() == _old and not op.locator("#askModal").is_visible(), (f.input_value(), _old))
    # changing a signed value requires reason+MPIN
    f.fill("11500"); f.blur(); op.wait_for_selector("#ak_reason"); op.wait_for_timeout(700)  # one change event: a second one reopens the dialog and clears the reason
    op.fill("#ak_reason", "typing error"); sign(op)
    # the same signature covers the BOM quantity this value fills: no second dialog
    op.wait_for_timeout(1500)
    _st = api(op, "GET", "/api/state"); _bt = [x for x in _st["batches"] if x["no"] == no][0]
    ok("one signature also updates the BOM quantity", not op.locator("#askModal").is_visible() and "11500" in str(_bt.get("inp") or _bt), str(_bt.get("inp"))[:200])
    op.wait_for_timeout(2000); _h = api(op, "GET", "/api/bmr/batch/" + no)["extra"]["steps"]["2"].get("hist") or []
    _x = api(op, "GET", "/api/bmr/batch/" + no)["extra"]; ok("signed value change creates numbered correction", len(_x.get("corrections") or []) >= 1, str(_x.get("corrections")))
    # send sample from step 2
    op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(1).locator("button:has-text('Send Sample to QC')").click(); op.wait_for_timeout(1500)
    ok("sample sent from the step is listed in the step", len(api(op, "GET", "/api/state")["samples"]) >= 1 and "No sample sent" not in op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(1).inner_text(), op.locator("#ebView table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").nth(1).inner_text()[:200])
    # tab 4 readings
    op.click("#ebView .ebtabs button:has-text('3. Reaction')"); op.wait_for_timeout(600)
    op.fill("#rdT2", "141"); op.fill("#rdP22", "540"); op.click("#ebView button:has-text('Add reading')"); op.wait_for_timeout(1200)
    ok("reading added in Table 04 inside the e-BMR", "141" in op.inner_text("#ebView"), "")
    op.locator("#ebView tr:has-text('141') button[title=Correct]").first.click(); op.wait_for_timeout(700)
    op.fill("#ak_val", "142"); op.fill("#ak_reason", "thermometer misread"); op.fill("#ak_password", "482715"); op.click("#akOk"); op.wait_for_timeout(1800)
    op.locator("#ebView .f1cw > .f1pen").last.click(); op.wait_for_timeout(300)
    _tx = op.inner_text("#ebView")
    ok("reading correction: new value current, old struck through, footnote with reason", "142" in _tx and "thermometer misread" in _tx and op.locator("#ebView .f1old").count() >= 1, _tx[-400:])
    _r = op.evaluate("""async()=>{try{await api('POST','/api/bmr/batch/'+encodeURIComponent(E2.no)+'/entry',{op:'logAdd',table:'t3',values:['TiO2','10','kg','x']});const d=await api('POST','/api/bmr/batch/'+encodeURIComponent(E2.no)+'/entry',{op:'logCorrect',table:'t3',index:0,col:1,value:'12',reason:'typing error',secret:'482715'});const c=d.extra.corrections.filter(z=>z.table==='t3');return c.length+':'+d.extra.logs.t3[0].values[1]+':'+c[0].old}catch(e){return 'ERR '+e.message}}""")
    ok("log table cell correction stored (old value kept in footnote)", _r == "1:12:10", _r)
    op.locator("#ebView .f1cc").last.scroll_into_view_if_needed(); op.screenshot(path="/tmp/shots/tblcorr.png")
    ok("Table shown in the e-BMR", op.locator("#ebView table").count() >= 1)
    # tab 2 BOM signing
    tab(op, 2)
    _bt = op.locator("#ebView tbody tr").first.locator("td.f1s >> nth=0 >> button")
    if _bt.count(): _bt.click(); sign(op)
    # tab 5
    tab(op, 5)
    ok("final sign-off lists QA + Production Manager only", "Reviewed By (Quality Assurance)" in op.inner_text("#ebView") and "Production Manager final sign-off" in op.inner_text("#ebView") and "Checked By (Production" not in op.inner_text("#ebView"))
    # tank levels are entered in the transfer step's own box
    for _i in range(op.locator("#ebView .ebtabs button").count()):
        op.locator("#ebView .ebtabs button").nth(_i).click(); op.wait_for_timeout(600)
        if op.locator("#ebView .e2transfer").count(): break
    for _n, _v in ((0, "10"), (1, "40")):
        op.locator("#ebView .e2transfer input").nth(_n).fill(_v); op.locator("#ebView .e2transfer input").nth(_n).blur(); op.wait_for_timeout(1100)
    bt = [x for x in api(op, "GET", "/api/state")["batches"] if x["no"] == no][0]
    ok("tank levels saved to the batch (auto-save)", bt["initialLevel"] == 10 and bt["finalLevel"] == 40, (bt["initialLevel"], bt["finalLevel"]))
    # QA + manager sign on their own screens
    mg.goto(URL); mg.wait_for_timeout(900); nav(mg, "batch"); mg.click("#procTabs button:has-text('Isomerisation')"); mg.wait_for_timeout(600); mg.locator("#ebList button:has-text('Open e-BMR')").first.click(); mg.wait_for_timeout(1500); tab(mg, 5)
    mg.locator("#ebView button:has-text('e-Sign (Production Manager)')").click(); sign(mg, "815926")
    ok("Production Manager signs final", "MGR1" in mg.inner_text("#ebView") or "mgr1" in mg.inner_text("#ebView").lower())
    qa.goto(URL); qa.wait_for_timeout(900); 
    api(qa, "POST", "/api/mpin/set", {"oldMpin": "640283", "mpin": "640283"}) if False else None
    nav(qa, "batch"); qa.click("#procTabs button:has-text('Isomerisation')"); qa.wait_for_timeout(600); qa.locator("#ebList button:has-text('Open e-BMR')").first.click(); qa.wait_for_timeout(1500)
    tab(qa, 5)
    qa.locator("#ebView button:has-text('e-Sign (QA)')").click(); sign(qa, "640283")
    ok("QA signs the final slot", "QA1" in qa.inner_text("#ebView") or "qa1" in qa.inner_text("#ebView").lower())
    tab(op, 5)
    _ph = op.evaluate("(async()=>{const d=await api('GET','/api/bmr/batch/'+E2.no);return ebPrintHtml(d,DB.batches.find(x=>x.no===E2.no))})()"); ok("printed BMR has equipment, operations table, BOM, yield", all(x in _ph for x in ("BMR instruction", "Date &amp; time", "Bill of materials", "Equipment")) and "Yield" in _ph, _ph[:200])
    op.screenshot(path="/tmp/c2_full.png", full_page=True)
    ok("no JS errors", not errs, errs)
    print("TOTAL %d FAILED %d" % (N[0], F[0]))

import os, sys, subprocess, json
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:5055/"; errs = []; N = [0]; F = [0]; DLG = []; REQ = []
def ok(t, c, info=""):
    N[0] += 1
    if not c: F[0] += 1
    print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
def mk(ctx):
    p = ctx.new_page(); p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept())); p.on("request", lambda r: REQ.append(r.url)); return p
def login(p, u, pw, newpw=None):
    p.goto(URL); p.fill("#loginUser", u); p.fill("#loginPass", pw); p.click("#loginGate button.btn"); p.wait_for_timeout(900)
    if p.locator("#cpOld").count() and p.locator("#cpOld").is_visible():
        p.fill("#cpOld", pw); p.fill("#cpNew", newpw); p.fill("#cpNew2", newpw); p.click("#modalBody button.btn"); p.wait_for_timeout(700)
        p.wait_for_function("() => document.querySelector('#loginGate').style.display !== 'none' && document.querySelector('#loginError').textContent.includes('Please sign in again')")
        p.fill("#loginUser", u); p.fill("#loginPass", newpw); p.click("#loginGate button.btn")
        p.wait_for_function("() => typeof ME !== 'undefined' && ME && ME.mustChange === false && document.querySelector('#loginGate').style.display === 'none'")
        p.wait_for_timeout(1200)
    p.wait_for_timeout(900)
    if p.locator("#mpOld").count() and p.locator("#mpOld").is_visible():
        p.fill("#mpOld", (newpw if (newpw and u!="x") else pw)); p.fill("#mpNew","482715"); p.fill("#mpNew2","482715"); p.click("#modalBody button.btn"); p.wait_for_timeout(600)
def nav(p, page): p.click("#nav button[data-page=%s]" % page); p.wait_for_timeout(900)
def navs(p): return [b.inner_text().strip()[1:] for b in p.locator("#nav button").all() if b.is_visible()]
def api(p, m, u, body=None): return p.evaluate("([m,u,b])=>api(m,u,b)", [m, u, body])
def pdf_text(p, path):
    p.evaluate("window.print=()=>{}"); p.emulate_media(media="print"); p.pdf(path=path, format="A4"); p.emulate_media(media="screen")
    return subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True).stdout
def tabs(p, sel): return [b.inner_text().strip() for b in p.locator(sel + " button").all() if b.is_visible()]
now = datetime.now()
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    ctx = b.new_context(viewport={"width": 1400, "height": 1000}, accept_downloads=True)
    g = mk(ctx); g.goto(URL); g.wait_for_timeout(700)
    ok("sign-in page shows the logo", g.evaluate("document.querySelector('#loginGate img').complete && document.querySelector('#loginGate img').naturalWidth>100"))
    ad = mk(ctx); login(ad, "admin", "admin123", "admin1239x")
    ok("sidebar shows the logo", ad.evaluate("(()=>{const i=document.querySelector('aside img');return !!i&&i.complete&&i.naturalWidth>100&&i.offsetWidth>0})()"))
    n = navs(ad); ok("admin menu: one Suggestions and one Overtime item, old items gone", "Suggestions" in n and "Overtime" in n and not {"My Suggestions", "My Overtime", "Overtime Management", "Overtime Reports"} & set(n), n)
    # seed
    for k, v in (("plant", "Plant 1"), ("department", "Production"), ("designation", "Operator")): api(ad, "POST", "/api/org", {"kind": k, "name": v})
    for uid, role in (("opr", "operator"), ("mgr", "manager"), ("qcu", "qc"), ("opiso", "operator")):
        api(ad, "POST", "/api/users", {"id": uid, "password": "Passw0rd1", "role": role, "name": uid.upper() + " Name", "empNo": uid.upper(), "department": "Production", "designation": "Operator", "plant": "Plant 1"})
    api(ad, "POST", "/api/users/mgr/departments", {"departments": ["Production"]}); api(ad, "POST", "/api/users/opiso/processes", {"processes": ["Isomerisation"]})
    # column through the admin UI
    nav(ad, "settings"); ad.wait_for_timeout(800); ad.click("#mdHome button:has-text('Column & Flaker')"); ad.wait_for_timeout(1500)
    ad.locator("#areaAdminBox").get_by_role("button", name="Add column").click(); ad.wait_for_timeout(500)
    ok("new column form is pre-filled with the 10 standard parameters and Table 01 components", ad.locator("#cePars .prow").count() == 10 and ad.locator(".cerow").count() == 8 and ad.input_value("#ceFmt") == "PRII037-F03-01" and ad.input_value("#ceInt") == "60")
    ok("signature block names default empty", all(v == "" for v in ad.eval_on_selector_all(".sgn", "e=>e.map(x=>x.value)")))
    ad.fill("#ceName", "503C1"); ad.fill("#ceProd", "Pure Iso Bornyl Acetate"); ad.fill("#cePre", "PIBA/P")
    ad.locator("#cePars .prow").nth(4).locator(".pmin").fill("100"); ad.locator("#cePars .prow").nth(4).locator(".pmax").fill("110")
    ad.locator(".sgn").nth(0).fill("MR. RAHUL SHINDE"); ad.locator(".sgd").nth(0).fill("PR - SR. OFFICER")
    ad.get_by_role("button", name="Save column").click(); ad.wait_for_timeout(900)
    ok("column saved and listed with prefix", "PIBA/P" in ad.inner_text("#areaAdminBox") and "503C1" in ad.inner_text("#areaAdminBox"))
    api(ad, "POST", "/api/area/grades", {"name": "FG-1", "suffix": "S", "kgBag": 25}); api(ad, "POST", "/api/area/grades", {"name": "FG-2", "suffix": "S", "kgBag": 20})
    api(ad, "POST", "/api/masterlists/qc", {"name": "Purity"})
    api(ad, "POST", "/api/area/settings", {"monthCodes": {str(i): "ABCDEFGHIJKL"[i - 1] for i in range(1, 13)}, "defComps": [{"n": "Purity"}]})
    # ---- operator
    op = mk(ctx); login(op, "opr", "Passw0rd1", "Passw0rd19x")
    n = navs(op); ok("operator menu: Suggestions + Overtime, no User Management", "Suggestions" in n and "Overtime" in n and "User Management" not in n, n)
    nav(op, "batch")
    ok("batch form has no Operator Name / Shift fields", op.locator("#operator").count() == 0 and op.locator("#shift").count() == 0 and "Operator Name" not in op.inner_text("#batchForm"))
    # reactor batches via API (operator session), two batches for the BMR isolation test
    st = api(op, "GET", "/api/state"); rx = [x.strip() for x in st["cfg"]["reactors"].split(",")]
    cat = st["cfg"].get("catalysts"); cat = (cat if isinstance(cat, list) else str(cat or "Tulsion T66").split(","))[0]
    def start(reactor, t):
        d = op.evaluate("([p])=>api('POST','/api/drafts',{payload:p})", [{"reactor": reactor, "freshAA": 2000, "freshPurity": 99, "recAA": 4000, "recTC": 30, "camphene": 5000, "camPurity": 97, "catalyst": cat, "catQty": 100, "checklistDone": True, "startAt": t, "remarks": "BMR remark X1"}])
        return op.evaluate("([i])=>api('POST','/api/drafts/'+i+'/start')", [d["id"]])["batch"]["no"]
    D = (now - timedelta(days=2)).strftime("%Y-%m-%d")
    b1 = start(rx[0], D + "T10:00"); b2 = start(rx[1], D + "T11:00")
    op.evaluate("()=>loadState()"); op.wait_for_timeout(600)
    sd = api(op, "GET", "/api/state"); bb = [x for x in sd["batches"] if x["no"] == b1][0]
    ok("batch stores operator name from profile and computed shift", bb["operator"] == "OPR Name" and bb["shift"] == "A", (bb["operator"], bb["shift"]))
    # BMR print
    op.evaluate("(n)=>{showPage('reports');batchDetail(n)}", b1); op.wait_for_timeout(1200)
    ok("batch detail has a Print BMR button", op.locator("#modal button", has_text="Print BMR").count() == 1)
    op.evaluate("window.print=()=>{}"); op.evaluate("(n)=>printBMR(n)", b1); op.wait_for_timeout(300)
    txt = pdf_text(op, "/tmp/out/p3work/bmr.pdf")
    ok("BMR print contains this batch, header, signatures", b1 in txt and "BATCH MANUFACTURING RECORD" in txt and "Reviewed By (Quality Assurance)" in txt and "Actual consumption" not in txt and "Operator / Shift" not in txt, txt[:300])
    for bad in ("BMR RANGE KG", "PRODUCTION RECORDS", "Reports", "Batch history", "Raw Materials", "Audit Trail", "Admin Settings"):
        ok("BMR print does NOT contain '%s'" % bad, bad.lower() not in txt.lower() if bad in ("Reports", "Batch history") else bad not in txt, bad)
    ok("BMR print does not contain the other batch", b2 not in txt)
    ok("BMR print has the logo image", op.evaluate("document.querySelector('#printArea img').complete&&document.querySelector('#printArea img').naturalWidth>100"))
    op.evaluate("()=>{document.body.classList.remove('pr')}"); op.evaluate("closeModal()")
    # ---- Column area: only Dashboard (cards), Shift handover, Reports -- readings and QC pages are gone (Column Log Sheet replaces them)
    op.evaluate("()=>{AREA='Column';AD=null}"); op.evaluate("()=>showPage('batch')"); op.wait_for_timeout(500)
    op.click("#procTabs button[data-p=Column]"); op.wait_for_timeout(1500)
    ok("Column tab opens the column cards, not the old readings page", op.locator("#colCards .reactor").count() >= 7 and "Start batch" not in op.inner_text("#areaBody"), op.inner_text("#areaBody")[:200])
    ok("Column area page buttons: no Column readings / QC samples", op.evaluate("()=>[areaOk('batch'),areaOk('qc'),areaOk('dashboard'),areaOk('handover'),areaOk('reports')]") == [False, False, True, True, True])
    qc = mk(ctx); login(qc, "qcu", "Passw0rd1", "Passw0rd19x")   # first login (forced password change) used later in this suite
    # ---- flaker shared suffix
    op.click("#procTabs button[data-p=Flaker]"); op.wait_for_timeout(1200)
    for gname, f, t in (("FG-1", 1, 10), ("FG-2", 11, 15)):
        op.select_option("#afG", gname); op.fill("#afF", str(f)); op.fill("#afT", str(t)); op.click("#areaBody button:has-text('Save entry')"); op.wait_for_timeout(900)
    body = op.inner_text("#areaBody")
    ok("flaker: both grades show the same batch number, totals per grade", body.count("S/%s/" % now.strftime("%y")) >= 4 and "FG-1" in body and "FG-2" in body, body[:400])
    ok("flaker page has no Operator/Shift input", op.locator("#areaBody input[id*=perator]").count() == 0)
    # ---- handover (Column)
    op.click("#nav button[data-page=handover]"); op.wait_for_timeout(1000)
    op.click("#procTabs button[data-p=Column]"); op.wait_for_timeout(1500)
    hb = op.inner_text("#areaBody")
    ok("column handover form lists every parameter and the remark field", "Column Top Vacuum" in hb and "PIC5301" in hb and op.locator("#areaBody .remin").count() >= 1 and "Remark for 503C1" in hb, hb[:300])
    opts = op.eval_on_selector_all("#ahInc input[type=checkbox]", "e=>e.map(x=>x.value)")
    ok("incoming list: only operators assigned to Column (or unrestricted)", "opiso" not in opts and "operator" in opts, opts)
    op.locator("#areaBody .remin").first.fill("pump vibrating"); op.check("#ahInc input[value=operator]"); op.click("#areaBody button:has-text('Submit handover')"); op.wait_for_timeout(1200)
    hid = api(op, "GET", "/api/state")["handovers"][0]
    ok("handover remark saved in the snapshot", hid["snapshot"]["columns"][0]["remark"] == "pump vibrating", hid["snapshot"]["columns"][0])
    op.evaluate("(i)=>showHandover(i)", hid["id"]); op.wait_for_timeout(500)
    ok("handover report shows parameters and the remark", "pump vibrating" in op.inner_text("#modalBody") and "Column Top Temp" in op.inner_text("#modalBody"))
    op.evaluate("closeModal()")
    # ---- page size dropdown
    sv = mk(ctx); api(ad, "POST", "/api/users", {"id": "sup", "password": "Passw0rd1", "role": "supervisor"}); login(sv, "sup", "Passw0rd1", "Passw0rd19x")
    nav(sv, "audit"); sv.wait_for_timeout(800)
    ok("audit page has per-page dropdown 10/15/20, default 10", sv.eval_on_selector_all("#auditPager select option", "e=>e.map(x=>x.value||x.textContent)") == ["10", "15", "20"] and sv.input_value("#auditPager select") == "10")
    ok("audit shows at most 10 rows by default", sv.locator("#auditTable tbody tr").count() <= 10 and sv.locator("#auditTable tbody tr").count() > 0)
    REQ.clear(); sv.select_option("#auditPager select", "15"); sv.wait_for_timeout(900)
    ok("choosing 15 asks the server for 15 and shows up to 15 rows", any("/api/audit" in r and "limit=15" in r for r in REQ) and 10 < sv.locator("#auditTable tbody tr").count() <= 15, (REQ[-2:], sv.locator("#auditTable tbody tr").count()))
    sv.select_option("#auditPager select", "20"); sv.wait_for_timeout(900); ok("20 rows", 15 < sv.locator("#auditTable tbody tr").count() <= 20)
    nav(sv, "reports"); sv.wait_for_timeout(900)
    ok("batch history has the dropdown and no '25 at a time'", sv.locator("#repPager select").count() == 1 and "25 at a time" not in sv.inner_text("#reports") and sv.input_value("#repPager select") == "20", sv.input_value("#repPager select") if sv.locator("#repPager select").count() else "none")
    nav(sv, "materials"); ok("material ledger pager has the dropdown", sv.locator("#matPager select").count() == 1 and "25 per page" not in sv.inner_text("#materials"))
    nav(sv, "handover"); ok("handover log pager has the dropdown", sv.locator("#handPager select").count() == 1)
    nav(ad, "users"); ad.wait_for_timeout(800); ok("user list pager has the dropdown", ad.locator("#userPager select").count() == 1)
    qcn = mk(ctx); qcn.goto(URL); login(qcn, "qcu", "Passw0rd19x"); nav(qcn, "qc"); qcn.click("#qcTabs button[data-t=hist]"); qcn.wait_for_timeout(900)
    ok("QC history pager has the dropdown", qcn.locator("#qcHistPager select").count() == 1)
    # ---- Suggestions / Overtime tabs
    nav(op, "suggestions"); op.wait_for_timeout(900)
    ok("Suggestions tabs (operator): New / My / Approved, no approval queue", tabs(op, "#suggestions .subtabs") == ["New Suggestion", "My Suggestions", "Approved Suggestions"], tabs(op, "#suggestions .subtabs"))
    op.click("#suggestions .subtabs button[data-t=mine]"); op.wait_for_timeout(700); ok("My Suggestions tab pager has the dropdown", op.locator("#msPager select").count() == 1)
    nav(op, "overtime"); op.wait_for_timeout(900); ok("Overtime tabs (operator): My Overtime only, with the request form", tabs(op, "#overtime .subtabs") == ["My Overtime"] and op.locator("#otDate").is_visible() and op.locator("#otMinePg select").count() == 1, tabs(op, "#overtime .subtabs"))
    mg = mk(ctx); login(mg, "mgr", "Passw0rd1", "Passw0rd19x")
    nav(mg, "suggestions"); mg.wait_for_timeout(900); ok("Suggestions tabs (manager) include Approval queue", tabs(mg, "#suggestions .subtabs") == ["New Suggestion", "My Suggestions", "Approved Suggestions", "Approval queue"], tabs(mg, "#suggestions .subtabs"))
    mg.click("#suggestions .subtabs button[data-t=q]"); mg.wait_for_timeout(800); ok("Approval queue tab shows the queue", mg.locator("#sgQSt").is_visible())
    nav(mg, "overtime"); mg.wait_for_timeout(1200); ok("Overtime tabs (manager): My Overtime / Approvals / Overtime Reports", tabs(mg, "#overtime .subtabs") == ["My Overtime", "Approvals", "Overtime Reports"], tabs(mg, "#overtime .subtabs"))
    mg.click("#overtime .subtabs button[data-t=rp]"); mg.wait_for_timeout(500); ok("Reports tab has register and employee history", mg.locator("#rgMon").is_visible() and mg.locator("#ehUser").is_visible())
    mg.click("#overtime .subtabs button[data-t=ap]"); mg.wait_for_timeout(500); ok("Approvals tab has the queue with pager", mg.locator("#otQSt").is_visible() and mg.locator("#otQPg select").count() == 1)
    ok("no separate old menu items for manager", not {"My Suggestions", "My Overtime", "Overtime Management"} & set(navs(mg)), navs(mg))
    n = navs(qcn); ok("QC menu: Suggestions + Overtime present", "Suggestions" in n and "Overtime" in n, n)
    # ---- phone width
    ph = b.new_context(viewport={"width": 375, "height": 800}); pp = mk(ph); login(pp, "opr", "Passw0rd19x"); pp.wait_for_timeout(500)
    for lab, act in (("Column page", lambda: (pp.evaluate("()=>{AREA='Column';AD=null;showPage('batch')}"), pp.wait_for_timeout(1500))), ("Suggestions", lambda: (pp.evaluate("showPage('suggestions')"), pp.wait_for_timeout(1000))), ("Overtime", lambda: (pp.evaluate("showPage('overtime')"), pp.wait_for_timeout(1000))), ("Handover (Column)", lambda: (pp.evaluate("()=>{AREA='Column';AD=null;showPage('handover')}"), pp.wait_for_timeout(1500)))):
        act(); w = pp.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"); ok("phone width 375: %s has no horizontal page scroll" % lab, w[0] <= w[1] + 1, w)
    ph.close()
    ok("QC approve and suggestion approve handlers do not clash (decide / decideReq)", qcn.evaluate("decide.length===2&&decideReq.length===3"))
    ok("no JavaScript errors", not errs, errs[:3])
    b.close()
print("\nUI TOTAL %d  FAILED %d" % (N[0], F[0]))

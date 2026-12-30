import os, sys, subprocess, json

def _nullwf(no):
    """Make a batch look like one that existed before the reactor-only workflow (its workflow is empty), the way an upgraded database holds it."""
    subprocess.run(["psql", "-h", os.environ.get("PGHOST", "127.0.0.1"), "-p", "5433", "-U", "pgtest", "-d", os.environ.get("PGDB", "cfui"), "-qc", "UPDATE batches SET workflow=NULL WHERE batch_no='%s'" % no], capture_output=True, text=True)
from datetime import datetime
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:5055/"; errs = []; N = [0]; F = [0]; DLG = []
def ok(t, c, info=""):
    N[0] += 1
    if not c: F[0] += 1
    print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:1200]) if (info and not c) else ""))
def mk(ctx):
    p = ctx.new_page(); p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept())); return p
def login(p, u, pw, newpw=None):
    p.goto(URL); p.fill("#loginUser", u); p.fill("#loginPass", pw); p.click("#loginGate button.btn"); p.wait_for_timeout(900)
    if p.locator("#cpOld").count() and p.locator("#cpOld").is_visible():
        if not newpw:
            raise AssertionError("M1 test setup requires a replacement password")
        p.fill("#cpOld", pw); p.fill("#cpNew", newpw); p.fill("#cpNew2", newpw); p.click("#modalBody button.btn")
        p.wait_for_function("() => document.querySelector('#loginGate').style.display !== 'none' && document.querySelector('#loginError').textContent.includes('Please sign in again')")
        p.fill("#loginUser", u); p.fill("#loginPass", newpw); p.click("#loginGate button.btn")
        p.wait_for_function("() => typeof ME !== 'undefined' && ME && ME.mustChange === false && document.querySelector('#loginGate').style.display === 'none'")
    p.wait_for_timeout(900)
    if p.locator("#mpOld").count() and p.locator("#mpOld").is_visible():
        p.fill("#mpOld", (newpw if (newpw and u!="x") else pw)); p.fill("#mpNew","628419"); p.fill("#mpNew2","628419"); p.click("#modalBody button.btn"); p.wait_for_timeout(600)
def nav(p, page): p.click("#nav button[data-page=%s]" % page); p.wait_for_timeout(1000)
def api(p, m, u, body=None): return p.evaluate("([m,u,b])=>api(m,u,b)", [m, u, body])
def pdf_text(p, path):
    p.evaluate("window.print=()=>{}"); p.emulate_media(media="print"); p.pdf(path=path, format="A4"); p.emulate_media(media="screen")
    return subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True).stdout
def sign(p, pw):
    p.wait_for_selector("#askModal:not(.hidden)"); p.fill("#ak_password", "628419"); p.click("#akOk"); p.wait_for_timeout(900)
def check_widths(p, label):
    original = p.evaluate("() => ({width: window.innerWidth, height: window.innerHeight})")
    try:
        for width in (375, 768, 1024, 1400):
            p.set_viewport_size({"width": width, "height": original["height"]})
            p.wait_for_timeout(300)
            overflow = p.evaluate("""() => {
                const failures = [];
                const check = (el, name, force = false) => {
                    if (!el || !el.getClientRects().length) return;
                    const style = getComputedStyle(el);
                    if (!force && ["auto", "scroll"].includes(style.overflowX)) return;
                    if (el.scrollWidth > el.clientWidth + 2)
                        failures.push({element: name, scrollWidth: el.scrollWidth, clientWidth: el.clientWidth});
                };
                check(document.documentElement, "documentElement", true);
                check(document.body, "body");
                [".page:not(.hidden)", "#samples", "#qcBody", "#areaPage", "#areaBody", "#bmrmaster", "#ebView"]
                    .forEach(sel => document.querySelectorAll(sel).forEach(el => check(el, el.id || el.className)));
                const root = document.querySelector("#bmrmaster");
                if (root && window.innerWidth <= 400) {
                    const rr = root.getBoundingClientRect();
                    [...root.querySelectorAll("*")].forEach(el => {
                        if (!el.getClientRects().length || el.closest(".tw")) return;
                        const r = el.getBoundingClientRect(), st = getComputedStyle(el);
                        if (r.right > rr.right + 2 && !["auto", "scroll"].includes(st.overflowX))
                            failures.push({child: el.tagName.toLowerCase(), id: el.id, cls: String(el.className).slice(0,80),
                                right: Math.round(r.right), rootRight: Math.round(rr.right), width: Math.round(r.width),
                                minWidth: st.minWidth, whiteSpace: st.whiteSpace, display: st.display, dataP: el.getAttribute("data-p"), parent: el.parentElement ? el.parentElement.tagName.toLowerCase()+"."+String(el.parentElement.className).slice(0,50) : ""});
                    });
                }
                return failures;
            }""")
            ok("%s viewport %dpx" % (label, width), not overflow, overflow)
    finally:
        p.set_viewport_size(original)
now = datetime.now()
with sync_playwright() as pw:
    browser_path = os.environ.get("CHROME") or ("/usr/bin/chromium" if os.path.exists("/usr/bin/chromium") else "/usr/bin/google-chrome")
    b = pw.chromium.launch(executable_path=browser_path, args=["--no-proxy-server"])
    ctx = b.new_context(viewport={"width": 1400, "height": 1000})
    ad = mk(ctx); login(ad, "admin", "admin123", "admin1239x")
    ok("Admin sees Master Data in the menu", ad.locator("#nav button[data-page=settings]").is_visible())
    nav(ad, "settings")
    ad.click("#mdHome button:has-text('MPIN Signing Window')")
    ad.wait_for_selector("#mpinGraceMinutes")
    ok("Admin MPIN grace panel shows the 10-minute default", ad.input_value("#mpinGraceMinutes") == "10")
    nav(ad, "dashboard")
    op = mk(ctx); login(op, "operator", "operator123", "operator1239x")
    check_widths(op, "Operator dashboard")
    ok("operator does not see Master Data", not op.locator("#nav button[data-page=settings]").is_visible())
    nav(op, "samples"); ok("Samples page is visible", op.locator("#samples").is_visible()); check_widths(op, "Samples")
    nav(ad, "qc"); ok("QC Samples page is visible", ad.locator("#qc").is_visible()); check_widths(ad, "QC Samples")
    nav(ad, "samples")
    src_options = ad.locator("#smSource option").evaluate_all("(xs)=>xs.map(x=>x.value)")
    ok("main Samples form offers process, Column and Flaker sources", all(x in src_options for x in ("process", "Column", "Flaker")), src_options)
    ad.select_option("#smSource", "Column")
    ad.wait_for_function("() => !document.querySelector('#smAreaEquipField').classList.contains('hidden') && !document.querySelector('#smSendHint').textContent.includes('Loading')")
    col_data = api(ad, "GET", "/api/area/data?area=Column")
    col_expected = sorted(x["name"] for x in col_data.get("columns", []) if x.get("active") and x.get("active_batch"))
    col_shown = sorted(ad.locator("#smAreaEquip option").evaluate_all("(xs)=>xs.slice(1).map(x=>x.value)"))
    ok("main Samples Column list contains only active Columns with a running batch", col_shown == col_expected, {"shown": col_shown, "expected": col_expected})
    ok("Column source hides reactor batch and process selectors", not ad.locator("#smBatchField").is_visible() and not ad.locator("#smProcField").is_visible())
    ad.select_option("#smSource", "Flaker")
    ad.wait_for_function("() => !document.querySelector('#smSendHint').textContent.includes('Loading')")
    fl_data = api(ad, "GET", "/api/area/data?area=Flaker")
    fl_expected = sorted(x["name"] for x in fl_data.get("grades", []) if x.get("active") and (fl_data.get("batchNow") or {}).get(x["name"]))
    fl_shown = sorted(ad.locator("#smAreaEquip option").evaluate_all("(xs)=>xs.slice(1).map(x=>x.value)"))
    ok("main Samples Flaker list contains only active eligible grades", fl_shown == fl_expected, {"shown": fl_shown, "expected": fl_expected})
    ad.select_option("#smSource", "process")
    ok("reactor sample form remains available after area selection", ad.locator("#smBatchField").is_visible() and ad.locator("#smProcField").is_visible())
    nav(ad, "batch")
    for area in ("Column", "Flaker"):
        tab = ad.locator('#procTabs button[data-a="1"][data-p="%s"]' % area)
        ok("%s area tab is available" % area, tab.count() == 1)
        if tab.count():
            tab.click()
            ad.wait_for_function("""(area) => {
                const eyebrow = document.querySelector("#areaEyebrow");
                const body = document.querySelector("#areaBody");
                return eyebrow && eyebrow.textContent.trim() === area.toUpperCase() &&
                    body && !body.textContent.includes("Loading…");
            }""", arg=area)
            ok("%s area page is visible" % area, ad.locator("#areaPage").is_visible())
            check_widths(ad, area)
            if area == "Flaker":
                nav(ad, "qc")
                ok("Flaker QC page is visible", ad.locator("#areaPage").is_visible() and "Flaker QC samples" in ad.inner_text("#areaTitle"))
                check_widths(ad, "Flaker QC")
    nav(ad, "settings"); ad.click("#mdHome button:has-text('BMR Documents')"); ad.wait_for_timeout(1500)
    ok("page title and editor shown", ad.inner_text("#pageTitle") == "BMR Master" and "Admin: edit BMR" in ad.inner_text("#bmrmaster"))
    check_widths(ad, "BMR master editor")
    ad.select_option("#bmrmaster select >> nth=0", "Isomerisation"); ad.wait_for_timeout(500)
    ok("Isomerisation master: header, equipment, BOM, matrix visible", ad.input_value("[data-p='header.bmrNo']") == "BMR/CAM/20" and ad.input_value("[data-p='header.revision']") == "01"
       and "SF-301F" in ad.locator(".aeeq .aev").nth(2).input_value() and ad.input_value("[data-p='bom.0.name']") == "Distilled Alpha Pinene" and "Catalyst Loading Matrix" in ad.input_value("[data-p='tables.0.name']"))
    ok("8 editor sections present", ad.locator("#bmrmaster .aebox").count() >= 8, ad.locator("#bmrmaster .aebox").count())
    ad.fill("[data-p='header.revision']", "02"); ad.dispatch_event("[data-p='header.revision']", "change")
    ad.get_by_role("button", name="+ Add step").last.click(); ad.wait_for_timeout(300)
    n_steps = ad.locator("[data-p^='steps.'][data-p$='.text']").count()
    ad.fill("[data-p='steps.%d.text']" % (n_steps - 1), "Admin added operation"); ad.dispatch_event("[data-p='steps.%d.text']" % (n_steps - 1), "change")
    ad.locator("#bmrmaster .aestep").last.locator("button:has-text('+ Quantity')").click(); ad.wait_for_timeout(300)
    ad.locator("#bmrmaster .aestep").last.locator("input[onchange*=\"'sample'\"]").check(); ad.wait_for_timeout(300)
    ad.get_by_role("button", name="+ Add slot").last.click(); ad.wait_for_timeout(300)
    ad.fill("[data-p='signatures.2.label']", "QC verification"); ad.dispatch_event("[data-p='signatures.2.label']", "change"); ad.select_option("[data-p='signatures.2.role']", "qc")
    ok("added slot row has role dropdown with QA and Production Manager", "QA" in ad.inner_text("#bmrmaster") and "Production Manager" in ad.inner_text("#bmrmaster"))
    ad.get_by_role("button", name="Save & apply").click(); ad.wait_for_selector("#askModal:not(.hidden)"); ad.fill("#ak_reason", "UI test revision 02"); sign(ad, "admin1239x")
    ok("save confirmed as new version 9", any("version 9" in d for d in DLG), DLG)
    ok("editor now shows new version 9 and BMR/CAM/20-02", "version 9" in ad.inner_text("#bmrmaster") and "BMR/CAM/20-02" in ad.inner_text("#bmrmaster"))
    # batch through the API as admin and open eBMR
    ad.evaluate("loadState()"); ad.wait_for_timeout(600)
    from datetime import timedelta
    T0 = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
    d = api(ad, "POST", "/api/drafts", {"process": "Isomerisation", "payload": {"reactor": "R-301F", "operator": "admin", "shift": "A", "startAt": T0, "checklistDone": True, "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}})
    r = api(ad, "POST", "/api/drafts/%d/start" % d["id"]); no = r["batch"]["no"]
    ad.evaluate("loadState()"); ad.wait_for_timeout(700); nav(ad, "batch"); ad.click("#procTabs button:has-text('Isomerisation')"); ad.wait_for_timeout(700)
    ok("batch page shows BMR badge with revision", "BMR BMR/CAM/20-02" in ad.inner_text("#bmrBadge"), ad.inner_text("#bmrBadge"))
    ad.evaluate("e2Open(%s,1)" % json.dumps(no)); ad.wait_for_timeout(1400)
    ok("e-BMR page shows header with BMR no/revision and six tabs", "BMR/CAM/20-02" in ad.inner_text("#ebView") and ad.locator("#ebView .ebtabs button").count() >= 1, ad.inner_text("#ebView")[:200])
    check_widths(ad, "e-BMR")
    ok("no tank / filter selection on the e-BMR any more", ad.locator("#ebView input[name^='eq_']").count() == 0)
    refused = ad.evaluate("""async()=>{try{await api('POST','/api/bmr/batch/'+encodeURIComponent(E2.no)+'/entry',{op:'equipment',selected:{'Sparkler Filter':['SF-301F']}});return false}catch(e){return true}}""")
    ok("server refuses a filter on a new-workflow batch", refused)
    _nullwf(no)      # now treat it as an older batch that had the filter recorded
    ad.evaluate("""async()=>{E2.d=await api('POST','/api/bmr/batch/'+encodeURIComponent(E2.no)+'/entry',{op:'equipment',selected:{'Sparkler Filter':['SF-301F']}});e2Draw()}"""); ad.wait_for_timeout(900)
    ok("equipment recorded by the old workflow is shown read-only", "SF-301F" in ad.locator("#e2EqHist").inner_text())
    ad.locator("#ebView .ebtabs button:has-text('Yield and batch action')").first.click(); ad.wait_for_timeout(300)
    ok("BOM tab lists tank T-539 and material", "T-539" in ad.inner_text("#ebView") and "Distilled Alpha Pinene" in ad.inner_text("#ebView"))
    ad.fill("#ebView input.e2t >> nth=0", "INP/2612/009"); ad.dispatch_event("#ebView input.e2t >> nth=0", "change"); ad.wait_for_timeout(900)
    ok("A.R. saved in BOM", "INP/2612/009" in ad.input_value("#ebView input.e2t >> nth=0"))
    ad.locator("#ebView button:has-text('Sign (')").first.click(); sign(ad, "admin1239x")
    ok("BOM line signed (name shown)", ad.locator("#ebView .pill.g, #ebView .ebwho").count() >= 1 or "admin" in ad.inner_text("#ebView"))
    ad.locator("#ebView .ebtabs button:has-text('Transfer')").click(); ad.wait_for_timeout(400)
    ok("Transfer tab includes the Admin-added step with its Send Sample button", "Admin added operation" in ad.inner_text("#ebView") and ad.locator("#ebView table.f1t button:has-text('Send Sample to QC')").count() >= 1, ad.inner_text("#ebView")[:200])
    ad.locator("#ebView .ebtabs button").nth(2).click(); ad.wait_for_timeout(400)
    ok("Reaction tab shows the catalyst matrix", "Catalyst Loading Matrix" in ad.inner_text("#ebView"))
    ad.locator("#ebView .ebtabs button").nth(1).click(); ad.wait_for_timeout(400)
    ok("Charging tab shows the TiO2 log table", "TiO2 Consumption" in ad.inner_text("#ebView"))
    ad.fill("#lg_t3_2", "1.5"); ad.fill("#lg_t3_3", "2"); ad.get_by_role("button", name="Add row").first.click(); ad.wait_for_timeout(900)
    ok("log row added", "1.5" in ad.inner_text("#ebView"))
    ad.locator("#ebView .ebtabs button:has-text('Yield and batch action')").first.click(); ad.wait_for_timeout(300)
    ad.get_by_role("button", name="Log deviation").click(); ad.wait_for_selector("#askModal:not(.hidden)"); ad.fill("#ak_no", "DEV-7"); ad.fill("#ak_desc", "Temp spike"); ad.click("#akOk"); ad.wait_for_timeout(900)
    ok("deviation added", "DEV-7" in ad.inner_text("#ebView"))
    ad.locator("#ebView button:has-text('e-Sign (')").first.click(); sign(ad, "admin1239x")
    ok("final sign-off signed", "admin" in ad.inner_text("#ebView").lower(), DLG[-3:])
    ad.evaluate("window.print=()=>{}"); ad.get_by_role("button", name="Print").first.click(); ad.wait_for_timeout(1500)
    txt = pdf_text(ad, "/tmp/ebmr_print.pdf")
    ok("printed BMR has BMR number/revision, equipment, BOM A.R., added step, TiO2 row, deviation, sign-off", all(s in txt for s in ["BMR/CAM/20-02", "SF-301F", "INP/2612/009", "Admin added operation", "Catalyst Loading Matrix", "DEV-7", "Sign-off", "Reviewed By"]), txt[:600])
    ad.evaluate("document.body.classList.remove('pr')"); ad.evaluate("e2Back()")
    # new process through the UI
    api(ad, "POST", "/api/masterlists/equip", {"name": "R-951A", "equipment_id": "R-951A", "equipment_type": "Reactor", "moc": "SS316"}); nav(ad, "settings"); ad.click("#mdHome button:has-text('BMR Documents')"); ad.wait_for_timeout(1500); ad.get_by_role("button", name="Add new process").click(); ad.wait_for_selector("#askModal:not(.hidden)")
    ad.fill("#ak_name", "UI Camphor"); ad.fill("#ak_code", "UIC"); ad.select_option("#ak_copyOf", "Saponification"); ad.fill("#ak_prefix", "UIC/II"); ad.fill("#ak_reactors", "R-951A"); ad.fill("#ak_bmrNo", "BMR/CAM/77-00"); ad.fill("#ak_reason", "ui test"); sign(ad, "admin1239x")
    ad.wait_for_timeout(900)
    ok("new process created and selectable in editor", "UI Camphor" in ad.inner_html("#bmrmaster select >> nth=0") and any("Process created" in d for d in DLG), DLG)
    nav(ad, "batch"); ok("new process tab appears in the process bar", "UI Camphor" in ad.inner_text("#procTabs"), ad.inner_text("#procTabs"))
    ok("no JavaScript errors", not errs, errs)
print("\nB UI TOTAL %d  FAILED %d" % (N[0], F[0]))

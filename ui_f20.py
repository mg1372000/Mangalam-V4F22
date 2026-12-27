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
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    ctx = b.new_context(viewport={"width": 1400, "height": 1000}); p = mk(ctx)
    login(p, "operator", "operator123", "operator1239x")
    navtxt = p.locator("#nav").inner_text()
    ok("menu says Logsheet, not Column Log; Samples has its own item", "Logsheet" in navtxt and "Column Log" not in navtxt and "Samples" in navtxt, navtxt)
    nav(p, "batch"); ok("Batch page has no Send-QC-sample tab", p.locator("#batchTabs button:has-text('sample')").count() == 0)
    nav(p, "samples")
    ok("Samples page: send panel + list", p.locator("#samples #samplePanel").is_visible() and p.locator("#smList").count() == 1 and "Samples" in p.locator("#pageTitle").inner_text())
    p.select_option("#smFS", "Sent"); p.wait_for_timeout(300); ok("filter works", "samples" in p.locator("#smCount").inner_text())
    nav(p, "clog"); p.wait_for_timeout(800)
    p.evaluate("window.__d=document.getElementById('clDateIn')")
    w0 = p.evaluate("[...document.querySelectorAll('#clBody table.cltab thead th')].map(t=>Math.round(t.getBoundingClientRect().width)).join(',')")
    p.locator("#clShifts button").nth(1).click(); p.wait_for_timeout(500)
    same = p.evaluate("document.getElementById('clDateIn')===window.__d")
    w1 = p.evaluate("[...document.querySelectorAll('#clBody table.cltab thead th')].map(t=>Math.round(t.getBoundingClientRect().width)).join(',')")
    ok("date field is not replaced when the shift changes (no blink)", same)
    ok("table column widths do not change between shifts", w0 == w1 and w0 != "", (w0, w1))
    ok("calendar button is back next to the date", p.locator("#clog button[title='Pick from calendar']:visible").count() >= 1)
    ok("heading says Logsheet", "Logsheet of Column" in p.locator("#clH2").inner_text())
    p.screenshot(path="/tmp/f20_logsheet.png")
    lab = p.evaluate("JSON.stringify(BM_SECT)+JSON.stringify(BM_LAB)")
    ok("limits panel has no Reactors / Tanks / Catalysts lists", "'reactors'" not in p.evaluate("JSON.stringify(BM_SECT)") and "tanks" not in p.evaluate("JSON.stringify(BM_SECT)") and "catalysts" not in p.evaluate("JSON.stringify(BM_SECT)"))
    # admin
    p2 = mk(ctx); login(p2, "admin", "admin123", "admin1239x")
    nav(p2, "materials"); ok("admin sees Choose materials button", p2.locator("#matChoose").is_visible())
    p2.click("#matChoose"); p2.wait_for_timeout(600); n = p2.locator(".matSel").count(); ok("material picker lists master materials", n >= 3, n)
    p2.evaluate("document.querySelectorAll('.matSel').forEach((c,i)=>c.checked=i<2)"); p2.click("#modalBody button.btn:has-text('Save')"); p2.wait_for_timeout(2200)
    opts = p2.locator("#matName option").count(); ok("pick list and ledger now hold only the 2 ticked materials", opts == 2, opts)
    p2.screenshot(path="/tmp/f20_ledger.png")
    # access modal
    api(p2, "POST", "/api/users", {"id": "voui", "password": "Passw0rd1", "role": "operator", "name": "V", "empNo": "9"})
    p2.evaluate("loadState()"); p2.wait_for_timeout(500); p2.evaluate("procAccess('voui')"); p2.wait_for_timeout(500)
    ok("process access modal has Full / View only / No access", p2.locator("select.pa").count() >= 6 and p2.locator("select.pa option[value=v]").count() >= 6)
    p2.screenshot(path="/tmp/f20_access.png"); p2.evaluate("closeModal()")
    # column editor sums
    nav(p2, "settings"); p2.evaluate("showPage('clogadm')"); p2.wait_for_timeout(1200)
    ok("column editor has the highlighted sums box", "Highlighted sums" in p2.locator("#clogadm").inner_text())
    p2.screenshot(path="/tmp/f20_editor.png")
    p2.evaluate("caAddS()"); p2.wait_for_timeout(400); ok("add sum shows name, spec fields", p2.locator("#clogadm select:has(option[value=NLT])").count() >= 1)
    ok("no page errors", not errs, errs)
    print("TOTAL", N[0], "FAIL", F[0]); b.close()

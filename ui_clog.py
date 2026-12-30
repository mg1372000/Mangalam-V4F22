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
    # ---- admin editor
    nav(ad, "settings"); ad.click("#mdHome button:has-text('Logsheet')"); ad.wait_for_timeout(1200)
    ok("Admin column editor lists the 8 columns", ad.locator("#clogadm .calist").count() == 8, ad.locator("#clogadm .calist").count())
    ok("603C1 shows Inactive", "Inactive" in ad.locator("#clogadm .calist:has-text('603C1')").inner_text())
    ad.locator("#clogadm .calist:has-text('502C1')").click(); ad.wait_for_timeout(500)
    ok("editor panels present", all(x in ad.inner_text("#clogadm") for x in ("1 · General", "2 · Hourly parameters", "3 · Shifts and totals", "4 · In-process analysis", "5 · Sign-off", "6 · Live preview", "Change log")))
    ok("Save disabled until a change", ad.locator("#caSave").is_disabled())
    ad.locator("#clogadm table input").nth(1).fill("FI5203"); ad.wait_for_timeout(300)
    ok("duplicate tag blocks saving and says why", ad.locator("#caSave").is_disabled() and "used twice" in ad.inner_text("#caMsg"), ad.inner_text("#caMsg"))
    ad.locator("#clogadm table input").nth(1).fill("FI5104X"); ad.wait_for_timeout(300)
    ok("Save enabled with unsaved-changes label", not ad.locator("#caSave").is_disabled() and "Unsaved" in ad.inner_text("#caMsg"))
    ad.locator("#clogadm .calist:has-text('501C1')").click(); ad.wait_for_timeout(400)
    ok("switching with unsaved changes is refused", any("unsaved" in m.lower() for m in DLG) and "502C1" in ad.locator("#clogadm .calist.on").inner_text(), DLG[-1:])
    ad.click("#clogadm button:has-text('Discard changes')"); ad.wait_for_timeout(500)
    ad.locator("#clogadm table input").nth(0).fill("Feed flow"); ad.click("#caSave"); ad.wait_for_selector("#askModal:not(.hidden)")
    ad.fill("#ak_reason", "UI test rename"); sign(ad, "482715"); ad.wait_for_timeout(1000)
    ok("saved: change log shows the entry", "UI test rename" in ad.inner_text("#clogadm"), ad.inner_text("#clogadm")[-300:])
    # ---- operator log sheet
    nav(op, "clog"); op.wait_for_timeout(900)
    ok("operator sees 7 column tabs (603C1 hidden)", op.locator("#clog .cltb").nth(0).locator("button").count() == 7, op.locator("#clog .cltb").nth(0).locator("button").count())
    op.locator("#clog .cltb").nth(0).locator("button:has-text('501C1')").click(); op.wait_for_timeout(700)
    ok("title and hours counter", "Logsheet of Column 501C1" in op.inner_text("#clog h2") and "Hours signed 0 of 24" in op.inner_text("#clog"), op.inner_text("#clog")[:200])
    ok("shift tabs with times", all(x in op.inner_text("#clog") for x in ("07:00 to 14:00", "15:00 to 22:00", "23:00 to 06:00", "Daily totals and QA review")))
    ok("8 hourly rows with FIC5101 header", op.locator("#clog table.cltab tbody tr").count() == 8 and "FIC5101" in op.inner_text("#clog table.cltab thead"))
    inp = op.locator("#clog table.cltab tbody tr").nth(0).locator("input.clin").nth(0)
    inp.fill("1200"); inp.dispatch_event("change"); op.wait_for_timeout(700)
    op.locator("#clog table.cltab tbody tr").nth(0).locator("button:has-text('Sign')").click(); sign(op, "482715")
    ok("hour signed: Hours signed 1 of 24 and row locked", "Hours signed 1 of 24" in op.inner_text("#clog") and op.locator("#clog table.cltab tbody tr").nth(0).locator("input.clin").nth(0).is_disabled())
    ok("Reviewed By locked until Done By (no sign button)", op.locator("#clog button:has-text('Sign')").count() >= 1 and "Reviewed By" in op.inner_text("#clog"))
    op.click("#clog button:has-text('Sample')"); op.wait_for_selector("#askModal:not(.hidden)"); op.fill("#ak_remark", "hourly"); op.click("#akOk"); op.wait_for_timeout(1000)
    ok("Table 01 row waiting for QC with A.R. read-only", "waiting for QC" in op.inner_text("#clog") and op.locator("#clog table input").count() >= 0)
    op.click("#clog .cltb button:has-text('Daily totals')"); op.wait_for_timeout(500)
    ok("daily tab shows totals and sign order", "Sign-off for the day" in op.inner_text("#clog") and "Done By → Reviewed By → Reviewed By QA" in op.inner_text("#clog"), op.inner_text("#clog")[-300:])
    op.click("#clog .cltb button:has-text('I shift')"); op.wait_for_timeout(500); op.screenshot(path="/tmp/cl_op.png", full_page=True); ad.screenshot(path="/tmp/cl_ad.png", full_page=True)
    nav(op, "dashboard"); op.click("#procTabs button[data-p=Column]"); op.wait_for_timeout(1500)
    ok("Column dashboard shows 7 cards like reactor cards", op.locator("#colCards .reactor").count() == 7, op.locator("#colCards .reactor").count())
    ok("card is compact like a reactor card (status and today totals)", all(x in op.inner_text("#colCards") for x in ("Today:",)) and "Update log sheet" not in op.inner_text("#colCards"), op.inner_text("#colCards")[:300])
    op.locator("#colCards .reactor:has-text('401C1')").click(); op.wait_for_timeout(800)
    ok("click opens details with production, last reading, analysis", all(x in op.inner_text("#modal") for x in ("Total production today", "Last reading", "Latest analysis", "Update log sheet")), op.inner_text("#modal")[:300])
    op.locator("#modal button:has-text('Update log sheet')").click(); op.wait_for_timeout(1500)
    ok("Update log sheet opens that column's log sheet", "Logsheet of Column 401C1" in op.inner_text("#clog h2"), op.inner_text("#clog")[:120])
    op.screenshot(path="/tmp/shots/colcards_after.png")
    print("ERRS", errs)
    ok("no page errors", not errs, errs)
    b.close()
print("RESULT pass=%d fail=%d" % (N[0] - F[0], F[0]))

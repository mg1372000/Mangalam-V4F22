import json
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:5055/"; errs = []; N = [0]; F = [0]; DLG = []
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1)
    print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
def mk(ctx):
    p = ctx.new_page(); p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept())); return p
def login(p, u, pw, newpw):
    p.goto(URL); p.fill("#loginUser", u); p.fill("#loginPass", pw); p.click("#loginGate button.btn"); p.wait_for_timeout(900)
    p.fill("#cpOld", pw); p.fill("#cpNew", newpw); p.fill("#cpNew2", newpw); p.click("#modalBody button.btn"); p.wait_for_timeout(1300)
    p.wait_for_function("() => document.querySelector('#loginGate').style.display !== 'none' && document.querySelector('#loginError').textContent.includes('Please sign in again')")
    p.fill("#loginUser", u); p.fill("#loginPass", newpw); p.click("#loginGate button.btn")
    p.wait_for_function("() => typeof ME !== 'undefined' && ME && ME.mustChange === false && document.querySelector('#loginGate').style.display === 'none'")
    p.wait_for_timeout(1200)
    p.fill("#mpOld", newpw); p.fill("#mpNew", "482715"); p.fill("#mpNew2", "482715"); p.click("#modalBody button.btn"); p.wait_for_timeout(700)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    ctx = b.new_context(viewport={"width": 1400, "height": 1000}); ad = mk(ctx); login(ad, "admin", "admin123", "admin1239x")
    ad.click("#nav button[data-page=batch]"); ad.wait_for_timeout(900)
    for proc, pref, reactor in (("Esterification", "IBA/II/", "R-401H"), ("Saponification", "IBO/II/", "R-501H")):
        ad.click("#procTabs button:has-text('%s')" % proc); ad.wait_for_timeout(700)
        ad.get_by_role("button", name="New Batch").click(); ad.wait_for_timeout(900)
        ok(proc + ": new e-BMR opens with BMR number in header", "BMR/CAM" in ad.inner_text("#ebView .ebhead"), ad.inner_text("#ebView .ebhead")[:200])
        ok(proc + ": Start disabled until reactor and checklist", ad.locator("#e2StartBtn").is_disabled())
        ad.click(".f1rx:has-text('%s')" % reactor); ad.wait_for_timeout(300)
        n = ad.locator(".f1ck input").count()
        for i in range(n): ad.locator(".f1ck input").nth(i).check()
        ad.wait_for_timeout(300)
        ok(proc + ": Start enabled after reactor + all checklist Yes", ad.locator("#e2StartBtn").is_enabled())
        ad.click("#e2StartBtn"); ad.wait_for_timeout(2500)
        hdr = ad.inner_text("#ebView .ebhead")
        ok(proc + ": batch started, number %s... in header" % pref, pref in hdr, hdr[:260] + " | " + str(DLG[-2:]))
        ad.locator("#ebView .ebtabs button").nth(1).click(); ad.wait_for_timeout(500)
        ok(proc + ": operations tab shows the BMR steps", ad.locator("table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").count() >= 5, ad.locator("table.f1t tbody tr").count())
        ad.locator("#ebView .ebtabs button:has-text('Yield and batch action')").first.click(); ad.wait_for_timeout(500)
        ok(proc + ": final sign-off shows QA and Production Manager", "Quality Assurance" in ad.inner_text("#ebView") and "Production Manager" in ad.inner_text("#ebView") and "Checked By (Production)" not in ad.inner_text("#ebView"))
        ad.evaluate("e2Back()"); ad.wait_for_timeout(500)
    ad.click("#procTabs button:has-text('Dehydrogenation')"); ad.wait_for_timeout(700)
    ad.get_by_role("button", name="New Batch").click(); ad.wait_for_timeout(900)
    ad.locator("#ebView .ebtabs button").nth(0).click(); ad.wait_for_timeout(400)
    ok("Dehydrogenation: a new batch opens on the checklist tab, later tabs locked (sources are entered in step 2)", ad.locator("#ebView .ebtabs button").count() >= 2 and ad.locator("#ebView .ebtabs button:not(:disabled)").count() == 1)
    ok("no JS errors", not errs, errs)
    print("\nC3 UI TOTAL %d  FAILED %d" % (N[0], F[0]))

import sys
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:5055/"; errs = []; N = [0]; F = [0]; DLG = []
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1)
    print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
def mk(ctx):
    p = ctx.new_page(); p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept())); return p
def login(p, u, pw):
    p.goto(URL); p.fill("#loginUser", u); p.fill("#loginPass", pw); p.click("#loginGate button.btn"); p.wait_for_timeout(900)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    ctx = b.new_context(viewport={"width": 1400, "height": 1000})
    p = mk(ctx); login(p, "admin", "admin123")
    p.fill("#cpOld", "admin123"); p.fill("#cpNew", "admin1239x"); p.fill("#cpNew2", "admin1239x"); p.click("#modalBody button.btn"); p.wait_for_timeout(1300)
    p.wait_for_function("() => document.querySelector('#loginGate').style.display !== 'none' && document.querySelector('#loginError').textContent.includes('Please sign in again')")
    p.fill("#loginUser", "admin"); p.fill("#loginPass", "admin1239x"); p.click("#loginGate button.btn")
    p.wait_for_function("() => typeof ME !== 'undefined' && ME && ME.mustChange === false && document.querySelector('#loginGate').style.display === 'none'")
    p.wait_for_timeout(1200)
    ok("MPIN dialog opens right after the forced password change", p.locator("#mpOld").is_visible() and "Set your MPIN" in p.inner_text("#modalBody"))
    p.fill("#mpOld", "admin1239x"); p.fill("#mpNew", "123456"); p.fill("#mpNew2", "123456"); p.click("#modalBody button.btn"); p.wait_for_timeout(1000)
    ok("weak MPIN 123456 refused with message", "too easy" in p.inner_text("#mpErr"), p.inner_text("#mpErr"))
    p.fill("#mpNew", "482715"); p.fill("#mpNew2", "482715"); p.click("#modalBody button.btn"); p.wait_for_timeout(700)
    ok("MPIN saved (confirmation shown)", any("MPIN saved" in d for d in DLG), DLG)
    ok("profile reports MPIN set", p.evaluate("ME.mpinSet") is True)
    # operator signs on a BMR with MPIN
    o = mk(ctx); login(o, "operator", "operator123")
    o.fill("#cpOld", "operator123"); o.fill("#cpNew", "operator1239x"); o.fill("#cpNew2", "operator1239x"); o.click("#modalBody button.btn"); o.wait_for_timeout(1300)
    o.wait_for_function("() => document.querySelector('#loginGate').style.display !== 'none' && document.querySelector('#loginError').textContent.includes('Please sign in again')")
    o.fill("#loginUser", "operator"); o.fill("#loginPass", "operator1239x"); o.click("#loginGate button.btn")
    o.wait_for_function("() => typeof ME !== 'undefined' && ME && ME.mustChange === false && document.querySelector('#loginGate').style.display === 'none'")
    o.wait_for_timeout(1200)
    o.click("#modalBody button.secondary"); o.wait_for_timeout(300)
    ok("'Later' lets the user continue", not o.locator("#mpOld").is_visible())
    r = o.evaluate("async()=>{try{await api('POST','/api/mpin/set',{password:'operator1239x',mpin:'593826'});return 'ok'}catch(e){return e.message}}")
    ok("MPIN set via API from the page", r == "ok", r)
    # quick switch from the profile menu helper
    r = o.evaluate("async()=>{try{const x=await api('POST','/api/quick-switch',{userId:'admin',mpin:'000111'});return 'ok'}catch(e){return e.message}}")
    ok("quick switch with wrong MPIN shows a clear message", "wrong MPIN" in r, r)
    r = o.evaluate("async()=>{const x=await api('POST','/api/quick-switch',{userId:'admin',mpin:'482715'});return x.user.id}")
    ok("quick switch with the right MPIN returns the admin", r == "admin", r)
    # Admin reset button
    p.evaluate("loadState&&0"); p.click("#nav button[data-page=users]"); p.wait_for_timeout(1000)
    ok("User Management shows MPIN reset action", "MPIN" in p.inner_text("#users"), p.inner_text("#users")[:200])
    ok("no JS errors", not errs, errs)
    print("\nTOTAL %d  FAILED %d" % (N[0], F[0]))

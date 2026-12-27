import json, urllib.request
from playwright.sync_api import sync_playwright
URL = "http://127.0.0.1:5055/"; errs = []; N = [0]; F = [0]; DLG = []
def ok(t, c, info=""):
    N[0] += 1; F[0] += (0 if c else 1)
    print(("PASS " if c else "FAIL ") + t + ((" | " + str(info)[:300]) if (info and not c) else ""))
def http(m, path, body=None, tok=None):
    rq = urllib.request.Request(URL.rstrip("/") + path, method=m, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json", **({"X-Session": tok} if tok else {})})
    try:
        with urllib.request.urlopen(rq) as r: return json.load(r)
    except urllib.error.HTTPError as e: return json.load(e)
adm = http("POST", "/api/login", {"id": "admin", "password": "admin123"})["token"]
http("POST", "/api/change-password", {"old": "admin123", "new": "admin1239x"}, adm)
adm = http("POST", "/api/login", {"id": "admin", "password": "admin1239x"})["token"]   # the change ended the old session
http("POST", "/api/mpin/set", {"password": "admin1239x", "mpin": "482715"}, adm)
op = http("POST", "/api/login", {"id": "operator", "password": "operator123"})["token"]
http("POST", "/api/change-password", {"old": "operator123", "new": "operator1239x"}, op)
op = http("POST", "/api/login", {"id": "operator", "password": "operator1239x"})["token"]   # the change ended the old session
import datetime
T0 = (datetime.datetime.now() - datetime.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
b_ = {"reactor": "R-301F", "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True, "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}
d = http("POST", "/api/drafts", {"payload": b_, "process": "Isomerisation"}, op); r = http("POST", "/api/drafts/%d/start" % d["id"], {}, op); no = r["batch"]["no"]
def login(p, u, pw):
    p.goto(URL); p.fill("#loginUser", u); p.fill("#loginPass", pw); p.click("#loginGate button.btn"); p.wait_for_timeout(1500)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    ctx = b.new_context(viewport={"width": 1400, "height": 1200}); p = ctx.new_page()
    p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept()))
    login(p, "operator", "operator1239x")
    p.evaluate("closeModal(true)")
    ok("bell is in the top bar", p.locator("#bellBtn").count() == 1)
    p.click("#bellBtn"); p.wait_for_timeout(700); ok("bell opens a list", "Notifications" in p.locator("#modalBody").inner_text()); p.evaluate("closeModal(true)"); p.wait_for_timeout(500)
    ok("Create Sample button on dashboard", p.locator("#csDash button:has-text('Create Sample')").count() == 1)
    p.evaluate("batchDetail('%s')" % no); p.wait_for_timeout(1500)
    mb = p.locator("#modalBody").inner_text()
    ok("reactor window shows BMR progress panel", "BMR progress" in mb, mb[:200])
    ok("Actual consumption table is gone", "Actual consumption" not in mb)
    ok("reactor window has Create Sample and BMR log sheet buttons", p.locator("#modalBody button:has-text('Create Sample')").count() == 1 and p.locator("#modalBody button:has-text('Open BMR')").count() == 1)
    ok("Create Sample button is visible", p.locator("#modalBody button:has-text('Create Sample')").is_visible(), p.evaluate("(()=>{const e=document.querySelector('#modalBody button.btn');const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height,getComputedStyle(e).display]})()"))
    p.locator("#modalBody button:has-text('Create Sample')").click(); p.wait_for_timeout(700)
    p.select_option("#csPurpose", "inprocess"); p.click("#modalBody button:has-text('Send sample to QC')"); p.wait_for_timeout(1500)
    ok("sample sent via Create Sample", any("Sample sent" in m for m in DLG), DLG)
    smp = http("GET", "/api/state", None, op)["samples"]; ok("sample is info-only in-process", smp and smp[0]["purpose"] == "inprocess" and smp[0]["specInfo"], smp[:1])
    p.evaluate("e2Open('%s')" % no); p.wait_for_timeout(2000)
    pg = p.locator("#ebView").inner_text()
    ok("no 'eBMR (5 steps)' button", "eBMR (5 steps)" not in pg)
    ok("no Operator / Shift line in section 1", "Operator / Shift" not in pg)
    ctx.close()
    ctx = b.new_context(viewport={"width": 1400, "height": 1200}); p = ctx.new_page()
    p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept()))
    login(p, "admin", "admin1239x")
    p.click("#nav button[data-page=settings]"); p.wait_for_timeout(900)
    p.click("#mdHome button:has-text('Display')"); p.wait_for_timeout(1200)
    t = p.locator("#mdDisplay").inner_text()
    ok("Display & Alerts shows reactor window, sound, overlap, view groups", all(w in t for w in ["reactor is clicked", "Notification sound", "Overlap check", "view groups"]), t[:300])
    p.locator(".rvp[value=samples]").uncheck(); p.click("#mdDisplay .panel:has-text('reactor is clicked') button:has-text('Save')"); p.wait_for_timeout(1200)
    ok("reactor window setting saved", "samples" not in http("GET", "/api/ui-settings", None, adm)["reactorView"])
    p.fill("#nsVol", "35") if False else p.evaluate("document.getElementById('nsVol').value=35;nsV.textContent=35")
    p.click("#mdDisplay button:has-text('Save')>>nth=1"); p.wait_for_timeout(1200)
    ok("volume saved", http("GET", "/api/ui-settings", None, adm)["notifVol"] == 35)
    p.fill("#vgN", "T+C"); p.locator(".vgP[value=Tricyclene]").check(); p.locator(".vgP[value=Camphene]").check(); p.click("#mdDisplay button:has-text('Add group')"); p.wait_for_timeout(1200)
    ok("view group added", "T+C" in p.locator("#mdDisplay").inner_text() and http("GET", "/api/ui-settings", None, adm)["viewGroups"][0]["name"] == "T+C")
    p.click("#nav button[data-page=reports]"); p.wait_for_timeout(1500)
    ok("idle report has process, start and end filters and a pager", p.locator("#rrProc").count() == 1 and p.locator("#rrFrom").count() == 1 and "Page 1 of" in p.locator("#reactorTable").inner_text(), p.locator("#reactorTable").inner_text()[:200])
    p.select_option("#rrProc", "Isomerisation"); p.wait_for_timeout(1200)
    ok("idle report filtered to one process", "Esterification" not in p.locator("#reactorTable").inner_text())
    ok("no page errors", not errs, errs)
    b.close()
print("TOTAL", N[0], "FAIL", F[0])

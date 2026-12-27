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
    ctx = b.new_context(viewport={"width": 1400, "height": 1400}); p = ctx.new_page()
    p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept()))
    login(p, "operator", "operator1239x"); p.evaluate("closeModal(true)")
    p.evaluate("e2Open('%s')" % no); p.wait_for_timeout(2000)
    tabs = p.locator("#ebView .ebtabs button").all_inner_texts()
    ok("tabs are checklist, phases and yield", len(tabs) == 6 and "Charging" in tabs[1] and "Yield and batch action" in tabs[5], tabs)
    p.locator("#ebView .ebtabs button").nth(1).click(); p.wait_for_timeout(900)
    ok("charging tab shows a steps table with 6 rows", p.locator("table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").count() == 6, p.locator("table.f1t tbody tr").count())
    ok("row has date and signatures", p.locator("table.f1t > tbody > tr:not(.f1ph) .e2tm").count() == 6 and p.locator("table.f1t > tbody > tr:not(.f1ph) .e2sg").count() == 0 and p.locator("table.f1t > tbody > tr:not(.f1ph) td.f1s button").count() >= 6)
    ok("catalyst log table sits under step 5 in the charging tab", p.locator("table.f1t tr.f1ex:has-text('TiO2 Consumption')").count() == 1)
    ok("step 3 has an A.R. input and the next step is locked", p.locator("table.f1t input.e2t").count() >= 1 and p.locator("table.f1t tr.f1lock").count() >= 4)
    p.locator("#ebView .ebtabs button").nth(2).click(); p.wait_for_timeout(900)
    ok("reaction tab shows steps 7-8", p.locator("table.f1t > tbody > tr:not(.f1ph):not(.f1ex)").count() == 2 and p.locator("table.f1t td.f1n").first.inner_text() == "7")
    p.locator("#ebView .ebtabs button").nth(5).click(); p.wait_for_timeout(900)
    t = p.locator("#ebView").inner_text()
    ok("yield tab has BOM, tables and sign-off", "Bill of Material" in t and "Catalyst" in t and "Yield" in t)
    p.locator("#ebView .ebtabs button").nth(0).click(); p.wait_for_timeout(900)
    ok("tab 1 is the checklist", "Checklist" in p.locator("#ebView").inner_text())
    ok("no page errors", not errs, errs)
    b.close()
print("TOTAL", N[0], "FAIL", F[0])

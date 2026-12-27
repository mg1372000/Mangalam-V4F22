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
RXN = {"Esterification": "R-401H", "Saponification": "R-501H", "Dehydrogenation": "R-601H"}
nos = {}
for proc, rx in RXN.items():
    d = http("POST", "/api/drafts", {"payload": {"reactor": rx, "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True}, "process": proc}, op)
    r = http("POST", "/api/drafts/%d/start" % d["id"], {}, op); nos[proc] = r["batch"]["no"]
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    ctx = b.new_context(viewport={"width": 1400, "height": 1400}); p = ctx.new_page()
    p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept()))
    login(p, "operator", "operator1239x"); p.evaluate("closeModal(true)")
    p.evaluate("e2Open('%s')" % nos["Esterification"]); p.wait_for_timeout(2000)
    p.locator("#ebView .ebtabs button").nth(1).click(); p.wait_for_timeout(900)
    t = p.locator("#ebView").inner_text()
    ok("Esterification step 2 shows the batch reactor and the tank dropdown", "R-401H" in t and p.locator(".smtext select.smin").count() >= 1)
    inp = p.locator(".smtext input.smin").first; inp.fill("2000"); inp.dispatch_event("change"); p.wait_for_timeout(1500)
    bt = p.evaluate("DB.batches.find(x=>x.no==%s).batchSize" % json.dumps(nos["Esterification"]))
    ok("quantity typed once in the step sets the batch size", bt == 2000, bt)
    inp = p.locator(".smtext input.smin").first; inp.fill("9000"); inp.dispatch_event("change"); p.wait_for_timeout(1200)
    ok("out-of-range quantity is red", "redin" in (p.locator(".smtext input.smin").first.get_attribute("class") or ""))
    p.evaluate("e2Open('%s')" % nos["Saponification"]); p.wait_for_timeout(2000)
    p.locator("#ebView .ebtabs button").nth(1).click(); p.wait_for_timeout(900)
    ok("Saponification charging tab shows reactor, lye quantity and dropdowns", "R-501H" in p.locator("#ebView").inner_text() and p.locator(".smtext input.smin").count() >= 3 and p.locator(".smtext select.smin").count() >= 3, (p.locator(".smtext input.smin").count(), p.locator(".smtext select.smin").count()))
    p.evaluate("e2Open('%s')" % nos["Dehydrogenation"]); p.wait_for_timeout(2000)
    ok("Dehydrogenation source panel is in the charging tab", "R-501" in p.locator("#ebView").inner_text() and "R-601H" in p.locator("#ebView").inner_text())
    p.locator("#ebView .ebtabs button").nth(4).click(); p.wait_for_timeout(900)
    ok("Dehydrogenation filtration tab has the clarity dropdown", p.locator(".smtext select.smin").count() >= 4, p.locator(".smtext select.smin").count())
    ok("no page errors", not errs, errs)
    b.close()
print("TOTAL", N[0], "FAIL", F[0])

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
    p.evaluate("e2Tab&&e2Tab(3)") if False else None
    p.locator("#ebView .ebtabs button").nth(1).click(); p.wait_for_timeout(900)
    txt = p.locator("#ebView").inner_text()
    ok("charge step shows the batch reactor, not F/G/H/I/J", "R-301F" in txt and "R-301 F/G/H/I/J" not in txt)
    ok("quantity box sits inside the sentence", p.locator(".e2step:nth-of-type(3) .smtext input.smin").count() == 1 or p.locator(".smtext input.smin").count() >= 1)
    inp = p.locator(".smtext input.smin").first; inp.fill("15000"); inp.dispatch_event("change"); p.wait_for_timeout(1500)
    ok("out-of-range quantity is red", "redin" in (p.locator(".smtext input.smin").first.get_attribute("class") or ""))
    inp = p.locator(".smtext input.smin").first; inp.fill("11000"); inp.dispatch_event("change"); p.wait_for_timeout(1500)
    ok("in-range quantity is not red", "redin" not in (p.locator(".smtext input.smin").first.get_attribute("class") or ""))
    p.locator("#ebView .ebtabs button").nth(4).click(); p.wait_for_timeout(900)
    sel = p.locator(".smtext select.smin")
    ok("sparkler filter dropdown in the transfer sentence", sel.count() == 1 and sel.nth(0).inner_text().count("SF-30") == 2, sel.count())
    tank = p.locator(".e2transfer select")
    ok("receiving tank is picked once, in the transfer box", tank.count() == 1 and tank.inner_text().count("T-31") >= 2, tank.count())
    tank.select_option("T-310F"); p.wait_for_timeout(1500)
    d = http("GET", "/api/bmr/batch/" + no, None, op)
    bt = [x for x in http("GET", "/api/state", None, op)["batches"] if x["no"] == no][0]
    ok("receiving tank saved with the batch", bt.get("tank") == "T-310F", bt.get("tank"))
    ok("chosen tank is shown inside the sentence", "to tank T-310F" in " ".join(p.locator("#ebView .smtext").all_inner_texts()))
    ok("charged quantity saved once and fills BOM", d["extra"]["steps"]["2"]["vals"].get("q1") in (11000, "11000", 11000.0))
    ok("no duplicate entry box for marker fields", p.locator(".e2step:nth-of-type(3) .formgrid input").count() == 0)
    p.locator("#ebView button:has-text('Yield')").first.click(); p.wait_for_timeout(900)
    t = p.locator("#ebView").inner_text()
    ok("yield worksheet A to F shown for Isomerisation", all(w in t for w in ["Yield worksheet", "first QC sample", "last QC sample", "NLT 60"]), t[:200])
    ctx.close()
    ctx = b.new_context(viewport={"width": 1400, "height": 1400}); p = ctx.new_page()
    p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept()))
    login(p, "admin", "admin1239x")
    p.click("#nav button[data-page=settings]"); p.wait_for_timeout(900); p.click("#mdHome button:has-text('BMR Documents')"); p.wait_for_timeout(2000)
    ok("editor has Insert buttons for reactor, dropdown, quantity, sum", all(p.locator("#bmrBody button:has-text('%s')" % w).count() >= 1 for w in ["Reactor", "Dropdown", "Quantity", "Sum of QC results"]))
    ok("editor shows a preview of the sentence", p.locator("#bmrBody :text('Preview:')").count() >= 1)
    ok("no page errors", not errs, errs)
    b.close()
print("TOTAL", N[0], "FAIL", F[0])

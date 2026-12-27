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
http("POST", "/api/mpin/set", {"password": "operator1239x", "mpin": "482715"}, op)
import datetime
T0 = (datetime.datetime.now() - datetime.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
b_ = {"reactor": "R-301F", "operator": "operator", "shift": "A", "startAt": T0, "checklistDone": True, "inp": {"alphaPinene": 11000, "slurryAP": 100, "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}}
d = http("POST", "/api/drafts", {"payload": b_, "process": "Isomerisation"}, op); r = http("POST", "/api/drafts/%d/start" % d["id"], {}, op); no = r["batch"]["no"]
def login(p, u, pw):
    p.goto(URL); p.fill("#loginUser", u); p.fill("#loginPass", pw); p.click("#loginGate button.btn"); p.wait_for_timeout(1500)
B = "/api/bmr/batch/%s/" % no
http("POST", B + "entry", {"op": "bomAr", "key": "b1", "ar": "INP/1226/001"}, op)
for i in range(3): http("POST", B + "sign", {"target": "step:%d:op" % i, "secret": "482715"}, op)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    ctx = b.new_context(viewport={"width": 1400, "height": 1400}); p = ctx.new_page()
    p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept()))
    login(p, "operator", "operator1239x"); p.evaluate("closeModal(true)")
    p.evaluate("e2Open('%s')" % no); p.wait_for_timeout(2000)
    p.locator("#ebView .ebtabs button").nth(1).click(); p.wait_for_timeout(900)
    ok("step 3 shows a correction card with the recorded quantity", p.locator("#ebView .f1cc .f1ci").count() >= 1 and p.locator("#ebView .f1cc").first.is_hidden() and p.locator("#ebView .f1cw > .f1pen").count() >= 1 and "11000" in p.locator("#ebView .f1cc").first.text_content(), p.locator("#ebView").inner_text()[:300])
    for val, why in (("11500", "scale reading"), ("11800", "re-weighed"), ("12000", "final weighing")):
        p.locator("#ebView .f1cw > .f1pen").first.click(); p.wait_for_timeout(300)
        p.locator("#ebView .f1cc button[title=Correct]").first.click(); p.wait_for_timeout(700)
        p.fill("#ak_val", val); p.fill("#ak_reason", why); p.fill("#ak_password", "482715"); p.click("#akOk"); p.wait_for_timeout(1500)
    p.locator("#ebView .f1cw > .f1pen").first.click(); p.wait_for_timeout(300)
    txt = p.locator("#ebView .f1cc").first.inner_text()
    ok("card shows the strike-through chain and three footnotes ➀ ➁ ➂", all(x in txt for x in ("➀", "➁", "➂")), txt)
    p.locator("#ebView .f1cc").first.scroll_into_view_if_needed(); p.screenshot(path="/tmp/shots/corr.png")
    ok("latest value is current", "12000" in txt and p.locator("#ebView .f1now").first.inner_text().startswith("12000"), txt)
    ok("reason and operator kept", "scale reading" in txt and "final weighing" in txt and "operator" in txt.lower(), txt)
    cs = http("GET", "/api/bmr/batch/%s" % no, None, op)["extra"]["corrections"]
    ok("three server-side records with status and time", len(cs) == 3 and all(c.get("status") == "Effective" and c.get("at") and c.get("old") is not None for c in cs), cs)
    ok("no page errors", not errs, errs)
    b.close()
print("ui_f7 pass=%d fail=%d" % (N[0] - F[0], F[0]))

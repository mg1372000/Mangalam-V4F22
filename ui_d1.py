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
for i, role in (("opa", "operator"), ("opb", "operator"), ("opc", "operator"), ("sva", "supervisor"), ("svb", "supervisor")):
    r = http("POST", "/api/users", {"id": i, "password": "Passw0rd1", "role": role, "name": i.upper(), "empNo": i}, adm); assert "error" not in r, r
    t = http("POST", "/api/login", {"id": i, "password": "Passw0rd1"})["token"]
    assert "error" not in http("POST", "/api/change-password", {"old": "Passw0rd1", "new": "Passw0rd19x"}, t)
    t = http("POST", "/api/login", {"id": i, "password": "Passw0rd19x"})["token"]   # the change ended the old session
    assert "error" not in http("POST", "/api/mpin/set", {"password": "Passw0rd19x", "mpin": "482715"}, t)
def mk(ctx):
    p = ctx.new_page(); p.on("pageerror", lambda e: errs.append(str(e))); p.on("dialog", lambda d: (DLG.append(d.message), d.accept())); return p
def login(b, u):
    ctx = b.new_context(viewport={"width": 1400, "height": 1100}); p = mk(ctx)
    p.goto(URL); p.fill("#loginUser", u); p.fill("#loginPass", "Passw0rd19x"); p.click("#loginGate button.btn"); p.wait_for_timeout(1200)
    p.click("#nav button[data-page=handover]"); p.wait_for_timeout(900); return p
def sign(p): p.wait_for_selector("#askModal:not(.hidden)"); p.fill("#ak_password", "482715"); p.click("#akOk"); p.wait_for_timeout(1000)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    a = login(b, "opa")
    ok("operator sees the incoming picker with checkboxes (no dropdown)", a.locator("#hoInc input[type=checkbox]").count() >= 2, a.locator("#hoInc input").count())
    rm = a.locator("input.remin").first
    ok("per-reactor remark box exists", rm.count() == 1)
    rm.click(); a.keyboard.type("stirrer on"); a.wait_for_timeout(300)
    ok("per-reactor remark is editable (typed text is there)", rm.input_value() == "stirrer on", rm.input_value())
    a.evaluate("loadState().then(refreshAll)"); a.wait_for_timeout(900)
    ok("remark survives a screen refresh", a.locator("input.remin").first.input_value() == "stirrer on", a.locator("input.remin").first.input_value())
    a.check("#hoInc_opb"); a.check("#hoInc_opc"); a.fill("#hoRemarks", "all fine")
    a.get_by_role("button", name="Submit handover").click(); a.wait_for_timeout(1500)
    ok("submitted: sender sees 'waiting' panel with the asked people and Cancel button", "is waiting" in a.inner_text("#hoBody") and "opb, opc" in a.inner_text("#hoBody") and a.get_by_role("button", name="Cancel handover").count() == 1, a.inner_text("#hoBody")[:300])
    c = login(b, "opc")
    ok("a picked operator sees 'Accept charge' and 'Decline'", c.get_by_role("button", name="Accept charge").count() == 1 and c.get_by_role("button", name="Decline with reason").count() == 1)
    c.get_by_role("button", name="Accept charge").click(); sign(c)
    ok("accepting with MPIN works; log shows Confirmed by opc", "Confirmed" in c.inner_text("#hoBody") and "opc" in c.inner_text("#hoBody"), c.inner_text("#hoBody")[-300:])
    d = login(b, "opb"); d.evaluate("loadState().then(refreshAll)"); d.wait_for_timeout(800)
    ok("the other picked person no longer has an Accept button", d.get_by_role("button", name="Accept charge").count() == 0)
    a.evaluate("loadState().then(refreshAll)"); a.wait_for_timeout(800)
    ok("sender's waiting panel is gone after acceptance", "is waiting" not in a.inner_text("#hoBody"))
    # cancel flow
    a.fill("#hoRemarks", ""); a.check("#hoInc_opb"); a.get_by_role("button", name="Submit handover").click(); a.wait_for_timeout(1400)
    a.get_by_role("button", name="Cancel handover").click(); a.wait_for_timeout(1400)
    ok("cancel works: status Cancelled in the log and the submit form is back", "Cancelled" in a.inner_text("#hoBody") and a.get_by_role("button", name="Submit handover").count() == 1, a.inner_text("#hoBody")[-300:])
    # supervisor plant handover
    s = login(b, "sva")
    ok("supervisor sees the whole-plant handover panel", "Supervisor handover – whole plant" in s.inner_text("#hoBody"))
    ok("plant panel lists all four processes", all(x in s.inner_text("#hoBody") for x in ("Isomerisation", "Esterification", "Saponification", "Dehydrogenation")))
    s.wait_for_timeout(1500); s.evaluate("PLS_T=0;loadState().then(refreshAll)"); s.wait_for_timeout(1500)
    ok("plant panel includes Column and Flaker", "Column" in s.inner_text("#hoBody") and "Flaker" in s.inner_text("#hoBody"))
    pr = s.locator("#hoBody input.remin"); ok("plant panel has a remark box for each equipment", pr.count() >= 4, pr.count())
    pr.first.click(); s.keyboard.type("checked by sva"); s.wait_for_timeout(200)
    s.evaluate("loadState().then(refreshAll)"); s.wait_for_timeout(900)
    ok("plant remark is editable and survives refresh", s.locator("#hoBody input.remin").first.input_value() == "checked by sva")
    # roster
    for _ in range(2):
        s.locator(".rssec:has-text('Isomerisation') button:has-text('Add operator')").click(); s.wait_for_timeout(300)
    sels = s.locator(".rssec:has-text('Isomerisation') select"); sels.nth(0).select_option("opa"); sels.nth(1).select_option("opb")
    s.locator(".rssec:has-text('DCS') button:has-text('Add operator')").click(); s.wait_for_timeout(300); s.locator(".rssec:has-text('DCS') select").nth(0).select_option("opc")
    ok("panel shows numbered rows and the 7 sections", "1)" in s.inner_text(".rssec:has-text('Isomerisation')") and s.locator(".rssec").count() == 7, s.locator(".rssec").count())
    s.get_by_role("button", name="Save operators on duty").click(); s.wait_for_timeout(1200)
    ok("supervisor saved the roster", any("Operators on duty saved" in m for m in DLG), DLG[-2:])
    ok("operator dropdown list now shows only ticked operators (opc not on duty)", s.evaluate("rosterOps('Isomerisation',true).join(',')") in ("opa,opb", "opb,opa"), s.evaluate("rosterOps('Isomerisation',true).join(',')"))
    s.check("#plInc_svb"); s.get_by_role("button", name="Submit plant handover").click(); s.wait_for_timeout(1500)
    ok("plant handover submitted and waiting", "whole-plant handover" in s.inner_text("#hoBody") and "is waiting" in s.inner_text("#hoBody"), s.inner_text("#hoBody")[:300])
    v = login(b, "svb")
    ok("incoming supervisor sees the plant report with the remark and the operators on duty", "checked by sva" in v.inner_text("#hoBody") and "opa" in v.inner_text("#hoBody") and v.get_by_role("button", name="Accept charge").count() == 1, v.inner_text("#hoBody")[:200])
    v.get_by_role("button", name="Accept charge").click(); sign(v)
    ok("supervisor accepts plant charge", "Confirmed" in v.inner_text("#hoBody"))
    ok("no JS errors", not errs, errs)
    print("\nD1 UI TOTAL %d  FAILED %d" % (N[0], F[0]))

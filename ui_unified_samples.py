import json, os, urllib.request, urllib.error, datetime
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:5055"
N = [0, 0]
errors = []

def ok(label, condition, detail=""):
    N[0] += 1
    N[1] += 0 if condition else 1
    print(("PASS " if condition else "FAIL ") + label + ((" | " + str(detail)[:250]) if not condition else ""))

def http(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Session"] = token
    req = urllib.request.Request(URL.rstrip("/") + path, method=method,
        data=json.dumps(body).encode() if body is not None else None, headers=headers)
    try:
        with urllib.request.urlopen(req) as res:
            return json.load(res)
    except urllib.error.HTTPError as exc:
        return json.load(exc)

def login_api(uid, password):
    result = http("POST", "/api/login", {"id": uid, "password": password})
    token, current = result["token"], password
    if result["user"]["mustChange"]:
        current = password + "9x"
        http("POST", "/api/change-password", {"old": password, "new": current}, token)
        result = http("POST", "/api/login", {"id": uid, "password": current})
        token = result["token"]
    return token, current

admin, admin_pw = login_api("admin", "admin123")
operator, operator_pw = login_api("operator", "operator123")
http("POST", "/api/masterlists/material", {"name": "UI-UNIFIED-MATERIAL", "density": "0.88"}, admin)
http("POST", "/api/masterlists/equip", {"name": "UI-UNIFIED-TANK", "equipment_id": "UI-UNIFIED-TANK-01",
     "equipment_type": "Tank", "moc": "SS316", "material_name": "UI-UNIFIED-MATERIAL",
     "capacity_l": "1000", "last_calibration_date": "2026-12-01", "next_calibration_due": "2027-12-01"}, admin)
http("POST", "/api/masterlists/test", {"name": "GC UI Unified", "unit": "Pass / Fail"}, admin)

start = (datetime.datetime.now() - datetime.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
draft = http("POST", "/api/drafts", {"process": "Isomerisation", "payload": {
    "reactor": "R-301F", "operator": "operator", "shift": "A", "startAt": start,
    "checklistDone": True, "inp": {"alphaPinene": 11000, "slurryAP": 100,
    "tio2FreshCharge": 12, "tio2SpentCharge": 18, "feedPct": 95}},}, operator)
started = http("POST", "/api/drafts/%d/start" % draft["id"], {}, operator)
batch_no = started["batch"]["no"]

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROME"), args=["--no-proxy-server"])
    page = browser.new_page(viewport={"width": 1400, "height": 900})
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(URL)
    page.fill("#loginUser", "admin")
    page.fill("#loginPass", admin_pw)
    page.click("#loginGate button.btn")
    page.wait_for_timeout(1500)
    if page.locator("#mpOld").is_visible():   # first sign-in offers to set an MPIN; not needed here
        page.click("#modalBody button:has-text('Later')")
    page.click("#nav button[data-page=samples]")
    page.wait_for_timeout(1600)

    sources = page.locator("#smSource option").all_text_contents()
    ok("all five sample sources are available", all(x in sources for x in ["Reactor", "Column", "Flaker", "Tank", "Other"]), sources)

    page.locator("#smProc").select_option("Isomerisation")
    page.wait_for_timeout(500)
    page.locator("#smBatch").select_option(batch_no)
    page.wait_for_timeout(1000)
    ok("Reactor sample types are populated from BMR", page.locator("#smSampleType option").count() > 1)

    page.locator("#smSource").select_option("Column")
    page.wait_for_timeout(300)
    column_types = page.locator("#smSampleType option").all_text_contents()
    ok("Column types are Top, Feed, Reflux and Bottom",
       column_types[-4:] == ["Top", "Feed", "Reflux", "Bottom"], column_types)
    ok("Column process defaults to Recovery",
       not page.locator("#smAreaProcessField").is_hidden() and page.locator("#smAreaProcess").input_value() == "Recovery")

    page.locator("#smSource").select_option("Flaker")
    page.wait_for_timeout(500)
    ok("Flaker sample type is manual", not page.locator("#smSampleTypeText").is_hidden())

    page.locator("#smSource").select_option("Tank")
    page.wait_for_timeout(900)
    ok("Tank comes from Equipment Master", "UI-UNIFIED-TANK-01" in page.locator("#smAreaEquip").inner_text())
    ok("Tank product is linked to Material Master",
       page.locator("#smAreaEquip option").count() > 1)
    page.locator("#smAreaEquip").select_option("UI-UNIFIED-TANK-01")
    ok("Tank product name is auto-filled",
       page.locator("#smProduct").input_value() == "UI-UNIFIED-MATERIAL")
    ok("Tank has no batch number field",
       page.locator("#smBatchField").is_hidden() and page.locator("#smBatchDisplayField").is_hidden())

    page.locator("#smSource").select_option("Other")
    page.wait_for_timeout(700)
    ok("Other exposes manual batch and sample type",
       not page.locator("#smOtherBatchField").is_hidden() and not page.locator("#smSampleTypeText").is_hidden())
    ok("GC is checked by default",
       page.locator(".smTestCheck[data-kind='extra'][value='GC UI Unified']").is_checked())

    for width in [375, 768, 1024, 1400]:
        page.set_viewport_size({"width": width, "height": 900})
        page.wait_for_timeout(250)
        metrics = page.evaluate("() => {const e=document.querySelector('#samplePanel');const r=e.getBoundingClientRect();return {left:r.left,right:r.right,scroll:e.scrollWidth,client:e.clientWidth};}")
        ok("Send Sample form fits %dpx viewport" % width,
           metrics["left"] >= -1 and metrics["right"] <= width + 1 and metrics["scroll"] <= metrics["client"] + 20, metrics)

    ok("no browser JavaScript errors", not errors, errors)
    browser.close()

print("TOTAL", N[0], "FAIL", N[1])
raise SystemExit(1 if N[1] else 0)

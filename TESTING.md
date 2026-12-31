# Mangalam V4C2 - test report (single e-BMR screen)

Run on a throw-away PostgreSQL 16 on the developer's test computer (not your plant server).

| Suite | Result |
|---|---|
| `test_c2.py` (auto-save, signed-value corrections, step values/times, sample from step, QA/Manager final slots) | 38 checks, 0 failed |
| `ui_c2.py` (Chrome, Isomerisation: list, New Batch, Start Batch, steps, signatures, readings, final sign-off, full sheet) | 26 checks, 0 failed |
| `ui_c3.py` (Chrome, Esterification and Saponification started from the e-BMR; Dehydrogenation source panel) | 16 checks, 0 failed |
| `ui_b.py` (BMR Master editor incl. entry fields and sample checkbox, then the e-BMR and print) | 23 checks, 0 failed |
| `test_b.py` 47, `test_c.py` 48, `test_cf.py` 109, `test_p2.py` 74, `test_p3.py` 85, `test_s3.py` 85, `upgrade_p3.py` 15, `ui_c.py` 10, `ui_p3.py` 89 | all pass |

Changed on purpose in old tests: master version numbers (documents + C2 layout = version 3) and the final sign-off slots (now QA + Production Manager). `ui_cf.py` was removed: it tested a Column/Flaker form that was redesigned in Phase 3 and had already stopped matching.
Not tested: real plant PCs, printers, Dehydrogenation start from the e-BMR with real Saponification batches in the pool (backend rules for it are covered by test_s3), more than one operator editing the same batch at the same second.

# Mangalam V4C - test report (MPIN)

Run on a throw-away PostgreSQL 16 on the developer's test computer (not your plant server).

| Suite | Result |
|---|---|
| `test_c.py` (new: MPIN set/change/weak, lockout and expiry, Admin reset, sign-on-behalf, quick switch, QA and manager final sign-off, numbered corrections) | 48 checks, 0 failed |
| `ui_c.py` (Chrome: MPIN dialog after password change, weak refusal, save, quick switch, reset action) | 10 checks, 0 failed |
| `test_b.py` 47, `test_cf.py` 109, `test_p2.py` 74, `test_p3.py` 85, `test_s3.py` 85, `upgrade_p3.py` 15 | all pass (old suites sign with the MPIN through `mpin_patch.py`) |
| `ui_b.py` 24, `ui_p3.py` 89, `ui_cf.py` 31 | all pass |

Notes: `test_s3.py` had been importing an old copy of the code; it now tests this build and its obsolete "Confirm consumption" checks (endpoint removed in V4B) were deleted. The old Phase-2 browser test `ui_p2.py` (and ui_s2/ui_s3) tested screens that no longer exist and were removed. Not tested: real plant PCs/printers, more than one person signing at the very same second, and the 5-minute lock was tested by moving the lock time back (not by waiting 5 minutes).

# Mangalam V4B – test report (BMR master)

| `test_b.py` (BMR master API: versions, signatures, roles, strike-through, new process, restart reload) | 47 checks, 0 failed |
| `ui_b.py` (Chrome: editor, save, eBMR 5 tabs, sign, print) | 24 checks, 0 failed |

Master version 2 is now loaded from the four BMR documents; the old suites were re-run on it: API 85, browser 89, upgrade 15, column/flaker 109, Stage 2 87, Phase 2 74 – all pass. Three old test values were updated on purpose because the documents changed them (catalyst 60 kg inside 1–70, the printed sign-off label, start times relative to now).

All earlier suites repeated on this build: API 85, browser 89, upgrade 15, column/flaker 109, Stage 2 87, Phase 2 74 – all pass.

# Test report of the section split (V4A)

Run on a throw-away PostgreSQL 16 on the developer's test computer (not your plant server) with the split code.

| Check | Result |
|---|---|
| Route list before vs after the split | the same 86 routes; only 2 added (`/js/…`, `/css/…`) |
| `test_p3.py` API | 85 checks, 0 failed |
| `ui_p3.py` browser (Chrome) | 89 checks, 0 failed |
| `upgrade_p3.py` (Phase 2 database upgraded, schema files run twice) | 15 checks, 0 failed |
| `test_cf.py` | 109 checks, 0 failed |
| `test_s3.py` | 87 checks, 0 failed |
| `test_p2.py` | 74 tests, 0 failed |

Not tested: real printers, Edge, Firefox, a real phone, the plant server itself. Old scripts `ui_cf.py`, `ui_p2.py`, `ui_s2.py` are for the old screens and were not run.

# Earlier report (Phase 3)

Run on a throwaway PostgreSQL 16 on the developer's test machine (not your server). Real counts:

| Suite | File | Result |
|---|---|---|
| API (page sizes, operator/shift, Column batches/serials/parameters/alerts/end totals/log data, Flaker shared suffix, handover content/remarks/incoming list, logo, menus, PDF/Excel logo) | `test_p3.py` (`runp3.sh`) | 85 checks, 0 failed |
| Browser (Chrome): logo, menus per role, Suggestions/Overtime tabs, page-size drop-downs, BMR print isolation, Column start→reading→sample→end→print (PDF text read), long log header repeat, Flaker shared suffix, Column handover, phone width 375 px | `ui_p3.py` | 89 checks, 0 failed |
| Upgrade from the Phase 2 database with Column / Flaker / reactor data, schema run twice | `upgrade_p3.py` | 15 checks, 0 failed |
| Earlier Column/Flaker/remarks/overlap suite (adapted: Column calls go through a small compatibility shim, "duplicate suffix" now expects success) | `test_cf.py` | 109 checks, 0 failed |
| Stage 2 suite | `test_s3.py` | 87 checks, 0 failed |
| Phase 2 suite | `test_p2.py` | 74 checks, 4 failed – the same 4 overtime-register checks fail on the Phase 2 build today; they assume a month with several days passed (test-data date issue, not a program change) |

BMR print isolation was proven by printing to PDF and reading the text: it does **not** contain `BMR RANGE KG`, `PRODUCTION RECORDS`, `Reports`, `Batch history`, the Admin Settings / Audit text or any other batch.

## Not tested / limits
* The older browser scripts `ui_cf.py`, `ui_p2.py`, `ui_s2.py` were written for the old menus and Column form and were **not** updated (`ui_p3.py` replaces them for the changed screens). `ui_s3.py` only prints information.
* `test_new.py` / `test_new3.py` are very old scripts bound to a fixed old folder and are not run.
* Printing was tested to PDF in Chrome. Real printers, Edge and Firefox were not tested. Page numbers "Page No. x of y" use the browser's page-margin feature (Chrome / Edge 131+).
* Phone width was checked for the new screens only (no sideways page scroll at 375 px); a real phone was not used.
* Excel header logo needs Pillow; without it the file is created without the logo (tested only with Pillow present).
* Load test of Phase 3 screens was not repeated (`loadtest.py` unchanged).
* Real plant data and your real printer paper size were not used.

# Earlier reports
# Mangalam V3 – Phase 2 test report (this version)

Run on the developer's test computer with a throw-away PostgreSQL 16 (not your plant server).

| Test | Result |
|---|---|
| test_p2.py – API: per-tab sessions, role permissions, manager department scoping, Admin fallback, suggestion visibility/attachments (type, content, 5 MB), overtime validations, approved-only totals, register xlsx (read back with openpyxl) and pdf, employee history maths | 74 checks, 0 failed |
| ui_p2.py – browser (Playwright, real Chrome): two users in two tabs of one browser, profile menu, User Management tab, lists/users/manager departments, suggestion + overtime with manager approval, register preview, Excel opened, PDF downloaded, per-tab sign-out, phone-width menu, no JS errors | 27 checks, 0 failed |
| upgrade_p2.py – database written by the previous (Column/Flaker) build, then this build started on it; old data kept, new features work on it | 19 checks, 0 failed |
| test_cf.py, test_s3.py – earlier API tests, unchanged | 109 and 87 passed |
| ui_cf.py – earlier browser test (helper adjusted for the new session token) | 31 passed |
| ui_s3.py – earlier scripted browser walk-through (user table step now goes via User Management) | ran to the end, no JS errors (it prints results, no pass count) |

How to repeat: start the test PostgreSQL, `python3 test_p2.py`, `bash runsrv.sh` then `python3 ui_p2.py`, `python3 upgrade_p2.py`.

## Not tested / limits
- Not tested on your Windows server or LAN, with Edge/Firefox/Safari, or on a real phone (only a 390 px wide Chrome window).
- Waitress thread count and load were not re-measured for Phase 2 (loadtest.py is unchanged).
- The PDF layout was checked for content and size, not by eye on paper. Long details may wrap into tall rows.
- Attachments are kept in the database; many large files will grow the database and backups.
- Sign-in tokens live in the server memory and the database; a server restart keeps tabs signed in until the inactivity timeout.
- Plain-text e-mail/notification to managers is not built (they see requests in their queue).

---- Older reports below ----

# Mangalam V3 – Test report: Column, Flaker, remarks, overlap, consumption (this version)

All numbers below were produced on the developer's throw-away PostgreSQL 16 + the real `app.py` (Flask test client) and a real Chrome browser (Playwright).
They are **not** a test on your server or with your real data.

| Test | File | Result |
|---|---|---|
| New API tests (Column, Flaker, remarks, overlap, consumption, access, handover, audit, backup) | `test_cf.py` | **109 passed, 0 failed** |
| Upgrade from the previous version's database (data created by the old files, then this build started on it) | `upgrade_cf.py` | **13 passed, 0 failed** |
| Browser run (admin setup, Column readings, Flaker entries with grade change, samples with remarks, QC flow, handover reject, overlap prompt, reports, column-only operator) | `ui_cf.py` | **31 passed, 0 failed**, no JavaScript errors |
| Earlier Stage 2 API tests re-run on this build | `test_s3.py` / `test_new3.py` / `test_new.py` | 85 + 27 + 27 passed; **2 expected failures** – they call the removed *Confirm consumption* endpoint (now 404 by design) |
| Earlier Stage 2 browser run re-run on this build | `ui_s3.py` | passed to the end (tab count check updated 4 → 6), no JavaScript errors |
| Imported Isomerisation data (36 batches) – overlap check | manual SQL | 0 overlaps |

What `test_cf.py` covers: Column batch number `yymmdd` and reuse across shifts; limits → supervisor alert (and not visible to the operator); reading interval alert and its
auto-clear; disabled column; Flaker batch number `suffix/yy/code/0dd`; missing month code refused; bags = TO−FROM+1 and kg; running total carries on; new grade → new batch number;
06:59 / 07:00 / 03:00 production-day boundary; bad ranges; sample remarks (sent and result) stored and returned; A.R. counter shared; component total rule; limits → out-of-limit alert;
QC reject / modify / approve; Flaker sample reminder; consumption filled from the BMR and the confirm endpoint gone; complete → verify → release without confirmation; overlap blocked,
blank remark refused, allowed with remark (audit + supervisor alert + listing), cancelled batch ignored, start exactly at the previous end OK, edit into another batch blocked,
other reactor unaffected, Isomerisation too; process access per area; Column and Flaker handover (snapshot content, reject → alert, confirm with signature); audit entries; backup export.

## Not tested / limits (be aware)
* No test on the real plant PCs, with real operators, or with more than the throw-away data. The load test (`loadtest.py`) was **not** re-run for this version.
* Phone / tablet screen sizes were not checked.
* A Column / Flaker user whose process-access list contains only areas (no reactor process) was tested through the API and the browser (Column-only operator lands on the Column page); the other pages for that user were not walked through.
* The Reports page for areas shows a date range of readings / entries and samples; there is no chart.
* Flaker bag-number ranges are not cross-checked for gaps or duplicates between entries (the suggestion FROM = previous TO + 1 is only a suggestion).

---

# Mangalam V3 – Test checklist (Stage 2)

Tick each line on the real plant server before go-live. "Result" is what you saw; write the date and your name.

| # | Test | How | Expected |
|---|---|---|---|
| 1 | Login / logout | Sign in with each role, log out | Menu matches the role; log out returns to sign-in |
| 2 | Wrong password | Wrong password 5 times | Message each time; account locked for 5 minutes |
| 3 | Unauthorised access | Operator opens `/api/users` or `/api/audit` in the address bar | "Not permitted" – nothing shown |
| 4 | Role permissions | Operator tries *Verify*, QC Operator tries *Approve* | Buttons absent; server refuses if forced |
| 5 | Duplicate batch | Start two batches on the same reactor | Second refused: reactor occupied |
| 6 | Two users, one reactor | Two operators press Start Batch on the same reactor together | Only one batch is created |
| 7 | Simultaneous editing | Two PCs open Update BMR of the same batch; save on PC 1, then PC 2 | PC 2: "changed by someone else"; its entries stay on screen |
| 8 | Draft auto-recovery | Save Draft, close browser, sign in again | Draft is listed and opens with all values |
| 9 | Network cut while saving | Unplug the LAN cable, press Save | Red banner, "Save failed"; values stay; after reconnect save works |
| 10 | Out-of-spec result | QC enters a result outside the control point | Red, QC Supervisor alert, not approved in bulk |
| 11 | Release with pending QC | Try Final Batch Release before last sample approval | Button disabled / refused |
| 12 | Process access | Admin limits an operator to Isomerisation | Operator sees only that tab; other processes refused by the server |
| 13 | R-501 → R-601 | Take more kg than left from an R-501 batch | Refused with the kg left |
| 14 | Split | One R-501 batch into two R-601 batches | Both allowed; "awaiting transfer" kg falls; trace shows both |
| 15 | R-601L size | Start R-601L with 7000 kg and with 9500 kg | Both refused (8000–9000) |
| 16 | Readings | Enter vacuum/pressure outside limits | Alert to Production Supervisor stays open until closed with a note |
| 17 | Audit | Open Audit Trail after the above | Every action listed with user, time, before/after |
| 18 | Export | Export batches / trace CSV | Dates DD/MM/YYYY HH:MM; numbers match the screen |
| 19 | Refresh in the middle of entry | Press F5 on the BMR form with a saved draft | Draft can be reopened; nothing is lost that was saved |
| 20 | Session expiry | Leave the page idle for the Admin session time | Signed out with a message |
| 21 | Large data | Create 200+ batches/samples (or use the real history) | Pages stay quick; lists load 25 at a time |
| 22 | Phone/tablet | Open from a phone on the LAN | Layout fits; forms usable |
| 23 | Error recovery | Stop and restart the server while PCs are open | Red banner, then normal again without re-login if inside session time |
| 24 | System health | Supervisor presses *System health* | Database connected, response time, last save shown |
| 25 | Search | Type a batch number, reactor or A.R. number | Matching batches listed (only processes you may see) |

## Performance plan (5, 10, 25, 50 users)
Run on the server PC while normal work is paused:
```
python loadtest.py --url http://192.168.1.141:5000 --user supervisor --password <password> --users 5  --seconds 60
python loadtest.py --url http://192.168.1.141:5000 --user supervisor --password <password> --users 10 --seconds 60
python loadtest.py --url http://192.168.1.141:5000 --user supervisor --password <password> --users 25 --seconds 60
python loadtest.py --url http://192.168.1.141:5000 --user supervisor --password <password> --users 50 --seconds 60
```
Write down median / 95th percentile / slowest and the number of errors for each run. A comfortable result for a plant LAN is a 95th percentile under about one second with no errors; decide your own limit.

## What was measured by the developer (test computer, not your server)
See the delivery message. These numbers belong to that test computer (2 CPU cores, PostgreSQL on the same machine, small data set) and say nothing certain about the plant server.


## Stage D1 tests (developer run)
`test_d1.py` (handover and roster, 50 checks), `test_d2.py` (master lists, pick rule, rename everywhere, upgrade of an older database, 41 checks), `ui_d1.py` (handover screens), `ui_d2.py` (Master Data tiles, lists, tick boxes, typed dates). Each UI test needs a fresh server: `runsrv.sh`.

## Stage E1 tests (developer run)
API: test_b 47, c 48, c2 38, cf 109, p2 74, p3 85, s3 85, d1 50, d2 41, upgrade_p3 15, e1 27 (new).
UI: ui_b 23, c 10, c2 26, c3 16, p3 89, d1 21, d2 22, e1 19 (new). Test computer, not your server.
Changed expectations: "Actual consumption" no longer printed; Master Data has 8 tiles.
Limits: Column automatic shift log, Flaker QC view / Flaker BPR, five-tab layout and the rich text editor are NOT in this build.

## Stage E2 smart BMR tests (developer run)
API: test_b 47, c 48, c2 38, cf 109, p2 74, p3 85, s3 85, d1 50, d2 41, upgrade_p3 15, e1 27, sm 14 (new) = 633.
UI: ui_b 23, c 10, c2 26, c3 16, p3 89, d1 21, d2 22, e1 19, sm 13 (new) = 239. Developer test computer, not your server.
Changed expectations: Isomerisation master is v4 (smart), step 3 quantity key is q1, Isomerisation yield B comes from the first QC sample.

## F1 (layout)
ui_f1.py checks the phase tabs and the steps table (8 checks). Run with: bash runui.sh ui_f1

## F2 (rules)
test_f2.py (24 checks): start with reactor and time only, steps signed in order, N/A on conditional steps, A.R. before signing, tables under steps. ui_f1.py now has 10 checks.

## F4 – BMR format (this build)
The e-BMR screen and the print both use the BMR table: No. | BMR instruction | Date & time | signatures. Phase tabs (Charging, Reaction ...) plus "Yield and batch action".
Removed: Full sheet tab, old tab layout code, the Limits & Rules page (Master Data now has 7 tiles), the old BOM-at-start form.
Run order: API suites test_b test_c test_c2 test_cf test_d1 test_d2 test_e1 test_p2 test_p3 test_s3 test_sm test_f2 test_f3, then UI suites one at a time (never two at once - they share port 5055).
Last result: all API suites and UI suites pass.
Assumptions: 75 % yield limit, supervisor signs main step rows only. Column and Flaker real-app screens are the next build.

## F5 – new-batch screen as the mock-up
Tab 1 = Pre-start checklist (tick boxes), Reactor selection (buttons), Basic instruction (stored in the BMR header notes), one Start bar. All six tabs are shown, later ones locked until Start. Master versions move up by one (basic instruction text). All API and UI suites pass.

## F6 – BMR as the approved screens
Step table: No. | BMR instruction | Date & time | Operator | Supervisor, section buttons, "sign all waiting". Start bar has no operator or time. Bill of material has no signatures (a quantity locks when the operator signs the step it is linked to). Readings and sample tables sit under their steps. Instruction wording of Isomerisation and Esterification taken from the approved screens (one-time master version "Stage F6", older versions stay in history). Saponification and Dehydrogenation master step lists still differ from their mock-ups (33 vs 36, 16 vs 17 steps): next stage.
All API and UI suites pass.

## F7 / F8
F7 correction cards (ui_f7): per step, current value, whole history (Original, Correction 1..n: previous, corrected, reason, operator e-sign, server time, status), Correct form. Takes effect at once; every correction record carries step, field, old, new, status.
F8: Saponification (36 rows) and Dehydrogenation (17 rows) step lists as the approved screens; instruction rows (ins) are not numbered or signed; wording, drop-downs and limits are in the text markers. Master version 8 for these two.

## F8b (fixes after review)
- Step rows show one Date & time and one pair of sign buttons; "Batch cycle time" panel removed (Remarks / deviations kept).
- Yield tab: one "Batch action" panel (Hold/Complete/Resume/Verify/Cancel by role) with the final sign-off. Order: Production Manager first, then QA (server refuses QA before manager, 409). Existing masters get a new system version with the new order.
- Dehydrogenation: new "Samples" tab (same samples as QC Samples; send sample form). Header shows "Started ...".
- Tests changed: test_b/test_c/test_c2 (order, versions), ui_c2/ui_f1 (sign buttons in sign columns, manager before QA).

## F9 (Admin BMR editor additions)
- Step instruction formatting toolbar (**bold**, *italic*, __underline__, bullets, numbers, indent) shown on screen and print.
- Step time modes: From-To, one date and time, date only, time only, none. "Can be signed only after step N" per step.
- Revision number is in the Header card; every save is a new version with reason and signature. test_f9.py covers these.
- Not built: custom yield formula, material codes, QC tests (by decision / later).

## F11 (Admin "edit BMR" page in the approved layout)
- New file static/js/98_bmr_editor.js replaces the old card editor: equipment lists, yield settings (standard / custom formula, precision, automatic on/off), checklist, basic instruction, custom dropdown lists, sections with steps (toolbar, step setup, insert chips, sign mode, table), BOM / tables / limits / deviation, final sign-off slots, revision, preview, Save & apply.
- Masters now keep sections (step.sec), lists, yieldCfg; step.signMode 'op' = operator only. Existing masters got a new system version with their sections (version numbers +1).
- test_f11.py covers the new settings. The custom yield formula is saved and wired in recalc_yield but not covered by an end-to-end test yet.

## F12 (Column log sheet, Column editor, custom yield parts)
- New section sections/clog.py + schema/140_clog.sql + static/js/99_column_log.js. 8 columns seeded from the plant log sheets (603C1 inactive).
- Operator page "Column Log": column tabs, shift tabs (I / II / III / Daily totals and QA review), 8 hourly rows, hour sign (MPIN), shift totals, Done By then Checked By / Reviewed By, daily sign order Done By, Checked By, QA, Table 01 linked to the QC Samples flow (A.R. and results read only). Admin page: Master Data, Column Log Sheets (General, parameters, shifts and totals, components, sign-off, preview, validation, unsaved-change guard, change log).
- Custom yield formula: choices for D, A, product D x E/100 and feed A x B/100 with component lists for B and E; test_s3 shows it equals the standard Isomerisation yield.
- Tests: test_clog.py, ui_clog.py; test_s3 and ui_d2 updated.

## F13 – visual theme ("controlled record sheet")
static/css/theme.css (loaded after app.css) + bundled Barlow fonts in static/fonts (works offline on the plant LAN). JS: signed = stamp (ebWho, clWho), stage counts on BMR tabs (e2TabCount), signed/current rows in the Column Log, "Needs you now" panel. All UI suites re-run: pass.

## F14 – Column cards on the Dashboard
GET /api/clog/dashboard; Dashboard > Column tab shows one reactor-style card per active column (status, last reading, total production today, latest QC analysis, "Update log sheet" opens the log sheet). Flaker unchanged (skipped by decision). test_clog 46, ui_clog 20.

## F15 – roster per section, Column area, BMR popup
Operators on duty per section (7 incl. DCS, several rows each, shown on dashboards, filters Switch user/Signing as); Column area = cards + handover + reports (readings/QC pages removed, Column Log Sheet only); batch popup: single "Open BMR" button, no "Update BMR"; cancel button text colour fixed; From/To aligned; palette A (deep petrol and brass) chosen and fixed. Suites: test_d1 56, test_clog 46, ui_d1 22, ui_p3 53, ui_e1 19, ui_clog 21.

## F16
Column Log nav between Batch/BMR and Shift Handover; Reports: overlap panel removed (API and the start-batch overlap remark rule stay); Column card without Signed n/24; js/100_rich_text.js: formatting toolbar on every textarea (not the BMR editor) and formatted display of **bold** __underline__ *italic* lists. ui_rt 5.

## F17
Formatting toolbar removed from general text boxes (BMR editor toolbar stays). Correction card redesigned: strike-through chain with footnotes (1)(2)(3), one card per field, reason + e-sign under each footnote. BMR table: Date & time column widened so stamps no longer overlap.

## F18
Table corrections: log-table cell (op logCorrect) and readings-table value (op readingCorrect, readings now carry id) with strike-through + numbered footnote cards (js/101_table_corr.js). Calendar pop-up button removed from all date fields (type or press Now). ui_c2 25.

## F19
Correction: pencil icon instead of Correct button; correction cards collapsed behind a pencil toggle with count (steps and tables). ui_f7 6, ui_c2 25, ui_f1 9.

## F20
- test_f20.py (API, 32 checks): Raw Material Ledger list chosen by Admin, view-only per process, highlighted sums with spec + alert.
- ui_f20.py (16 checks): Logsheet rename, no blink on shift change, calendar button, Samples page, material picker, access modal, sums editor.
- ui_b / ui_p3 now stub window.print before clicking Print (headless Chrome otherwise blocks page.pdf).
- F21: one solid petrol Sign button (✍) everywhere; correction footnotes panel collapsed.

## F22 – Dehydrogenation as in the approved draft (BMR/CAM/24)
- Limits: IBO NMT 5 %, temperature 190–198 °C, pressure 0.1–0.5 kg/cm² (new Dehydrogenation master version, upgrade_f22_deh).
- One copper oxide table (date & time, type, A.R./batch no., CuO kg, xylene kg, operator sign) under steps 4, 9, 10; Xylene A.R. required before operator signs step 4.
- Source batches table (QC IBO/Camphor/Xylene, operator sign per row, total 8000–12000 kg); readings with operator sign and total reaction time; IBO rounds + highlighted Table 2 under steps 7 and 11; xylene block under step 13; yield worksheet (A, B, yield, NLT 75 %).
- Only the operator signs source/catalyst/reading rows. Tests: test_f22.py (21), ui_f22.py (14); test_b, test_f2, test_s3 expectations updated.
- Note: the double-click guard ignores a second click on the same button within 700 ms (tests wait 1 s).

## Start/Edit page, version history, saving, calendar icon
`ui_dev123.py` (Playwright, 58 checks). Needs the app running on 127.0.0.1:5055 with a fresh database; set `CHROME` to use a specific Chromium build. Run: `python3 ui_dev123.py`

## MTCMS V4F22 policy administration (new; verification pending)

### Database-independent validation
Run from the repository root:
```bash
python -m unittest -v test_mtcms_policy test_mtcms_client
```
These tests validate policy input rules and the fail-closed HTTP adapter. They do not validate a live MTCMS service.

### Disposable PostgreSQL / API checks
Use a new, synthetic database and run the normal application startup so `schema/160_mtcms_policy.sql` is applied. Verify:
1. Admin can list policies; non-Admin receives HTTP 403.
2. Admin can create a draft with company/plant, department and designation scopes.
3. Non-empty sub-department or individual-shift scopes are rejected until the employee source provides those fields.
4. Admin can edit a draft with a reason; active and superseded versions cannot be edited.
5. Activation requires a reason; the former active policy remains visible as superseded.
6. Every create/edit/activation action appears in the audit trail.
7. The Master Data `Training Policy (MTCMS)` tile and its create/edit/view/activate actions work in Chromium.
8. Direct API calls remain Admin-protected; hiding the tile is not the authorization control.

### Integration boundary
Do not mark MTCMS complete based on these checks. A separate MTCMS service/worker is still required for programme catalogues, employee assignments, attendance, assessments, approvals, validity/expiry, reminders and qualification decisions. V4F22 manufacturing authorization remains unenforced until the approved operation matrix and live service contract are verified.

**Current test status for the earlier policy change:** Not run at the time of that change. The legacy P0 workflow checks out `p0-sample-management`, not this branch.

## MTCMS Phase 2 adapter hardening (2026-12-31)

The following V4F22 adapter regression cases were added:
- JSON `decision` values that are arrays/objects return `mtcms_invalid_response` and never raise an unhandled exception.
- Loopback HTTP is rejected by default and in production; it is allowed only with `APP_ENV=development` (or `FLASK_ENV=development`) and `MTCMS_ALLOW_HTTP_LOOPBACK_DEV=1`.
- Remote plain HTTP remains rejected.

Run from the repository root:
```bash
python -m compileall -q mtcms_client.py sections/admin.py
python -m unittest -v test_mtcms_client test_mtcms_policy
```

A branch-specific workflow, `.github/workflows/mtcms-adapter-verify.yml`, checks out `feature/mtcms-integration`, compiles the adapter/policy modules and runs these database-independent tests. It does not run the separate MTCMS resource-service, media-storage, malware-scan, browser or disaster-recovery tests; those remain blocked until the MTCMS service is available.

**Execution status:** Passed in [GitHub Actions run #1](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/53004121892) on tested commit `0068515158553f4c01a4c8e90696d15c1ea1baa3`. Dependency installation, compile check and `python -m unittest -v test_mtcms_client test_mtcms_policy` all completed successfully. The final branch HEAD later advanced to `f9b8256bcf07fb521548c0373abbdfdcde90f45f`; comparison confirmed only documentation files changed after the tested commit, with the code and test files unchanged.

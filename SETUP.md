# Mangalam V4E2 – Smart BMR (Isomerisation first)
Update: stop the server, copy this folder over the old one (keep your database), start again. A new Isomerisation BMR version is added automatically (v4); nothing else is touched.
Step text can now carry live markers. In the BMR editor (Master Data -> BMR Documents) use the Insert buttons under a step; a preview shows the sentence:
- {reactor}  - the batch's own reactor (e.g. R-301F). Nobody picks it.
- {choice:SF-301F|SF-302F}  - a dropdown inside the sentence; the choice is saved with the batch and printed.
- {qty:10000-12000 kg}  - a number box with limits, red outside. Charge step quantity fills the Alpha Pinene BOM line (entered once).
- {sum:Tricyclene+Camphene|last}  - sum of QC components of the batch's first or last approved sample.
Isomerisation steps 3 and 11 use these. Yield worksheet (tab 5): A batch size, B = (alpha+beta+T+C) % of the FIRST sample, C = A x B / 100, D quantity manufactured, E = T+C % of the LAST sample, F = D x E / 100, Yield = F / C x 100, limit NLT 60 %.
NOT done yet: Start Batch with reactor + time only (the charged quantity must still be typed on the BOM tab before starting), sample-round rows and 2-hour reading reminders inside steps 7-8, tank calibration (420) moved into Master Lists, steps in strict order, Esterification/Saponification/Dehydrogenation/Column/Flaker smart versions, and E1b items (Column shift log, Flaker QC view/BPR print, five-tab layout).

# Mangalam V4E1 – e-BMR fixes, Create Sample, Admin display options
Update: stop the server, copy this folder over the old one (keep your database), start again. New schema `130_e1.sql` is applied automatically.
What is new (full list in TESTING.md):
- Reactor click window: Admin chooses what it shows (Master Data -> Display & Alerts). Shows BMR step progress with sign buttons, supervisor "Sign all waiting" (one MPIN), Create Sample (operator: own section only; all sections viewable read-only), BMR log sheet.
- Create Sample button (dashboard and window). In-process samples are "guide only"; feed and final samples are checked against limits.
- e-BMR: per-step timing (from/to, single time, none), equipment dropdown in a step, quantity entered once (step linked to BOM), tables after a step, red out-of-range quantities, "Actual consumption" table and "eBMR (5 steps)" button removed, Operator/Shift line removed.
- Extra QC tests with their own limits (e.g. SAT %), Master Lists -> tests.
- QC View Groups (T+C shown together) and highlight rules, view and print only.
- Notification bell for everyone; Admin sound on/off and volume.
- Reports: idle/utilisation filters (process, start, end) with "Page X of Y"; overlap check gap, cancelled option and filters.
Not in E1 (still to do): Column automatic shift log and Admin shift times, Flaker QC result view and "Flaker BPR" print, QC result print button wiring in the QC page, the five-tab layout. Editor and approval chain are Stage E2/E3.

# Mangalam V4D1 – Master Data, shared lists, shift handover rebuild

**What changed for the user**
* **Shift Handover (operator)**: hand over to 1–3 incoming operators (tick boxes). **Any one** of them accepts with his own MPIN and takes charge; the others see "Accepted by …". Until someone accepts, the outgoing operator stays in charge. The sender can cancel before anyone accepts. The remark box of each reactor is editable.
* **Whole-plant supervisor handover** (supervisor/admin): every reactor, Column and Flaker with status and an editable remark each, to 1–3 supervisors (any one accepts). The report shows the operators of his shift.
* **Shift roster**: inside the handover screen the Shift Supervisor, Manager or Admin ticks the operators on duty. Operator dropdowns (e-BMR operator, Sign as, Switch user) show only those; if nobody is ticked every active operator of that process is shown. The QC analysts list is set once by the QC Supervisor or Admin (Master Data → QC Analysts List).
* **Master Data** (one menu item; replaces "Admin Settings" and "BMR Master"): big tiles – Master Lists, BMR Documents, Column & Flaker Setup, Users & MPIN, Backup, QC Analysts List. One Back button.
* **Master Lists**: QC components, Equipment and Materials are written once. BMR, Column and Flaker pick from them (tick boxes / dropdown); a name that is not in the list cannot be typed. **Rename** (Admin, with a reason) shows the new name everywhere – settings, every BMR master version, QC sample results, Column and Flaker setup, batches, reactor status, raw-material ledger; the audit trail keeps the old name. Names used by a formula (IBA, IBO, Camphor, Xylene …) are marked "fixed" and cannot be renamed or switched off.
* On the first start every name already in use is copied into the lists (nothing is lost). Look-alike names (e.g. "Tulsion T66" / "tulsion t66") are shown on the Master Lists page for you to confirm; rename one so both match.
* QC component names now follow the documents for Saponification and Dehydrogenation (T+C → "Tricyclene / Camphene", IF-OL → "IFA-OL", IF-ONE → "IF-ol / IF-One"); existing samples and settings are renamed automatically. Saponification gets the component "Others".
* Saponification washes record **SAT %** as a value with the limit NMT 0.02 % (red when above). "Fresh Xylene (If required)" 500–1500 kg (1000 ± 500) is a BOM line.
* Dates are typed as dd/mm/yyyy (or dd/mm/yyyy hh:mm) with a calendar button.
* The server now uses 16 threads (was 8).

**Not changed (decisions kept):** Esterification QC names (IBA, Acid, IFA …) are tied to its yield formula and stay as they are; Pure Camphene stays 4000–6000 kg; Dehydrogenation pressure 0.0–0.5 and IBO NMT 2 %.

---
# Mangalam V4C2 – one e-BMR screen (replaces the batch form)

**What changed for the user**
* Menu **Batch / BMR** shows the list of batches of the chosen process and **New Batch**. There is no separate batch form any more: the e-BMR is the only form, laid out like your approved e-BMR page (top strip with BMR number-revision, batch number, dates, progress bar; tabs 1 Equipment & Pre-Startup, 2 Bill of Material, 3 Manufacturing Operations, 4 Catalyst & Process Logs, 5 Yield, Breakdown & Sign-Off, and View Full BMR Sheet).
* **New Batch**: choose the reactor (Equipment tab), operator from the list, start time, answer the checklist Yes/No, enter the used quantities in the BOM, then **Start Batch**. Nothing is saved before Start Batch (no drafts); the batch number is given then. Tabs 3-5 open after Start.
* **No Save button.** Every value is saved when you leave the field ("Saved hh:mm" at the top). A value that is already signed can only be changed with a reason + MPIN; the old value stays visible, struck through, with a numbered mark (①②③) listed at the bottom.
* Steps that carry entry fields (quantity, temperature, vacuum ...) have them under the step with red marks when outside the BMR range, From / To times and sign buttons. Steps that send a sample have a **Send Sample to QC** button; the QC Samples page works exactly as before and both give the same sample and A.R. number. QC results appear in Table 05, in the CCP warning and in the yield automatically.
* Top bar: **Switch user** dropdown (always needs that person's MPIN). **Sign as** another person: choose the person in the signature box and type their own MPIN.
* Final sign-off is **QA** and **Production Manager** only (Production Supervisor/QC sign the BOM and step slots).
* The BMR print now includes recorded step values, times, used quantities, yield, corrections and sign-off.
* BMR Master (Admin): each step now also has "Show a Send Sample to QC button" and "+ Add entry field" (label, unit, number/text, min, max).

**Install:** same as V4C (stop, backup, copy over, keep `.env`, start). The four BMR masters are upgraded automatically to a new version (entry fields, sample steps, QA + Production Manager final slots); running batches keep the version they started with. Admin-edited masters are not touched. New/changed files: `static\js\75_ebmr_page.js` (new), `static\js\70_bmr_master.js`, `static\index.html`, `static\css\app.css`, `sections\bmr.py`, `sections\batches.py`, `bmr_docs.py`, `sections\mpin.py`.

**Known limits (please read):** the entry fields on steps are derived from the quantities printed in each BMR text; check them for your documents and edit in BMR Master. Isomerisation follows your HTML page most closely; Esterification, Saponification and Dehydrogenation use the same screen with their own DOCX content.

# V4C notes (MPIN)

**What is new**
* Every e-signature (approve, verify, release, confirm handover, BMR signatures, corrections) now uses a personal **4-digit MPIN** instead of the account password.
* First time: after the forced password change the screen asks "Set your MPIN" (account password once + new MPIN). Profile menu -> MPIN changes it later (old MPIN needed). Easy MPINs (1234, 1111, 0000 ...) are refused.
* 5 wrong MPIN tries lock that MPIN for 5 minutes (audited). Admin: User Management -> **Reset MPIN** (user sets a new one at next signing).
* Signing for another person at a shared PC: choose the signer, they type **their own MPIN**; the record shows the real signer and the audit says "signed on behalf".
* **Quick switch user** (profile menu): this tab continues as another user after their MPIN; audited.
* New role **QA**: signs "Reviewed By (Quality Assurance)"; Production Manager signs the final sign-off.
* Changing an entered A.R. number or striking a log row needs reason + MPIN and is listed as numbered correction (1, 2, 3 ...) at the bottom of the BMR; the old entry stays visible.

**Install:** same as V4B - stop the server, backup, copy the folder over (keep your `.env`), start. New files: `sections\mpin.py`, `schema\100_mpin.sql`, `static\js\80_mpin.js`; changed: `core.py`, `app.py`, auth/users/batches/qc/handover/bmr sections, `static\index.html`, `static\js\10_core_session.js`, `50_...users.js`, `70_bmr_master.js`. The schema adds columns by itself on first start; nobody has an MPIN until they set it.

# V4B notes

Install exactly as below (V4A steps). New: `sections\bmr.py`, `schema\090_bmr.sql`, `static\js\70_bmr_master.js`; `sections\admin.py`, `sections\startup.py`, `app.py`, `static\index.html` changed. See `BMR_MASTER.md`. The database upgrade is automatic; existing batches are untouched.

# V4A notes

## What is new
Same screens and rules as Phase 3. The single big `app.py` and single big page are now many small files (see `SECTIONS.md`), so later updates replace only the section that changed.

## Install / upgrade (Windows)
1. Stop the server. Take a backup (pgAdmin or backup.bat).
2. In `D:\Mangalam_Production_Monitor` **delete the old `app.py`, `schema.sql` and `static\mangalam_production_v3.html`**, then copy in the new `app.py`, `core.py`, `pdefs.py`, `requirements.txt` and the folders `sections`, `schema`, `static`, `tools`. Keep your own `.env`.
3. `python -m pip install -r requirements.txt` (nothing new).
4. Start the server as usual. The database is upgraded automatically; nothing is lost.
5. Press Ctrl+F5 once in each browser (the page address now loads `index.html` with separate js/css files).

---
# Earlier notes (Phase 3)

# Mangalam V3 – Phase 3: logo, page sizes, BMR print, Column log sheet, handover remarks – Windows setup

## 0. What is new
1. **Company logo** on the sign-in page, the sidebar, every print view (BMR, Column log sheet, handover) and the headers of the Overtime register (PDF and Excel). If the Python imaging parts are missing the Excel/PDF still download, only without the logo (`python -m pip install -r requirements.txt` installs everything).
2. **Page size**: every list that is shown page by page (batch history, QC history, audit trail, trace, material ledger, handover logs, users, suggestions, overtime, Column/Flaker readings, entries and batches) has a *Per page* drop-down **10 / 15 / 20** (default 10). The server accepts only these three numbers. The choice is kept while the page stays open (not saved on disk).
3. **BMR print** prints only the selected batch: header with logo, batch / process / reactor, charges, readings, QC samples with remarks, yield, actual consumption (without the Admin range), cycle times and signature lines. No menu, tabs, Admin ranges, reports or other batches.
4. **Menus**: one **Suggestions** item (New Suggestion · My Suggestions · Approved Suggestions · Approval queue for Manager/Admin) and one **Overtime** item (My Overtime incl. request form · Approvals · Overtime Reports, the last two for Manager/Admin). Roles see exactly what they saw before.
5. **Operator name and Shift are no longer typed.** Operator = the signed-in user's name (Admin → User Management → Edit profile; if empty, the User ID). Shift is worked out from the time: A 07:00–15:00, B 15:00–23:00, C 23:00–07:00. Old records keep what was stored.
6. **Flaker**: grades may share one suffix. They then share the batch number `suffix/yy/monthcode/0dd` of the production day (07:00–07:00). Bags and kg, samples, reminders and handover are kept **per grade**.
7. **Column redesign** (see section 3).
8. **Handover**: Column handover shows the last value of every parameter and the running batch; Flaker handover shows this shift's bags and kg per grade and the total kg; a **Remark** can be written for every reactor, column and grade; the supervisor sees the same. The incoming-operator list contains only active operators assigned to that section (an operator with *no* process restriction counts as assigned to every section).
9. **Bulk users**: `tools/make_users_sql.py` (section 5).
10. A real bug from Phase 2 is fixed: the suggestion/overtime approve function had the same name as the QC approve function, which could break the QC *Approve / Reject* buttons. Renamed.

## 1. Install / upgrade (Windows)
1. Stop the server. Take a backup (pgAdmin → Backup, or `pg_dump`).
2. Replace in `D:\Mangalam_Production_Monitor`: `app.py`, `pdefs.py`, `schema.sql`, `requirements.txt`, the whole `static` folder, and add the new `tools` folder.
3. `python -m pip install -r requirements.txt` (adds nothing new if Phase 2 is installed; Pillow comes with openpyxl).
4. Start the server as usual. `schema.sql` is applied automatically and can be run again any time (it is idempotent).

## 2. What happens to existing data
* Column readings, samples and old yymmdd batch numbers are kept. Every old Column day becomes a *Completed* batch with its old number and its readings (old Temperature / Pressure values still show).
* Each existing column gets: the 10 standard parameters, interval 60 min, the 8 Table 01 components (only if it had none), print format `PRII037-F03-01` and an empty signature block. **Admin must set the batch prefix and product of each column** (Settings → Column & Flaker setup) before a new batch can be started.
* Flaker data is unchanged; the old "suffix already used" rule is gone.

## 3. Column – how it works
* **Admin** (Settings → Column & Flaker setup → Add / Edit column): name, product name, batch prefix, reading interval (default 60 min; an *overdue* alert is raised when no reading arrives in time), print format no., parameters (name, instrument tag, unit, optional min / max, order, on/off), Table 01 components (default Acetic Acid, Xylene, Tricyclene, Camphene, Low boilers, IFA, IBA, HB), and the signature block (Prepared / Checked / Authorised / Approved by – name and designation **stay empty** until Admin fills them).
* **Operator**: *Start batch* (column + product; one running batch per column) → readings every hour with all parameters and an optional remark → QC samples → *End batch* with Total Feed, Total Top Withdrawal, Total Bottom Withdrawal (kg) and *Checked by*.
* **Batch number** = `PREFIX/YY/MM/NNN`, e.g. `PIBA/P/26/12/001`; the serial restarts every month for each prefix and is generated when the batch starts.
* A reading outside min / max raises an alert for the Production Supervisor; parameters without limits never alert.
* **Print log sheet** (batch list → *Print log sheet*) follows the paper log sheet: logo, title, product, batch no, hourly table with tag and unit rows (header repeats on every page), totals, Table 01 analysis, Done By / Checked By / Reviewed By QA, signature block, Format No. and page numbers. Use Chrome or Edge → Print → Save as PDF.

## 4. Defaults chosen (tell me if you want them different)
* Page size default 10; allowed 10 / 15 / 20.
* A Column reading may leave some parameters empty (at least one value is needed).
* An existing column's missing prefix blocks *Start batch* with a clear message.
* Operator with no process restriction = assigned to every section for the incoming-operator list.
* Excel / PDF exports use the logo at about 150 px (Excel) / 120 pt (PDF).
* Sample can be sent for a Column only while a batch is running.

## 5. Bulk user upload (tools\make_users_sql.py)
Prepare a sheet with the columns **Employee Code, id, Employee Name, Password, role** (optional Designation, Plant, Department, Email); roles: admin, operator, supervisor, qc, qc_supervisor, manager. Run `python tools\make_users_sql.py users.csv` (or `.xlsx`); it writes `users_import.sql` with secure password hashes (the plain password is never written). Open the file in pgAdmin Query Tool and run it. Existing IDs are not overwritten; every user must change the password at first sign-in. Departments / plants / designations must already exist in Admin lists only if you use those columns.

---
# Earlier notes (previous builds)

# Mangalam V3 – Phase 2: profile menu, per-tab sign-in, Manager role, Suggestions, Overtime – Windows setup

## 0. What is new
1. **Profile menu** (top right): name, login ID or email, last login (DD/MM/YYYY HH:MM), Profile Details, Sign Out. Change password is inside Profile Details.
2. **Sign-in per browser tab.** Two different users can work in two tabs of the same browser. Signing out in one tab does not sign out the other. A new tab asks for sign-in. (A tab you *duplicate* copies its sign-in; that is a browser behaviour.)
3. Sidebar footer text and the BMR/product subtitle removed from the screens.
4. **User Management** is its own sidebar tab (Admin only) and is no longer inside Admin Settings. All old functions are kept.
5. New role **Manager**: Admin gives each Manager one or many departments. A Manager sees/approves only those departments' Suggestions and Overtime. Existing roles are unchanged.
6. **Suggestions**, **My Suggestions**, **Overtime Management**, **My Overtime**, **Overtime Reports** (monthly register in Excel and PDF, employee-wise history in Excel).

## 1. Install (Windows)
1. Stop the server. Take a backup (backup.bat).
2. Replace in D:\Mangalam_Production_Monitor: app.py, pdefs.py, schema.sql, requirements.txt, loadtest.py and static\mangalam_production_v3.html (also SETUP.md, TESTING.md).
3. Install the two new libraries (needed only for Excel and PDF files):
   `python -m pip install openpyxl reportlab`
   (or `python -m pip install -r requirements.txt`). If they are missing the register buttons show a clear message and everything else works.
4. Start the server as usual. The database upgrades itself on start (new tables and columns only; no existing data is touched).
5. Sign in as Admin and open **User Management**.

## 2. First-time set-up by Admin (nothing is pre-filled)
1. In User Management add the **Plant**, **Department** and **Designation** lists.
2. Edit each existing user's profile (button *Edit profile*): name, employee ID, email, designation, plant, department. Suggestions and Overtime need name and department in the profile.
3. Create Manager accounts (role Manager) and press **Departments** to tick the departments each Manager looks after.

## 3. Defaults chosen (tell me if you want them different)
- A suggestion or overtime request goes to the Manager(s) of the *submitter's department*. If a department has no Manager the **Admin** approves. A Manager cannot approve his own request; Admin can.
- Suggestion: pending and rejected ones are visible only to the submitter, the responsible Manager and Admin. Approved ones are visible to every signed-in user. Rejection needs a remark.
- Attachment (optional): pdf, png, jpg, xlsx, docx, max 5 MB, content is checked against the type. Stored in the database.
- Overtime: date cannot be in the future; shifts A / B / C / General; hours more than 0, at most 24, in steps of 0.5; one request per user, date and extra shift (a rejected one can be re-sent). Reasons: Extra Work, Reliever Absent, PH (Public Holiday), Other (then "Specify Other Reason" is required). Details are required for the first three reasons.
- Only **Approved** hours are counted anywhere (year totals, history, register).
- Employee *Remarks* and the Manager's approval remarks are separate. The register never shows Manager remarks. The employee can see the approval history (action, who, when, remark) of his own request.
- Register columns, in this order: Sr. No., DATE, NAME OF EMPLOYEE, DESIGNATION, DEPT, REGULAR SHIFT, EXTRA SHIFT, EXGRATIA-HOURS, REASON, DETAILS, REMARKS, with a total row. Reason "Other" is printed as "Other: <text>". Manager sees his departments, Admin sees all.
- Employee history: Previous Months, Current Month, Year-to-Date for the chosen month (default current month), plus the approved entries of the year up to that month; Excel download.
- Date fields in the Overtime form are the browser's own date picker (its display follows the browser/Windows language). Dates in lists and files are DD/MM/YYYY.
- Menus: operator / supervisor / QC roles keep their old pages and also get Suggestions, My Suggestions, My Overtime. Manager: Dashboard (read-only), Reports, Suggestions, My Suggestions, Overtime Management, My Overtime, Overtime Reports. Admin: everything.
- The BMR number and product name remain only as Admin data inside Admin Settings (master data); they are no longer shown elsewhere.

## 4. Upgrading from the previous build
Replace the files, install openpyxl and reportlab, restart. Old users keep their passwords; their new profile fields are empty until Admin fills them.

---- Older notes below (Column, Flaker and earlier stages) ----

# Mangalam V3 – Column, Flaker, sample remarks, no-overlap rule – Windows setup

Project folder: `D:\Mangalam_Production_Monitor\`  (same folder you already use)

## 0. What changed in this version
1. **Column and Flaker** – two new tabs after the four processes (Esterification, Isomerisation, Saponification, Dehydrogenation).
   They have only **Readings / Entries**, **QC samples** and **Shift handover** (plus a Reports page).
   * **Column**: Admin adds / edits / disables columns (Settings → *Column & Flaker setup*). Batch number = `yymmdd` (e.g. `261128`),
     one per column per day, shared by all shifts, created automatically by the first reading or sample of that column on that day
     (calendar date of the reading / sample time). A reading is date/time, temperature, pressure. Admin sets temperature and pressure
     min/max (empty until set) and a reading interval in minutes (empty = no reminder). A reading outside a limit raises an alert for
     the Production Supervisor. Every column has its own analysis component list (QC total counts down from 100; optional min / max per component).
   * **Flaker**: Admin manages **grades** (name, batch suffix, kg per bag, sample reminder hours, own component list) and a **month code for each of the
     12 months**, plus a default component list for grades that have none of their own. Batch number = `suffix/yy/monthcode/0dd`, e.g. `A/26/K/028`.
     The production day runs **07:00 → 07:00 next day**; a new grade starts a new batch number, the same grade on the same production day continues the same one.
     The operator enters time, grade, bag FROM and bag TO; the server calculates **bags = TO − FROM + 1** and **kg = bags × kg per bag**.
     The next entry suggests FROM = previous TO + 1 (editable). Running totals per batch carry on across entries and shifts.
     The sample reminder for a grade uses that grade's frequency.
   * Samples of Column / Flaker follow the same flow as the other processes: operator sends → QC Operator receives (A.R. number from the same counter) →
     enters results → QC Supervisor approves / rejects / modifies.
   * **Handover** for Column lists every column (last reading, readings in the shift, samples sent / pending). Flaker handover shows the shift production per grade
     (bags, kg) and the grand total kg. Shifts: A 07–15, B 15–23, C 23–07. Same submit → confirm / reject flow as the other processes.
2. **Remark on every sample (all six areas)** – optional text. The production operator can write one when sending the sample, the QC Operator when entering results.
   Both are shown in the QC tabs, history, batch details, reports and CSV.
3. **No-overlap rule** – two (non-cancelled) batches in the same reactor may not overlap in time. Checked when a batch is started, when its start time is edited
   and when it is completed (including back-dated times). Starting exactly when the previous batch ended is allowed. If there is a clash the operator is asked
   for a **mandatory remark**; the batch is then saved, the remark is stored on the batch and in the audit trail and the Production Supervisor receives an alert.
   Reports → *Batches that overlap in the same reactor* lists existing overlaps (see the SQL below).
4. **"Confirm actual consumption" is removed.** The actual quantities are the ones the operator types in the BMR; the Consumption table in the batch
   details now fills itself from them (Admin ranges still show red). Verify and Release never wait for a confirmation.
5. Process access (Settings → Users → *Process access*) now also lists Column and Flaker. An operator with an empty list sees everything.
   An operator who already has an explicit list (for example only Esterification) will **not** see Column / Flaker until Admin ticks them.

## 1. Replace these files
| File | Where | Note |
|---|---|---|
| `app.py` and `pdefs.py` | project folder | Both are needed. Rename your current `app.py` to `app_old.py` first |
| `schema.sql` | project folder (next to `app.py`) | Upgrades your existing tables in place; no data is lost |
| `mangalam_production_v3.html` | `static\` | Same page name as the last version – overwrite it |
| `requirements.txt` | project folder | Same packages as before |

**Before you replace anything:** run `backup.bat` (or Settings → *Download Data Export*) and keep that file. The upgrade only adds tables and columns,
but a backup before any update is the rule.

## 2. Upgrade steps
1. Run the backup (above).
2. Stop the server window (Ctrl+C), replace the four files, start the server again (`python app.py`).
3. On first start the new tables are created automatically (`col_equipment`, `col_readings`, `flaker_grades`, `flaker_entries`, new sample and batch columns).
   Existing batches, samples, consumption rows, handovers and the audit trail are untouched.
4. Sign in as Admin → Settings → **Column & Flaker setup**: add the columns, the grades, set the **12 month codes** and, if you want, the default Flaker
   components. **Until a month code exists, Flaker entries and samples for that month are refused** (nothing is guessed).
5. Settings → Users → Process access: tick Column / Flaker for the operators who work there.

## 3. Overlap listing – SQL (pgAdmin Query Tool, or use Reports → Check now)
```sql
SELECT a.reactor, a.batch_no AS batch_a, a.start_at AS a_start, a.end_at AS a_end,
       b.batch_no AS batch_b, b.start_at AS b_start, b.end_at AS b_end
FROM batches a JOIN batches b
  ON a.reactor = b.reactor AND a.batch_no < b.batch_no
 AND a.status <> 'Cancelled' AND b.status <> 'Cancelled'
 AND a.start_at < COALESCE(b.end_at, 'infinity'::timestamptz)
 AND b.start_at < COALESCE(a.end_at, 'infinity'::timestamptz)
ORDER BY a.reactor, a.start_at;
```
An empty result means no overlaps. The Isomerisation November import (36 batches) gives an empty result.

## 4. Defaults chosen (change in Settings if you disagree)
* Column batch number uses the **calendar date** of the reading / sample time (so a reading at 01:00 belongs to that day, not the previous one).
* Flaker production day = 07:00 → 07:00; the month code is the month of the **production day**.
* Column "reading overdue" reminder starts only after at least one reading in the last 24 hours (an idle column does not alarm).
* Flaker "sample due" counts from the grade's first entry of the batch (or the last sample sent) and only while the grade is running
  (an entry within the last *frequency* hours).
* Column / Flaker QC limit check: a component left at 0 is treated as "not tested" for its minimum only; its maximum is still checked.
  If Admin sets no limits the result simply shows "no limits set".
* No component list, limit, interval, month code or kg per bag is invented – everything starts empty and is set by Admin.

## 5. Accounts, daily flow and older notes
The accounts (each forced to change password at first login) and the daily flow of the four processes are unchanged from the previous version; see the
User Manual. The text below is the earlier Stage 2 guide, still valid.

---

## 2. What happens to your existing data on first start
- Old batches become **Verified** (or **Released** if they were released) and their reactors show as vacant.
- Old QC rows are copied into the new samples table (type In-process).
- The batch prefix `IBA` is changed to `IBA/II`, so new batch numbers look like `IBA/II/26/11/001`.
  The monthly counter starts again at 001 under the new prefix.
- A new account **qcsupervisor** (QC Supervisor) is added if no QC Supervisor exists. Starter password `qcsuper123`, changed at first login.

## 3. Accounts (each forced to change password at first login)
| User ID | Role | Starter password |
|---|---|---|
| admin | Admin | admin123 |
| operator | Production Operator | operator123 |
| supervisor | Production Supervisor | super123 |
| qc | QC Operator | qc123 |
| qcsupervisor | QC Supervisor | qcsuper123 |

Login is **User ID + password only**; the role comes from the account. A person with two roles needs two accounts (Admin Settings > User management).
Handover needs at least two Production Operator accounts.

## 4. Daily flow in this stage
1. **Operator**: Batch/BMR > fill form > *Save Draft* (optional) > tick checklist > *Start Batch* (number is generated now).
2. Operator adds temperature readings, sends samples (Send sample to QC), updates the BMR, confirms actual consumption (Details), presses *Complete batch*.
3. **QC Operator**: QC Samples > Awaiting receipt (A.R. No. + received time) > Enter results (all components, total 100 ± 0.5).
4. **QC Supervisor**: Awaiting approval > Approve / Reject / Modify, or *Approve all in-spec* (out-of-spec red results are left out). Passwords are re-entered as the electronic signature.
5. **Production Supervisor**: Verify batch (reactor becomes vacant, idle-time counter starts) > Final Batch Release once Final QC is approved. Hold / Cancel need a reason.
6. Shift change: outgoing operator submits a handover; the incoming operator confirms (final) or rejects with a reason.
7. Alerts: temperature out of limit stays open until the Production Supervisor closes it with a note. Sample-due alerts clear when the sample is recorded.

## 5. Admin settings added
A.R. pattern, component total tolerance, reading interval (0 = overdue alert off), consumption variance %, QC component list, reactor statuses, release conditions (verified, finalqc, yield) and "verification needs Final QC".

## Notes
- Still plain HTTP on the LAN. Nightly `pg_dump` backup and the read-only control-room display are later stages.

## Stage 2 – what is new
- **Four processes, one page**: a tab bar under the title switches between Esterification, Isomerisation, Saponification and Dehydrogenation. Each has its own dashboard, reactors, limits, QC components, drafts, readings, handover and reports.
- **Batch numbers**: CMN/II (Isomerisation), IBA/II, IBO/II (Saponification), CCM/II (Dehydrogenation) + `/YY/MM/NNN`, counter restarts each month per prefix.
- **Second reading**: Vacuum (mmHg) for Isomerisation, Pressure (kg/cm²) for Saponification and Dehydrogenation, checked against Admin limits (alert to the Production Supervisor when outside).
- **Charge entry per process** (Batch/BMR > BMR form): the fields come from each BMR bill of material. Batch size is calculated: Isomerisation = Distilled Alpha Pinene; Saponification = Pure IBA + Fresh Xylene + Recovered Xylene + IBO ML; Dehydrogenation = total kg taken from R-501 batches.
- **Yield**: always from the **last QC sample with results** (provisional until approved). Feed values the formula needs (for example "(α+β+T+C)% in feed", "IBA % in feed") are typed on the batch form because sample types no longer exist. Dehydrogenation uses the results of its R-501 source batches.
- **R-501 → R-601**: in the Dehydrogenation BMR form press *Add R-501 batch*, pick the batch and the kg taken. One R-501 batch can feed several R-601 batches (split) as long as the kg taken do not exceed its quantity manufactured. Dashboard shows "awaiting transfer" with kg left. *Backward trace* (in an R-601 batch) and *Forward trace* (in an R-501 batch); Reports shows the whole transfer list (CSV export).
- **R-601L** batch size must be inside 8000–9000 kg (other R-601 reactors 8000–12000 kg, Admin editable).
- **Process-wise operator access**: Admin Settings > User management > *Process access*. Nothing ticked = all processes (existing users keep working).
- **Admin Settings** are per process (choose the process tab first): reactors, prefix, limits, reading interval, sample timing, control point, yield limit, QC components, allowed consumption.
- **Handover** is one per process and lists all reactors of that process, including vacant ones with vacant time.
- **Reliability items added**: Saving / Saved / Save failed indicator (Saved only after the server confirms), double-click / double-submit guard, stale-edit protection (a batch changed by someone else is refused and your entries stay on screen), red banner when the server is not reachable, *System health* button (Admin, Supervisor, QC Supervisor), global search (batch, reactor, A.R. number) in the top bar.
- `loadtest.py` measures response times for 5 / 10 / 25 / 50 users (see TESTING.md). `TESTING.md` is the test checklist.

## Defaults used where the BMR gives no value (Admin can change them)
- Saponification: first QC sample after 4 h, no repeat interval set (0); Dehydrogenation: first sample 6 h, repeat 6 h; Isomerisation: first sample 8 h, repeat 2 h (BMR). Readings every 120 / 60 / 120 min (Isomerisation / Saponification / Dehydrogenation).
- Allowed-consumption ranges are the BMR "standard quantity" ranges where printed; blank (no check) otherwise.
- Control points: Isomerisation Alpha Pinene NMT 1.0%; Saponification IBA NMT 1.0%; Dehydrogenation IBO NMT 2.0%. Yield limits: Isomerisation NLT 60%, Saponification NLT 75%, Dehydrogenation NLT 75%.
- Dehydrogenation xylene top-up formula (batch size × (30 − xylene %)/100) is shown as text only; it is not calculated by the program until you confirm it.
- A restore-to-original-values button exists only for Esterification.

## Upgrading from the Stage 1 / Update 2 files
Replace `app.py`, add `pdefs.py`, replace `schema.sql` and the html file, restart. The tables are upgraded in place (new columns / tables only). Existing Esterification batches, QC results and users are kept.


## HR employee login network restriction

HR and employee accounts, including existing production logins linked to an HR employee record, are restricted at sign-in by the `HR_ALLOWED_CIDRS` environment variable. Set it to the approved company LAN CIDR range(s), comma-separated (for example, `192.168.10.0/24,10.20.0.0/16`). Do not copy this example unless it matches the actual company network. The application checks the direct client IP and does not trust an unverified `X-Forwarded-For` header. If the variable is empty, HR/employee login fails closed with HTTP 503.


## HR employee network restriction

HR and employee accounts (and any production account linked to an HR employee record) are restricted to the company network at login. Configure `HR_ALLOWED_CIDRS` in the server environment using the actual approved company LAN/VPN CIDR ranges, comma-separated. Example format only:

```env
HR_ALLOWED_CIDRS=<company-lan-cidr>,<approved-vpn-cidr>
```

Do not copy example or guessed ranges into production. If the variable is missing or invalid, HR/employee logins fail closed. For local Flask test-client runs only, use `127.0.0.1/32,::1/128`. If the application is behind a reverse proxy, configure and verify trusted client-IP handling before enabling HR logins; do not trust arbitrary forwarded-IP headers.

# Mangalam Production Monitor – section map (V4C2)

From this version the program is split by section. **To change one section later, only that section's files are replaced.** Every file starts with a header line `SECTION: … VERSION: …`; the page files are loaded with a cache tag built from that VERSION and the file time, so Chrome / Edge always load a replaced file (no Ctrl+F5 needed).

| Section | Server file (`sections\`) | Database file (`schema\`) | Page file (`static\js\`) |
|---|---|---|---|
| Entry / start-up | `app.py`, `startup.py`, `core.py` (shared helpers, settings, audit, process definitions) | `000_core.sql` | `10_core_session.js`, `99_boot.js` |
| Sign-in, change password | `auth.py` | `010_auth_users.sql` | `10_core_session.js` |
| User management, profile | `users.py` | `010_auth_users.sql` | `50_profile_suggestions_overtime_users.js` |
| Dashboard, search, alerts | `dashboard.py` | – | `20_dashboard_batches.js` |
| Batches (reactors) | `batches.py` | `020_batches.sql` | `20_dashboard_batches.js` (data helpers), `60_print_column_handover.js` (BMR print) |
| **e-BMR page (the only batch entry form: list, New Batch, Start Batch, 5 tabs, auto-save)** | `bmr.py` (entries, auto-save `/patch`, signatures) | `090_bmr.sql` | `75_ebmr_page.js` |
| QC samples | `qc.py` | `030_qc.sql` | `30_qc_reports_admin.js` |
| Shift handover (operator to 1–3 operators, whole-plant supervisor handover; any one accepts with MPIN) | `handover.py` | `040_handover.sql`, `110_roster_handover.sql` | `85_handover.js`, `60_print_column_handover.js` |
| Shift roster (operators on duty) and QC analysts list | `roster.py` (+ `roster_key`, `roster_ids` in `core.py`) | `110_roster_handover.sql` | `85_handover.js` (roster panel), `90_master_data.js` (QC list tile) |
| Master Lists (QC components, equipment, materials; rename everywhere) and the Master Data page | `masterlists.py` | `120_master_lists.sql` | `90_master_data.js` (tiles, lists, tick-box pickers, typed dd/mm/yyyy dates) |
| Column | `column.py`, `areas.py` (shared with Flaker) | `050_column.sql` | `40_column_flaker_area.js`, `60_print_column_handover.js` |
| Flaker | `flaker.py`, `areas.py` | `060_flaker.sql` | `40_column_flaker_area.js`, `60_print_column_handover.js` |
| Suggestions | `suggestions.py` | `070_suggestions.sql` | `50_…js`, `60_…js` |
| Overtime | `overtime.py` | `080_overtime.sql`, `180_hr_overtime_context.sql` | `50_…js`, `60_…js` (HR context is advisory only) |\n| HR foundation | `hr.py` | `130_hr_foundation.sql` | `106_hr.js` |\n| HR organisation and shifts | `hr_org.py` | `140_hr_org_shifts.sql` | `106_hr.js` (partial UI) |\n| HR attendance | `hr_attendance.py` | `150_hr_attendance.sql` | `106_hr.js` |\n| HR leave | `hr_leave.py` | `160_hr_leave.sql` | `106_hr.js` |\n| HR communications | `hr_comms.py` | `170_hr_communications.sql` | `106_hr.js` |\n| HR dashboards | `hr_dashboard.py` | – | `106_hr.js` |
| MPIN e-signature, quick switch, Admin reset | `mpin.py` (+ `verify_mpin`/`sign` in `core.py`) | `100_mpin.sql` | `80_mpin.js` |
| BMR master (versions, Admin editor, new process by copy, per-batch eBMR) | `bmr.py` | `090_bmr.sql` | `70_bmr_master.js` |
| Admin settings | `admin.py` | – | `30_qc_reports_admin.js` |
| Reports / traceability | `reports.py` | – | `30_qc_reports_admin.js` |
| Audit trail view | `audit_view.py` | – | `30_qc_reports_admin.js` |
| Health, backup | `health_backup.py` | – | `10_core_session.js` |
| Web page, logo | `static_pages.py` | – | `static\index.html`, `static\css\app.css` |

## How a later update works
1. Stop the server (or just replace the files and restart).
2. Copy the files of the section named in the update note into the same folders. Nothing else is touched. Your `.env` is never part of an update.
3. Start the server. Database files in `schema\` are idempotent and are applied automatically on every start.

## Rules for the files
* A section file may use `core.py` directly. Names it needs from another section are listed in `NEEDS_FROM` at the top of the file and linked by `app.py` after all sections are loaded.
* The order in which sections load is `SECTION_ORDER` in `app.py`. Adding a section = one new file + one name in that list.
* The page JavaScript files are plain scripts that share one global scope, loaded in numeric order by `static\index.html`. Page files are grouped by area, not one file per screen, because some screens (for example print and handover) use code from the older files.

## Honest notes
* Stage B adds the BMR master section (`bmr.py`, `090_bmr.sql`, `70_bmr_master.js`). `admin.py` now exposes `apply_cfg` (same checks as before) so the master editor uses the same safety rules.
* Page JavaScript is split by area, not into one file per section; a section update may therefore need up to two page files (shown in the table).

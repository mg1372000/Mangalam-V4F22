# Code map

Flask and PostgreSQL on the server, plain JavaScript in the browser, served by Waitress.
`app.py` loads `core.py`, then each module in `sections/` in `SECTION_ORDER`, links the names each
lists in `NEEDS_FROM`, and initialises the database.

## Top-level files
| File | Contents |
|---|---|
| `app.py` | Start-up, section load order, host and port |
| `core.py` | Flask app, database, settings, sessions, permissions, signatures, audit, alerts |
| `pdefs.py` | Process definitions for the four processes |
| `bmr_docs.py` | Content of the plant BMR documents used to build the system masters |
| `loadtest.py`, `tools/make_users_sql.py` | Load check, bulk user SQL |
| `mpin_patch.py` | Test helper: lets older API tests sign with the MPIN |

## Sections
| Area | Server (`sections/`) | Schema (`schema/`) | Page (`static/js/`) |
|---|---|---|---|
| Core, start-up | `startup.py` | `000_core` | `10_core_session`, `99_boot` |
| Sign-in | `auth.py` | `010_auth_users` | `10_core_session` |
| Users, profile, view-only | `users.py` | `010_auth_users`, `150_view_only` | `50_profile_suggestions_overtime_users`, `102_view_only` |
| MPIN signature, quick switch | `mpin.py` | `100_mpin` | `80_mpin` |
| Dashboard, search, alerts | `dashboard.py` | | `20_dashboard_batches` |
| Batches | `batches.py` | `020_batches`, `124_batch_number_edit` | `20_dashboard_batches`, `60_print_column_handover` |
| BMR master and e-BMR | `bmr.py` | `090_bmr` | `70_bmr_master`, `75_ebmr_page`, `96_smart_bmr`, `97_ebmr_layout`, `98_bmr_editor`, `104_deh`, `105_now_note_reactor`, `101_table_corr` |
| QC samples | `qc.py` | `030_qc`, `031_sample_number`, `032_sample_integrity`, `122_unified_send_sample` | `30_qc_reports_admin`, `103_samples_page` |
| Samples page | `areas.py`, `qc.py` | | `103_samples_page` |
| Column and Flaker | `areas.py`, `column.py`, `flaker.py` | `050_column`, `060_flaker`, `123_flaker_camphor_target` | `40_column_flaker_area`, `60_print_column_handover` |
| Column log sheet | `clog.py` | `140_clog` | `99_column_log` |
| Shift handover and roster | `handover.py`, `roster.py` | `040_handover`, `110_roster_handover` | `85_handover` |
| Master lists and data | `masterlists.py` | `120_master_lists`, `121_equipment_material_master` | `90_master_data` |
| Reactor window, display options | `e1.py` | `130_e1` | `95_e1_views` |
| Suggestions | `suggestions.py` | `070_suggestions` | `50_…`, `60_…` |
| HR foundation | `hr.py` | `130_hr_foundation.sql`, `140_hr_org_shifts.sql` | Planned HR workspace frontend |
| HR Training | `training.py` | `135_hr_training.sql`, `170_hr_training_roles.sql` | Planned HR Training frontend |
| Overtime | `overtime.py` | `080_overtime` | `50_…`, `60_…` |
| Admin settings, reports, audit view | `admin.py`, `reports.py`, `audit_view.py` | | `30_qc_reports_admin` |
| Health, export | `health_backup.py` | | |
| Static pages | `static_pages.py` | | `static/index.html`, `static/css/` |

Later additions: approved batch-number correction with FK cascades and live-link updates (`schema/124_batch_number_edit.sql`); linked equipment/material master data with material density and calibration dates (`schema/121_equipment_material_master.sql`); unified Tank/Other sample metadata and Flaker grade Camphor Purity targets (`schema/122_unified_send_sample.sql`, `schema/123_flaker_camphor_target.sql`); immutable sample send-time QC specification snapshots and lifecycle history (`schema/032_sample_integrity.sql`); completed-BMR archive (`sections/archive.py`, `archive_store.py`,
`schema/150_archive.sql`, `archive_schema.sql`, `105_archive.js`; see
[ARCHIVE_DATABASE.md](ARCHIVE_DATABASE.md)), MPIN hardening and browser signing grants
(`schema/125_mpin_hardening.sql`, `160_mpin_device_grants.sql`), and browser routes
(`106_route_navigation.js`, `static_pages.py`).

## Rules
- Page scripts share one global scope and load in the order listed in `static/index.html`. Later
  files override or wrap earlier functions, so check for a later definition before editing one.
- Styles load as `app.css`, `theme.css`, then `direction-02.css`.
- Schema files run on every start, so they must be safe to repeat and must not destroy data.
- A new section needs a file in `sections/` and its name in `SECTION_ORDER`.

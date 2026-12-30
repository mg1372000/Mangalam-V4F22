# Mangalam Production Monitor: working instructions

Repository: `mg1372000/Mangalam-V4F22`. An electronic Batch Manufacturing Record (eBMR) and plant
monitoring application. Current code and tests take precedence over any document.

Read also: [SETUP.md](SETUP.md), [SECTIONS.md](SECTIONS.md), [TESTING.md](TESTING.md), [BMR_MASTER.md](BMR_MASTER.md).

## Branches
| Branch | Use |
|---|---|
| `main` | Stable baseline. **Never modify directly.** |
| `p0-sample-management` | Integration and verification branch; recent work was done here. The CI workflow runs only on it. |
| `version_p-0` | Promotion target. Update only after the source branch is verified and the owner approves. |
| `developer` | The project description asks for work here with Pull Requests. It is behind `version_p-0`. |

Open decision: the project description (`developer` + Pull Requests) and recent practice
(`p0-sample-management`) differ. Ask the owner which applies before starting new work.

## Rules
- Read all `.md` files before changing code. Verify file structure and business logic against source.
- Inspect and test the source branch before promoting. If tests fail or there are conflicts, stop and report.
- Make the smallest safe change and add a regression test.
- Preserve historical BMR, sample/QC, production and material records, signatures, audit trails,
  permissions and GMP history. Never silently overwrite a historical value: corrections need
  identity, reason and timestamp.
- Do not weaken authorization or loosen tests to get a pass.
- Use disposable PostgreSQL databases only. Never access or change production data.
- Do not merge, deploy, run production migrations or manually dispatch cloud workflows without
  explicit owner approval. Automatic branch CI is allowed.
- Do not force-push or rewrite history.
- Before a destructive action (deleting files, force-push), show the findings first.
- Keep commit messages clear, atomic and descriptive.
- Do not invent a business rule. If source and approved requirements do not settle it, ask.

## Workflow for a change
1. Verify branch and HEAD.
2. Trace the requirement through UI, API, schema and tests.
3. Classify it: Implemented, Partially Implemented, Missing, Defective or Unverified.
4. Separate application defects from stale test fixtures or environment problems.
5. Change, add a test, run the narrow test, then all in-repository suites (see TESTING.md). CI runs the full in-repository API and Chromium inventory.
6. Report files, commit, tested SHA, commands, results and remaining risks.

## Do not rebuild these (they exist)
- Sample sending from the BMR step (`/api/batches/<batch>/samples`), the Column/Flaker area pages
  (`/api/area/samples`) and the Samples menu page. There is no separate dashboard send button;
  the Samples page form is not a duplicate of one.
- Unique, backfilled sample numbers (`schema/031_sample_number.sql`); Samples search matches them.
- Sample detail card from the sample number / A.R. link, using the existing sample history.
- Master-list rename collision protection for sample JSON (HTTP 409).
- Password, session and MPIN protections. A password change ends every session of that user.
- Approved system BMR masters have no BOM signature slots. Do not add them by default.

## Company Portal link
The sidebar has an external link to `http://192.168.1.213:8080/` (plain HTTP, opens in a new tab). No
login is shared with it. Embedding or single sign-on waits for HTTPS and SSO/API support from the
provider; do not proxy it or store its password.

## Release gate
**NOT READY for release.** Passing tests is not release approval. Before a release:
- [ ] Review historical BMR/sample/QC data, signatures, audit trails, role permissions,
      upgrade compatibility and the production workflow. Record evidence and limitations.
- [ ] Fix the high-risk deployment items below.

## Open items

### Security and deployment (high risk)
- An empty database gets known starter accounts and passwords (`sections/startup.py`). Production
  needs a one-time secret or out-of-band admin provisioning.
- The server listens on `0.0.0.0` over plain HTTP. No TLS, HSTS, CSP or other security headers in the
  app. It needs a correctly configured HTTPS reverse proxy.
- Branch protection was reported disabled (2026-12-25).
- Not verified: production secrets, database grants, network, TLS, backup restore, host patching.

### Backup
- `/api/backup` is a partial JSON export. It omits e-BMR entries and signatures (`batch_bmr`), BMR
  masters, column batches, column log sheets and users. Full backup needs `pg_dump`.

### Next task: sample cooldown and QC-result reuse (not implemented)
Today `core.py::refresh_alerts()` and `sections/areas.py::refresh_area_alerts()` only raise
"sample due" alerts. No send route blocks, warns or reuses.

Confirmed business rules:
- Cooldown applies to all configured stages and equipment types; Admin sets it as HH:MM.
- It starts at the saved Sample Collected/Sent time.
- An authorized user may override it only with a reason, recorded in the audit trail.
- Only Completed/Entered QC results may be reused; never rejected or invalid ones.
- Reuse needs the same stage and same step.
- Sample types are configurable independently for each equipment type.
- One A.R. number per sample.
- A Column Feed sample belongs to the tank, not the reactor. A change of BMR step or reactor alone
  must not force a new sample for the same tank; a different tank does.

To settle before coding: the exact matching key, who may override, how a pending result is treated,
and how tank identity is recorded (`e2Sample()` currently sends only a text remark).
Inspect `schema/030_qc.sql`, every send route, BMR step data, Column tank linkage and Admin settings.

### Batch number edit on a started BMR (implemented on P0; verification pending)
Admin → Master Data → Batch Number Control enables/disables correction. When enabled, Operator,
Supervisor and Manager can change an already-started batch number with a reason and six-digit MPIN.
Duplicates are rejected under a transaction lock. FK-linked readings, consumption, source batches,
legacy QC and archive outbox links cascade; samples, per-batch BMR data, request IDs, material
transactions and alerts are updated in the same transaction. BMR signature JSON and historical
sample-history/audit snapshots remain unchanged. Regression coverage: `test_batch_number_edit.py`.
A new number may contain only letters, digits, space and `/ _ . -`, because numbers are placed inside
page buttons. **Open question for the owner:** the correction is still allowed on Released and
Cancelled batches.

### Batch samples and other samples
Only samples with an empty `samples.area` belong to a reactor batch (release check, yield, BMR values,
alerts, batch screens). Tank, Other, Column and Flaker samples set `area`; an Other sample that quotes a
batch number stays separate.

### Admin configuration (source-reviewed, not remediated)
- Build a UI → API → default → storage → test matrix for every setting.
- Add boundary tests: malformed `cfg`, unknown keys (ignored silently today), non-finite and very
  large numbers, date/time/backdating modes, step dependencies, QC ranges, yield settings.

### Master data rename (source-reviewed, not remediated)
- Duplicate detection scans names in use, not all of `master_items`.
- Renames rewrite historical records, so old prints can show new names. The audit keeps a summary,
  not per-record before/after values. Decide whether historical labels must be frozen.
- Test name variants, concurrent renames, every reference location, rollback and the material ledger.

### Other requirements to reconcile with source
- Sample lifecycle states and timestamps for every origin (reactor, Column, Flaker, BMR).
- BOM standard versus actual quantity, material consumption linkage and duplicate entry.
- BMR reference fields as dropdowns of available A.R./batch numbers.
- Admin limit on backdated entry.

### Test and CI gaps
- `upgrade_p3.py` cannot run: it expects a folder outside the repository. `ui_urgent.py` remains a manual port-5066 suite.
- P0 CI runs the in-repository API and Chromium suites. It does not run for `version_p-0`.

### Still to check
- A step quantity that also fills the BOM asks for reason and MPIN twice (step value, then BOM line).
  Confirm with the owner whether one signature should cover both.
- The 30 Dec bug and security review did not cover `sections/bmr.py`, archive, e1, user/MPIN routes,
  column, handover, reports or suggestions, and was not a full SQL-injection/XSS sweep.

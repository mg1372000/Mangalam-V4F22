# Mangalam V4F22 — P0 Integration & Verification Report

**Repository:** `mg1372000/Mangalam-V4F22`  
**Working branch:** `p0-sample-management`  
**Report date:** 2026-12-25  
**P0 application-code HEAD before report cleanup:** `80867b7b2da23082336bef78095974a9b8327425`  
**Report cleanup commit:** `e4c382419c9287f556c79fb475665ddf44f75857` (this file; latest branch tip may include this and the final accuracy edit)  
**Release status:** **NOT READY — runtime verification blocked**

## 1. Branch consolidation

The following PRs are closed and merged into `p0-sample-management`:

| PR | Scope | Merge commit |
|---|---|---|
| #3 | Responsive UI CSS | `73083231e5f32dabefe25c24228c585f3c3b41f2` |
| #4 | QA / developer / BMR integration | `5ce96b894efbd5c492ffdca4b1ec54fa9f1d295d` |
| #5 | Security H1/M1 | `214b543eb2dd6a892ffb136bbd3cdea2e3af504c` |

Latest independently checked comparisons show every non-P0 branch tip is an ancestor of P0 (behind-by = 0). The table records the compared branch tips; P0-only report commits do not change these source-branch tips:

| Branch | Tip SHA | P0 behind |
|---|---|---:|---:|
| `main` | `44e08dbf5eb4ed0184b7fbd2b1be843e6a606062` | 0 |
| `data-fixes` | `44e08dbf5eb4ed0184b7fbd2b1be843e6a606062` | 0 |
| `developer` | `025aa0c03c13d74231f1b7dde7b938cf40e8d73f` | 0 |
| `security-hardening` | `025aa0c03c13d74231f1b7dde7b938cf40e8d73f` | 0 |
| `security-fix-h1-m1` | `009447c581c8a7fe334c29335e02b28b05b76f17` | 0 |
| `auditor` | `44e08dbf5eb4ed0184b7fbd2b1be843e6a606062` | 0 |
| `qa-fix-request-id-scope-retention` | `f9059aa175f130ae78d2d9f1001c911890744f55` | 0 |
| `ui-design` | `ecc16fafbc90085dc3a47d522c776ab5ae162625` | 0 |

These comparisons establish commit ancestry, not runtime correctness or equivalence of deployed behavior. `main` was not changed by this work. No force-push was performed.

## 2. P0 implementation to preserve

- **Sample No.:** migration `schema/031_sample_number.sql` provides deterministic historical identifiers, sequence/default, NOT NULL and uniqueness; it also adds QC fields `purpose`, `spec_info` and `extra`.
- **JSONB safety:** `sections/masterlists.py` checks rename collisions in `samples.components` and `samples.extra`, prevents unsafe overwrites and records audit behavior.
- **QC visibility:** `sections/qc.py` and `static/js/30_qc_reports_admin.js` expose Sample No.
- **Documentation:** `SECTIONS.md` documents migration 031.

## 3. Follow-up fixes committed to P0

- `cd6ca500ec639ff9e31047fa22187d9c5f997d96` — refresh cached session activity from a newer database timestamp to avoid stale multi-worker session state.
- `e5479a548ee41178d436a4b74c0700ca39255a8f` — regression test for the session timestamp issue.
- `8d3a021d8765444b5b2c5304109b4aaefb1d231c` — update `test_fix4.py` to reauthenticate after mandatory password change.
- `c1e72bb2262ffddd2d8dd2b69eb6d602fd8f033c` — correct M1 reauthentication flow in `ui_b.py`.
- `c0e8d7cdf9260f6885b54dd50ee9d240d240d9e6` — correct M1 reauthentication flow and assertion in `ui_dev123.py`.
- `24c2578e07557a65c04bc5eab5648b85a0e6d268` — correct M1 reauthentication flow and assertion in `ui_fix4.py`.

The three browser-helper changes were fetched again after commit and source-checked. They have **not** been executed in a browser.

## 4. Test evidence

### Passed
- GitHub repository and P0 branch access.
- Branch comparison and PR merge-state checks described above.
- Source inspection of the Sample No. migration, QC mapping/UI, JSONB collision protection and M1 browser-helper changes.

### Blocked / not run
- Project test assertions executed: **0**.
- Python/API/security tests: not run; no local repository checkout and required Flask/psycopg/waitress packages unavailable.
- PostgreSQL migration, legacy upgrade, rollback, backfill, uniqueness and concurrency tests: not run; PostgreSQL server/client and Docker unavailable.
- Browser tests and responsive viewport checks: not run; application server/database unavailable.
- JavaScript/CSS project checks: not run against a local checkout.
- GitHub Actions push runs for current HEAD `80867b7b2da23082336bef78095974a9b8327425`: none returned.

Environment checks previously recorded:
- Python 3.13.5; Node 22.16.0; Playwright 1.57.0.
- Chromium exists at `/usr/bin/chromium`; `/usr/bin/google-chrome` is absent.
- Flask, psycopg and waitress are not installed.
- Git clone and package installation attempts were blocked by DNS resolution failure.
- `ui_b.py` uses a hardcoded Google Chrome path; make it configurable or detect Chromium before browser execution.

A previous `compileall` attempt scanned the container root rather than the repository and is **not a valid project check**. No result from it is counted as a pass.

## 5. Remaining verification work

1. Obtain a working checkout of this branch and install the project's pinned dependencies.
2. Provision a disposable PostgreSQL instance; never use production data.
3. Run the maintained API, security, BMR, migration/upgrade and regression suites from `TESTING.md`, including `test_session_revocation.py`, `test_fix4.py`, `test_b.py`, `test_f22.py`, `test_f9.py`, `test_f11.py`, `test_f20.py`, `test_c.py` and `test_sm.py`.
4. Run the browser suites after fixing browser executable discovery; verify sample dispatch paths (Sample Management, column, flaker, dashboard and BMR), M1 login, and responsive layouts at 375, 768, 1024 and 1400 px.
5. Verify Sample No. backfill/sequence/uniqueness, JSONB collision rollback/audit, request-ID scope/retry/expiry/concurrency, multi-process session revocation, BMR history/signatures and legacy-batch behavior.
6. Record exact commands, environment versions, database setup, pass/fail/blocked outcomes and commit any verified fixes to P0 only.

## 6. Safety boundary and recommendation

- Work and fixes are confined to `p0-sample-management`.
- Do not merge into `main` or deploy until the blocked runtime and data-integrity checks pass and a separate release approval is given.
- No production database was accessed or modified; no deployment occurred.

**Final recommendation: NOT READY.** Branch consolidation and source-level corrections are recorded, but no project runtime test has passed in this environment.

## Cloud test environment setup — 2026-12-25

- Cloud runner selected: GitHub-hosted Actions runner `ubuntu-24.04`; no separate VM or production connection is required.
- Repository checked: public, not archived or disabled; default branch is `main`; P0 is `p0-sample-management`.
- Dependency manifest verified: `requirements.txt` includes Flask, psycopg[binary], python-dotenv, waitress, openpyxl, reportlab and Pillow.
- Initial workflow added on P0: `.github/workflows/p0-cloud-verify.yml` (commit `ed6d6e8a22ee0369dd4fd2be18955d1c44d676db`). It installs requirements, compiles `app.py`, `core.py`, `sections/`, and runs database-independent `test_session_revocation`.
- Trigger verification: no Actions run was returned for the workflow commit. The workflow file exists on P0, but P0 is not the default branch. GitHub's manual `workflow_dispatch` requires the workflow file on the default branch; do not merge this workflow to `main` without separate approval. A normal authenticated Git push to P0 should trigger the configured push event; API-created commits may not trigger Actions.
- Initial cloud workflow is deliberately limited to DB-independent checks. PostgreSQL/API/migration and browser jobs must be added only after the test harness is adapted to a disposable CI database and the actual browser commands are confirmed. Existing integration scripts hardcode the local socket `/tmp`, port `5433`, and role `pgtest`; a hosted PostgreSQL service container will not satisfy those settings without adaptation.
- No cloud test result is claimed yet. The workflow is committed but has not executed. No production secrets, database, or deployment target are configured.


## PostgreSQL 16 cloud test setup — implementation committed, not executed

- Added a dedicated `postgres-regression` GitHub Actions job to `.github/workflows/p0-cloud-verify.yml`.
- Runner: GitHub-hosted `ubuntu-24.04`; installs PostgreSQL 16 and the repository's `requirements.txt`.
- Disposable DB configuration matches the legacy integration scripts: Unix socket `/tmp`, port `5433`, role `pgtest`. The runner is ephemeral; the role is a CI-only superuser and has no production access.
- Each API suite receives a newly created, isolated database through `TDB`; databases are dropped/recreated before each suite:
  - `test_fix4.py`
  - `test_b.py`
  - `test_f22.py`
  - `test_f9.py`
  - `test_f11.py`
  - `test_f20.py`
  - `test_c.py`
  - `test_sm.py`
- The job fails on a non-zero script exit or any printed `FAIL` result. This is necessary because some legacy scripts report failures in their output without consistently returning a failing exit code.
- Workflow path filters now include `test_*.py`, `mpin_patch.py`, `pdefs.py` and `TESTING.md`, so changes to the tested suites can trigger the job.
- PostgreSQL cloud setup is **configured in source but not run**. No cloud test execution was requested in this step; no result is claimed.
- Browser test setup remains pending. Next implement Playwright/Chromium installation, application startup on port 5055, browser executable configuration and isolated database handling for `ui_b.py`, `ui_dev123.py` and `ui_fix4.py`.
- Keep the workflow and all fixes on `p0-sample-management`; do not merge to `main`, deploy, or connect to production.


## Chromium browser cloud test setup — implementation committed, not executed

- Added a dedicated `browser-regression` job to `.github/workflows/p0-cloud-verify.yml`.
- Installs Playwright 1.57.0, its Chromium browser, PostgreSQL 16 and `poppler-utils` (required by the BMR print/PDF assertions).
- Each browser suite gets a fresh disposable `cfui` database and a fresh Waitress application process on `127.0.0.1:5055`.
- Configures the browser path through `CHROME`; the browser job discovers Playwright's installed Chromium executable.
- Updated `ui_b.py` to use `CHROME` when supplied, otherwise detect `/usr/bin/chromium` before falling back to `/usr/bin/google-chrome`. This removes the known hard-coded Chrome-only path.
- Browser suites configured: `ui_b.py`, `ui_dev123.py`, `ui_fix4.py`. The job checks explicit failure output as well as process exit codes.
- Browser configuration is **committed but not executed**. No viewport or browser pass is claimed. Additional 375/768/1024/1400 responsive viewport coverage still needs a dedicated verified test; existing helpers do not collectively prove all four widths.


## Current setup checkpoint

- Latest P0 commit after PostgreSQL and browser setup: `ae2e9b67c385f97fc75b8bfccbf6a1f40e1eb359`.
- Re-fetched the workflow and confirmed both `postgres-regression` and `browser-regression` jobs are present; all eight configured API suites and all three configured browser helpers are listed.
- Confirmed `ui_b.py` now supports the configured Chromium executable instead of requiring only `/usr/bin/google-chrome`.
- Corrected PostgreSQL administration commands to use the configured `/tmp` Unix socket.
- Workflow execution was explicitly skipped. Therefore all cloud jobs remain unexecuted and there are still zero newly verified cloud test results. Do not treat workflow configuration or source review as passing tests.

## Additional source audit — 2026-12-25 (cloud execution skipped)

### Sample dispatch entry points

- `static/js/20_dashboard_batches.js` defines `sendSample()` and posts to `/api/batches/<batch>/samples`; this is the general production batch-detail dispatch action.
- `sections/qc.py` defines that API. It requires a production role, checks process access and active batch status, rejects future timestamps, stores the remark/purpose/spec-info, and writes an audit event.
- `static/js/75_ebmr_page.js` defines `e2Sample()` and offers a separate **Send Sample to QC** action for BMR steps. It calls the same batch API and tags the remark with the BMR step number/text.
- `static/js/40_column_flaker_area.js` defines `aSendSample()` for Column/Flaker and posts to the separate `/api/area/samples` endpoint. The area QC page then displays receipt, result and approval queues.
- `static/js/103_samples_page.js` is a history/filter/list view; it does not itself dispatch a sample.
- Do not remove the Dashboard, BMR or Column/Flaker entry points yet. They represent different workflows/context, and the Column/Flaker backend route plus its authorization and batch linkage still need a complete trace. No dispatch UI was removed.

### Sample No. and QC

- `schema/031_sample_number.sql` adds QC fields, backfills blank Sample No. values as `SMP-` plus the zero-padded immutable sample ID, advances `sample_number_seq` to at least the existing maximum ID, sets the generated default, enforces NOT NULL and creates a unique index.
- `sections/qc.py:sample_out` exposes `sampleNo`; `static/js/30_qc_reports_admin.js` displays it in the receipt queue and QC history.
- Source review only: migration execution against both a fresh and legacy database, pre-existing duplicate nonblank Sample No. handling, rollback and concurrent allocation are not verified. No migration test was found in the inspected `test_sm.py` or `test_fix4.py` excerpts.

### Master-list JSONB rename safety

- `sections/masterlists.py` counts rows containing both old and new keys in `samples.components` or `samples.extra`; if any collision exists, it raises HTTP 409 before the rename cascade.
- With no collision, the cascade moves the old key to the new key and removes the old key. The route's transaction boundary must be exercised in PostgreSQL to prove rollback and audit behavior under an induced failure.
- The rename path also updates settings, BMR masters and Column/Flaker component definitions. Runtime atomicity and preservation of all legacy result values remain untested.

### BMR and request-ID coverage

- `sections/bmr.py` defines versioned BMR masters, per-batch data, system QC sample tables and sample-step behavior.
- `test_sm.py` contains BMR master/step/signature coverage; `test_fix4.py` contains recorded-time correction, equipment validation and request-ID duplicate-protection checks for readings/log rows/deviations. These are test definitions, not executed results.
- The inspected test files do not establish complete coverage for BMR history retention, all signature-role combinations, sample-number migration, or concurrent request-ID races. Those require explicit isolated database tests.

### Current decision and execution boundary

- User instruction: **skip cloud execution**. No GitHub Actions run was triggered.
- No local PostgreSQL/API/browser integration tests were executed in this pass. Source inspection is not a test pass.
- No dispatch option was removed, no production data was accessed, and no deployment or merge to `main` occurred.
- Release remains **NOT READY** until the missing database migration, JSONB transaction, area-dispatch authorization/linkage, BMR history/signature, request-ID concurrency and responsive-browser checks are executed in an approved isolated environment.

## Follow-up P0 coding — Sample No. safeguards

- Hardened `schema/031_sample_number.sql`: the sequence now advances beyond the existing sequence value, highest immutable sample ID, and highest existing `SMP-<digits>` suffix. This prevents a collision if historical records already contain a manually assigned Sample No. higher than the sample ID.
- Updated `sections/qc.py`: QC history search now includes Sample No. alongside batch number, A.R. number and status.
- Added regression checks to `test_fix4.py`: create a sample through the production batch API, verify the generated Sample No. format and verify uniqueness.
- Commits on P0:
  - `60e73dada9d57a72262ec6c885b3d8642a43055e` — initial allocator hardening (superseded by corrected full-file commit below).
  - `548a01ef933e0487c8bf851cb81ffcde8be9a6dc` — QC Sample No. search.
  - `9e130f97e362c4af3927624cb268f92abbf3a6e0` — Sample No. regression test (regex assertion corrected in later commit).
  - `17bc07c2d7d4ad8995afc0edd7c88b4cd5d041c8` — corrected complete migration file.
  - `bbc9415233f4960ab980d72ae31748fe08c2766d` — corrected regression regex.
- Latest P0 head at time of report update: `bbc9415233f4960ab980d72ae31748fe08c2766d`.
- These changes are source edits only. No PostgreSQL, browser or cloud tests were executed. Do not mark these checks as passing until `test_fix4.py` is run against a fresh isolated database.
- P0 remains separate from `main`; no merge, deployment or production-data change was made.


## Additional P0 regression coverage — 2026-12-25

- `test_fix4.py` now covers QC JSONB rename collisions (HTTP 409, both result values preserved, master-list rename rolled back), successful collision-free rename, area dispatch authorization/invalid equipment, and parallel request-ID retries from two separate sessions (exactly one reading expected).
- `test_sm.py` now checks BMR version history, preservation of the old master record, and that an existing batch remains pinned to the master version used when it was opened.
- `ui_b.py` now checks the operator dashboard at 375, 768, 1024 and 1400 px for document-level horizontal overflow.
- Existing `test_c.py` continues to cover MPIN signature rules, signer-role enforcement, Production Manager-before-QA final sign-off and audit entries.
- Latest P0 source commit for this coverage: `6435d5f13bf9b7e46c382fb3a721f360e3cfcd19`.
- These are test additions only; they have **not been executed**. No PostgreSQL or browser pass is claimed. Cloud execution remains skipped as instructed.

### Still not proven

- Successful Column sample dispatch against a real active Column batch and Flaker dispatch against a configured grade, including exact batch-number linkage.
- Full responsive checks on the BMR editor, e-BMR, QC and area pages; the new four-width assertion currently covers the operator dashboard.
- Runtime execution of JSONB transaction rollback, BMR version pinning, and parallel request-ID tests against isolated PostgreSQL.
- End-to-end browser execution and all remaining API/security suites.



## Follow-up code checkpoint — 2026-12-25

- Added Flaker active-grade dispatch and stored batch-link assertions to `test_fix4.py`.
- Added BMR BOM role assertions to `test_c.py` for Operator and Supervisor slots.
- Latest P0 HEAD: `ec513cfa6d0f147d301c5016ee1672014f0aee2e`.
- Tests are source additions only and have not been executed. Cloud execution remains skipped. Column success against a running Column batch and responsive checks outside the dashboard remain pending.


## Column linkage test added — 2026-12-25

- `test_fix4.py` now creates a disposable Column fixture through the Admin API, starts a Column batch, dispatches a sample as Production, and checks that the saved sample uses the exact running batch number and selected Column.
- Latest P0 HEAD: `8218cf4804af3b0faa15f17c0af0599d8dec4425`.
- Source-level test addition only; PostgreSQL/browser execution remains unrun. Cloud execution remains skipped.


## Deterministic area-dispatch fixtures — 2026-12-25

- `test_fix4.py` now creates its own active Flaker grade and month code before testing successful Flaker sample dispatch; it also creates and starts its own Column batch before checking sample-to-batch linkage.
- Latest P0 code commit: `1e0e4b0f373935b490c3e54abea2752d0cda7060`.
- These regression tests have not been executed. Cloud execution remains skipped.


## Remaining P0 work — refreshed 2026-12-25

1. Expand responsive viewport coverage to BMR master editor, e-BMR, Samples, Column, Flaker and Flaker QC. Dashboard currently has 375/768/1024/1400px coverage only.
2. Review the newly added JSONB rename, area dispatch, BMR history/signature and concurrent request-ID tests for fixture validity and cleanup.
3. Execute the isolated PostgreSQL suite locally; record exact commands, environment and pass/fail output. Do not use cloud workflows.
4. Execute browser suites locally and fix verified layout or JavaScript failures.
5. Run final API/security regression review, then report release readiness. No merge/deploy without approval.

Current boundary: no cloud workflow, no production database, no merge to main, no deployment. All newly added regression tests remain unexecuted until an isolated local environment is available.


## P0 coding checkpoint — regression exit status — 2026-12-25

- Fixed the BMR master suite `test_sm.py` to exit non-zero whenever any assertion fails.
- Added the same explicit failure exit behavior to `test_b.py`, `test_f22.py`, `test_f9.py`, `test_f11.py`, `test_f20.py` and `test_c.py`.
- This makes direct local runs and CI fail reliably on assertion failures instead of relying only on parsing printed output.
- Commits: `700c08f` (test_sm), `28f24a1` (test_b), `ffce92a` (test_f22), `85dd56f` (test_f9), `3e1ed89` (test_f11), `0a1b25d` (test_f20), `0187919` (test_c).
- These suites were not executed. This is a test-harness reliability fix, not a test pass.
- Responsive viewport helper expansion was attempted but GitHub blocked the source-file write; `ui_b.py` remains unchanged. Responsive coverage outside the dashboard is still pending.
- Cloud execution remains skipped. No merge, deployment, or production database access.

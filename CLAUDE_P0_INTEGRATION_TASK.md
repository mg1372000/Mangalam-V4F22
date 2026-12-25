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
# Testing

Use disposable PostgreSQL databases only. Never point a test at production.

## Test server
The suites expect PostgreSQL 16 on socket directory `/tmp`, port `5433`, with a superuser role
`pgtest` (trust login). Install `requirements.txt` and, for browser suites, `playwright`.

```bash
export PGHOST=/tmp PGPORT=5433 PGUSER=pgtest SECRET_KEY=test-only
```

## API suites
One fresh database per suite, named in `TDB`:
```bash
createdb t1 && TDB=t1 python3 test_b.py
python3 -m unittest -v test_session_revocation     # needs no database
```
Do not rely on the exit code alone; also check the output for `FAIL` lines.

## Browser suites
Fresh database `cfui` and a server on port 5055 for each suite:
```bash
dropdb --if-exists cfui && createdb cfui
DB_HOST=/tmp DB_PORT=5433 DB_USER=pgtest DB_NAME=cfui \
  python3 -c "import app; from waitress import serve; serve(app.app, host='127.0.0.1', port=5055)" &
python3 ui_b.py
kill %1
```
Most suites use `/usr/bin/google-chrome`; a few also accept `CHROME`. `runsrv.sh` does the server
step but stops every process matching `import app` first.

## Writing tests
- A password change ends the session: sign in again with the new password (see `cl()` in
  `test_b.py` and `login()` in `ui_b.py`).
- Replacement passwords need 8 or more characters with letters and digits.
- First-login password change is enforced, so complete it before calling other APIs.

## Continuous integration
`.github/workflows/p0-cloud-verify.yml` runs on pushes to `p0-sample-management` only. It compiles
source, runs session-security unit tests, and runs every in-repository API and Chromium suite listed
below except the legacy upgrade/browser scripts that require files outside this repository. Each API
suite gets a fresh disposable PostgreSQL database; each browser suite gets a fresh disposable database.

## Run of 2026-12-30 (`version_p-0` after merging seven branches)
Local run, Python 3.13, PostgreSQL 16. All API suites (including `test_merge_fixes.py`), `tests/`, the
session-revocation tests, the 20 browser suites listed in CI order and `ui_urgent.py` passed.
`upgrade_p3.py` was not run (needs an old build). GitHub CI does not run for `version_p-0`.

## Historical run of 2026-12-28 (merge of `p0-sample-management` 5b64f17)
Local run, PostgreSQL 16. All API suites passed except `upgrade_p3.py` (needs an old build outside the
repository). All browser suites passed (`ui_urgent.py` on port 5066). No upgrade check of an old
database was run. This is historical evidence, not verification of the current P0 HEAD.

## Last full run: 2026-12-26
Code identical to the merge of `71a9d44` into `version_p-0` (`d6a075c`); local run, Python 3.13,
PostgreSQL 16, Chrome. CI run 51898349682 passed on `71a9d44`.

### API
| Suite | Historical result | In CI |
|---|---|---|
| `test_b.py` | 48 checks passed (2026-12-26) | yes |
| `test_c.py` | 52 checks passed (2026-12-26) | yes |
| `test_c2.py` | 39 checks passed (2026-12-26) | yes |
| `test_cf.py` | 109 checks passed (2026-12-26) | yes |
| `test_clog.py` | 46 checks passed (2026-12-26) | yes |
| `test_d1.py` | 56 checks passed (2026-12-26) | yes |
| `test_d2.py` | 41 checks passed (2026-12-26) | yes |
| `test_e1.py` | 27 checks passed (2026-12-26) | yes |
| `test_f11.py` | 10 checks passed (2026-12-26) | yes |
| `test_f2.py` | 25 checks passed (2026-12-26) | yes |
| `test_f20.py` | 32 checks passed (2026-12-26) | yes |
| `test_f22.py` | 21 checks passed (2026-12-26) | yes |
| `test_f3.py` | 17 checks passed (2026-12-26) | yes |
| `test_f9.py` | 8 checks passed (2026-12-26) | yes |
| `test_fix4.py` | 82 checks passed (2026-12-26) | yes |
| `test_p2.py` | 74 checks passed (2026-12-26) | yes |
| `test_p3.py` | 85 checks passed (2026-12-26) | yes |
| `test_s3.py` | 88 checks passed (2026-12-26) | yes |
| `test_sm.py` | 20 checks passed (2026-12-26) | yes |
| `test_unified_samples.py` | Current branch: Reactor BMR step, Tank, Other, Column and dashboard lifecycle coverage | yes |
| `test_batch_number_edit.py` | Current branch: Admin toggle, role/MPIN, duplicate rejection, linked-record retention and historical snapshot | yes |
| `test_corr_batches.py` | API regression for audited correction of recorded batch cycle times | yes |
| `test_urgent.py` | API regression for concurrency, correction and MPIN edge cases | yes |
| `test_bmr_full.py` | Current branch: BMR sample-step to QC linkage and all four process flows | yes |
| `test_session_revocation.py` | 8 tests passed (2026-12-26) | yes |
| `test_merge_fixes.py` | Regressions for the 2026-12-30 bug and security fixes | yes |
| `test_archive_print.py` | Archived BMR print data equals the live batch (needs `ARCHIVE_DATABASE_URL`) | yes |
| `upgrade_p3.py` | Requires an older build outside this repository | no |

### Browser
| Suite | Historical result | In CI |
|---|---|---|
| `ui_b.py` | 70 checks passed (2026-12-26) | yes |
| `ui_c.py` | 10 checks passed (2026-12-26) | yes |
| `ui_c2.py` | 25 checks passed (2026-12-26) | yes |
| `ui_c3.py` | 14 checks passed (2026-12-26) | yes |
| `ui_clog.py` | 21 checks passed (2026-12-26) | yes |
| `ui_d1.py` | 22 checks passed (2026-12-26) | yes |
| `ui_d2.py` | 22 checks passed (2026-12-26) | yes |
| `ui_dev123.py` | 59 checks passed (2026-12-26) | yes |
| `ui_e1.py` | 18 checks passed (2026-12-26) | yes |
| `ui_f1.py` | 9 checks passed (2026-12-26) | yes |
| `ui_f20.py` | 16 checks passed (2026-12-26) | yes |
| `ui_f22.py` | Requires an older build outside this repository | no |
| `ui_f3.py` | 7 checks passed (2026-12-26) | yes |
| `ui_f7.py` | 6 checks passed (2026-12-26) | yes |
| `ui_fix4.py` | 34 checks passed (2026-12-26) | yes |
| `ui_unified_samples.py` | Current branch: five sample sources and responsive widths 375/768/1024/1400 | yes |
| `ui_p3.py` | 53 checks passed (2026-12-26) | yes |
| `ui_sm.py` | 13 checks passed (2026-12-26) | yes |
| `ui_corr_batches.py` | Browser regression for audited cycle-time corrections | yes |
| `ui_times4.py` | Browser regression for four BMR cycle-time fields and MPIN corrections | yes |
| `ui_urgent.py` | Uses a separate port (5066); manual suite | no |

## Not covered
`upgrade_p3.py` and `ui_f22.py` need an older project folder not present in this repository. `ui_urgent.py` uses a separate port (5066) and remains a manual suite. Real plant PCs, printers, other browsers, phones, production data, load on the plant server, and
upgrade of a real production database. An upgrade check on synthetic data (2026-12-26) lost no
existing rows.

# Mangalam V4F22 — P0 Release Verification

**Repository:** `mg1372000/Mangalam-V4F22`  
**Branch:** `p0-sample-management`  
**Verified code HEAD:** `bcbca9cefdf117cc0a14985feb207275f7f170ca`  
**Latest automatic CI:** [P0 Cloud Verification #51803991631](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/51803991631)  
**CI result:** ALL THREE JOBS PASS  
**Release status:** **NOT READY — final data-integrity and release review remains**

## Latest verification evidence

All results below are from the same tested SHA, `bcbca9cefdf117cc0a14985feb207275f7f170ca`.

| Job / suite | Result |
|---|---:|
| Source compile and session-security tests | PASS |
| PostgreSQL 16 API/regression suites | PASS — 273 checks, 0 failed, 8 suites |
| `ui_b.py` | PASS — 70 checks, 0 failed |
| `ui_dev123.py` | PASS — 59 checks, 0 failed |
| `ui_fix4.py` | PASS — 30 checks, 0 failed |
| Chromium browser job | PASS |

The browser suite now verifies the main Samples page source selector for reactor processes, Column and Flaker. Column options are restricted to active Columns with a running batch; Flaker options are restricted to active eligible grades. Existing area-page and BMR sample actions remain available.

## Remaining P0 release gate

- [ ] Complete the final review of historical BMR/sample/QC records, signatures, GMP audit trails, role permissions, migration/upgrade compatibility and production workflow behavior.
- [ ] Record the reviewed evidence, exact tested SHA, CI run, any skipped/not-run checks and known limitations.
- [ ] Only then prepare a release recommendation. Do not merge or deploy without explicit user approval.

## Completed — do not repeat without a new defect

- Source compilation and session-security tests pass.
- PostgreSQL 16 API/regression suites pass: 273 checks across eight isolated suites.
- Browser regression suites pass: 70 responsive/UI checks, 59 BMR/developer workflow checks and 30 follow-up regression checks.
- Responsive checks cover Operator dashboard, Samples, QC Samples, Column, Flaker, Flaker QC, BMR master editor and e-BMR at 375/768/1024/1400 px.
- BMR start/edit, version history, async save, draft recovery, duplicate-request protection, equipment validation and historical workflow handling are covered by integrated code and passing tests.
- MPIN/password/session security H1/M1 changes are integrated and runtime-tested. Do not weaken authorization.
- Sample-number uniqueness, batch dispatch, Column/Flaker API dispatch, role checks and JSONB rename-collision behavior are covered by `test_fix4.py`.
- BMR sample dispatch is covered by `ui_b.py`.
- Main-menu Samples sending now supports reactor process, Column and Flaker sources. Existing Column/Flaker area-page and BMR step-level send actions are preserved.
- Approved Stage F6 system masters intentionally have no BOM signature slots; stale BOM-signing targets are rejected. Admin-configured BOM-signature capability remains separate.

## Working constraints

- Stay on `p0-sample-management`; never modify `main`.
- Use isolated/disposable PostgreSQL databases only. Never access or mutate production data.
- Do not merge, deploy, migrate production or manually dispatch cloud workflows without explicit approval. Automatic CI on branch commits is allowed.
- Do not remove distinct sample-send paths, weaken MPIN/security, loosen assertions without evidence, or rewrite historical records.
- Keep changes minimal. Report exact files, commit, test commands/results and remaining risks.

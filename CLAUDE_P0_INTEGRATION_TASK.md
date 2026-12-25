# Mangalam V4F22 — P0 Release Verification

**Repository:** `mg1372000/Mangalam-V4F22`  
**Branch:** `p0-sample-management`  
**Current branch HEAD:** `31a32091e2e9d6dfeeb276550bc6511e994090eb` (documentation-only update)
**Latest fully tested code SHA:** `c218a906e113aeee299d9200adb8955a9356d47b`  
**Latest automatic CI:** [P0 Cloud Verification #51805037432](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/51805037432)  
**CI result:** ALL THREE JOBS PASS  
**Release status:** **NOT READY — final data-integrity and release review remains**

## Latest verification evidence

All results below are from the same tested code SHA, `c218a906e113aeee299d9200adb8955a9356d47b`.

| Job / suite | Result |
|---|---:|
| Source compile and session-security tests | PASS |
| PostgreSQL 16 API/regression suites | PASS — 273 checks, 0 failed, 8 suites |
| `ui_b.py` | PASS — 70 checks, 0 failed |
| `ui_dev123.py` | PASS — 59 checks, 0 failed |
| `ui_fix4.py` | PASS — 33 checks, 0 failed |
| Chromium browser job | PASS |

The browser suites verify responsive layouts at 375/768/1024/1400 px for Operator dashboard, Samples, QC Samples, Column, Flaker, Flaker QC, BMR master editor and e-BMR. They also cover BMR workflow/version/save behavior, historical workflow handling, correction reason + MPIN, unsaved-entry recovery, duplicate-request protection, and the main-menu sample send/detail flows.

## Remaining P0 release gate

- [ ] Complete the final review of historical BMR/sample/QC records, signatures, GMP audit trails, role permissions, migration/upgrade compatibility and production workflow behavior.
- [ ] Record reviewed evidence, exact tested SHA, CI run, skipped/not-run checks and known limitations.
- [ ] Only then prepare a release recommendation. Do not merge or deploy without explicit user approval.

## Completed — do not repeat without a new defect

- Source compilation and session-security tests pass.
- PostgreSQL 16 API/regression suites pass: 273 checks across eight isolated suites.
- Browser regression suites pass: 70 responsive/UI checks, 59 BMR/developer workflow checks and 33 follow-up regression checks.
- Responsive coverage includes Samples, QC Samples, Column, Flaker, Flaker QC, BMR editor and e-BMR.
- BMR start/edit, version history, async save, draft recovery, duplicate-request protection, equipment validation and historical workflow handling are covered.
- MPIN/password/session security H1/M1 changes are integrated and runtime-tested. Do not weaken authorization.
- Sample-number uniqueness, batch dispatch, Column/Flaker API dispatch, role checks and JSONB rename-collision behavior are covered by `test_fix4.py`.
- BMR sample dispatch is covered by browser/API tests.
- Main-menu Samples sending supports reactor process, Column and Flaker. Column choices require an active Column with a running batch; Flaker choices require an active eligible grade. Existing area-page and BMR send actions are preserved.
- Sample number and A.R. links open a detail card with sender/receiver, status, QC result, workflow timestamps and existing sample history. No new schema or open-event audit field was added.
- Approved Stage F6 system masters intentionally have no BOM signature slots; stale BOM-signing targets are rejected. Admin-configured BOM-signature capability remains separate.
- CI failure detection was corrected so successful test labels such as `B1 failed save` are not mistaken for failed assertions.

## Remaining P1 / P2 register

- [ ] Implement and test sample cooldown and valid QC-result reuse rules; first reconcile exact matching key, HH:MM scope, tank association, override permission/reason and audit behavior.
- [ ] Verify all sample lifecycle transitions and status timestamps across reactor, Column, Flaker and BMR-originated samples, including pending, received, result, approved and rejected states.
- [ ] Review BMR/BOM material-consumption linkage, standard-vs-actual quantities, duplicate entry prevention and historical reconciliation.
- [ ] Review Admin process configuration: backdating limits, date/time modes, step dependencies, QC tests/specifications/ranges, rich-text instructions, mandatory/duplicate/move-step controls and yield calculations.
- [ ] Review master-data rename/collision handling and historical references before any consolidation or cleanup.
- [ ] Complete security/deployment configuration review: default credentials, MPIN/password protections, throttling/lockout, HTTPS/security headers, DB least privilege, dynamic SQL identifiers and production settings.
- [ ] Complete migration/upgrade compatibility and final historical-data/audit/permission review; record evidence and known limitations.
- [ ] Reconcile outstanding shared-file and open-PR changes independently before any merge.
- [ ] Keep this checklist and `CLAUDE.md` synchronized; move items to Completed only after source evidence and tests confirm them.

## URL convention
Use a literal forward slash `/` as the path separator in ordinary URLs. Example: `https://github.com/owner/repo/blob/branch/folder/file`. Do not use backslashes or encode path separators as `%2F` when constructing normal repository/page URLs.

## Working constraints

- Stay on `p0-sample-management`; never modify `main`.
- Use isolated/disposable test databases only. Never access or mutate production data.
- Do not merge, deploy, migrate production or manually dispatch cloud workflows without explicit approval. Automatic CI on branch commits is allowed.
- Do not remove distinct sample-send paths, weaken MPIN/security, loosen assertions without evidence, or rewrite historical records.
- Keep changes minimal. Report exact files, commit, tested SHA, test results and remaining risks.

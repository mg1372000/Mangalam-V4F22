# Mangalam V4F22 — P0 Remaining Work

**Repository:** `mg1372000/Mangalam-V4F22`  
**Branch:** `p0-sample-management`  
**Last verified code HEAD:** `21be63089797e14ff7613850cf15d06fe449e7fe` (documentation update follows)  
**Release status:** **NOT READY**

This file contains only outstanding P0 release gates. Reconcile integrated PR #3 (UI CSS), PR #4 (QA/developer/BMR), PR #5 (security), current source, and agent discussions before reopening any older requirement. Do not redo completed work unless a new failure requires it.

## Reconciliation update — 2026-12-25

- `test_fix4.py` already covers sample-number uniqueness, batch dispatch, Column/Flaker dispatch, role checks and JSONB rename collision behavior; CI #41 passed all 82 checks. Do not list these as missing.
- PR #4 integrated the developer/BMR and QA changes; PR #5 integrated security H1/M1; PR #3 integrated responsive CSS. Their implementation is present in P0 and must be verified, not reimplemented.
- CI #41 browser failure was traced to `ui_dev123.py`: the MPIN setup modal overlay intercepted the `New Batch` click. A wait for the modal to close was added.
- CI #41 `test_b.py` failures were traced to stale hard-coded master versions and a QC test sending the pre-password-change password. The fixture now validates positive master versions for all processes (with detailed Isomerisation version assertions retained) and sends the QC user's current password so the test MPIN adapter can use MPIN. No app authorization was weakened.
- The next CI pass exposed a stale BOM-signature test: Stage F6 explicitly removes BOM sign-off slots from all four approved system masters. The test now asserts that the Isomerisation master has no BOM sign-off slots and that an attempted stale BOM signing target is rejected. Application behavior was not changed. `BMR_MASTER.md` now documents this distinction. Fix commit: `1e9b8ff96c174ab89e0fe78961e7799bc24ed0d8`.
- Responsive checks were added in `ui_b.py` for Samples, QC Samples, Column, Flaker, Flaker QC, BMR master editor and e-BMR at 375/768/1024/1400 px. All 65 `ui_b.py` checks now pass, including BMR master editor at 375 px. The BMR signature-slot table is wrapped in the existing horizontal-scroll container.
- Fix commits: `115adcdc354e765b8546d73bfe72d64d024a227e`, `fabdb693341c708dd3ccf1732f3f634f88d8023d`, `bd52f82c3f68a47b6402d3210d4f0944459af9bf`. CI #41 is historical; these fixes await a fresh green run.

## Latest verification evidence

Latest automatic CI run: [P0 Cloud Verification #51798563948](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/51798563948)
Tested code SHA: `21be63089797e14ff7613850cf15d06fe449e7fe`.

- Source compile and session-security tests: PASS.
- PostgreSQL 16 API/regression: PASS — 273 checks, 0 failed across eight suites.
- Chromium: `ui_b.py` PASS — 65 checks, 0 failed, including all expanded responsive checks. `ui_dev123.py` FAILS before Task 1 because a `.modalbg` overlay remains open after login/process navigation; the current wait for all modal overlays times out. `ui_fix4.py` was not reached.

### Remaining P0 release gates

- [ ] Diagnose which modal overlay remains open in `ui_dev123.py` after mandatory password change and MPIN setup; log its id, class, text and trigger. Do not force-click through or hide a modal without understanding it.
- [ ] Fix the browser-test setup only if the overlay is a stale test fixture; fix application behavior only if the modal is incorrectly left open for a real user.
- [ ] Run `ui_dev123.py` and `ui_fix4.py` to completion.
- [ ] Re-run the complete automatic CI suite and confirm all three jobs pass on the same code SHA.
- [ ] Final review of historical BMR/sample/QC data, signatures, audit trails, role permissions, migration compatibility and production workflow behavior.
- [ ] Record exact final tested SHA, CI run, pass/fail/skipped/not-run counts and known limitations before release recommendation.

### Known source/test reconciliation

- `test_b.py`: positive master-version validation for all processes; specific Isomerisation version/history assertions retained. QC test uses the post-change password so the test adapter can set/use the test MPIN. Application authorization is unchanged.
- `test_c.py`: verifies that Stage F6 approved system masters have no BOM signature slots and that a stale BOM-signing target is rejected.
- `ui_b.py`: all 65 checks pass. The mobile BMR editor overflow was traced to an unwrapped signature-slot table; `bmSlots()` now wraps the table in `.tw` so it scrolls within the editor rather than widening the page.
- `ui_dev123.py`: the current blocker is a modal overlay that remains visible after the initial login/MPIN sequence. The latest test logs do not yet identify which modal or why it is open.

### Integrated work not to redo

- PR #3: responsive CSS in `static/css/theme.css` is already integrated; remaining work is runtime/device verification.
- PR #4: QA/developer/BMR changes are integrated, including BMR start/edit, versions, async save/draft recovery, duplicate request protection, equipment validation and historical workflow handling.
- PR #5: security H1/M1 changes are integrated; session/password security still requires passing runtime verification.
- `test_fix4.py` already verifies sample-number uniqueness, batch dispatch, Column/Flaker dispatch, role checks and JSONB rename collision behavior (82/82 passed in CI #41).
- BMR sample dispatch is covered by `ui_b.py`; do not duplicate or redesign it without a new defect.

## Working constraints

- Stay on `p0-sample-management`; never modify `main`.
- Use isolated/disposable test databases only; no production database access or mutation.
- Do not merge, deploy, or manually dispatch cloud workflows without explicit approval. Automatic CI triggered by a branch commit is distinct from manually dispatching a workflow.
- Do not remove sample dispatch paths, weaken MPIN/security checks, loosen assertions without evidence, or rewrite historical records.
- Keep changes minimal and report exact files/commit/test outcomes.

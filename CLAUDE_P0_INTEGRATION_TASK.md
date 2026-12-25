# Mangalam V4F22 — P0 Remaining Work

**Repository:** `mg1372000/Mangalam-V4F22`  
**Branch:** `p0-sample-management`  
**Last verified code HEAD:** `c81cd5d29e5feb251a4f67f83694d11d0f9d3efe` (documentation update follows)  
**Release status:** **NOT READY**

This file contains only outstanding P0 release gates. Reconcile integrated PR #3 (UI CSS), PR #4 (QA/developer/BMR), PR #5 (security), current source, and agent discussions before reopening any older requirement. Do not redo completed work unless a new failure requires it.

## Reconciliation update — 2026-12-25\n\n- `test_fix4.py` already covers sample-number uniqueness, batch dispatch, Column/Flaker dispatch, role checks and JSONB rename collision behavior; CI #41 passed all 82 checks. Do not list these as missing.\n- PR #4 integrated the developer/BMR and QA changes; PR #5 integrated security H1/M1; PR #3 integrated responsive CSS. Their implementation is present in P0 and must be verified, not reimplemented.\n- CI #41 browser failure was traced to `ui_dev123.py`: the MPIN setup modal overlay intercepted the `New Batch` click. A wait for the modal to close was added.\n- CI #41 `test_b.py` failures were traced to stale hard-coded master versions and a QC test sending the pre-password-change password. The fixture now validates positive master versions for all processes (with detailed Isomerisation version assertions retained) and sends the QC user's current password so the test MPIN adapter can use MPIN. No app authorization was weakened.\n- The next CI pass also exposed stale BOM signature-key assumptions in `test_c.py`: Isomerisation's approved master uses the configured Operator/Supervisor keys (`op`/`sup`), not `weighed`/`checked`. The test now derives the operator and supervisor keys from the returned master and retains the role-enforcement assertions. Fix commits: `6b5b4ee2326440f5ddfcc32e2198402cfe9fbc97`, `c81cd5d29e5feb251a4f67f83694d11d0f9d3efe`.\n- Responsive checks were added in `ui_b.py` for Samples, QC Samples, Column, Flaker, Flaker QC, BMR master editor and e-BMR at 375/768/1024/1400 px. Existing dashboard checks remain.\n- Fix commits: `115adcdc354e765b8546d73bfe72d64d024a227e`, `fabdb693341c708dd3ccf1732f3f634f88d8023d`, `bd52f82c3f68a47b6402d3210d4f0944459af9bf`. CI #41 is historical; these fixes await a fresh green run.\n\n## Latest verification evidence

CI run #41: [P0 Cloud Verification](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/51791672521)

| Job | Result | Evidence |
|---|---|---|
| Source compile and session security unit tests | PASS | Completed successfully |
| PostgreSQL 16 API/regression suites | FAIL | `test_fix4.py` passed all 82 checks; `test_b.py` has two remaining failures below |
| Chromium browser regression suites | FAIL | Browser suite step failed; inspect the job log to identify the first failing assertion |

### 1. Fix the two remaining PostgreSQL `test_b.py` failures

- [ ] **BMR master versions assertion:** The test reports `masters exist for the 4 processes` as failed. Inspect the actual API response and canonical seed/master data. Correct the expected versions only when supported by the source/fixture; do not simply loosen or remove the assertion.
- [ ] **QC signature MPIN contract:** QC signing currently fails with `Enter the 4-digit MPIN.` Trace the BMR sign route and MPIN validation in the current application. Update the test fixture/request to use the real supported MPIN contract, or fix the application only if the route is defective. Do not replace MPIN validation with password validation or weaken authorization.

### 2. Diagnose and fix the Chromium regression failure

- [ ] Inspect the failed browser job log from CI run #41 and identify the first failing test/assertion.
- [ ] Reproduce the failure against a disposable database and the configured Chromium/Playwright environment.
- [ ] Fix only the confirmed cause; retain all existing browser assertions.

### 3. Complete responsive viewport coverage in `ui_b.py`

- [ ] Commit the pending viewport checks for Samples, QC Samples, Column, Flaker, Flaker QC, BMR master editor and e-BMR.
- [ ] Run the helper at 375, 768, 1024 and 1400 px on each targeted page.
- [ ] Preserve viewport height and restore the original viewport after each check.
- [ ] Check horizontal overflow on the document, body and relevant page containers; allow intentional scrollable sub-containers.
- [ ] The existing dashboard four-width check is already present; do not duplicate it.

The minimal page-coverage patch was previously prepared but was not committed because the GitHub write was blocked. Re-fetch `ui_b.py` before applying it; do not assume the local or remote file has changed.

### 4. Final verification and release decision

- [ ] Re-run the focused `test_b.py` tests after the two fixes.
- [ ] Re-run all configured PostgreSQL API/regression suites and confirm no printed failure or non-zero exit.
- [ ] Re-run all configured Chromium browser suites and responsive checks.
- [ ] Confirm the source/session security job remains green.
- [ ] Record the exact tested commit, commands, job results and any skipped tests.
- [ ] Review any remaining data-integrity, history, signature, authorization and audit risks before recommending release.

## Working constraints

- Stay on `p0-sample-management`; never modify `main`.
- Use isolated/disposable test databases only; no production database access or mutation.
- Do not merge, deploy, or manually dispatch cloud workflows without explicit approval. Automatic CI triggered by a branch commit is distinct from manually dispatching a workflow.
- Do not remove sample dispatch paths, weaken MPIN/security checks, loosen assertions without evidence, or rewrite historical records.
- Keep changes minimal and report exact files/commit/test outcomes.

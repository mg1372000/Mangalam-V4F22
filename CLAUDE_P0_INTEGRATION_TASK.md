# Mangalam V4F22 — P0 Integration and Implementation Task for Claude

**Repository:** `mg1372000/Mangalam-V4F22`  
**Assigned branch:** `p0-sample-management`  
**Task status:** Implementation authorized on this branch only  
**Do not merge or deploy.**

## 1. Objective

Reconcile the approved work from the developer, security, and QA branches into `p0-sample-management`, while preserving all existing P0 Sample Management work. Make the smallest safe changes, run tests, and update this same Markdown file with evidence and final status.

This is NOT permission to blindly merge another branch. Inspect and port/reconcile changes deliberately.

## 2. Verify current repository state first

1. Confirm access to `mg1372000/Mangalam-V4F22`.
2. Checkout `p0-sample-management` and pull its latest state.
3. Record the exact starting commit SHA.
4. Compare the latest commits and file diffs from:
   - `developer`
   - `security-hardening`
   - `security-fix-h1-m1`
   - `qa-fix-request-id-scope-retention`
   - `ui-design` (review only; do not integrate)
5. Inspect PR #4: https://github.com/mg1372000/Mangalam-V4F22/pull/4
6. Do not assume the PR's mergeable flag proves functional safety. P0 and QA branches have diverged.

## 3. Existing P0 work that MUST be preserved

Verify the current P0 implementation and retain it:

- `schema/031_sample_number.sql`: stable Sample No. backfill, sequence, default, NOT NULL and uniqueness.
- Migration 031 additions for QC fields `purpose`, `spec_info`, and `extra`, including safe sequence initialization.
- `sections/masterlists.py`: JSONB rename collision detection for `samples.components` and `samples.extra`; safe handling and audit behavior.
- `sections/qc.py`: Sample No. in QC sample output.
- `static/js/30_qc_reports_admin.js`: Sample No. in QC reports/lists.
- `SECTIONS.md`: migration documentation.

Check the actual current branch files; this list is a preservation checklist, not a substitute for source inspection. Do not remove, weaken, or overwrite this work.

## 4. Changes to reconcile from other branches

Review and integrate only after understanding behavior, dependencies, and overlap:

### Developer / BMR
- `BMR_MASTER.md`
- `TESTING.md`
- `core.py`
- `schema/020_batches.sql`
- `schema/090_bmr.sql`
- `sections/batches.py`
- `sections/bmr.py`
- `static/js/104_deh.js`
- `static/js/70_bmr_master.js`
- `static/js/75_ebmr_page.js`
- `static/js/90_master_data.js`
- `static/js/98_bmr_editor.js`
- `test_b.py`, `test_fix4.py`, `ui_b.py`, `ui_dev123.py`, `ui_fix4.py`

### Security
- `core.py`
- `sections/auth.py`
- `static/js/10_core_session.js`
- `test_session_revocation.py`
- `test_f22.py`, `test_f9.py`, `test_f11.py`, `test_f20.py`, `test_b.py`, `test_c.py`, `test_sm.py`

### QA integration branch
Use `qa-fix-request-id-scope-retention` as a comparison/reference branch, not as an automatically trusted replacement. It contains combined work and additional QA changes. Review its exact diffs, especially shared files:
- `core.py`
- `static/js/10_core_session.js`
- `schema/090_bmr.sql`
- `test_b.py`
- `test_fix4.py`

Also inspect all other changed files and commits in PR #4. Confirm whether any source-branch changes are missing from the QA branch before concluding integration is complete.

## 5. Required safety and compatibility checks

- Preserve Sample No. generation and historical sample identifiers.
- Preserve JSONB collision protection and audit records.
- Preserve existing QC/sample APIs and workflows.
- Preserve historical BMR records, versions, completion percentages, signatures, print output, and audit history.
- Validate request-ID idempotency is scoped to user, batch, and operation; confirm retention/expiry behavior and migration compatibility.
- Validate session revocation across multiple app processes and password-change enforcement.
- Validate BMR correction rules, reason/MPIN checks, and atomic audit behavior.
- Validate reactor-only workflow behavior for new batches while legacy batches remain unchanged.
- Check permissions and authorization; do not weaken access controls.
- Do not run destructive tests against production. Use a disposable PostgreSQL database.
- Do not remove files as cleanup without proving they are unused.

## 6. UI branch boundary

The `ui-design` branch and PR #3 remain separate under the existing instruction. Do not merge or cherry-pick its CSS/UI changes into P0. You may report dependencies or conflicts, but wait for separate approval before integrating UI work.

## 7. Implementation and testing

1. Build a file-by-file reconciliation table: already present, missing, changed, conflicting, not applicable.
2. Resolve shared-file conflicts deliberately; retain P0 sample-management behavior.
3. Implement the necessary changes directly on `p0-sample-management`.
4. Add/update focused regression tests.
5. Run relevant unit/API tests, browser tests, and migration/upgrade tests on a disposable database.
6. Run syntax/static checks where relevant.
7. If a test cannot run, state why; never report it as passed.
8. Review the final diff against the starting P0 commit and check for accidental unrelated changes.
9. Commit changes to `p0-sample-management` with clear commit messages. Do not merge any PR.

## 8. Restrictions

- Do not modify `main`.
- Do not merge PR #1, #2, #3, or #4.
- Do not deploy.
- Do not access or modify production data.
- Do not change repository visibility or branch protection.
- Do not integrate `ui-design`.
- Do not claim completion without commit SHAs and test evidence.
- If a business-rule ambiguity or data-integrity risk cannot be resolved from source, stop that part and report the precise question.

## 9. Update this file when finished

Replace the status below with a dated, evidence-based report. Keep the original task instructions intact and append your report under **Implementation Report**.

### Implementation Report

**Status:** NOT STARTED  
**Date:**  
**Starting P0 commit:**  
**Final P0 commit(s):**  

#### Branch and commit verification
- Branches inspected:
- Source commits reviewed:
- PR #4 status:
- Any source changes not represented in QA branch:

#### Reconciliation
| Area/file | P0 baseline | Source change | Action taken | Evidence/status |
|---|---|---|---|---|
| Sample No. migration and QC | | | | |
| JSONB rename protection | | | | |
| BMR/backend | | | | |
| Session/security | | | | |
| Request-ID/idempotency | | | | |
| Frontend | | | | |
| Tests/docs | | | | |

#### Files changed
List every changed file and explain why it changed.

#### Tests
For every command, record exact command, environment/database type, result, and failures. Separate PASSED, FAILED, BLOCKED, and NOT RUN.

#### Data integrity and regression review
Report results for historical samples, QC/AR links, BMR history, signatures, audit logs, permissions, and legacy batch behavior.

#### Remaining risks / decisions
List unresolved conflicts, untested cases, and questions requiring user decision.

#### Final recommendation
Choose one: READY FOR REVIEW / NOT READY / BLOCKED. Explain why. Confirm explicitly that no PR was merged and no deployment or production-data change occurred.

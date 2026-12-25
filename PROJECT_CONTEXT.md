# Mangalam V4F22 — Central Project Context

**Repository:** `mg1372000/Mangalam-V4F22`  
**Current integration branch:** `p0-sample-management`  
**Last branch HEAD verified for this document:** `c6a22753e983f3b4d5faf987e256af2d35cca267`  
**Document purpose:** Central, durable project requirements, architecture/workflow expectations, development history, current P0 status, and handoff context for ChatGPT, Claude, Gemini, Copilot (if enabled), developers, and auditors.

> **Source-of-truth rule:** Current repository code, migrations, database schema, tests, and verified GitHub state take precedence over this document. This document is a requirements and coordination reference, not proof that a feature is implemented or production-ready. Reconcile every item against source before changing code.

---

## 1. Project purpose and objectives

Mangalam V4F22 is an existing electronic Batch Manufacturing Record (eBMR) application. The goal is to complete and improve the current application without unnecessary redesign while preserving approved production workflows, user access, historical records, auditability, and existing functionality.

Primary objectives:
- Maintain reliable BMR start, edit, save, version history, sign-off, correction, and print workflows.
- Deliver safe sample management and QC workflows for Reactor, Column, Flaker, and Tank equipment.
- Preserve production, batch, material-consumption, QC, AR, signature, and audit history.
- Improve BOM/material consumption, administration, security, and responsive UI only after source reconciliation.
- Coordinate work across GitHub and AI/development agents with clear ownership and evidence.
- Test using isolated disposable databases and synthetic records before release.

**Working principle:** Inspect first. Reconcile second. Change minimally. Test thoroughly. Preserve history. Report evidence. Obtain approval.

## 2. Repository, branches, and change controls

Repository: `mg1372000/Mangalam-V4F22`

### Current branch policy
- `main` is the stable baseline. Do not modify it directly.
- `p0-sample-management` is the current consolidated P0 integration and verification branch.
- Perform current P0 work only on `p0-sample-management`, unless the project owner explicitly changes the assignment.
- Historical feature branches (`developer`, `data-fixes`, `ui-design`, `auditor`, and security/QA branches) are retained as historical development context; do not assume they are current work targets.
- Do not merge a PR, deploy, alter production configuration, or modify production data without explicit approval.
- Do not force-push or rewrite branch history.
- Check branch HEAD and file contents before each write.
- Review shared-file overlap before parallel development.
- Keep changes minimal and avoid unrelated refactoring.
- Never infer an agent has repository access; verify actual access and resulting commits.

### Consolidation recorded on P0
The following PRs were reported merged into `p0-sample-management`:
- PR #3 — responsive UI CSS; merge commit `73083231e5f32dabefe25c24228c585f3c3b41f2`.
- PR #4 — QA/developer/BMR integration; merge commit `5ce96b894efbd5c492ffdca4b1ec54fa9f1d295d`.
- PR #5 — security H1/M1; merge commit `214b543eb2dd6a892ffb136bbd3cdea2e3af504c`.

Historical branch comparisons recorded all compared non-P0 branch tips as ancestors of P0. This proves commit ancestry only, not runtime correctness or deployed behavior. `main` was not changed by this consolidation.

## 3. AI and human responsibilities

- **Claude / implementation agents:** Work only within the currently assigned branch and task. Inspect first, implement minimal approved scope, add regression tests, and report exact commits and test evidence.
- **Independent auditor:** Read-only review unless implementation is explicitly authorized. Review security, migration safety, regression risks, auditability, and test completeness.
- **ChatGPT:** Maintain requirements/context, reconcile reports, inspect connected GitHub evidence, coordinate tasks, identify conflicts and gaps, and avoid unsupported completion claims.
- **Gemini / secondary reviewer:** Independent analysis, review, and test-case generation when useful.
- **GitHub Copilot coding agent:** Use only if the repository/account exposes the feature. Issue #6 was created for P0 Stage 2; GitHub's assignee API did not retain the `copilot` assignee and the user reports no Copilot option in the UI. Do not claim Copilot accepted or owns the task.
- **Project owner:** Retains final authority over requirements, business rules, implementation approvals where required, migrations, PR approval/merge, release, and production deployment.

Every agent must distinguish verified facts, source observations, assumptions, predictions, unverified claims, and pending decisions.

## 4. Non-negotiable data integrity and GMP rules

Protect all of the following:
- Historical BMR records, original values, versions, completion percentages, and printed records.
- Production batches, material consumption, yields, and released-batch history.
- QC results, AR records, sample history, and sample-to-AR relationships.
- Operator, supervisor, manager, and QA signatures and approvals.
- GMP audit trails, correction history, timestamps, and identity records.
- Existing users, roles, permissions, and authorization checks.

Never silently overwrite historical values. Corrections must use an authorized and auditable correction workflow with reason, identity, and timestamp. Do not delete or fabricate historical records. Never use production credentials or data in tests. Prefer additive, repeatable migrations and verify compatibility against an existing disposable database before release.

## 5. Development reconciliation and acceptance method

For every requirement:
1. Identify the relevant UI, route/API, database schema, migration, and tests.
2. Reconcile current behavior: Implemented, Partially Implemented, Missing, Defective, or Unverified.
3. Confirm the business rule; do not infer missing rules.
4. Propose the smallest safe change and identify shared-file conflicts.
5. Define baseline and regression tests.
6. Verify permissions, audit trails, historical data, and adjacent workflows.
7. Report exact files, commits, commands, test outcomes, limitations, and decisions.
8. Obtain approval where required before implementation, migration, merge, or deployment.

Do not duplicate a feature because it appears in a new request; inspect whether it already exists.

## 6. BMR functional requirements

These are requirements to verify against current code, not blanket claims of implementation:
- BMR start page should show Reactor selection and Instructions only.
- Edit BMR should not incorrectly show obsolete Tank or other equipment selection.
- Latest approved BMR version should be the default while preserving historical versions.
- Saving should not require a full-page refresh.
- Prevent duplicate submissions and protect unsaved-entry recovery.
- Remove duplicate calendar icons where confirmed.
- Preserve existing process functions and approved layout.
- Support samples for Reactor, Column, Flaker, and Tank.
- Review duplicate Master Tank and QC components.
- Correct signature icon alignment.
- Keep correction-entry UI simple; do not add unnecessary supervisor signature requirements.
- Preserve historical completion percentages and print output.
- Validate equipment and role permissions on the server, not only in the UI.
- Verify retry/discard behavior, save reliability, version history, and historical BMR rendering.

### BMR process/master editor history (from project test documentation)
Historical implementation notes describe:
- Step instruction formatting in the BMR editor and print.
- Step time modes: From-To, one date/time, date only, time only, or none.
- Per-step dependency setting (“can be signed only after step N”).
- Revision number, reason, signature, and new version on save.
- Section/step editor, equipment lists, yield settings, checklists, dropdowns, BOM/tables/limits/deviations, final sign-off slots, preview, and Save & apply.
- Operator-only signing mode for selected rows.
- Correction cards with old/new values, reason, operator e-sign, server time, and correction history.
- Manager then QA final sign-off order; server must reject QA before manager.
- Dehydrogenation master requirements and associated source/catalyst/readings/yield tables.
- Column Log sheet, shift review/sign-off, and dashboard integration.

These are historical documentation entries. Verify the actual current source, schema, and test coverage before relying on them.

## 7. Sample management and QC business rules

### Confirmed business rules
- Cooldown applies to all configured stages and equipment types.
- Admin configures cooldown duration in HH:MM format.
- Cooldown begins at Sample Collected / Sent time.
- Authorized users may override cooldown only with a mandatory audit-logged reason.
- QC result reuse accepts Completed/Entered results.
- Rejected or invalid results cannot be reused.
- Compatibility requires the same stage and same step.
- Sample types are configurable independently for each equipment type.
- AR-to-Sample relationship is strictly one-to-one: one AR per sample.
- Avoid unnecessary restrictions that defeat the objective of reducing QC workload.

### Equipment identity example
For a Column Feed sample, the sample is associated with the tank, not the reactor. If the same tank's Feed sample is within configured cooldown, changing BMR step or reactor should not automatically require a new sample. A different tank requires a new sample. This illustrates the intended identity rule; do not hardcode a special case only for Feed samples.

### Sample card and tracking expectations
Display:
- AR number and Sample number.
- Sent by and sample sent time.
- Received by.
- Result and status, including Pending.
- Link/open tracking.

The Samples tab should allow opening a sample card by clicking its AR number or Sample number. A horizontal workflow stepper is preferred.

### BMR references
Where a BMR step requires a reference, use a dropdown for available AR number / batch number rather than unrestricted manual text. Reconcile reference/generation rules against current code and obtain approval for unresolved business rules.

### Sample dispatch paths to audit
The user explicitly wants a source-confirmed inventory of every sample-send route and duplicate entry point:
- Samples / Sample Management main menu.
- Column workflow.
- Flaker workflow.
- Dashboard entry point (check whether duplicate and whether it should be removed).
- BMR send-sample action.
- Any other equipment-specific or shared workflow discovered in routes/UI.
- Sample number generation, display, uniqueness, and propagation into QC/reporting.

Do not remove a UI entry point until confirming whether it is duplicate, used by a distinct workflow, or required by a role.

## 8. P0 sample-management implementation to preserve

### Sample number migration
- `schema/031_sample_number.sql` adds `samples.sample_no`.
- Deterministic historical backfill uses the immutable numeric ID to form identifiers such as `SMP-00000001`.
- Sequence/default, NOT NULL, and uniqueness are established.
- QC fields `purpose`, `spec_info`, and `extra` are added as documented.
- Sequence initialization was corrected using maximum existing ID and `is_called`.
- `sections/qc.py` includes `sampleNo` in sample output mapping.
- `static/js/30_qc_reports_admin.js` displays Sample No. in QC report/list tables.
- `SECTIONS.md` documents migration 031.

### JSONB rename collision protection
- `sections/masterlists.py` checks rename conflicts in `samples.components` and `samples.extra`.
- Unsafe collisions are prevented rather than silently overwriting a destination value.
- Cascade operations return conflict behavior (409) where applicable.
- Automatic `DOC_RENAMES` collision pre-check skips conflicting renames and records audit behavior.
- Safe cascade runs before master-list update/delete.
- Preserve this protection and test both conflict and non-conflict paths.

### Session/security fixes recorded on P0
- `cd6ca500ec639ff9e31047fa22187d9c5f997d96`: refresh cached session activity from newer DB timestamp to avoid stale multi-worker session state.
- `e5479a548ee41178d436a4b74c0700ca39255a8f`: regression test for session timestamp issue.
- `8d3a021d8765444b5b2c5304109b4aaefb1d231c`: `test_fix4.py` reauthentication after mandatory password change.
- `c1e72bb2262ffddd2d8dd2b69eb6d602fd8f033c`: M1 reauthentication correction in `ui_b.py`.
- `c0e8d7cdf9260f6885b54dd50ee9d240d240d9e6`: M1 reauthentication correction/assertion in `ui_dev123.py`.
- `24c2578e07557a65c04bc5eab5648b85a0e6d268`: M1 reauthentication correction/assertion in `ui_fix4.py`.
- Browser helper changes were source-inspected; do not describe them as browser-tested unless a real run is recorded.

## 9. BOM, AR, and material consumption

Requirements to reconcile:
- Overall BMR material usage must link to the BOM table.
- Avoid repeatedly entering the same material consumption manually.
- Investigate existing Admin setting/concept for quantity per BMR before proposing a new setting.
- Avoid duplicate audit-reason prompts when quantity is changed in BOM and reflected elsewhere.
- Preserve material consumption and historical production records.

The relationship among BOM standard quantity, actual quantity, BMR consumption, and administrative quantity settings must be traced in current code/schema before implementation.

## 10. Admin settings and future improvements

Investigate existing behavior before adding or changing:
- Allowed backdated/backtime entry duration.
- Step date-time mode: Full date-time, Date only, Time only, or None.
- After Step dependencies.
- BOM master and material code.
- Standard versus actual quantity.
- Operator sign-off per material item.
- BOM item linked to a process step.
- Multiple QC tests, specifications, ranges, and results.
- Rich-text process instructions.
- Duplicate, move, and mandatory-step controls.
- BMR preview.
- Yield calculation administration.

Admin-only changes must not unintentionally alter production-user screens. Backdated entry must use an Admin-configured limit and preserve timestamps, identity, and audit history.

## 11. Master data and repository cleanup

Before merging, renaming, or deleting master records:
- Identify all references across current and historical records.
- Check JSONB values, equipment snapshots, QC, samples, batches, BMRs, and production workflows.
- Distinguish genuine duplicates from different chemical/material identities.
- Require appropriate Production, QC, QA, or Admin approval.
- Preserve historical references and audit trails.
- Do not automatically consolidate ambiguous chemical names or abbreviations.

Repository cleanup must not delete files merely because they appear unused. Verify imports, routes, script loading, migrations, and runtime references first.

## 12. Security and access control

Review and preserve:
- Default-password and initial-password handling.
- MPIN and password protections.
- Caller and target throttling.
- Escalating lockout behavior.
- HTTPS and secure headers.
- Database least-privilege access.
- Safe dynamic SQL identifiers.
- Production deployment configuration.
- Removal of test credentials and default logins.
- Session revocation and multi-worker correctness.
- Server-side authorization for every sensitive action.

Do not weaken authorization to simplify a workflow.

## 13. UI and responsive design

- Preserve the existing approved design and production-user workflow.
- Keep UI changes minimal and scoped.
- Responsive CSS changes from PR #3 are on P0; source-level brace check was recorded, but browser/device validation remains necessary.
- Verify at 375, 768, 1024, and 1400 px where applicable.
- Check sample dispatch discoverability and remove only genuinely duplicate entry points after workflow mapping.
- Verify signature alignment, date/time controls, sample cards, dashboard cards, tables, and navigation across roles.
- Do not claim visual/browser verification without actual Playwright/browser evidence.

## 14. Test inventory and test discipline

`TESTING.md` is the repository's detailed historical test inventory/report. It contains multiple version-era suites and explicitly identifies legacy scripts. Do not treat every historical test as current or maintained.

Examples of relevant current/P0 tests identified in the project task:
- Security/session: `test_session_revocation.py`, `test_fix4.py`, `test_sm.py`.
- BMR/API: `test_b.py`, `test_f22.py`, `test_f9.py`, `test_f11.py`, `test_f20.py`, `test_c.py`.
- Browser helpers include `ui_b.py`, `ui_dev123.py`, `ui_fix4.py`, and other suites listed in `TESTING.md`.
- Migration/upgrade scripts include `upgrade_cf.py`, `upgrade_p2.py`, `upgrade_p3.py`, and Dehydrogenation upgrade coverage referenced by the test documentation.

Legacy cautions recorded in `TESTING.md`:
- `ui_cf.py`, `ui_p2.py`, `ui_s2.py` relate to old screens in historical contexts.
- `ui_s3.py` is a walkthrough/reporting script, not an assertion suite.
- `test_new.py` and `test_new3.py` are old scripts tied to a fixed historical folder and are not maintained current-suite evidence.
- Establish the exact maintained inventory from the current repository before declaring suite completeness.

Required verification before release:
- API and browser tests for affected workflows.
- Migration/upgrade compatibility against disposable legacy-shaped data.
- Sample number backfill, sequence, NOT NULL, uniqueness, and concurrent generation.
- JSONB collision rollback/audit and successful non-conflicting rename.
- Request-ID scope, retry, expiry, and concurrency.
- Multi-process session revocation.
- BMR history, signatures, print output, completion percentages, and legacy records.
- Sample history, QC approvals, permissions, and AR one-to-one mapping.
- Production material consumption, BOM linkage, and yield.
- Audit logs and role permissions.
- Responsive layouts and browser console/network failures.
- Record exact commands, environment versions, pass/fail/skipped/not-run counts, and logs.

## 15. Verified cloud CI status — 2026-12-25

Workflow: `.github/workflows/p0-cloud-verify.yml`  
Workflow commit: `ed6d6e8a22ee0369dd4fd2be18955d1c44d676db`  
Verified GitHub Actions run: [Run #1](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/51706784306)  
Run ID: `51706784306`  
Tested commit: `ed6d6e8a22ee0369dd4fd2be18955d1c44d676db`

**Observed results:**
- Ubuntu 24.04 / Python 3.12.16.
- Dependencies installed successfully.
- `python -m compileall -q app.py core.py sections` passed.
- `python -m unittest -v test_session_revocation`: 8 tests passed.

This is limited source-compile and session-security evidence. It does **not** establish PostgreSQL integration, migration compatibility, sample/BMR/QC end-to-end correctness, browser behavior, or release readiness.

### Remaining P0 verification
- PostgreSQL 16 disposable cloud database and migration verification: pending.
- Database-backed API/BMR/QC/sample regression: pending.
- Playwright + Chromium browser assertions: pending.
- Historical data/upgrade compatibility: pending.
- Full maintained suite inventory and outcome report: pending.

### CI environment notes
- Workflow currently runs on GitHub-hosted `ubuntu-24.04`.
- It installs `requirements.txt`, compiles application/sections, and runs `test_session_revocation`.
- Workflow includes push path filters for `p0-sample-management` and `workflow_dispatch`. Because P0 is not the default branch, manual dispatch availability may be constrained by GitHub's default-branch workflow rules.
- Existing integration scripts have been observed to expect local PostgreSQL socket/port/role conventions (including `/tmp`, port `5433`, role `pgtest`). Inspect actual scripts before designing CI. Prefer environment-variable configuration while preserving local defaults.
- `ui_b.py` historically used a hardcoded `/usr/bin/google-chrome`; Chromium was available at `/usr/bin/chromium` in the earlier test environment. Make browser selection configurable/detectable only after checking current source.
- Never connect CI to production. Use synthetic data and a disposable database service/runner instance.

## 16. Active P0 Stage 2 task

GitHub Issue #6: [P0 Stage 2 — Build isolated PostgreSQL 16 cloud integration tests](https://github.com/mg1372000/Mangalam-V4F22/issues/6)

Scope:
1. Inspect P0 branch and current test harness.
2. Add isolated disposable PostgreSQL 16 to GitHub Actions, or provision PostgreSQL on runner if existing tests require local socket/port behavior.
3. Identify DB configuration; prefer environment variables and preserve local defaults.
4. Verify migration/schema including migration 031 and safe historical sample data behavior.
5. Run database-backed API/BMR/QC/sample regression tests.
6. Enable Playwright + Chromium browser tests and correct hardcoded browser paths only as needed.
7. Capture logs/artifacts and report exact revision, commands, pass/fail/skipped/not-run counts, and blockers.
8. Make minimal evidence-based fixes for confirmed P0 defects and add regression tests.

**Boundaries:** P0 branch only; no `main`, no PR merge, no deployment, no production DB, no historical data deletion/rewriting, synthetic data only. If a test cannot be run safely, report the blocker rather than bypassing it.

**Copilot status:** Issue #6 exists, but the Copilot assignee was not retained by GitHub and the user confirmed no Copilot option is visible. The issue remains an unassigned work specification; do not report it as delegated to Copilot.

## 17. BOM/AR/sample open questions and decision discipline

The following require source reconciliation and/or explicit owner decision if current code does not settle them:
- Exact relationship between BOM standard quantity, actual quantity, BMR material consumption, and Admin quantity-per-BMR setting.
- Exact AR/batch reference dropdown and generation behavior in BMR steps.
- Any ambiguous sample reuse edge cases beyond the confirmed same-stage/same-step and equipment identity rules.
- Whether dashboard sample-send entry is a duplicate or a distinct workflow.
- Whether sample numbering must be exposed in any additional screens, exports, or printed records beyond current QC mapping/list.
- Any ambiguous master-data rename/consolidation affecting chemical identity or historical snapshots.

Ask one focused question when a business rule cannot be established from source or approved requirements. Do not invent a rule.

## 18. Required reporting format for all agents

Every work report must include:
1. Task and branch.
2. Latest commit verified.
3. Files inspected.
4. Existing implementation and source locations.
5. Missing/defective/unverified behavior.
6. Minimal proposed/implemented change.
7. Files modified.
8. Shared-file conflict risks.
9. Exact tests and commands executed, with results.
10. Historical data and audit impact.
11. Known limitations and blockers.
12. Decisions still required.
13. Approval/merge/deployment status.

Use explicit status labels: **Verified**, **Source observation**, **Assumption**, **Unverified**, **Blocked**, **Pending decision**.

## 19. Release decision

P0 is **not release-ready** until the required PostgreSQL integration, migration/historical data, API/BMR/QC/sample, browser, security, audit, and responsive checks have real evidence and are reviewed. The limited cloud run above is a successful baseline, not a full release gate.

No production deployment or production database change is authorized by this document.

---
*Maintained project context. Update this file when verified requirements, branch state, implementation, or test evidence changes. Do not replace source verification with this document.*

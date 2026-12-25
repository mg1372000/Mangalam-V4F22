# Mangalam V4F22 — Claude Working Instructions

Repository: `mg1372000/Mangalam-V4F22`
Active branch: `p0-sample-management`
Current branch HEAD: `92fd501b5d9949236421b99a8a01883c26ba3e7c` (documentation-only reconciliation)
Latest fully tested code SHA: `bcbca9cefdf117cc0a14985feb207275f7f170ca`
Latest automatic CI: [P0 Cloud Verification #51803991631](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/51803991631) — all three jobs PASS.

## Scope and guardrails
- Work only on `p0-sample-management`; never modify `main`.
- Read `CLAUDE_P0_INTEGRATION_TASK.md` first. It contains the current P0 gate and verified completion record.
- Do not revive old broad brainstorm lists as open tasks without checking current source and agent work.
- Do not redo completed implementation or test-harness work unless a new failure proves it necessary.
- Inspect source, schema, API contracts and fixtures before editing. Make the smallest safe change.
- Preserve historical BMR, sample/QC, production and material records; signatures; audit trails; permissions and GMP history.
- Use disposable PostgreSQL databases only. Never access or mutate production data.
- Do not merge, deploy, run production migrations or manually dispatch cloud workflows without explicit user approval. Automatic branch CI is allowed.
- Do not weaken application authorization or tests to obtain a pass.

## Required workflow
1. Verify branch and HEAD.
2. Read the current requirement and trace it through UI, API, schema and tests.
3. Reconcile it as Implemented, Partially Implemented, Missing, Defective or Unverified.
4. Distinguish application defects from stale fixtures, assertions or environment problems.
5. Make a minimal change and add a regression test.
6. Run the narrow test, then the relevant suite.
7. Report exact files, commit, tested SHA, commands/results and remaining risks.

## Completed reconciliation — do not repeat

- P0 source compile/session-security, PostgreSQL 16 and all three Chromium suites pass on code SHA `bcbca9cefdf117cc0a14985feb207275f7f170ca`.
- PostgreSQL: 273 checks, 0 failed across eight suites.
- Browser: `ui_b.py` 70/70, `ui_dev123.py` 59/59, `ui_fix4.py` 30/30.
- Responsive checks cover Operator dashboard, Samples, QC Samples, Column, Flaker, Flaker QC, BMR master editor and e-BMR at 375/768/1024/1400 px.
- Integrated BMR/QA work includes start/edit, versions, async save/draft recovery, duplicate-request protection, equipment validation and historical workflow handling.
- Integrated security H1/M1 work includes password/session and MPIN protections; authorization remains unchanged.
- `test_fix4.py` covers sample-number uniqueness, batch dispatch, Column/Flaker dispatch, role checks and JSONB rename-collision behavior.
- BMR step-level sample sending exists through `e2Sample()` and `/api/batches/<batch>/samples`.
- Column and Flaker area-page sample sending exists through `aSendSample()` and `/api/area/samples`.
- Main-menu Samples send form now supports reactor process, Column and Flaker. Column choices require an active Column with a running batch; Flaker choices require an active grade with a valid current batch. Browser coverage verifies the choices and eligibility filtering. Existing area-page and BMR actions are preserved.
- There is no separate dashboard sample-send button. Do not remove or duplicate the Samples-page form as a supposed dashboard duplicate.

## Next P1 task — Sample detail card and workflow tracking

Reconcile the main-menu Samples list against the approved project requirement before changing it.

Desired behavior from the project requirements:
- Clicking the A.R. number or Sample number opens the sample detail card.
- Show sample number, A.R. number, source/equipment or batch, sent by/time, received by/time, QC result, current status (including Pending), and remarks.
- Prefer a horizontal workflow stepper for Sent → Received → Result entered / Pending approval → Approved or Rejected, using actual persisted timestamps/statuses.
- Investigate existing sample history and link/open tracking before adding fields or schema. Reuse existing API/history where possible; do not invent audit data or silently change historical records.
- Preserve the one-AR-per-sample relationship and existing reactor, Column, Flaker and BMR sample-send paths.
- Add browser/API regression coverage and verify role-based visibility.

Before implementing, inspect `sample_out`, sample-history routes/schema, and current Samples page rendering. Mark each field/step as present, missing or unverified. Do not add a new migration until the existing schema and audit behavior are understood.

## Release gate
Release remains **NOT READY** until the final historical BMR/sample/QC data, signatures, audit trails, permissions, migration compatibility and production workflow review is completed and documented. Passing automated CI alone is not production release approval.

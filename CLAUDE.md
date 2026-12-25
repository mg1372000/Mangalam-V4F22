# Mangalam V4F22 — Claude Working Instructions

Repository: `mg1372000/Mangalam-V4F22`
Active branch: `p0-sample-management`
Current branch HEAD: `31a32091e2e9d6dfeeb276550bc6511e994090eb` (documentation-only reconciliation)
Latest fully tested code SHA: `c218a906e113aeee299d9200adb8955a9356d47b`
Latest automatic CI: [P0 Cloud Verification #51805037432](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/51805037432) — all three jobs PASS.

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
- In URLs, use the literal forward slash `/` as the path separator (for example, `https://github.com/owner/repo/blob/branch/folder/file`). Do not replace path separators with backslashes or encode `/` as `%2F` when constructing ordinary repository/page URLs.

## Required workflow
1. Verify branch and HEAD.
2. Read the current requirement and trace it through UI, API, schema and tests.
3. Reconcile it as Implemented, Partially Implemented, Missing, Defective or Unverified.
4. Distinguish application defects from stale fixtures, assertions or environment problems.
5. Make a minimal change and add a regression test.
6. Run the narrow test, then the relevant suite.
7. Report exact files, commit, tested SHA, commands/results and remaining risks.

## Completed reconciliation — do not repeat

- P0 source compile/session-security, PostgreSQL 16 and all three Chromium suites pass on code SHA `c218a906e113aeee299d9200adb8955a9356d47b`.
- PostgreSQL: 273 checks, 0 failed across eight suites.
- Browser: `ui_b.py` 70/70, `ui_dev123.py` 59/59, `ui_fix4.py` 33/33.
- Responsive checks cover Operator dashboard, Samples, QC Samples, Column, Flaker, Flaker QC, BMR master editor and e-BMR at 375/768/1024/1400 px.
- Integrated BMR/QA work includes start/edit, versions, async save/draft recovery, duplicate-request protection, equipment validation and historical workflow handling.
- Integrated security H1/M1 work includes password/session and MPIN protections; authorization remains unchanged.
- `test_fix4.py` covers sample-number uniqueness, batch dispatch, Column/Flaker dispatch, role checks and JSONB rename-collision behavior.
- BMR step-level sample sending exists through `e2Sample()` and `/api/batches/<batch>/samples`.
- Column and Flaker area-page sample sending exists through `aSendSample()` and `/api/area/samples`.
- Main-menu Samples send form supports reactor process, Column and Flaker. Column choices require an active Column with a running batch; Flaker choices require an active eligible grade. Browser tests verify eligibility filtering. Existing area-page and BMR send actions are preserved.
- Sample number and A.R. links open a detail card with sender/receiver, status, QC result, workflow timestamps and the existing `/api/samples/<id>/history` audit history. No schema migration or open-event audit field was added.
- There is no separate dashboard sample-send button. Do not remove the Samples-page form as a supposed dashboard duplicate.

## Next P1 task — Sample cooldown and result-reuse rules

Source audit found that this requirement is not yet implemented as a send-time guard/reuse workflow:

- `core.py::refresh_alerts()` uses process settings `qcFirst` and `qcRepeat` to create `sample_due` alerts. The first due time is based on `reaction_start`; repeat due time is based on the last `sent_at`. This is alert scheduling, not a block/override rule at sample-send time.
- `sections/areas.py::refresh_area_alerts()` uses Column reading intervals and Flaker `sample_hours` to create due alerts; it does not enforce a sample-send cooldown.
- `sections/qc.py::send_sample()` and the area sample-send route create new samples; no shared cooldown/reuse eligibility check was found.
- BMR `e2Sample()` currently sends a human-readable step remark, not a structured step/equipment/tank identity.
- Existing sample history records QC receive/result/decision/edit events; there is no separate sample-open event field. Reuse existing history for the detail card; do not add open tracking unless its audit purpose and retention are defined.

Requirements to reconcile before implementation:
- Admin-configurable HH:MM cooldown and its exact scope by process, stage/step, sample type and equipment.
- Cooldown starts from the persisted Sample Collected/Sent timestamp, not merely reaction start.
- Authorized override requires a reason and is recorded in audit history.
- Reuse only a completed, valid QC result; rejected, invalid or pending results must not be reused.
- Enforce same-stage/same-step compatibility.
- Column Feed samples must be associated with the correct tank, not the reactor.
- A BMR step/reactor change alone must not force a new sample; a change to the associated tank must force a new sample where applicable.
- Keep sample types independent by equipment.

Before changing code, inspect `schema/030_qc.sql`, all sample-send routes, BMR step payloads, Column tank association, Admin settings UI and existing test fixtures. Propose a matching key and migration only after confirming these business rules against the recorded requirements. Add isolated API and browser regression tests. Preserve all existing sample records and sample-send paths.

## Release gate
Release remains **NOT READY** until the final historical BMR/sample/QC data, signatures, audit trails, permissions, migration compatibility and production workflow review is completed and documented. Passing automated CI alone is not production release approval.

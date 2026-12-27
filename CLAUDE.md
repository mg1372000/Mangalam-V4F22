# Mangalam V4F22 — Claude Working Instructions

Repository: `mg1372000/Mangalam-V4F22`
Active branch: `p0-sample-management`
Audit checkpoint HEAD before cross-chat reconciliation: `a64bc91c7b4c4548f62021db4e4130d6bca31377`
Latest fully tested code SHA: `c218a906e113aeee299d9200adb8955a9356d47b`
Latest code CI checkpoint: [P0 Cloud Verification #52103382383](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/52103382383) — source compile/session tests PASS; PostgreSQL and browser jobs FAIL. See `CLAUDE_P0_INTEGRATION_TASK.md` for suite-level evidence.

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


## P1 audit results — 2026-12-25 (source review; no code changed)

### Admin process configuration — REVIEWED, remediation pending
- Server-side `apply_cfg()` validates reactor/prefix uniqueness, batch-size relationships, temperature/pressure/ratio/yield bounds, QC component requirements, control-point mode, release-condition allowlist, required reactor statuses, A.R. regex compilation, material consumption-plan shape and session timeout minimum.
- Config saves require Admin and a non-empty reason; changed values are written with updater/time and an audit entry. BMR master saves share this validation path.
- Gaps: review evidence does not yet prove every UI field maps to a validated server field or that all numeric edge cases are covered. The server silently ignores unknown config keys; malformed/non-object `cfg` payload handling and finite-number/upper-bound behavior need explicit regression coverage. Cross-field validation for process-specific step dependencies, QC specifications/ranges, date/time/backdating modes, mandatory/duplicate/move-step controls and yield calculations remains unverified.
- Next: build a field-by-field UI → API → DEFAULT_CFG/PDEF → persistence/test matrix. Add boundary tests before changing validation. Do not mark this audit complete as an implementation sign-off.

### Master-data rename and collision — REVIEWED, remediation pending
- Rename requires Admin, a non-empty reason, and rejects locked formula/fixed-BMR names. A case-insensitive target-name collision is rejected. The sample JSONB cascade explicitly rejects rows containing both old and new keys with HTTP 409; regression tests verify both values and the master name remain unchanged on conflict.
- Successful QC/test renames rewrite historical sample JSONB keys; equipment/material renames rewrite batch/draft/BMR references and material ledger names. This means historical displays/reprints can change labels. Current audit records a summary/count and reason, not a per-record before/after snapshot.
- Gap: duplicate detection is derived from names found in active usage scans, not the complete `master_items` inventory. An unused master-list near-duplicate can therefore be omitted from the duplicate warning. `_norm` and duplicate grouping are advisory and do not establish a canonical identity. Material-ledger rename and BMR historical-version effects need explicit evidence/tests before approving GMP history semantics.
- Next: include all master_items names in duplicate scan; test case/whitespace/hyphen variants, simultaneous rename attempts, all reference locations, transaction rollback, and historical print/export behavior. Decide whether immutable historical labels/snapshots are required before changing cascade behavior.

### Security and deployment — REVIEWED, HIGH-RISK GAPS
- Positive controls found: password hashes use Werkzeug; initial/reset passwords require change; login locks after five failures for five minutes; MPIN is hashed, weak common values are rejected and repeated failures lock it; password/role/disable/delete changes revoke sessions; session validity is checked against PostgreSQL; API responses are no-store.
- Critical deployment risk: `startup.py` creates known starter accounts/passwords when the user table is empty. Forced password change is helpful but does not make a publicly reachable first boot safe. Production bootstrap must use an explicit one-time secret or an out-of-band admin provisioning flow, and startup must not expose known defaults.
- The app entry point binds to `0.0.0.0` and serves plain HTTP through Waitress. TLS termination, HSTS, CSP, frame/content-type/referrer headers and trusted-proxy configuration are not implemented in the inspected app code. Deployment must place it behind a correctly configured HTTPS reverse proxy before any non-isolated network exposure.
- Branch API reports branch protection disabled for `p0-sample-management`; require protection and CI checks before treating this branch as a controlled release branch.
- Not verified from repository alone: production `.env`/secret values, actual PostgreSQL role grants/least privilege, network firewall, reverse-proxy/TLS policy, backup encryption/restore, host patching and deployed runtime configuration. No production environment was accessed.
- Next: remove default credential bootstrap for production, add deployment security headers/HTTPS enforcement strategy, verify DB grants and environment using a controlled deployment checklist, enable branch protection, and add tests for bootstrap and headers. Never print or commit secrets.



## Cross-chat requirement added — existing BMR batch-number edit
The user-approved requirement is an Admin ON/OFF control. When enabled, Operator, Supervisor and Manager can edit the batch number on an existing started BMR. The current eBMR UI displays the number read-only, `_save_batch()` does not rename it, and no matching Admin setting was found. The batch number is a primary key with dependent references; map every reference and define a transaction-safe rename before implementation. Preserve all history and write an immutable old/new audit event. `sections/batches.py` overlaps with developer/ui-design work, so report and coordinate before modifying it. Do not touch security-hardening.

## Branch reconciliation note — 2026-12-27
At the verified P0 checkpoint, P0 is diverged from main (200 commits ahead, 16 behind). PR #2 and #7 are merged into main; PR #3, #4 and #5 are merged into P0; PR #1 is closed unmerged. Review new main commits independently; do not merge/rebase or deploy without approval.

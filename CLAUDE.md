# Mangalam V4F22 — Claude Working Instructions

Repository: `mg1372000/Mangalam-V4F22`
Active branch: `p0-sample-management`
Current verified branch HEAD at handoff: `7fe876b829588ef3931e062f672fd0355f6e072a` (code under CI: `c81cd5d29e5feb251a4f67f83694d11d0f9d3efe`)

## Scope
- Work only on `p0-sample-management`.
- Read `CLAUDE_P0_INTEGRATION_TASK.md` first. It is the active, remaining-work checklist; do not revive the older broad 100+ item brainstorm as open work without source evidence.
- Do not repeat completed implementation or test-harness work unless a new failure proves it is necessary.
- Inspect current source and fixtures before editing. Make the smallest safe change.
- Preserve BMR history, sample/QC records, signatures, audit trails and permissions.
- Use disposable PostgreSQL databases only. Never access or modify production data.
- Do not merge, deploy, migrate production, or manually dispatch cloud workflows without explicit approval. Branch commits may trigger the configured automatic CI.
- Do not weaken tests or application security merely to obtain a pass.

## Required workflow
1. Verify branch and HEAD before work.
2. Read the exact failing test and application route/contract.
3. Identify whether the failure is an application defect, stale fixture/assertion, or environment issue.
4. Make a minimal change and add/adjust a regression assertion.
5. Run the narrow test first, then the relevant suite.
6. Report exact files, commit, commands, results and remaining risks. Distinguish passed, failed, blocked and not run.

## Current release gate
Release remains **NOT READY**. The current CI run is recorded in `CLAUDE_P0_INTEGRATION_TASK.md`; resolve every listed item and obtain a clean, relevant verification result before recommending release.

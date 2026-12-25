# Mangalam V4F22 — Claude Working Instructions

Repository: `mg1372000/Mangalam-V4F22`
Active branch: `p0-sample-management`
Current verified branch HEAD at handoff: `405cca60a1254eb01bd5a4ef8aab7b2e73d3d173` (code under CI: `279012521d0f5421e64f26a62e9399e9cc1cf44f`)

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

## Next P1 task — Sample dispatch entry points

Source audit on the current branch confirms:
- The main-menu **Samples** page lists samples across reactor processes, Column and Flaker, but its send form currently populates only `DB.procs` / reactor batches (`static/index.html`, `static/js/103_samples_page.js`, `static/js/20_dashboard_batches.js`).
- Column and Flaker already have their own send actions through `aSendSample()` and `/api/area/samples` (`static/js/40_column_flaker_area.js`, `sections/areas.py`).
- BMR step-level sample sending already exists through `e2Sample()` and `/api/batches/<batch>/samples` (`static/js/75_ebmr_page.js`, `sections/qc.py`).
- There is no separate dashboard send button: `sendSample()` is invoked by the Samples-page form in `static/index.html`. Do not remove it as a dashboard duplicate.

After P0 CI is green, implement the previously requested Column and Flaker choices in the main-menu Samples send form. Use the existing `/api/area/samples` contract, show only accessible/eligible equipment (active Column with a running batch; active Flaker grade), preserve the area-page and BMR send actions, and add browser regression coverage. Do not duplicate or remove distinct workflow actions.

## Current release gate
Release remains **NOT READY**. The current CI run is recorded in `CLAUDE_P0_INTEGRATION_TASK.md`; resolve every listed item and obtain a clean, relevant verification result before recommending release.

# Mangalam V4F22 — P0 Release Verification

**Repository:** `mg1372000/Mangalam-V4F22`  
**Branch:** `p0-sample-management`  
**Verified branch checkpoint before this documentation reconciliation:** `a64bc91c7b4c4548f62021db4e4130d6bca31377` (latest commit at audit start; documentation-only update)
**Latest fully tested code SHA:** `c218a906e113aeee299d9200adb8955a9356d47b`  
**Latest automatic CI:** [P0 Cloud Verification #52103382383](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/52103382383)  
**CI result:** FAILED — source compile/session tests PASS; PostgreSQL and browser regression jobs FAIL.  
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
- [x] Source-review Admin process configuration validation and audit behavior (2026-12-25); remediation/test matrix remains open for UI/API mapping, malformed payloads, numeric boundaries, date/time/backdating, step dependencies, QC specs/ranges, rich text, mandatory/duplicate/move-step controls and yield calculations.
- [x] Source-review master-data rename/collision behavior (2026-12-25); remediation remains open for full-inventory duplicate detection, complete reference coverage, concurrency, material-ledger effects and immutable historical-label/GMP semantics.
- [x] Source-review application security/deployment configuration (2026-12-25); HIGH-RISK remediation remains open: known default bootstrap credentials, plain HTTP/0.0.0.0 serving, missing inspected-app security headers, disabled branch protection, and unverified production DB grants/secrets/network/TLS/backup controls.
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


## P1 audit evidence — 2026-12-25

- Reviewed `sections/admin.py`, `sections/masterlists.py`, `sections/users.py`, `sections/auth.py`, `sections/mpin.py`, `sections/startup.py`, `core.py`, `app.py`, auth/master-list schemas, Admin/master-data UI scripts and focused regression tests.
- Admin process config has substantial server-side validation and reasoned audit logging; full field coverage and boundary testing remain unverified.
- Master-list JSONB collision protection has a focused regression test. Successful cascades rewrite historical names; full inventory duplicate detection and GMP historical-label semantics remain unresolved.
- Password/session/MPIN protections are present, but first-boot known default credentials and plain HTTP serving are release-blocking deployment risks. The branch protection API reports protection disabled.
- Production secrets, PostgreSQL grants, network/TLS termination, backup/restore and host configuration were not inspected; no production system was accessed.
- No source-code change or production action was made during this audit. The audit rows above mean source review completed, not remediation complete. Release remains NOT READY.


## Continuation audit — 2026-12-27 (current HEAD d029b888)

### Current branch and CI evidence
- Verified branch: `p0-sample-management`; HEAD: `d029b88811b04844b7ec3bcea56e1de0ab2ade19` (commit: "Lock batch links during master snapshot backfill").
- Latest Archive tests workflow: PASS on this SHA.
- Latest P0 Cloud Verification: FAIL on this SHA. Source compile/session-security job PASS. PostgreSQL API/regression job FAIL in `test_b.py`; Chromium browser job FAIL in `ui_b.py`.
- PostgreSQL run: `test_fix4.py` passed 82 checks. `test_b.py` reported 4 failed assertions. Remaining PostgreSQL suites (`test_f22.py`, `test_f9.py`, `test_f11.py`, `test_f20.py`, `test_c.py`, `test_sm.py`) did not run because the workflow stops at the first failing suite.
- Browser run: `ui_b.py` reported 70 checks with 2 failures. `ui_dev123.py` and `ui_fix4.py` did not run because the workflow stops at the first failing suite.
- The 4 API and 2 browser failures concern BMR master versioning. `BMR_MASTER.md` states that every save creates a new version and historical versions remain available. The current `sections/bmr.py::bmr_master_save()` updates the latest `bmr_masters` row in place and returns the same version number. This conflicts with the documented behavior and the version-increment assertions in `test_b.py` / `ui_b.py`; do not relabel these as merely stale tests or weaken the assertions.
- No code change has been made for this finding yet. A safe fix needs a coordinated change to `sections/bmr.py`, preserving old master rows and pinning existing batches to their prior master snapshot.

### Shared-file coordination before BMR fix
- Current branch comparisons show overlapping changes between P0 and `developer`, `ui-design`, and `security-hardening`. The BMR implementation file is changed across these branches; security-related shared files including `core.py` and `sections/auth.py` also overlap.
- `security-hardening` was not modified. Do not edit `core.py`, authentication, MPIN or session code as part of this P0 continuation without a separately coordinated scope.
- The P0 branch currently has no open pull request, and the GitHub branch API reports branch protection disabled. No PR was created, no branch protection was changed, and no merge/deployment was performed.

### Sample lifecycle / cooldown source audit
- Reactor-process sending uses `sections/qc.py::send_sample()` via `POST /api/batches/<batch>/samples`.
- Column and Flaker sending use `sections/areas.py::area_send_sample()` via `POST /api/area/samples`.
- BMR step and Dehydrogenation sample actions call the reactor batch sample endpoint; BMR step identity is currently carried in a free-text remark (for example, `[Step N]`), not a structured step/equipment key.
- The send routes create a new sample record; no shared server-side cooldown/reuse guard was found. Existing `qcFirst` / `qcRepeat` and Column/Flaker intervals drive due alerts, not send-time blocking or result reuse.
- Column sending is linked to the active Column batch; Flaker sending is linked to the selected active grade/batch. QC results are stored on the sample and decisions/history are audited.
- Cooldown/result reuse remains unimplemented. Before implementation, confirm the matching key (process + stage/step + sample type + equipment/tank), cooldown HH:MM scope, authorized override roles/reason, and the exact definition of a reusable valid QC result. Do not infer these business rules or add a migration yet.

### Current release status
**NOT READY.** Latest HEAD has failing P0 CI, BMR version-history behavior conflicts with the documented requirement, sample cooldown/result reuse is not implemented, and final historical BMR/sample/QC, signature, audit, permission and migration review remains outstanding.


## Cross-chat backlog reconciliation — 2026-12-27

### Existing-started-BMR batch-number editing — MISSING
The user-approved requirement is: Admin controls an ON/OFF setting; when enabled, Operator, Supervisor and Manager may change the batch number on an already-started BMR. Server-side validation must reject duplicates transactionally and preserve all linked production records, signatures and audit history. The requested UI should support the change on an existing started BMR, not only before batch start.

Current source evidence:
- The eBMR metadata in `static/js/75_ebmr_page.js` renders the batch number as plain text; no edit control is present.
- `sections/batches.py::_save_batch()` looks up the existing batch by `batch_no` and updates other fields, but does not implement batch-number rename or the requested role/config gate.
- `core.py::DEFAULT_CFG` and the inspected Admin settings route contain no batch-number-edit setting.
- `schema/020_batches.sql` defines `batches.batch_no` as the primary key and other tables reference it. A safe rename therefore requires a complete dependency/reference inventory and transactional strategy; changing only the batches row would break linked BMR, QC, sample, material, source and audit references.

Status: not implemented; no code or migration changed in this audit. Before code changes, shared-file overlap must be coordinated: `sections/batches.py` differs across P0, developer and ui-design; `core.py` and related security-sensitive files also overlap with security-hardening. Do not edit security-hardening or weaken any permissions. Preserve the old/new batch number in an immutable audit event and retain all historical records.

### BMR master version-history regression — confirmed blocker
The continuation audit above remains valid: latest P0 code CI reported four API failures in `test_b.py` and two browser failures in `ui_b.py` because `bmr_master_save()` updates a version row in place, contrary to `BMR_MASTER.md`. A safe fix must preserve old master rows and existing batch snapshots. `sections/bmr.py` overlaps with developer/ui-design/security-hardening changes; this overlap is reported before any modification. No source change has been made.

### Branch / PR reconciliation
- P0 branch checkpoint at audit start: `a64bc91c7b4c4548f62021db4e4130d6bca31377`; the commit only updates this task document.
- P0 compares as diverged from `main` (200 commits ahead, 16 behind at this checkpoint). Do not merge or rebase automatically; review the 16 commits now on main separately.
- PR #2 (H1/M1) and PR #7 (MPIN hardening) are now closed as merged into `main`. PR #3 (UI responsive), #4 (QA integration) and #5 (H1/M1 into P0) are closed as merged into P0. PR #1 is closed without merge. No open PR was returned by the repository-wide PR listing.
- No merge, deployment, production database access or security-hardening branch edit was performed in this reconciliation.


## Active implementation update — BMR version history — 2026-12-27

**Implementation branch:** `p0-sample-management` only. MTCMS and HR workstreams are explicitly out of the current assignment.

### Fix committed
- `55b8e6272b947191fdc60120e718ad68fc37b641` — `sections/bmr.py`: every changed Admin BMR master save now inserts the next immutable version; prior rows are not updated or deleted. Existing batch snapshots are pinned before publishing the new version. A transaction-scoped per-process advisory lock serializes version allocation. Existing signature/reason validation and audit logging remain in place.
- `e597791876820022153bbe395ed351b50fa95196` — `test_b.py`: asserts next version increments, previous master row remains unchanged, version history includes all rows, and restoring an old version creates a new latest version.
- `f85c6af477ae70391a33a99ad813756c28f91433` — `ui_b.py`: corrected stale test descriptions for version 9.

### Verification at HEAD `f85c6af477ae70391a33a99ad813756c28f91433`
- P0 Cloud Verification run: [52115625686](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/52115625686).
- Source compile + session-security unit tests: PASS.
- PostgreSQL 16 API/regression suites: PASS (the workflow completed all configured API suites).
- Chromium browser regression suites: IN PROGRESS at the last check; no browser pass is claimed yet.
- Archive tests: run on prior code checkpoint `55b8e627` and passed; the final commit's archive workflow is separate and must be checked.

### Consolidation
- Current comparisons show `developer` and `ui-design` have no commits ahead of P0; their applicable work is already contained in P0. No cherry-pick or wholesale merge is required.
- Do not merge `security-hardening`; it remains independently owned. Security changes already merged into P0 through reviewed PRs remain intact.
- P0 remains diverged from `main`; do not merge/rebase automatically.

### Next approved P0 item — Admin-controlled batch-number edit
- Admin ON/OFF configuration; when enabled, Operator, Supervisor and Manager can change the batch number on an already-started BMR.
- Preserve all batch, QC, sample, source, material, BMR snapshot, request-id and signature links; never rewrite append-only audit events or archived records.
- Before implementation, map every FK and non-FK reference, prevent collisions/reuse of historical numbers, reject archived/released records, write an immutable old/new history event, and add API + browser regression tests.
- This touches shared `sections/batches.py`, `sections/admin.py`, schema and eBMR UI. Scope is approved for P0 only; keep `core.py`, auth/session/MPIN files and `security-hardening` untouched.


## Latest P0 test-fixture and authorization update — 2026-12-27

**Branch:** `p0-sample-management`  
**Code HEAD before this documentation update:** `40a323eb27cb10caebda2c87f8ec3eddfeb64e16`

### Test-only corrections committed
- `c155159bc8f0c581d876da984e19189c2c6bb268` — `test_fix4.py`: assign the test operator to the active production roster through the Admin roster API before MPIN-signed time corrections; use a six-digit wrong-MPIN case.
- `a67180299110c9ea66c4fafebef60266fc289e47` — `test_b.py`: seed production and QC roster entries before signature tests.
- `759162a7f2b7e27b1297129bf02907fd98707970` — `test_f22.py`: seed the production roster before Dehydrogenation operator-signature tests.
- `19e66248bc1185215c08965ef9b4ffe3fde319c5` — `test_c.py`: add production/QC roster fixtures and align MPIN test values with the six-digit policy.
- `dde3d035f68bcc22f6d5726332395ee7e669abb9` — `test_f9.py`: seed the production roster before step-signature tests.
- `93e18e00417ba1884ea43990a42169b6474923c8` — `test_f11.py`: seed the production roster before operator-only signature tests.
- `fadd04f230a65d38d3a0e05996a5ed0aa39fe2f3` — `test_c.py`: correct a remaining four-digit QC old-MPIN fixture.
- `40a323eb27cb10caebda2c87f8ec3eddfeb64e16` — `test_c.py`: align the lockout assertion with the authenticated actor policy. Failed delegated MPIN attempts lock the logged-in actor, not the target signer.

These commits modify test files only. No production authorization, MPIN, session, database migration, BMR or QC implementation file was changed.

### Latest CI evidence
- P0 Cloud Verification run: [52149032175](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/52149032175), tested code HEAD `40a323eb27cb10caebda2c87f8ec3eddfeb64e16`.
- Source compile + session-security unit tests: PASS.
- PostgreSQL 16: `test_fix4.py` 83 checks / 0 failed; `test_b.py` 49 / 0; `test_f22.py` 21 / 0; `test_f9.py` 8 / 0; `test_f11.py` 10 / 0; `test_f20.py` 32 / 0.
- `test_c.py`: MPIN six-digit, delegated signing, actor lockout/expiry, reset and quick-switch checks now pass. Its final Manager/QA sign-off checks fail because `core.py::mpin_signer_allowed()` rejects the `manager` and `qa` roles with “This person is not on the current shift signing roster.” The test's approved final-signature workflow expects Production Manager then QA.
- `test_sm.py` was not reached because the PostgreSQL runner stops at the failing `test_c.py` suite.
- Chromium browser regression job was still running at the last check; do not claim browser tests passed until the workflow reports completion.

### Shared-file overlap — stop before implementation
The Manager/QA final-signature rejection requires review of signer eligibility in `core.py`. This is a security-sensitive shared file and overlaps with the separately owned security-hardening work. **No change has been made.** Coordinate with that owner and obtain explicit approval before modifying `core.py`; do not bypass or weaken roster/MPIN enforcement. Until resolved and retested, P0 status is **NOT READY FOR RELEASE REVIEW**.

### Historical note reconciliation
The earlier section titled “BMR master version-history regression — confirmed blocker” is a historical finding and is superseded by the later BMR version-history implementation update and its commits (`55b8e6272b947191fdc60120e718ad68fc37b641`, `e597791876820022153bbe395ed351b50fa95196`, `f85c6af477ae70391a33a99ad813756c28f91433`). Do not treat that earlier failure description as the current BMR version-history status without a fresh regression result.


## Follow-up verification — 2026-12-28

- CI runner change: `bbbeb01ccbb90dbba2b8d6c2a852d5b9d53d918a` updates `.github/workflows/p0-cloud-verify.yml` to continue running all PostgreSQL suites after an individual suite fails, while still returning a failing job if any suite fails. This makes `test_sm.py` run even when `test_c.py` fails.
- Latest P0 Cloud Verification: [run 52194749241](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/52194749241), tested HEAD `bbbeb01ccbb90dbba2b8d6c2a852d5b9d53d918a`.
- Source compile + session security: PASS.
- PostgreSQL 16 results: `test_fix4.py` 83 checks / 0 failed; `test_b.py` 49 / 0; `test_f22.py` 21 / 0; `test_f9.py` 8 / 0; `test_f11.py` 10 / 0; `test_f20.py` 32 / 0; `test_sm.py` 20 / 0.
- `test_c.py` still has three failures: QA signing before Manager, Manager final sign-off, and QA final sign-off all receive “This person is not on the current shift signing roster.” The following assertion then raises `KeyError: 'final'` because the Manager sign-off was rejected. The runner nevertheless continued and completed `test_sm.py` successfully.
- Chromium browser suites on this exact HEAD: still running at the time this note was written. Earlier completed browser run [52149032175](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/52149032175) passed all three suites, but is an earlier code revision.
- `core.py::mpin_signer_allowed()` on P0 and the security-hardening branch currently has the same restrictive role policy (admin, supervisor, qc_supervisor, rostered operator, rostered QC only). This confirms a shared-file overlap; no changes to either branch were made. Manager/QA final-slot authorization requires coordinated review and explicit approval before changing this policy.
- Current status remains **NOT READY FOR RELEASE REVIEW** until the Manager/QA signer policy is resolved and the full suite passes.


## Company Portal / third-party HSE Tool integration audit — 2026-12-28

**Scope:** Read-only audit on `p0-sample-management`. This is separate from the P0 sample/BMR release gate and does not authorize changes to the third-party HSE Tool.

### Repository checkpoint and source findings
- Branch verified: `p0-sample-management`.
- HEAD before this documentation update: `655598d85c95dcef17691617c12cc7561ee44c52` (`Load route navigation before application boot`).
- The current sidebar in `static/index.html` has no Company Portal navigation item.
- `app.py` loads the existing Flask sections; `sections/static_pages.py` serves the application page and static assets. No Company Portal route or external authentication integration was found in the inspected files.
- Existing employee identity is available in the authenticated profile: `sections/auth.py::profile_out()` returns `empNo`; `sections/users.py` stores and returns `emp_no`. Reuse this identity; do not create a second Mangalam login or let the browser choose another employee number.
- No external-portal credential table/vault or SSO/API client was found in the inspected auth, user, schema and page files. Do not store the shared third-party password in source, browser storage, logs, a database field, or per-employee copies.

### Third-party HSE Tool evidence supplied by the user
- Login page: `http://192.168.1.213:8080/users/sign_in` (private LAN address; HTTP).
- Form: `POST /users/sign_in`; username field `user[username]`; password field `user[password]`; Rails authenticity-token field present.
- Response header: `X-Frame-Options: SAMEORIGIN`. This blocks direct cross-origin iframe embedding in Mangalam.
- Response cookie: Rails session cookie marked `HttpOnly; SameSite=Lax`; `Secure` was not present in the supplied header. The session-cookie value was exposed in a user-shared screenshot/text and must be treated as compromised; do not retain or reuse it. User should invalidate that session / clear the site's cookies.
- No `Content-Security-Policy` header was present in the supplied response headers. This does not override the separate `X-Frame-Options: SAMEORIGIN` restriction.
- `Referrer-Policy: strict-origin-when-cross-origin`; `X-Content-Type-Options: nosniff`.
- The private IP could not be reached from the remote integration environment. The local screenshot/header evidence is user-supplied; no remote login or end-to-end authentication was performed.

### Assessment
- **Direct iframe embedding: BLOCKED** by `X-Frame-Options: SAMEORIGIN`; `SameSite=Lax` also makes a cross-site iframe session unsuitable. Do not attempt to bypass these browser controls with an unapproved proxy or header manipulation.
- **Automatic login/API/SSO: UNVERIFIED.** The login form structure alone does not establish a supported integration contract. A Rails form may require CSRF/session handling and can change without notice.
- **Transport security: BLOCKED for credential integration** until the provider supplies HTTPS and secure session-cookie configuration. Do not transmit credentials to the current HTTP endpoint from Mangalam.
- Preferred path: provider-supported SSO (OIDC/SAML or short-lived signed assertion) or official authentication API over HTTPS. If the provider requires iframe use, it must explicitly allow the exact Mangalam origin using its supported framing policy and configure cross-site cookies securely. Provider must own these changes.
- Keep HSE Tool logout separate from Mangalam logout. Handle provider outage separately from invalid credentials. Never expose third-party session cookies or shared credentials to browser JavaScript.

### Implementation decision
**No Company Portal application code or database migration is safe to implement yet.** A disabled placeholder/nav item would not deliver the approved embedded experience, and a credential-scraping/reverse-proxy workaround would bypass provider controls. The repository-side audit is complete for the inspected files; integration is waiting on the provider's HTTPS + SSO/API/framing support. No production data, third-party account, or database was accessed; no tests were run because no code changed.

### Required provider confirmation before implementation
1. HTTPS endpoint and supported TLS configuration.
2. Official SSO/API authentication documentation and test credentials/environment.
3. Whether embedding is supported; if yes, approved Mangalam origin and required cookie/framing settings.
4. Supported logout/session-expiry behavior and whether employee username can be the Mangalam employee number.


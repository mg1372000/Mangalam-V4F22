# Manufacturing Training & Competency Management System (MTCMS)
## Requirements baseline and V4F22 integration specification

**Status:** Requirements baseline committed for technical review; implementation not yet release-approved.  
**Industry context:** Pharmaceutical / API / chemical manufacturing. Confirm site-specific regulatory applicability before configuring training rules.  
**Primary system:** Company Management System (CMS), which owns employee identity and organizational assignments.  
**Training system:** MTCMS, a separate application/service integrated through authenticated APIs.  
**Manufacturing consumer:** Mangalam V4F22.  
**Branch:** `feature/mtcms-integration`

## 1. Repository and change-control boundaries

- This repository is the Mangalam V4F22 manufacturing application. It is not the confirmed CMS repository.
- MTCMS must be a separate module/application; this branch contains the V4F22 integration specification and, after review, a narrowly scoped adapter.
- Do not duplicate the CMS employee master or make V4F22 the authoritative training-record store.
- Do not modify `main`, merge branches, deploy, or access production data.
- Preserve existing BMR, QC, MPIN, electronic-signature, audit-trail, sample, batch, and historical-record behavior.
- The CMS repository supplied earlier as `mg1372000/Company-Management-System` returned GitHub 404 and was not visible in the authenticated account's repository list. CMS-side branch creation and implementation are blocked until its correct repository URL/name is provided.
- The active P0 branch HEAD used as this branch's starting point was `ce9e74c2f0cfb5bb6d062422a66810eafa7d2c9d`. It was selected instead of stale `main` to retain the consolidated P0 work. The current `main` HEAD at audit time was `44e08dbf5eb4ed0184b7fbd2b1be843e6a606062`.

## 2. Selected feature scope

There are **29 selected feature IDs**: 24 P0 and 5 P1. Seven original catalogue items were not selected as standalone features. The requirements below include practical competency/evaluation only where needed within the selected assessment and approval workflow.

### P0 — Initial release (24)

| ID | Requirement |
|---|---|
| T01 | Training programme management |
| T02 | Employee-wise training records |
| T03 | Department-wise training matrix |
| T04 | Designation-wise training requirements |
| T05 | SOP training and revision tracking |
| T06 | GMP training |
| T08 | Training attendance |
| T09 | Training assessments and examinations |
| T12 | Training approval workflow |
| T14 | Refresher training and expiry reminders |
| T15 | Employee training history |
| T16 | Training effectiveness evaluation |
| T25 | Total training sessions conducted |
| T26 | Total employee training attendances (received) |
| T27 | Total training sessions/deliveries by trainers (given) |
| T28 | Employee-wise training received count |
| T29 | Trainer-wise training delivery count |
| T30 | Department-wise training activity |
| T31 | Shift-wise training activity |
| T32 | Monthly and yearly training reports |
| T33 | Training hours received and delivered |
| T34 | Pending, completed, failed and overdue training statistics |
| T35 | Training compliance percentage |
| T36 | Management training performance report |

### P1 — Second release (5)

| ID | Requirement |
|---|---|
| T17 | Training calendar and scheduling |
| T18 | Training material/document library |
| T19 | External training management |
| T20 | Training dashboards and reports (detailed report/export experience; core manager metrics are P0) |
| T21 | Contractor training records |

### Not selected as separate features

T07 machine/equipment training, T10 standalone practical competency assessment module, T11 trainer qualification records, T13 certificates, T22 cost management, T23 video-based training, and T24 advanced analytics. Where a task-specific practical observation is required, it may be recorded as part of T09 assessment/evaluation without implying a full T10 module.

## 3. Training assignment targeting

A training programme must be assignable to one or more target scopes:
- Company / legal entity
- Department
- Sub-department / team
- Designation / job position
- Shift
- Individual employee
- New-joining / onboarding cohort
- Contractor cohort (P1 record management; essential safety induction may be configured earlier by site policy)

Target rules must support combinations, inclusion/exclusion criteria, effective dates, and re-evaluation when employee department, designation, shift, company, or employment status changes. The system must resolve eligible employees from the CMS employee master and create traceable individual assignments. Do not create duplicate assignments when overlapping rules target the same employee and same training revision; record the assignment source/rule provenance.

## 4. Training programme and validity rules

Each programme should support:
- Unique programme code, title, category, purpose, owner, applicable roles/departments/shifts.
- Required/optional designation and criticality.
- Delivery mode and duration.
- Assessment type, pass threshold, allowed attempts, retraining rule, and evaluator role.
- Effective date, validity duration or non-expiring designation, refresher interval, and revision.
- Linked SOP/document identifier and exact revision where applicable.
- Required approvers (department and QA as configured by approved procedure).
- Reminder schedule and escalation recipients.

Validity must be configurable per programme and must not be hard-coded to generic examples such as 12 months. SOP revision training must be triggered according to the approved change-control/training-impact assessment. A new revision must not silently rewrite the employee's prior completion history.

Reminder schedules must be configurable (example defaults may be 30/15/7 days before expiry, on expiry, and after expiry). Store notification events and delivery outcomes. Avoid duplicate reminders for the same event/window.

## 5. New-joining mandatory training gate (critical P0)

When HR creates or activates an employee in CMS, MTCMS must receive a verified employee event/API payload and automatically calculate mandatory onboarding training from company, department, sub-department, designation, shift, and site rules.

Before clearance, the employee must be able to authenticate and access only explicitly permitted onboarding functions, including assigned training, permitted materials, attendance, examinations, personal profile, and permitted HR/self-service functions. Do not disable the entire account.

Normal business and manufacturing access must remain restricted until:
1. All mandatory assigned training is completed;
2. Required assessments meet the configured pass criteria;
3. Required department evaluation is completed and approved;
4. QA approval is completed where the approved quality procedure requires it; and
5. MTCMS issues a current, attributable clearance status.

The application enforcing access must check this state server-side on every protected operation. Frontend hiding/disablement is not a security control. Direct API calls must be denied when clearance is missing, expired, suspended, or revoked. Keep identity, logout, password/security recovery, and training completion endpoints available as policy permits.

Failure must produce a failed assessment state, notify the responsible department/evaluator, assign retraining/reassessment according to policy, and keep the relevant restriction in force. No self-approval or user-controlled bypass.

## 6. Department evaluation and approval

Workflow is configurable by programme and site SOP. Typical steps:
1. Trainer records delivery and attendance.
2. Employee completes knowledge assessment.
3. Practical observation is recorded within the assessment workflow where required.
4. Department evaluator records result, evidence/comments, and recommendation.
5. Department head approves/rejects when required.
6. QA approves quality-critical training when required.
7. MTCMS recalculates training completion and qualification status.

Capture evaluator identity, role, timestamp, assessment version, score, pass/fail, observations, evidence reference, approval/rejection reason, electronic-signature reference where applicable, and immutable audit events. Evaluators must not approve their own assessment unless a formally approved procedure explicitly allows it.

## 7. Validity, expiry, and operation restrictions

On expiry or revocation:
- Mark the specific training completion/qualification as expired or revoked without deleting its history.
- Create refresher assignment and reminders.
- Notify employee, supervisor/department, and QA where applicable.
- Recalculate only the permissions/operations dependent on that training.
- Restore eligibility only after valid completion and required approvals.

An expired training item must not automatically block unrelated HR/payroll/self-service functions. Restrictions must be mapped to a specific role, task, equipment, area, or manufacturing operation. Changes to shift or department must trigger a training-gap review; they do not silently grant qualification.

## 8. Manager dashboard and reporting (P0)

Provide role-scoped, read-only manager views with filters for company, department, sub-department, designation, employee, trainer, shift, programme/category, status, and date range.

Required measures:
- Unique sessions conducted.
- Employee attendance instances / training participations received.
- Unique session deliveries and trainer delivery counts.
- Employee-wise received training count and hours.
- Trainer-wise delivered training count and hours.
- Department-wise and shift-wise activity.
- Monthly/yearly trends.
- Pending, completed, failed, overdue, expiring, expired, and awaiting-evaluation counts.
- Compliance percentage against the applicable mandatory assignment population.
- Training hours received vs delivered.
- Management performance report.

Counting definitions:
- One delivered class/session counts once as a session, even if many employees attend.
- Each employee's attendance at a session counts as one participation.
- Trainer delivery count is attributed to the trainer/session assignment; co-trainers must be represented explicitly to avoid accidental double counting.
- Training hours received are calculated per employee participation; delivered hours are calculated per delivered session/trainer according to the reporting definition. Do not mix the two.
- Rescheduled/cancelled sessions and no-shows must not inflate completed attendance or delivered training counts.
- Compliance denominator and treatment of exemptions, new joiners, leave, and inactive employees must be configurable and auditable.

Managers see only organizational scopes they are authorized to view. Detailed employee assessment data is restricted to authorized HR, department, QA, and training roles. Export is P1; dashboard summary metrics are P0.

## 9. Proposed roles

- HR Administrator: employee onboarding trigger and employee organizational data through CMS; no authority to self-approve quality qualification.
- Training Coordinator: programme setup, assignment rules, scheduling and reminders.
- Trainer: session delivery, attendance, assessment entry.
- Department Evaluator/Supervisor: assigned competency evaluation.
- Department Head: departmental approval and compliance oversight.
- QA: quality/GMP training oversight and configured approvals.
- Employee: own assignments, learning material, attendance, assessments and history.
- Manager: scoped, read-only activity/compliance dashboard.
- Auditor: read-only evidence and audit history.
- System Integration Service: narrowly scoped service identity for verified employee and qualification APIs.

Use least privilege and separation of duties.

## 10. Data ownership and API boundary

- CMS is authoritative for employee ID, company, department, designation, shift, reporting line, employment status, and joining/transfer events.
- MTCMS is authoritative for programmes, assignments, attendance, assessments, approvals, validity, history, reminders, and training clearance.
- V4F22 is authoritative for its manufacturing records and must consume only the qualification/clearance information needed to authorize its own operations.

Proposed API concepts (not yet implemented):
- CMS -> MTCMS: employee.created/activated, employee.updated, employee.transferred, employee.shift_changed, employee.deactivated.
- MTCMS -> CMS: onboarding training status and summary for permitted HR screens.
- V4F22 -> MTCMS: request current qualification/authorization for employee + operation/resource + context.
- MTCMS -> V4F22: signed/secured response with decision, reason code, relevant qualification references, status version, and checked-at timestamp.

Use authenticated service-to-service calls, scoped credentials, TLS, replay protection/idempotency, request correlation IDs, strict schemas, timeouts, and fail-closed behavior for safety/quality-critical operations when current authorization cannot be verified. Define a documented, controlled emergency override only if the site's approved quality procedure permits it; require reason, authorized identity, time limit, and audit trail. Never rely on a stale frontend cache as final authorization.

Do not expose full employee assessment records to V4F22 when a minimal eligibility response is sufficient. Avoid shared unrestricted database access.

## 11. V4F22 protected-operation integration candidates

Perform a source audit before selecting exact routes. Candidate protected operations include Reactor, Column, Flaker, batch/BMR steps, sample handling, QC testing/review/approval, and other role/task-specific operations. Do not blanket-block all BMR or QC access without mapping each operation to its approved training requirement.

Existing BMR, QC, MPIN, electronic signatures, sample/batch history, audit trails, and permissions must remain intact. Add authorization as a narrow server-side policy check at verified operation boundaries. Preserve existing role authorization; training clearance is an additional condition, not a replacement.

## 12. Record integrity and audit requirements

- No silent deletion or overwriting of approved training records.
- Corrections require reason, actor, timestamp, before/after values, and approval where required.
- Preserve historical programme/SOP revision references and the exact training version completed.
- Retain failed attempts, retraining, reassessment, expiry, revocation, exemptions, and approvals.
- Make audit history append-only or equivalently tamper-evident according to the platform's controls.
- Preserve identity and signature evidence; do not claim an electronic signature is compliant without validation against applicable requirements.
- Apply retention periods from the approved site record-retention policy.

## 13. Initial acceptance tests

1. Assignment by company, department, sub-department, designation, shift, and individual; combined target rules and exclusions.
2. Overlapping rules do not create duplicate assignments; assignment provenance remains visible.
3. CMS new-employee event reliably creates mandatory training.
4. Employee login remains available while restricted business APIs are denied.
5. Employee can complete assigned training while restricted.
6. Failed assessment causes retraining and maintains restriction.
7. Department evaluator and QA approval are required only according to configured rules.
8. Self-approval and unauthorized approval attempts are rejected.
9. Expiry creates reminders/refresher and restricts only mapped operations.
10. Shift/department/designation transfer triggers a training-gap review.
11. SOP revision triggers the approved training-impact workflow and preserves prior history.
12. Manager dashboard counts sessions, participations, trainer deliveries, and hours without conflating them.
13. Dashboard filters and row-level authorization prevent cross-company/unauthorized employee disclosure.
14. Notification retries are idempotent and logged.
15. V4F22 direct API calls are denied when required training is absent, expired, revoked, or unverifiable.
16. Existing BMR, QC, MPIN, signature, audit, sample, and batch workflows pass regression tests.
17. Migrations and integration tests run only against disposable synthetic databases.

## 14. Decisions and blockers before application implementation

- Correct CMS repository URL/name and verified default/base branch are required before CMS branch creation.
- Audit the CMS employee master, roles, authentication, shift/department model, migrations, and API patterns.
- Audit current V4F22 authorization boundaries and exact routes before adding training checks.
- Confirm site-specific regulatory applicability, required training matrix, validity periods, pass marks, exemptions, and approval roles with QA/management.
- Confirm whether contractor onboarding is mandatory in P0 or only the P1 contractor records feature.
- Confirm manager dashboard compliance denominator and report export format.
- Define API outage/emergency procedure with QA; do not invent a bypass.

## 15. Implementation status

**Implemented in the V4F22 integration branch:**
- Requirements and integration baseline.
- Versioned Admin policy schema and Admin-only policy CRUD/activation APIs.
- Admin Master Data UI for creating/editing drafts, configuring applicability/settings, mapping operation/resource pairs to external MTCMS programme IDs, and activating with a reason.
- Policy version history listing, including superseded versions.
- Transactional new-joiner outbox schema/trigger and authenticated claim/ack API.
- Fail-closed HTTP authorization client adapter and focused unit-test files.

**Not implemented / still blocked:**
- The external MTCMS application/service and its authoritative data store.
- Training programme catalogue and revision management inside MTCMS.
- Employee training assignments, attendance, assessments/examinations, department and QA approval, effectiveness evaluation, refresher/expiry processing, reminders, certificates, and management dashboards/reports inside MTCMS.
- Verified CMS employee event delivery and end-to-end synchronization. The V4F22 outbox exists, but no live MTCMS worker/service has been connected.
- V4F22 server-side manufacturing authorization enforcement. The adapter is not wired into manufacturing routes; no operation-to-training matrix has been approved and verified.
- End-to-end integration validation and production deployment.

**Tests:** Test files are present. No test command or runtime test result is claimed by this change; run the repository's documented disposable PostgreSQL and browser suites before release review.

**Release status:** NOT READY. V4F22's policy administration and outbox are an integration foundation, not a complete MTCMS implementation or proof of employee training clearance.


## 16. Phase 0 decisions finalized (2026-12-31)

The following decisions are approved and are specified in full in [MTCMS Phase 0 Architecture](MTCMS_PHASE_0_ARCHITECTURE.md):

- **File storage:** Hybrid — company-controlled local storage plus approved cloud storage for replication/backup and permitted delivery. Provider, region, key ownership, retention, RPO/RTO and recovery procedures remain subject to IT/QA approval.
- **Video sources:** Both managed MP4 uploads and approved external HTTPS video links. Both require revisioning, access control and resource validation. Video viewing alone is not proof of competence.
- **Practical competency approval:** `department_qa` — Department Head and QA approvals are separate required workflow stages for practical competency/qualification. Self-approval is prohibited; any programme-specific exception requires documented QA/site approval.

Phase 0 architecture, logical data model, API contract, role matrix, storage controls, phase plan and implementation checklist are documented in `docs/MTCMS_PHASE_0_ARCHITECTURE.md`. This is a design baseline only; it does not claim the MTCMS service or runtime workflows are implemented. Release status remains **NOT READY**.


## 17. Phase 2 resource library and adapter hardening (2026-12-31)

The Phase 2 storage/media contract, target lifecycle, acceptance tests, bug register and remaining blockers are documented in [MTCMS Phase 2 Resource Library](MTCMS_PHASE_2_RESOURCE_LIBRARY.md).

**Confirmed V4F22 adapter defects corrected:**
- Malformed JSON responses with a non-string `decision` (for example an array/object) previously could raise an unhandled `TypeError`. The client now validates the type before membership checks and returns a fail-closed `mtcms_invalid_response` result.
- Loopback HTTP was previously accepted without checking whether the application was in development mode. It now requires an explicit development environment and `MTCMS_ALLOW_HTTP_LOOPBACK_DEV=1`; remote HTTP remains rejected.

Regression tests were added in `test_mtcms_client.py`; `TESTING.md` records the commands and branch-specific verification workflow. GitHub Actions run [#1](https://github.com/mg1372000/Mangalam-V4F22/actions/runs/53004121892) completed successfully on tested commit `0068515158553f4c01a4c8e90696d15c1ea1baa3`; subsequent commits to the final branch HEAD changed documentation only, not the tested code or tests.

**Phase 2 resource service status:** Not implemented in this V4F22 repository. There is no accessible MTCMS service/repository, resource schema, upload endpoint, quarantine/scanning worker, local/cloud storage adapter, approved external-link validator or resource audit workflow here. These are implementation gaps, not confirmed runtime defects in existing resource code. Do not duplicate the MTCMS resource master inside V4F22. Runtime Phase 2 work remains blocked until the correct MTCMS repository is available.

**Release status remains NOT READY.** No production files/database or manufacturing routes were changed.

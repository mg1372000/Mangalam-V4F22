# MTCMS Phase 0 — Architecture and technical implementation plan

**Project:** Mangalam Manufacturing Training & Competency Management System (MTCMS)  
**Consumer:** Mangalam V4F22  
**Branch:** `feature/mtcms-integration`  
**Phase:** 0 — architecture, data model, API contract, permissions and implementation checklist  
**Status:** Design baseline; implementation and release validation remain pending.

## 1. Approved decisions

| Decision | Approved value | Design consequence |
|---|---|---|
| File storage | Hybrid | Company-controlled local storage is the primary operational repository for controlled records where required; approved cloud storage may be used for replicated backup, remote access or approved delivery. Metadata and access control remain centralized. |
| Video source | Both | Support managed MP4 upload and approved external video links. Each resource is revisioned and access-controlled. |
| Practical competency approval | `department_qa` | Department Head approval and QA approval are required for competency records/qualifications in the configured workflow. QA applicability may be narrowed only by an approved programme/site rule; no silent bypass. |

These decisions supersede the earlier proposed defaults. They do not authorize production deployment, live employee imports, or changes to manufacturing authorization routes.

## 2. System boundaries and ownership

- **CMS** remains authoritative for employee identity, company/legal entity, plant, department, designation, shift, reporting line, employment status and joining/transfer events.
- **MTCMS** owns training programmes and revisions, resource metadata, assignments, sessions, attendance, assessments, practical observations, approvals, qualification/clearance, validity, reminders and training history.
- **V4F22** owns manufacturing records and its existing BMR, QC, MPIN, electronic-signature and audit-trail behavior. It consumes a minimal current qualification decision for a mapped operation/resource; it does not become the training-record master.
- Do not create a second employee master in MTCMS. Store the CMS employee ID as the stable external identity and retain the source event/version for synchronization.
- MTCMS is a separate service/application. The V4F22 branch contains the integration adapter/policy and specifications, not the full MTCMS product.

## 3. Logical architecture

1. **Employee integration:** authenticated, idempotent CMS event receiver; validates schema, source identity and event version; queues processing; records delivery outcome.
2. **MTCMS application/API:** programme catalogue, training matrix/rules, assignment engine, learner portal, trainer workspace, assessments, practical competency, approvals and reporting.
3. **Controlled content service:** document/video metadata, immutable resource revisions, access checks and storage adapters for local and approved cloud stores.
4. **Workflow/notification worker:** scheduled assignment recalculation, reminders, expiry, retry and escalation. Workers must be idempotent and observable.
5. **Qualification service:** derives employee eligibility from required training, successful assessments, practical evidence, Department Head approval, QA approval and validity.
6. **V4F22 adapter:** authenticates service calls, maps operation/resource to approved programme requirements and returns a minimal decision. Existing V4F22 role checks remain in force; training is an additional condition.

Use PostgreSQL as the transactional system of record. Keep binary files out of relational rows; store metadata, hashes, storage keys, revision references and access policy in PostgreSQL. Do not share unrestricted database credentials between systems.

## 4. Hybrid storage design

### 4.1 Storage tiers
- **Local company-controlled store:** primary repository for controlled SOPs, signed/approved evidence and files requiring plant-network availability. Use a managed storage service or protected filesystem/object store, not a public web directory.
- **Approved cloud store:** encrypted replication/backup and approved remote delivery. Cloud provider, region, data residency, retention and access model must be approved by company IT/QA before activation.
- **Database:** stores metadata, content hash (SHA-256), MIME type, size, revision, uploader, approval state, storage tier/key, retention category and audit references. Never store public permanent URLs as the only reference to controlled content.

### 4.2 Required controls
- Encrypt in transit and at rest; use separate service credentials and least-privilege access.
- Upload to quarantine; validate extension, MIME/signature, size and malware scan before publication.
- Publish only approved revisions. New revision never overwrites historical bytes.
- Generate short-lived signed download URLs or stream through an authorization gateway; do not expose bucket credentials or filesystem paths.
- Record checksum and verify it on replication/restore.
- Define local-to-cloud replication, retry, conflict handling, restore testing, RPO/RTO and outage behavior.
- If cloud is unavailable, local approved content may remain available according to policy. If local storage is unavailable, do not silently treat an unverified cloud copy as authoritative; use a documented recovery path.
- Backups are not a substitute for retention, legal hold or immutable audit controls.

### 4.3 Storage decision still requiring governance
The architecture is hybrid, but the exact cloud provider/account/region, encryption-key ownership, retention schedule, backup frequency, RPO/RTO and disaster-recovery owner must be approved by IT and QA. No provider is assumed.

## 5. Video and learning resource design

Support two resource types:
- **Managed MP4:** uploaded to quarantine, scanned, hashed, transcoded where necessary, then published as a controlled revision. Store duration, codec/format, size, captions/subtitles and thumbnail metadata.
- **Approved external link:** allowlisted HTTPS provider/domain and approved URL; capture provider, title, revision/verification date, owner and fallback material. Revalidate links periodically. Do not permit arbitrary embed HTML or untrusted scripts.

Both types must be attached to a programme revision, have audience/role permissions, and preserve revision history. Track learner progress only where the provider/player supplies reliable progress events. Opening a video or reaching the final frame alone is not proof of competence. Completion must follow the configured learning rule and assessment/evaluation.

For low-resource shop-floor devices: responsive player, adaptive/low-bandwidth delivery where available, resumable playback, lazy loading, no autoplay, and no requirement to download large files before viewing. Provide a text/PDF alternative for critical instructions where approved.

## 6. Practical competency and approval workflow

Required workflow for a competency item:
1. Programme revision defines competency criteria, equipment/process context, evaluator qualifications, evidence requirements and validity.
2. Trainer/authorized evaluator records the practical observation against the employee and programme revision.
3. Record each criterion as pass/fail/not-observed, comments, timestamp, equipment/process context, evidence references and evaluator identity.
4. Department Head reviews and approves or rejects with reason.
5. QA reviews and approves or rejects with reason.
6. Qualification service evaluates all required learning, knowledge assessment, competency criteria and approvals.
7. Only then may MTCMS issue a current qualification/clearance with validity, scope and provenance.

Rules:
- Department Head and QA approvals are separate, attributable steps. One person cannot satisfy both merely by holding both roles unless a formally approved separation-of-duties exception is documented; default is distinct approvers.
- Self-approval is prohibited.
- Rejection returns the record to a defined corrective/retraining workflow; it does not delete the observation.
- Edits after an approval invalidate affected approvals and create a new revision/review cycle.
- Emergency override is not part of the default workflow. Any site-approved exception requires a separately approved procedure, strict scope, reason, time limit and audit evidence.
- A qualification is not equivalent to merely completing a course. It is a derived authorization result.

## 7. Core data model (logical entities)

| Entity | Key fields / relationships |
|---|---|
| EmployeeReference | cms_employee_id, company_id, plant_id, department_id, designation_id, shift_id, employment_status, source_version, last_synced_at |
| TrainingProgramme | programme_id, code, title, category, owner, criticality, active_revision_id, status |
| ProgrammeRevision | programme_id, revision, effective_from/to, delivery_mode, required flag, validity, pass_mark, attempts, refresher rule, approval policy, created/approved by |
| LearningResource | resource_id, type (document/mp4/external_link), title, owner, access policy, status |
| ResourceRevision | resource_id, revision, checksum, MIME/size/duration, storage tier/key or approved URL, scan status, approval status, effective dates |
| ProgrammeResource | programme_revision_id, resource_revision_id, sequence, mandatory flag |
| AssignmentRule | scope criteria, inclusion/exclusion, effective dates, programme_revision_id, rule version |
| TrainingAssignment | employee_id, programme_revision_id, source_rule_id, assigned_at, due_at, status, unique idempotency key |
| TrainingSession | programme_revision_id, trainer(s), scheduled/actual times, mode, location/link, status |
| Attendance | session_id, employee_id, attendance state, duration, recorded_by, timestamps |
| KnowledgeAssessment | assignment_id, assessment_revision_id, attempt_no, score, result, submitted_at |
| CompetencyAssessment | assignment_id, criteria revision, evaluator, observation, evidence, result, status |
| Approval | target_type/id, stage (department_head/qa), approver, decision, reason, timestamp, signature reference |
| Qualification | employee_id, programme_revision_id, scope, status, valid_from/to, decision_version, provenance |
| Notification | recipient, event/window, channel, delivery state, attempts, idempotency key |
| AuditEvent | actor/service, action, object, before/after or change reference, timestamp, correlation_id, tamper-evident sequence |

### Integrity constraints
- Unique employee/programme-revision assignment for a given assignment cycle; overlapping rules retain provenance without duplicate active assignments.
- Unique attempt number per assignment and assessment revision.
- Attendance unique per employee/session unless a formally supported multi-part attendance model is specified.
- Approval unique per target/stage/review cycle; new material changes create a new cycle.
- Resource and programme revisions are immutable after approval; corrections create new revisions.
- Qualification history is append-only; revocation/expiry changes status without deleting past decisions.
- All external events and API mutations have idempotency/correlation identifiers.

## 8. API contract (Phase 0 baseline)

All endpoints use TLS, authenticated service identities, strict request schemas, bounded payloads, request IDs, idempotency keys, replay protection and structured error codes. Exact paths may be finalized during Phase 1 API design.

### CMS → MTCMS
- `POST /integration/v1/employees/events`
- Event types: `employee.created`, `employee.activated`, `employee.updated`, `employee.transferred`, `employee.shift_changed`, `employee.deactivated`.
- Required envelope: event_id, event_type, occurred_at, schema_version, source, employee_id, source_version, correlation_id, payload.
- Receiver returns accepted/duplicate/rejected with event reference; processing is asynchronous and observable.
- Older source versions must not overwrite newer employee state.

### MTCMS internal/application APIs
- Programme and revision management; resource upload/approval; assignment preview/create; learner assignments/resources; session/attendance; assessment submission; competency observation; Department Head/QA approval; qualification status; reminders/reporting.
- Every route enforces role, organizational scope, object ownership and state transition server-side.

### V4F22 → MTCMS
- `POST /integration/v1/authorization/check`
- Request: employee_id, operation_code, resource_type, resource_id, context_id, request_id, checked_at.
- Response: decision (`allow`/`deny`/`unavailable`), reason_code, qualification references (minimal), policy_version, decision_version, checked_at, expires_at, correlation_id.
- V4F22 must not cache an allow beyond the explicitly approved short validity window. Safety/quality-critical operations fail closed for deny/unavailable/expired response.
- No full assessment answers, medical information or unrelated employee data are returned to V4F22.

### Error semantics
- 400 invalid schema; 401 missing/invalid service identity; 403 scope/permission denied; 409 version/state conflict; 422 valid schema but invalid business transition; 429 throttled; 5xx/unavailable.
- Distinguish a verified denial from a service outage. Never convert an outage to allow.

## 9. Roles and permission matrix

| Capability | Employee | Trainer | Training Coordinator | Department Head | QA | HR Admin | Manager | Auditor | Service |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| View own assignments/resources/history | Yes | Assigned scope | Scoped | Department scope | QA scope | HR scope | Summary only | Read-only | No |
| Create programme/revision | No | No | Yes | Review | QA review | No | No | Read-only | No |
| Upload/approve learning resource | No | Submit if granted | Manage | Review if required | QA approval if controlled | No | No | Read-only | No |
| Record attendance/delivery | Own attendance | Assigned session | Yes | View | View | View | Summary | Read-only | No |
| Submit knowledge assessment | Own | Configure/grade if assigned | Configure | View where permitted | View where permitted | No | No | Read-only | No |
| Record practical observation | No | If qualified/assigned | No by default | If qualified/assigned | If qualified/assigned | No | No | Read-only | No |
| Department Head approval | No | No | No | Yes, assigned scope | No | No | No | Read-only | No |
| QA approval | No | No | No | No | Yes, assigned scope | No | No | Read-only | No |
| Employee source sync | No | No | No | No | No | CMS authority | No | Read-only | Scoped CMS service |
| Qualification decision | No | No | No | Approval only | Approval only | No | Summary | Read-only | MTCMS internal |
| V4F22 eligibility check | No | No | No | No | No | No | No | No | Scoped V4F22 service |

Permission checks must also enforce company/plant/department scope, assignment ownership, programme state and separation of duties. Manager reporting is aggregate/scoped by default; detailed employee assessment data is restricted.

## 10. V4F22 integration and preservation

- Existing policy administration and transactional employee outbox are foundations only; they do not constitute live MTCMS.
- Before route enforcement, audit exact server-side operation boundaries and approve an operation-to-programme matrix with Production, Department and QA.
- Keep existing role checks; add a narrow training check only at approved operation boundaries.
- Do not blanket-block BMR/QC or alter unrelated endpoints.
- Preserve BMR, QC, MPIN, electronic signatures, audit trails, sample numbering/history, batch history and existing calculations.
- Do not modify `main`, `hr-analysis`, `p0-sample-management` or deploy as part of this phase.

## 11. Implementation phases after Phase 0

| Phase | Scope | Exit evidence |
|---|---|---|
| 0 | Architecture, data model, API, permissions, storage/security decisions | This document reviewed; open governance blockers assigned |
| 1 | MTCMS service foundation, auth/RBAC, schema/migrations, audit, integration event receiver | Disposable DB migrations; API and permission tests |
| 2 | Controlled resource library, hybrid storage adapters, MP4 and approved-link support | Malware/quarantine, versioning, checksum, access, replication/restore tests |
| 3 | Programme catalogue, revisions, assignment matrix and employee sync | Rule/overlap/idempotency tests; CMS event replay tests |
| 4 | Employee portal, learning progress, trainer sessions and attendance | Responsive device tests; attendance and progress tests |
| 5 | Knowledge assessments and attempts/retraining | Pass/fail, attempts, unauthorized access, audit tests |
| 6 | Practical competency, Department Head + QA approvals, qualification | Separation-of-duties, rejection, reapproval, expiry tests |
| 7 | Reminders, refresher, reporting and dashboards | Idempotent notification and metric reconciliation tests |
| 8 | V4F22 operation matrix and narrow server-side enforcement | Direct API denial tests, outage/fail-closed tests, full regression suite |
| 9 | Controlled pilot and release review | QA/IT sign-off, backup restore, monitoring, rollback and training evidence |

## 12. Phase 0 implementation checklist

- [x] Confirm hybrid storage.
- [x] Confirm MP4 upload and approved external links.
- [x] Confirm Department Head + QA practical competency approval.
- [x] Define ownership boundaries and logical architecture.
- [x] Define core entities and integrity constraints.
- [x] Define integration API envelopes and decision semantics.
- [x] Define role and permission baseline.
- [x] Define post-Phase-0 implementation sequence and exit evidence.
- [ ] Confirm CMS repository URL/name and access; prior supplied CMS repository was not accessible during earlier audit.
- [ ] Confirm CMS employee API/event source, field mapping, stable employee identifier and event version semantics.
- [ ] Confirm cloud provider, region, key ownership, retention, RPO/RTO and local/cloud outage behavior with IT/QA.
- [ ] Confirm approved external video providers/domains and video retention/caption rules.
- [ ] Approve site-specific training matrix, GMP/SOP applicability, validity, pass marks, attempt limits and exemptions with QA/management.
- [ ] Confirm which programmes require QA approval and whether any narrowly defined programme can use Department Head approval only. Default for practical competency remains both.
- [ ] Approve exact V4F22 operation/resource mapping after source audit.
- [ ] Approve service identity, secrets lifecycle, network topology and monitoring owner.
- [ ] Approve retention/legal-hold and electronic-signature requirements.

## 13. Verification and release status

Phase 0 is a design/documentation deliverable, not a working MTCMS implementation. No migrations, service runtime, media storage, live employee synchronization, browser workflow or end-to-end qualification checks are claimed as implemented or tested by this document.

**Release status remains NOT READY.** Next authorized engineering work should start with Phase 1 only after CMS integration details and IT/QA governance blockers are resolved. All development remains on `feature/mtcms-integration`.

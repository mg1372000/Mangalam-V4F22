# MTCMS Phase 2 — Controlled learning-resource library

**Branch:** `feature/mtcms-integration` (V4F22 integration-side documentation and client hardening only)  
**Phase:** 2 — controlled resource library, hybrid storage, MP4 uploads and approved external video links  
**Status:** V4F22-side contract and defect fixes recorded; MTCMS runtime implementation is blocked by the absence of an accessible MTCMS application repository/service.

## 1. Phase 2 boundaries

MTCMS is the authoritative owner of learning resources and their revisions. V4F22 must not store training files, expose file paths, host a second resource catalogue, or make its own resource-approval decisions.

The current Git repository is the Mangalam V4F22 manufacturing application. Its current branch contains the Admin training-policy adapter, transactional employee outbox and V4F22 authorization client; it does **not** contain an MTCMS web application, resource API, upload handler, media service, storage adapter or resource database schema. Implementing those as manufacturing features here would violate the approved ownership boundary.

Therefore, this branch may define and validate the V4F22-facing contract and fix defects in the existing adapter. The actual upload/library/storage application must be implemented in the correct MTCMS repository. The prior CMS repository URL/name was not accessible during the earlier audit; obtain the correct MTCMS/CMS repository before runtime resource-service work.

## 2. Approved product decisions

- Storage: **hybrid** — company-controlled local storage and approved cloud storage.
- Video sources: **both** managed MP4 uploads and approved external HTTPS links.
- Practical competency approvals: **Department Head + QA**. This governs competency/qualification evidence, not ordinary resource upload approval; resource publication must follow a separately defined content-control workflow.

## 3. Target resource lifecycle

A resource is a logical item (for example, an SOP or training video). Its binary/link details belong to immutable revisions.

Recommended states:

`draft → quarantined → scanning → awaiting_approval → published → superseded/retired`

Failure/rejection paths must preserve the submitted revision and decision evidence. Do not overwrite a published revision. A correction or replacement creates a new revision; retire or supersede the old one while preserving historical assignments and completion references.

Every published revision must have an owner, resource type, revision identifier, effective date, access policy, approval record, and content integrity metadata.

## 4. Hybrid storage design

### Local company-controlled tier
- Store managed content in a service-owned directory or object store outside the web root and outside Git.
- Generate opaque storage keys server-side; never use the submitted filename as a filesystem path.
- Upload first to a quarantine area. Never serve quarantined files.
- Restrict directory/object access to the MTCMS service identity; use least privilege and prevent path traversal/symlink escapes.
- Keep the local tier usable over the plant LAN according to approved access policy.

### Approved cloud tier
- Use only a company-approved account, region and storage provider.
- Keep provider credentials in a secrets manager/environment injection, never source control or the browser.
- Use private buckets/containers, encryption at rest, TLS, object versioning or immutable object keys, and narrowly scoped service identities.
- Replication must be idempotent and checksum verified. A failed or partial copy must never be marked replicated.
- Do not assume cloud is the only source of truth during local or network outages; define a controlled recovery/restore decision.

### Metadata and integrity
The MTCMS database stores only metadata and opaque storage references: resource ID, revision, storage tier, object key, original display filename, detected MIME type, byte size, SHA-256 checksum, scan result, uploader, approval state, retention category, timestamps and audit references. Do not store file bytes in PostgreSQL rows and do not persist public permanent download URLs as the only pointer.

Define RPO/RTO, backup schedule, retention, legal hold, cloud region, key ownership, replication direction and restore owner with IT/QA before enabling cloud storage. Perform restore tests before release.

## 5. Managed MP4 upload controls

1. Authenticate the uploader and authorize resource creation against company/plant and content-owner scope.
2. Enforce a configurable maximum file size and upload rate before accepting bytes.
3. Treat filename and browser-supplied Content-Type as untrusted. Validate extension, detected file signature/MIME, container metadata and allowed codec policy.
4. Write to quarantine using a generated opaque key; do not publish or stream while scanning.
5. Run malware scanning in an isolated worker. A missing scanner, scan error, timeout or unavailable verdict keeps the file quarantined; it must not be treated as clean.
6. Calculate SHA-256 server-side. Verify it after cloud replication and after restore.
7. Validate that the file is a supported MP4 media container. Validate duration and metadata; reject malformed or unsupported files.
8. Optionally transcode to approved delivery profiles in an isolated worker. Transcoding is not a reason to discard the original approved source.
9. Require content-owner approval before publication. Record approver, timestamp, revision, and reason.
10. Deliver only through an authorization gateway or short-lived signed URL. Never expose object credentials or physical storage paths.

The system must not count opening, playing or completing a video as proof of competence. Progress events may support the learning record; knowledge assessment and practical competency remain separate requirements.

## 6. Approved external video link controls

- Accept HTTPS only. Reject URL credentials, non-default schemes, malformed URLs and arbitrary HTML/iframe/script input.
- Use an Admin-managed host allowlist of approved video providers. The allowlist must be exact-host based, not a substring or suffix check.
- Reject IP-literal hosts and any destination resolving to loopback, private, link-local, multicast, reserved or otherwise non-public address ranges.
- Prevent DNS rebinding and redirect-based allowlist bypass. Revalidate the final host at playback time if the platform resolves/opens the target.
- Prefer client-side playback/embed of an allowlisted provider; do not make arbitrary server-side URL requests to fetch previews or metadata. If server-side metadata fetch is later required, isolate it behind a hardened SSRF-safe fetch service with redirects disabled and strict egress policy.
- Use a provider-specific embed template and restrictive Content Security Policy / frame-src policy. Never inject arbitrary external HTML.
- Record provider, canonical URL, owner, approval, validation timestamp and link status. Periodically revalidate and mark broken/withdrawn links without deleting training history.
- Provide an approved alternate resource where a critical programme cannot rely on an external service.

## 7. Proposed MTCMS data entities

| Entity | Purpose |
|---|---|
| `training_resources` | Stable resource identity, type, title, owner, scope, lifecycle status |
| `training_resource_revisions` | Immutable revision, source type, checksum, media metadata, approval, effective dates |
| `resource_assets` | Opaque local/cloud object references, storage state, replication checksum and timestamps |
| `resource_link_policy` | Admin-approved external host entries and provider/embed configuration |
| `resource_access_events` | Attributable view/download/stream access evidence, without treating access as competence |
| `resource_audit_events` | Append-only or tamper-evident changes, upload/scan/approval/retire events |

These are logical names; final physical schema and migration naming belong in the MTCMS repository.

## 8. Proposed MTCMS API surface

All endpoints require authenticated MTCMS sessions/service identities, server-side RBAC, organization-scope enforcement, CSRF protection for browser mutations, request-size limits, audit events and idempotency for upload completion/replication operations.

- `POST /api/v1/resources` — create a draft resource.
- `POST /api/v1/resources/{id}/revisions` — create a new draft revision.
- `POST /api/v1/resources/{id}/revisions/{revision}/upload-init` — allocate a quarantined upload key and upload session.
- `PUT /api/v1/resource-uploads/{upload_id}` — transfer bytes to quarantine (or issue a narrowly scoped temporary upload target).
- `POST /api/v1/resource-uploads/{upload_id}/complete` — verify size/checksum and enqueue scan/validation.
- `POST /api/v1/resources/{id}/revisions/{revision}/approve` — approve publication with reason and attributable identity.
- `GET /api/v1/resources` and `GET /api/v1/resources/{id}` — list/view resources allowed to the current user.
- `POST /api/v1/resources/{id}/revisions/{revision}/access` — issue a short-lived authorized stream/download or allowlisted external-link response.
- `POST /api/v1/resources/{id}/retire` — retire the logical resource without deleting historical references.

The exact API paths are a Phase 1/2 MTCMS implementation decision; this proposal does not imply they currently exist. Do not expose upload or download APIs through V4F22.

## 9. Phase 2 acceptance and security tests

### Upload and file validation
- Oversize upload is rejected before storage; quota/rate limits are enforced.
- Mismatched extension/MIME/signature and malformed MP4 are rejected.
- Malware-positive, scanner-unavailable and scan-timeout files remain quarantined.
- Upload filename traversal, absolute paths, encoded traversal, null bytes and symlink attempts cannot escape the storage root.
- Unapproved/quarantined content cannot be viewed or downloaded by direct URL or ID.
- SHA-256 matches source, replicated object and restored object.
- Retry of upload completion/replication is idempotent and does not create duplicate published revisions.

### Revision, permissions and audit
- New revision does not overwrite a published revision.
- Old revision remains available to historical training records and authorized auditors.
- Employee sees only assigned/authorized resources; cross-company/plant access is denied.
- Trainer/coordinator may submit resources only within granted scope; only configured content approvers can publish.
- Retire/supersede actions preserve old bytes and audit references according to retention.
- Direct API calls are denied when UI controls are hidden or disabled.

### External links
- Reject `http://`, data/javascript/file schemes, URL credentials, IP literals, private/reserved IPs, unapproved domains and lookalike suffix hosts.
- Reject redirect-to-unapproved-host and DNS rebinding attempts.
- Confirm iframe policy blocks unapproved frames/scripts.
- Broken provider links are reported but do not rewrite historical records.
- A video being watched does not automatically satisfy assessment or competency requirements.

### Hybrid storage and operations
- Local storage stays available during cloud outage according to policy.
- Cloud replication outage queues retries and remains visibly pending.
- Restore drills validate checksum, access controls and historical revision references.
- No binary content is served from the application static/public directory.
- Observability includes upload, scan, replication, playback, denial and restore outcomes without logging tokens or sensitive file contents.

## 10. Defect and gap register

### Confirmed defects found and corrected in this branch

| ID | Severity | Finding | Correction | Evidence |
|---|---|---|---|---|
| MTCMS-ADP-001 | High | A valid JSON response with `decision` as a list/object caused set-membership evaluation to raise `TypeError`; malformed service output could crash the authorization call rather than fail closed. | Validate that `decision` is a string before membership testing; malformed types now return `mtcms_invalid_response`. | `mtcms_client.py`; regression cases in `test_mtcms_client.py`. |
| MTCMS-ADP-002 | Medium | Loopback HTTP endpoints were accepted in every environment, although the contract permits HTTP only for development. A production misconfiguration could silently use cleartext transport. | Require both `APP_ENV=development` (or `FLASK_ENV=development`) and `MTCMS_ALLOW_HTTP_LOOPBACK_DEV=1`; remote HTTP stays rejected. | `mtcms_client.py`; regression tests in `test_mtcms_client.py`; contract updated. |

### Phase 2 implementation gaps (not falsely labelled as existing-code bugs)

| ID | Severity | Gap / release blocker | Required resolution |
|---|---|---|---|
| MTCMS-P2-GAP-001 | Blocker | No accessible MTCMS application repository/service is present in this V4F22 repository. | Provide correct MTCMS/CMS repository and grant access; implement resource service there. |
| MTCMS-P2-GAP-002 | High | No local/cloud storage adapter, quarantine area, replication worker or restore implementation exists. | Implement storage ports/adapters and disposable-storage integration tests in MTCMS. |
| MTCMS-P2-GAP-003 | High | No upload validation or malware-scanning pipeline exists. | Add quarantine, file-signature/media validation, scanner integration and fail-closed behavior. |
| MTCMS-P2-GAP-004 | High | No approved external-video host policy or SSRF-safe link validation exists. | Add exact-host allowlist, safe URL parsing, DNS/IP and redirect protections, restrictive embed policy. |
| MTCMS-P2-GAP-005 | High | No immutable resource revision/checksum/approval schema or resource audit trail exists. | Add immutable revision model and append-only/tamper-evident audit events. |
| MTCMS-P2-GAP-006 | Medium | No runtime/browser/storage/restore tests can be run in this V4F22 repository because the MTCMS service is absent. | Run MTCMS unit, API, upload, browser, cloud outage and restore suites after implementation in its own repository. |

## 11. Work performed in the V4F22 branch

- Hardened the existing authorization adapter against malformed decision types.
- Restricted loopback HTTP to an explicit development-only opt-in.
- Added regression tests for malformed decision payloads and development-only loopback transport.
- Updated `docs/MTCMS_V4F22_API_CONTRACT.md` to match the transport control.

These are V4F22 adapter hardening fixes, not the MTCMS resource library itself.

## 12. Verification status

The regression workflow completed successfully. GitHub Actions run #1 (`53004121892`) on tested commit `0068515158553f4c01a4c8e90696d15c1ea1baa3` completed with conclusion `success`; dependency installation, compile check and `python -m unittest -v test_mtcms_client test_mtcms_policy` all completed successfully. The final branch HEAD is `f9b8256bcf07fb521548c0373abbdfdcde90f45f`. A comparison from the tested commit to the final HEAD shows that only `TESTING.md` and `docs/MTCMS_INTEGRATION_SPEC.md` changed afterward; no code or test files changed after the passing run.

**Phase 2 status: NOT READY FOR RELEASE.** The V4F22-side defect fixes are committed. The core Phase 2 resource library remains blocked pending the correct MTCMS repository/service and IT/QA storage-provider decisions. No production files or databases were accessed or changed.

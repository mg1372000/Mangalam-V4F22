# MTCMS V4F22 authorization API contract (provisional)

**Status:** Draft integration contract for adapter development. This is not evidence that an MTCMS server exists or that its API has been deployed.
**Consumer:** Mangalam V4F22.
**Authority:** MTCMS owns training records and qualification decisions; V4F22 remains authoritative for manufacturing records.

## Request

V4F22 sends an authenticated HTTPS POST to the URL configured in `MTCMS_AUTHORIZATION_URL`. The bearer credential is supplied by `MTCMS_SERVICE_TOKEN` and must be a narrowly scoped service credential stored outside source control.

```json
{
  "employee_id": "CMS employee identifier",
  "operation": "stable.operation.code",
  "resource": {"type": "reactor|column|flaker|batch|sample|qc", "id": "resource identifier"},
  "context": {},
  "request_id": "unique correlation identifier"
}
```

The client also sends `X-Correlation-ID`, `Content-Type: application/json`, and `Accept: application/json`. Operation and resource codes must be defined by an approved site training/qualification matrix before route enforcement is enabled.

## Response

A successful response must be JSON with all four fields:

```json
{
  "decision": "allow",
  "reason_code": "qualified",
  "checked_at": "2026-12-25T10:00:00Z",
  "status_version": "opaque-current-status-version"
}
```

`decision` is exactly `allow` or `deny`. The service must evaluate current employee qualification for the requested operation/resource and return an attributable current decision. Unknown values, missing fields, non-JSON bodies, oversized responses, HTTP/network errors, and timeouts are treated as unavailable and denied by the client.

## Security and operational requirements

- Use TLS for remote services. Loopback HTTP is rejected by default and is permitted only when both `APP_ENV=development` (or `FLASK_ENV=development`) and `MTCMS_ALLOW_HTTP_LOOPBACK_DEV=1` are explicitly configured. Never set this opt-in in production.
- Never place service credentials in source code, logs, browser code, or API responses.
- Do not cache authorization decisions in V4F22. The MTCMS response must be checked for each protected server-side operation.
- Use bounded timeouts and fail closed for operations whose approved policy requires training authorization.
- Do not apply a blanket gate to all BMR/QC access. Map each protected server operation to its approved qualification requirement.
- Existing V4F22 role checks, MPIN/e-signature, BMR, QC, sample/batch history, and audit behavior remain independently enforced.
- Emergency override is out of scope until QA approves a controlled procedure and its audit requirements.

## Current implementation boundary

`mtcms_client.py` implements transport and strict response parsing only. It is not imported by `app.py`, does not register routes, does not alter database schema, and does not enforce access on any manufacturing endpoint. Route integration is blocked pending source-level route mapping, confirmation of the deployed MTCMS endpoint/schema, and QA approval of the operation-to-training matrix.

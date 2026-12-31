"""Fail-closed V4F22 client for the MTCMS authorization decision API.

This module is deliberately not wired into manufacturing routes yet. Route
coverage and the site's approved operation-to-training map must be reviewed
before enforcement is enabled.
"""
from __future__ import annotations
import json
import os
import secrets
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

DEFAULT_TIMEOUT_SECONDS = 3.0
MAX_RESPONSE_BYTES = 64 * 1024

@dataclass(frozen=True)
class AuthorizationDecision:
    allowed: bool
    available: bool
    reason_code: str
    checked_at: str | None = None
    status_version: str | None = None
    request_id: str | None = None

def _unavailable(reason_code: str, request_id: str | None = None) -> AuthorizationDecision:
    return AuthorizationDecision(False, False, reason_code, request_id=request_id)

def _configured_endpoint() -> tuple[str, str] | None:
    endpoint = (os.getenv("MTCMS_AUTHORIZATION_URL") or "").strip()
    token = (os.getenv("MTCMS_SERVICE_TOKEN") or "").strip()
    if not endpoint or not token:
        return None
    try:
        parsed = urlsplit(endpoint)
        hostname = parsed.hostname
    except ValueError:
        return None
    local_http_dev = (
        parsed.scheme == "http"
        and hostname in {"127.0.0.1", "localhost", "::1"}
        and bool(parsed.netloc)
        and not parsed.username
        and not parsed.password
        and os.getenv("MTCMS_ALLOW_HTTP_LOOPBACK_DEV", "").strip() == "1"
        and (os.getenv("APP_ENV") or os.getenv("FLASK_ENV") or "").strip().lower() == "development"
    )
    if (parsed.scheme != "https" and not local_http_dev) or not parsed.netloc or parsed.username or parsed.password:
        return None
    if parsed.query or parsed.fragment:
        return None
    return endpoint, token

def check_training_authorization(employee_id: str, operation: str, resource: dict | None = None,
                                 context: dict | None = None, *, opener=None,
                                 timeout: float = DEFAULT_TIMEOUT_SECONDS) -> AuthorizationDecision:
    """Ask MTCMS for a current decision; every failure denies access.

    Expected response JSON: decision (allow|deny), reason_code, checked_at,
    and status_version. No decision is cached in this client.
    """
    request_id = secrets.token_urlsafe(18)
    employee_id = str(employee_id or "").strip()
    operation = str(operation or "").strip()
    if not employee_id or len(employee_id) > 100 or not operation or len(operation) > 120:
        return _unavailable("invalid_request", request_id)
    if resource is not None and not isinstance(resource, dict):
        return _unavailable("invalid_request", request_id)
    if context is not None and not isinstance(context, dict):
        return _unavailable("invalid_request", request_id)
    configured = _configured_endpoint()
    if configured is None:
        return _unavailable("mtcms_not_configured", request_id)
    endpoint, token = configured
    payload = {"employee_id": employee_id, "operation": operation,
               "resource": resource or {}, "context": context or {}, "request_id": request_id}
    try:
        body = json.dumps(payload, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError):
        return _unavailable("invalid_request", request_id)
    try:
        req = Request(endpoint, data=body, headers={
            "Authorization": "Bearer " + token, "Content-Type": "application/json",
            "Accept": "application/json", "X-Correlation-ID": request_id}, method="POST")
        response_opener = opener or urlopen
        with response_opener(req, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            return _unavailable("mtcms_invalid_response", request_id)
        data = json.loads(raw.decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, UnicodeError, TypeError):
        return _unavailable("mtcms_unreachable", request_id)
    if not isinstance(data, dict):
        return _unavailable("mtcms_invalid_response", request_id)
    decision, reason_code = data.get("decision"), data.get("reason_code")
    checked_at, status_version = data.get("checked_at"), data.get("status_version")
    if (not isinstance(decision, str) or decision not in {"allow", "deny"}
        or not isinstance(reason_code, str) or not reason_code.strip()
        or not isinstance(checked_at, str) or not checked_at.strip()
        or not isinstance(status_version, str) or not status_version.strip()):
        return _unavailable("mtcms_invalid_response", request_id)
    return AuthorizationDecision(decision == "allow", True, reason_code, checked_at, status_version, request_id)

import json
import os
import unittest
from unittest.mock import patch
from mtcms_client import check_training_authorization

class FakeResponse:
    def __init__(self, data): self.data = json.dumps(data).encode("utf-8")
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, size=-1): return self.data[:size]

class MTCMSClientTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "MTCMS_AUTHORIZATION_URL":"https://training.example.test/api/v1/authorization/check",
            "MTCMS_SERVICE_TOKEN":"test-only-secret"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_allows_only_complete_explicit_allow_response(self):
        def opener(req, timeout):
            self.assertEqual(req.get_method(), "POST")
            self.assertEqual(req.get_header("Authorization"), "Bearer test-only-secret")
            body = json.loads(req.data)
            self.assertEqual(body["employee_id"], "EMP-1")
            self.assertEqual(body["operation"], "reactor.batch.start")
            self.assertTrue(body["request_id"])
            return FakeResponse({"decision":"allow","reason_code":"qualified",
                "checked_at":"2026-12-25T10:00:00Z","status_version":"v7"})
        result = check_training_authorization("EMP-1","reactor.batch.start",opener=opener)
        self.assertTrue(result.allowed)
        self.assertTrue(result.available)
        self.assertEqual(result.status_version,"v7")

    def test_explicit_deny_is_available_but_not_allowed(self):
        result = check_training_authorization("EMP-1","qc.approve",opener=lambda *a,**k:
            FakeResponse({"decision":"deny","reason_code":"training_expired","checked_at":"now","status_version":"v8"}))
        self.assertFalse(result.allowed)
        self.assertTrue(result.available)
        self.assertEqual(result.reason_code,"training_expired")

    def test_missing_configuration_fails_closed(self):
        with patch.dict(os.environ,{"MTCMS_AUTHORIZATION_URL":"","MTCMS_SERVICE_TOKEN":""}):
            result = check_training_authorization("EMP-1","reactor.batch.start")
        self.assertFalse(result.allowed)
        self.assertFalse(result.available)
        self.assertEqual(result.reason_code,"mtcms_not_configured")

    def test_network_error_fails_closed(self):
        def broken(*args,**kwargs): raise OSError("offline")
        result = check_training_authorization("EMP-1","reactor.batch.start",opener=broken)
        self.assertFalse(result.allowed)
        self.assertFalse(result.available)
        self.assertEqual(result.reason_code,"mtcms_unreachable")

    def test_incomplete_allow_response_fails_closed(self):
        result = check_training_authorization("EMP-1","reactor.batch.start",opener=lambda *a,**k:
            FakeResponse({"decision":"allow","reason_code":"qualified"}))
        self.assertFalse(result.allowed)
        self.assertFalse(result.available)
        self.assertEqual(result.reason_code,"mtcms_invalid_response")

    def test_malformed_non_string_decision_fails_closed_without_exception(self):
        for malformed in ([], {}, ["allow"], {"value":"allow"}):
            with self.subTest(decision=malformed):
                result = check_training_authorization(
                    "EMP-1", "reactor.batch.start",
                    opener=lambda *a, decision=malformed, **k: FakeResponse({
                        "decision": decision,
                        "reason_code": "qualified",
                        "checked_at": "2026-12-31T10:00:00Z",
                        "status_version": "v9",
                    }))
                self.assertFalse(result.allowed)
                self.assertFalse(result.available)
                self.assertEqual(result.reason_code, "mtcms_invalid_response")

    def test_invalid_request_fails_closed_without_network_call(self):
        def forbidden(*args,**kwargs): self.fail("network must not be called")
        result = check_training_authorization("","reactor.batch.start",opener=forbidden)
        self.assertFalse(result.allowed)
        self.assertEqual(result.reason_code,"invalid_request")

    def test_remote_plain_http_endpoint_is_rejected(self):
        with patch.dict(os.environ,{"MTCMS_AUTHORIZATION_URL":"http://training.example.test/check"}):
            result = check_training_authorization("EMP-1","reactor.batch.start")
        self.assertFalse(result.allowed)
        self.assertEqual(result.reason_code,"mtcms_not_configured")

    def test_loopback_http_requires_explicit_development_opt_in(self):
        with patch.dict(os.environ, {
            "MTCMS_AUTHORIZATION_URL": "http://127.0.0.1:8080/api/authorization/check",
            "APP_ENV": "production",
            "MTCMS_ALLOW_HTTP_LOOPBACK_DEV": "",
        }):
            result = check_training_authorization("EMP-1", "reactor.batch.start")
        self.assertFalse(result.allowed)
        self.assertFalse(result.available)
        self.assertEqual(result.reason_code, "mtcms_not_configured")

    def test_loopback_http_is_available_only_with_development_opt_in(self):
        with patch.dict(os.environ, {
            "MTCMS_AUTHORIZATION_URL": "http://127.0.0.1:8080/api/authorization/check",
            "APP_ENV": "development",
            "MTCMS_ALLOW_HTTP_LOOPBACK_DEV": "1",
        }):
            result = check_training_authorization(
                "EMP-1", "reactor.batch.start",
                opener=lambda *a, **k: FakeResponse({
                    "decision": "allow",
                    "reason_code": "qualified",
                    "checked_at": "2026-12-31T10:00:00Z",
                    "status_version": "v10",
                }))
        self.assertTrue(result.allowed)
        self.assertTrue(result.available)

    def test_non_json_context_fails_closed_before_network(self):
        def forbidden(*args,**kwargs): self.fail("network must not be called")
        result = check_training_authorization("EMP-1","reactor.batch.start",context={"bad":object()},opener=forbidden)
        self.assertFalse(result.allowed)
        self.assertEqual(result.reason_code,"invalid_request")

if __name__ == "__main__":
    unittest.main()

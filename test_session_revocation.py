"""Focused tests for database-authoritative session revocation.

These tests use fake database connections and disposable in-memory user rows;
they do not connect to or modify any production database.
"""
import os
import time
import unittest
from unittest.mock import Mock, patch

# Import only the modules under test. Importing app runs startup.init_database(),
# which executes schema/startup SQL. These unit tests need route registration,
# not application startup or a database.
with patch.dict(os.environ, {"SECRET_KEY": "test-session-revocation-only"}):
    import core
import sections.auth as auth
import sections.users as users
from werkzeug.security import generate_password_hash


class FakeCursor:
    def __init__(self, password_hash=None, rowcount=1):
        self.password_hash = password_hash
        self.rowcount = rowcount
        self.executed = []

    def execute(self, sql, params=()):
        self.executed.append((sql, params))

    def fetchone(self):
        return {"pw_hash": self.password_hash}


class FakeConnection:
    def __init__(self, cursor=None, execute=None):
        self._cursor = cursor or FakeCursor()
        self._execute = execute

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def cursor(self):
        return self._cursor

    def execute(self, sql, params=()):
        if self._execute:
            return self._execute(sql, params)
        raise AssertionError("Unexpected SQL: " + sql)


class FakeResult:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class SessionUidTests(unittest.TestCase):
    def setUp(self):
        self.old_sessions = dict(core._SESS)
        core._SESS.clear()

    def tearDown(self):
        core._SESS.clear()
        core._SESS.update(self.old_sessions)

    def _db(self, row):
        def execute(sql, params):
            self.assertIn("SELECT uid, extract(epoch FROM last_seen)", sql)
            self.assertEqual(params, ("token-1",))
            return FakeResult(row)
        return FakeConnection(execute=execute)

    def test_valid_cached_token_is_confirmed_by_database(self):
        now = time.time()
        core._SESS["token-1"] = ["operator", now, now]
        with patch.object(core, "db", return_value=self._db({"uid": "operator", "seen": now})):
            self.assertEqual(core._session_uid("token-1", 15), "operator")

    def test_newer_database_activity_from_another_worker_refreshes_cached_idle_time(self):
        now = time.time()
        core._SESS["token-1"] = ["operator", now - 16 * 60, now]
        with patch.object(core, "db", return_value=self._db({"uid": "operator", "seen": now - 5})):
            self.assertEqual(core._session_uid("token-1", 15), "operator")
        self.assertGreaterEqual(core._SESS["token-1"][1], now - 5)

    def test_deleted_database_row_invalidates_cached_token(self):
        now = time.time()
        core._SESS["token-1"] = ["operator", now, now]
        with patch.object(core, "db", return_value=self._db(None)):
            self.assertIsNone(core._session_uid("token-1", 15))
        self.assertNotIn("token-1", core._SESS)

    def test_second_worker_stale_cache_cannot_authorize_revoked_token(self):
        # A second worker has its own stale local cache, but shares the DB.
        now = time.time()
        core._SESS["token-1"] = ["operator", now, now]
        with patch.object(core, "db", return_value=self._db(None)):
            self.assertIsNone(core._session_uid("token-1", 15))
        self.assertNotIn("token-1", core._SESS)

    def test_request_starting_after_revoke_commit_is_rejected(self):
        # The deleting transaction has committed before this request's lookup.
        now = time.time()
        core._SESS["token-1"] = ["operator", now, now]
        with patch.object(core, "db", return_value=self._db(None)):
            self.assertIsNone(core._session_uid("token-1", 15))

    def test_request_authenticated_before_revoke_may_finish_but_next_request_fails(self):
        now = time.time()
        row = {"uid": "operator", "seen": now}
        with patch.object(core, "db", return_value=self._db(row)):
            already_authenticated_uid = core._session_uid("token-1", 15)
        self.assertEqual(already_authenticated_uid, "operator")

        # Simulate revocation commit: the shared database no longer has the row.
        with patch.object(core, "db", return_value=self._db(None)):
            self.assertIsNone(core._session_uid("token-1", 15))
        # Authentication already completed for the in-flight request is not retroactively cancelled.
        self.assertEqual(already_authenticated_uid, "operator")


class PasswordRevocationRouteTests(unittest.TestCase):
    def test_normal_password_change_revokes_all_user_sessions_including_current(self):
        cur = FakeCursor(password_hash=generate_password_hash("Oldpass123"))
        conn = FakeConnection(cursor=cur)
        revoke = Mock()
        audit = Mock()
        with patch.object(auth, "require", return_value={"id": "operator", "role": "operator"}), \
             patch.object(auth, "db", return_value=conn), \
             patch.object(auth, "revoke_user_sessions", revoke), \
             patch.object(auth, "audit", audit):
            with core.app.test_request_context(
                "/api/change-password", method="POST",
                json={"old": "Oldpass123", "new": "Newpass456"},
            ):
                response = auth.change_password()
        self.assertEqual(response.get_json(), {"ok": True})
        revoke.assert_called_once_with(cur, "operator")
        audit.assert_called_once_with(cur, "PASSWORD CHANGED", "operator")

    def test_admin_reset_revokes_target_sessions_not_admin_sessions(self):
        cur = FakeCursor(rowcount=1)
        conn = FakeConnection(cursor=cur)
        revoke = Mock()
        audit = Mock()
        with patch.object(users, "require", return_value={"id": "admin", "role": "admin"}), \
             patch.object(users, "db", return_value=conn), \
             patch.object(users, "revoke_user_sessions", revoke), \
             patch.object(users, "audit", audit):
            with core.app.test_request_context(
                "/api/users/target/reset-password", method="POST",
                json={"password": "TempPass123"},
            ):
                response = users.reset_pw("target")
        self.assertEqual(response.get_json(), {"ok": True})
        revoke.assert_called_once_with(cur, "target")
        audit.assert_called_once_with(cur, "PASSWORD RESET", "target")


if __name__ == "__main__":
    unittest.main()

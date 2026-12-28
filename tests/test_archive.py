"""Fast, database-free tests for the archive primitives.

Run with: python -m unittest discover -s tests -p 'test_archive*.py'
Database transfer/retry acceptance tests require two disposable PostgreSQL
instances and are listed separately in ARCHIVE_DATABASE.md.
"""
import os
import unittest
from decimal import Decimal
from unittest.mock import patch

from archive_store import archive_db
import sections.archive as archive
from core import app
from sections.archive import (
    _archive_revision_for,
    _build_archive_pdf,
    _normalise,
    _payload_checksum,
    _archive_eligible,
)


class ArchivePrimitiveTests(unittest.TestCase):
    def test_checksum_is_stable_for_dictionary_key_order(self):
        first = {"batch": {"no": "B-1", "values": [1, 2]}, "tables": {}}
        second = {"tables": {}, "batch": {"values": [1, 2], "no": "B-1"}}
        self.assertEqual(_payload_checksum(first), _payload_checksum(second))

    def test_checksum_changes_when_record_changes(self):
        before = {"batch": {"status": "Verified"}}
        after = {"batch": {"status": "Released"}}
        self.assertNotEqual(_payload_checksum(before), _payload_checksum(after))

    def test_revision_is_not_rewritten_for_identical_snapshot(self):
        self.assertEqual(_archive_revision_for("abc", "abc", 3), ("unchanged", 3))

    def test_changed_snapshot_creates_next_revision(self):
        self.assertEqual(_archive_revision_for("abc", "def", 3), ("new_revision", 4))

    def test_first_snapshot_creates_revision_one(self):
        self.assertEqual(_archive_revision_for(None, "abc", None), ("new_revision", 1))

    def test_only_finally_released_batches_are_archive_eligible(self):
        self.assertTrue(_archive_eligible("Released"))
        self.assertFalse(_archive_eligible("Verified"))
        self.assertFalse(_archive_eligible("Completed"))
        self.assertFalse(_archive_eligible("Running"))

    def test_postgres_values_are_json_compatible(self):
        self.assertEqual(_normalise({"qty": Decimal("12.50")}), {"qty": "12.50"})

    def test_pdf_is_generated_on_demand_from_archive_snapshot(self):
        payload = {
            "batch": {
                "batch_no": "TEST/001", "process": "Esterification",
                "status": "Verified", "reactor": "R-401H",
                "batch_size": "1000", "approved_by": "supervisor",
            },
            "tables": {
                "batch_bmr": [], "bmr_masters": [],
                "samples": [], "sample_history": [],
            },
        }
        pdf = _build_archive_pdf({
            "payload": payload, "current_revision": 1,
            "checksum": _payload_checksum(payload),
        })
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 500)

    def test_archive_connection_fails_closed_without_dsn(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "ARCHIVE_DATABASE_URL"):
                archive_db()

    @patch("sections.archive._set_job")
    @patch("sections.archive._write_archive", return_value=("new_revision", 1))
    @patch("sections.archive._snapshot_batch")
    def test_transfer_success_records_processing_and_done(self, snapshot, write, set_job):
        payload = {"batch": {"batch_no": "B-2", "process": "Esterification",
                             "status": "Verified", "updated_at": None}, "tables": {}}
        snapshot.return_value = payload
        result = archive.transfer_batch("B-2", "supervisor")
        self.assertEqual(result["status"], "done")
        self.assertEqual(result["revision"], 1)
        self.assertEqual(set_job.call_args_list[0].args, ("B-2", "processing"))
        self.assertEqual(set_job.call_args_list[1].args, ("B-2", "done"))
        write.assert_called_once()

    @patch("sections.archive._set_job")
    @patch("sections.archive._snapshot_batch", side_effect=RuntimeError("archive unavailable"))
    def test_transfer_failure_is_left_retryable(self, snapshot, set_job):
        with self.assertRaisesRegex(RuntimeError, "archive unavailable"):
            archive.transfer_batch("B-3", "supervisor")
        self.assertEqual(set_job.call_args_list[0].args, ("B-3", "processing"))
        self.assertEqual(set_job.call_args_list[1].args[0:2], ("B-3", "failed"))

    def test_historical_archive_endpoint_returns_saved_snapshot(self):
        payload = {"batch": {"batch_no": "B-4", "process": "Esterification"},
                   "tables": {"samples": []}}
        row = {"payload": payload, "current_revision": 2, "checksum": "a" * 64,
               "archived_at": "2026-12-27T00:00:00+05:30"}
        with patch("sections.archive.require", return_value={"id": "qc", "role": "qc"}), \
             patch("sections.archive._read_archive", return_value=row):
            response = app.test_client().get("/api/archive/B-4")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["revision"], 2)
        self.assertEqual(response.get_json()["batch"]["batch_no"], "B-4")

    def test_pdf_endpoint_returns_pdf_only_when_requested(self):
        payload = {"batch": {"batch_no": "B-5", "process": "Esterification",
                             "status": "Verified", "reactor": "R-401H"},
                   "tables": {"batch_bmr": [], "bmr_masters": [], "samples": [],
                              "sample_history": []}}
        row = {"payload": payload, "current_revision": 1,
               "checksum": _payload_checksum(payload), "archived_at": "2026-12-27T00:00:00+05:30"}
        with patch("sections.archive.require", return_value={"id": "qc", "role": "qc"}), \
             patch("sections.archive._read_archive", return_value=row):
            response = app.test_client().get("/api/archive/B-5/pdf")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/pdf")
        self.assertTrue(response.data.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()

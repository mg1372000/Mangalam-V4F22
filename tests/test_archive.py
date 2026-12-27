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
from sections.archive import (
    _archive_revision_for,
    _build_archive_pdf,
    _normalise,
    _payload_checksum,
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


if __name__ == "__main__":
    unittest.main()

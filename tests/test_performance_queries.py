import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import core
from sections.batches import transfer_taken_map


class FakeCursor:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))

    def fetchall(self):
        return self.rows


class TransferPoolQueryTests(unittest.TestCase):
    def test_aggregates_all_source_batches_in_one_query(self):
        cur = FakeCursor([
            {"src_batch": "B-001", "kg": 120.5},
            {"src_batch": "B-002", "kg": 80},
        ])

        result = transfer_taken_map(cur, ["B-001", "B-002"])

        self.assertEqual(result, {"B-001": 120.5, "B-002": 80.0})
        self.assertEqual(len(cur.calls), 1)
        self.assertIn("GROUP BY s.src_batch", cur.calls[0][0])
        self.assertEqual(cur.calls[0][1], (["B-001", "B-002"],))

    def test_empty_source_list_does_not_query_database(self):
        cur = FakeCursor()

        self.assertEqual(transfer_taken_map(cur, []), {})
        self.assertEqual(cur.calls, [])

    def test_alert_refresh_batches_sample_and_reading_lookups(self):
        class AlertCursor:
            def __init__(self):
                self.calls = []
                self.last_sql = ""

            def execute(self, sql, params=None):
                self.calls.append((sql, params))
                self.last_sql = sql

            def fetchall(self):
                if "FROM batches WHERE status='Running'" in self.last_sql:
                    return [
                        {"batch_no": "B-001", "reactor": "R-1", "process": "Esterification",
                         "start_at": datetime(2026, 1, 1, tzinfo=timezone.utc), "reaction_start": datetime(2026, 1, 1, tzinfo=timezone.utc)},
                        {"batch_no": "B-002", "reactor": "R-2", "process": "Esterification",
                         "start_at": datetime(2026, 1, 1, tzinfo=timezone.utc), "reaction_start": datetime(2026, 1, 1, tzinfo=timezone.utc)},
                    ]
                return []

        cur = AlertCursor()
        cfg = {"qcFirst": 4, "qcRepeat": 4, "readingInterval": 10}
        with (
            patch.object(core, "get_all_cfg", return_value={"Esterification": cfg}),
            patch.object(core, "refresh_area_alerts", create=True),
            patch.object(core, "raise_alert"),
        ):
            core.refresh_alerts(cur)

        self.assertEqual(len(cur.calls), 3)
        self.assertIn("DISTINCT ON (batch_no)", cur.calls[1][0])
        self.assertIn("GROUP BY batch_no", cur.calls[2][0])


    def test_alert_refresh_skips_disabled_sample_and_reading_checks(self):
        class AlertCursor:
            def __init__(self):
                self.calls = []

            def execute(self, sql, params=None):
                self.calls.append((sql, params))

            def fetchall(self):
                return [
                    {"batch_no": "B-003", "reactor": "R-3", "process": "Esterification",
                     "start_at": datetime(2026, 1, 1), "reaction_start": None},
                ]

        cur = AlertCursor()
        cfg = {"qcFirst": 4, "qcRepeat": 4, "readingInterval": 0}
        with (
            patch.object(core, "get_all_cfg", return_value={"Esterification": cfg}),
            patch.object(core, "refresh_area_alerts", create=True),
        ):
            core.refresh_alerts(cur)

        self.assertEqual(len(cur.calls), 1)
        self.assertIn("FROM batches WHERE status='Running'", cur.calls[0][0])

    def test_dashboard_state_uses_alert_refresh_throttle(self):
        original = core._ALERT_T[0]
        core._ALERT_T[0] = 100.0
        try:
            with (
                patch.object(core.time, "time", return_value=105.0),
                patch.object(core, "refresh_alerts") as refresh,
            ):
                core.maybe_refresh_alerts(object(), {}, force=False)
                refresh.assert_not_called()
        finally:
            core._ALERT_T[0] = original


if __name__ == "__main__":
    unittest.main()

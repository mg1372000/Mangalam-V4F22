import unittest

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


if __name__ == "__main__":
    unittest.main()

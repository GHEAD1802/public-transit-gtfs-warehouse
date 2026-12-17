import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pipeline import build_warehouse, delay_minutes, query_rows  # noqa: E402


class TransitTests(unittest.TestCase):
    def test_delay_minutes(self):
        self.assertEqual(delay_minutes("2026-12-17T08:00:00", "2026-12-17T08:07:30"), 7.5)

    def test_reliability_mart(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "transit.sqlite"
            loaded = build_warehouse(ROOT / "data", db)
            routes = query_rows(db, "mart_route_reliability")
        self.assertEqual(loaded["stop_events"], 10)
        self.assertEqual(len(routes), 3)
        airport = [row for row in routes if row["route_id"] == "R2"][0]
        self.assertEqual(airport["max_delay_minutes"], 12.0)
        self.assertEqual(airport["pct_late_over_5_min"], 50.0)


if __name__ == "__main__":
    unittest.main()

"""python -m unittest discover -s skills/industry-trend/scripts -p 'test_*.py'"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import arxiv_hf as ax  # noqa: E402


class Months(unittest.TestCase):
    def test_twelve_months_end_at_the_date_and_cross_the_year(self):
        spans = ax.months_back(date(2026, 10, 30), 12)
        self.assertEqual(len(spans), 12)
        self.assertEqual(spans[0], ("2025-11-01", "2025-11-30"))
        self.assertEqual(spans[-1], ("2026-10-01", "2026-10-30"))
        self.assertEqual(spans[2], ("2026-01-01", "2026-01-31"))

    def test_leap_february(self):
        self.assertIn(("2024-02-01", "2024-02-29"), ax.months_back(date(2024, 3, 15), 2))


class Parsing(unittest.TestCase):
    def test_total_results(self):
        self.assertEqual(
            ax.total_results('<opensearch:totalResults xmlns:opensearch="x">6129</opensearch:totalResults>'), 6129
        )
        with self.assertRaises(ValueError):
            ax.total_results("<feed/>")

    def test_top_papers_sorts_by_upvotes_and_tolerates_missing_ones(self):
        rows = [
            {"paper": {"id": "1", "title": "a", "upvotes": 5}, "publishedAt": "2026-10-01T00:00:00Z"},
            {"paper": {"id": "2", "title": "b"}},
            {"paper": {"id": "3", "title": "c", "upvotes": 9}, "publishedAt": "2026-10-02T00:00:00Z"},
        ]
        top = ax.top_papers(rows, 2)
        self.assertEqual([p["id"] for p in top], ["3", "1"])
        self.assertEqual(top[0]["published"], "2026-10-02")


if __name__ == "__main__":
    unittest.main()

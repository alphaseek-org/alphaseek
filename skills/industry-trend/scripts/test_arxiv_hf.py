"""python -m unittest discover -s skills/industry-trend/scripts -p 'test_*.py'"""

import contextlib
import io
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

    def test_arxiv_fallback_entries_are_labelled_and_limited(self):
        xml = (
            "<feed>"
            "<entry><id>http://arxiv.org/abs/2610.00001v1</id><title>A\n  title</title>"
            "<published>2026-10-30T01:02:03Z</published></entry>"
            "<entry><id>http://arxiv.org/abs/2610.00002v1</id><title>B</title><published>2026-10-29T00:00:00Z</published></entry>"
            "</feed>"
        )
        self.assertEqual(
            ax.arxiv_entries(xml, 1),
            [
                {
                    "id": "2610.00001v1",
                    "title": "A title",
                    "upvotes": None,
                    "published": "2026-10-30",
                    "source": "arXiv fallback",
                }
            ],
        )
        self.assertEqual(ax.arxiv_entries("<feed/>", 5), [])

    def test_month_window_covers_the_whole_month_and_crosses_the_year(self):
        self.assertEqual(ax.month_window("2026-10"), "[202610010000+TO+202610312359]")
        self.assertEqual(ax.month_window("2026-12"), "[202612010000+TO+202612312359]")
        self.assertEqual(ax.month_window("2024-02"), "[202402010000+TO+202402292359]")


class Fallback(unittest.TestCase):
    ARXIV = (
        "<feed><entry><id>http://arxiv.org/abs/2610.00001v1</id><title>T</title>"
        "<published>2026-10-30T00:00:00Z</published></entry></feed>"
    )

    def papers(self, args, hugging_face_ok):
        """Run `papers --month 2026-10` with fetch replaced; returns (result, stdout, urls asked)."""
        urls = []

        def fetch(url):
            urls.append(url)
            if "huggingface" not in url:
                return self.ARXIV
            if not hugging_face_ok:
                raise OSError("Network is unreachable")
            return '[{"paper": {"id": "1", "title": "t", "upvotes": 3}}]'

        original, ax.fetch = ax.fetch, fetch
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                try:
                    result = ax.main(["papers", "--month", "2026-10", *args])
                except OSError:
                    result = "raised"
            return result, out.getvalue(), urls
        finally:
            ax.fetch = original

    def test_hugging_face_is_used_when_it_answers(self):
        result, out, urls = self.papers(["--fallback", "arxiv"], True)
        self.assertEqual(result, 0)
        self.assertNotIn("arXiv fallback", out)
        self.assertEqual(len(urls), 1)

    def test_without_the_flag_a_failure_is_an_error(self):
        self.assertEqual(self.papers([], False)[:2], ("raised", ""))

    def test_the_flag_falls_back_to_the_months_arxiv_papers(self):
        result, out, urls = self.papers(["--fallback", "arxiv"], False)
        self.assertEqual(result, 0)
        self.assertIn('"source": "arXiv fallback"', out)
        self.assertIn("submittedDate:[202610010000+TO+202610312359]", urls[-1])


if __name__ == "__main__":
    unittest.main()

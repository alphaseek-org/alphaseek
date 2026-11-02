"""python -m unittest discover -s skills/usa-top-company/scripts -p 'test_*.py'"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sec_filings as sec  # noqa: E402

SUBMISSIONS = {
    "cik": "1045810",
    "filings": {
        "recent": {
            "form": ["8-K", "10-Q", "10-K", "10-Q", "4"],
            "filingDate": ["2026-10-28", "2026-08-27", "2026-02-25", "2026-11-20", "2026-08-01"],
            "reportDate": ["2026-10-28", "2026-07-26", "2026-01-25", "2026-10-25", ""],
            "accessionNumber": [
                "0001-26-000003",
                "0001-26-000002",
                "0001-26-000001",
                "0001-26-000004",
                "0001-26-000005",
            ],
            "primaryDocument": ["a.htm", "b.htm", "c.htm", "d.htm", "e.htm"],
        }
    },
}


class Filings(unittest.TestCase):
    def test_only_filings_on_or_before_the_date_of_the_wanted_forms_newest_first(self):
        rows = sec.latest_filings(SUBMISSIONS, "2026-10-30", ("10-K", "10-Q"), 5)
        self.assertEqual([r["filed"] for r in rows], ["2026-08-27", "2026-02-25"])  # the 2026-11-20 10-Q is after as_of
        self.assertEqual(rows[0]["url"], "https://www.sec.gov/Archives/edgar/data/1045810/000126000002/b.htm")

    def test_n_limits_the_rows(self):
        self.assertEqual(len(sec.latest_filings(SUBMISSIONS, "2026-12-31", ("8-K", "10-Q", "10-K"), 2)), 2)


class Facts(unittest.TestCase):
    def test_facts_filed_after_the_date_are_ignored_and_periods_are_not_repeated(self):
        concept = {
            "units": {
                "USD": [
                    {
                        "start": "2026-04-27",
                        "end": "2026-07-26",
                        "val": 10,
                        "form": "10-Q",
                        "fy": 2027,
                        "fp": "Q2",
                        "filed": "2026-08-27",
                    },
                    {
                        "start": "2026-04-27",
                        "end": "2026-07-26",
                        "val": 11,
                        "form": "10-K",
                        "fy": 2027,
                        "fp": "FY",
                        "filed": "2026-08-30",
                    },
                    {
                        "start": "2026-07-27",
                        "end": "2026-10-25",
                        "val": 12,
                        "form": "10-Q",
                        "fy": 2027,
                        "fp": "Q3",
                        "filed": "2026-11-20",
                    },
                    {
                        "start": "2026-01-26",
                        "end": "2026-04-26",
                        "val": 9,
                        "form": "10-Q",
                        "fy": 2027,
                        "fp": "Q1",
                        "filed": "2026-05-28",
                    },
                ]
            }
        }
        facts = sec.pick_facts(concept, "2026-10-30", 4)
        self.assertEqual(
            [f["val"] for f in facts], [11, 9]
        )  # the later filing of the same period wins, nothing after as_of


class Text(unittest.TestCase):
    def test_html_is_stripped(self):
        self.assertEqual(
            sec.strip_html("<p>Capital&nbsp;expenditures <b>rose</b></p><script>x()</script>"),
            " Capital expenditures rose ",
        )

    def test_excerpts_do_not_overlap_and_respect_the_limit(self):
        text = "a capex b " * 40
        found = sec.excerpts(text, ["capex"], 5, 3)
        self.assertEqual(len(found), 3)
        self.assertTrue(all("capex" in f for f in found))

    def test_a_contact_is_required(self):
        import os
        from unittest import mock

        with mock.patch.dict(os.environ, {"ALPHASEEK_SUPPORT_EMAIL": ""}):
            with self.assertRaises(SystemExit):
                sec.user_agent()
        with mock.patch.dict(os.environ, {"ALPHASEEK_SUPPORT_EMAIL": "a@b.example"}):
            self.assertEqual(sec.user_agent(), "AlphaSeek research a@b.example")


if __name__ == "__main__":
    unittest.main()

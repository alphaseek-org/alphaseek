"""python -m unittest discover -s skills/usa-macro/scripts -p 'test_*.py'"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fred_series as fred  # noqa: E402

CSV = "observation_date,DGS10\n2026-10-27,4.99\n2026-10-28,5.05\n2026-10-29,.\n2026-10-30,4.98\n2026-11-02,5.10\n"


class Observations(unittest.TestCase):
    def test_empty_values_and_dates_after_as_of_are_dropped(self):
        self.assertEqual(
            fred.observations(CSV, "2026-10-30", 10),
            [("2026-10-27", "4.99"), ("2026-10-28", "5.05"), ("2026-10-30", "4.98")],
        )

    def test_last_limits_to_the_newest(self):
        self.assertEqual(fred.observations(CSV, "2026-10-30", 1), [("2026-10-30", "4.98")])

    def test_every_listed_series_names_its_publisher(self):
        self.assertTrue(all(what and who for what, who in fred.SERIES.values()))


if __name__ == "__main__":
    unittest.main()

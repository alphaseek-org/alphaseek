"""Tests for the pure parts of ashare.py, no baostock needed: python -m unittest discover -s skills/china-top-company/scripts -p 'test_*.py'"""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import a_share_screen as ashare  # noqa: E402


def universe(n=12, financial=()):
    rows = []
    for i in range(n):
        rows.append(
            {
                "code": f"sz.{300000 + i}",
                "name": f"n{i}",
                "industry": "J66货币金融服务" if i in financial else "C39计算机、通信和其他电子设备制造业",
                "roe": 5 + i,
                "net_margin": 3 + i,
                "gross_margin": 20 + i,
                "cfo_to_np": 0.5 + i / 10,
                "liability_to_asset": 0.8 - i / 30,
                "np_growth": i,
                "equity_growth": i,
                "pe": 40 - i,
                "pb": 6 - i / 4,
                "amount": 1e8 * (i + 1),
                "turn": i + 1,
            }
        )
    return rows


class Percentile(unittest.TestCase):
    def test_higher_is_better_spans_zero_to_hundred(self):
        values = [1, 2, 3, 4, 5]
        self.assertEqual([ashare.percentile(v, values, True) for v in values], [0, 25, 50, 75, 100])

    def test_lower_is_better_mirrors(self):
        values = [1, 2, 3, 4, 5]
        self.assertEqual(ashare.percentile(1, values, False), 100)

    def test_ties_take_the_average_rank(self):
        self.assertEqual(ashare.percentile(2, [1, 2, 2, 3, 4], True), 37.5)

    def test_fewer_than_five_values_is_refused(self):
        with self.assertRaises(ValueError):
            ashare.percentile(1, [1, 2, 3, 4], True)


class Scoring(unittest.TestCase):
    def test_the_best_name_ranks_first_and_ranks_are_dense(self):
        ranked = ashare.rank(universe(), ashare.WEIGHTS)
        self.assertEqual([r["rank"] for r in ranked], list(range(1, 13)))
        # valuation prefers the low P/E and P/B, quality and growth prefer the top; the mix decides, not the order of input
        self.assertEqual(ranked[0]["score"], max(r["score"] for r in ranked))

    def test_negative_pe_is_unavailable_not_favourable(self):
        rows = universe()
        rows[0]["pe"] = -5
        comps = ashare.component_scores(rows)
        # with P/E unavailable the valuation component is P/B only: the lowest-P/B-score name is the highest-index one
        self.assertAlmostEqual(
            comps[rows[0]["code"]]["valuation"], ashare.percentile(rows[0]["pb"], sorted(r["pb"] for r in rows), False)
        )

    def test_a_name_below_seventy_percent_coverage_is_dropped(self):
        rows = universe()
        for key in ("roe", "net_margin", "gross_margin", "cfo_to_np", "liability_to_asset"):
            rows[3][key] = None
        for key in ("np_growth", "equity_growth"):
            rows[3][key] = None
        self.assertNotIn(rows[3]["code"], [r["code"] for r in ashare.rank(rows, ashare.WEIGHTS)])

    def test_financials_are_ranked_among_themselves(self):
        rows = universe(14, financial=range(7, 14))
        comps = ashare.component_scores(rows)
        self.assertEqual(comps[rows[7]["code"]]["liquidity"], 0)  # lowest traded value of the seven financials
        self.assertEqual(comps[rows[0]["code"]]["liquidity"], 0)  # and of the seven others

    def test_ties_break_by_code(self):
        rows = [dict(universe()[0], code=f"sz.{300100 - i}") for i in range(6)]
        self.assertEqual([r["code"] for r in ashare.rank(rows, ashare.WEIGHTS)], sorted(r["code"] for r in rows))

    def test_weights_stay_fixed_and_sum_to_one(self):
        self.assertAlmostEqual(sum(ashare.WEIGHTS.values()), 1)
        self.assertEqual(ashare.WEIGHTS, {"quality": 0.4, "growth": 0.25, "valuation": 0.2, "liquidity": 0.15})


class Sensitivity(unittest.TestCase):
    def test_shifted_weights_still_sum_to_one(self):
        moved = ashare.shifted(ashare.WEIGHTS, "valuation", 0.05)
        self.assertAlmostEqual(sum(moved.values()), 1)
        self.assertAlmostEqual(moved["valuation"], 0.25)

    def test_reports_the_structure(self):
        result = ashare.sensitivity(universe(), ashare.WEIGHTS, 3)
        self.assertEqual(set(result), {"moved", "unstable", "leave_top_list"})


class Selection(unittest.TestCase):
    def test_pool_keeps_the_ai_industries_whatever_the_csrc_prefix(self):
        rows = [
            ("sz.000001", "a", "C39计算机、通信和其他电子设备制造业"),
            ("sz.000002", "b", "C15酒、饮料和精制茶制造业"),
            ("sh.600001", "c", "I65软件和信息技术服务业"),
            ("sh.600002", "d", ""),
        ]
        self.assertEqual([r["code"] for r in ashare.ai_pool(rows)], ["sz.000001", "sh.600001"])

    def test_listed_drops_indices_st_suspended_and_delisting(self):
        stock = [
            ("sh.000001", "1", "上证指数"),
            ("sz.000063", "1", "中兴通讯"),
            ("sz.000004", "1", "*ST国华"),
            ("sz.000005", "0", "停牌"),
            ("sh.600001", "1", "邯郸钢铁退"),
            ("sh.688111", "1", "金山办公"),
            ("bj.830001", "1", "北交"),
        ]
        self.assertEqual([c for c, _ in ashare.listed_a_shares(stock)], ["sz.000063", "sh.688111"])

    def test_vintages_run_from_the_latest_period_before_the_cutoff(self):
        self.assertEqual(ashare.vintage_candidates(date(2026, 10, 30))[:3], [(2026, 3), (2026, 2), (2026, 1)])
        self.assertEqual(ashare.vintage_candidates(date(2026, 2, 1))[0], (2025, 4))

    def test_the_financial_industry_pattern(self):
        self.assertTrue(ashare.is_financial("J66货币金融服务"))
        self.assertFalse(ashare.is_financial("C39计算机"))


if __name__ == "__main__":
    unittest.main()

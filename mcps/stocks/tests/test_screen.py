"""Tests of the stage-1 screen: from mcps/stocks, python -m unittest discover -s tests"""

import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import common  # noqa: E402
import screen  # noqa: E402
import server  # noqa: E402
from service import Service  # noqa: E402
from akshare_source import AkSource  # noqa: E402
from store import Store  # noqa: E402

ELEC = "制造业-计算机、通信和其他电子设备制造业"
BANK = "金融业-货币金融服务"


def metrics(i):
    return {
        "roe": 5 + i, "net_margin": 3 + i, "gross_margin": 20 + i, "liability_to_asset": 80 - i,
        "net_profit_yoy": i, "revenue_yoy": i, "pe": 40 - i, "pb": 6 - i / 4, "amount": 1e8 * (i + 1), "turnover": i + 1,
    }  # fmt: skip


def rows(n=12, financial=()):
    return [
        {"code": f"{300000 + i}.SZ", "name": f"n{i}", "industry": BANK if i in financial else ELEC, **metrics(i)}
        for i in range(n)
    ]


class Percentiles(unittest.TestCase):
    def test_higher_is_better_spans_zero_to_hundred_and_lower_mirrors(self):
        values = [1, 2, 3, 4, 5]
        self.assertEqual([screen.percentile(v, values, True) for v in values], [0, 25, 50, 75, 100])
        self.assertEqual(screen.percentile(1, values, False), 100)

    def test_ties_take_the_average_rank(self):
        self.assertEqual(screen.percentile(2, [1, 2, 2, 3, 4], True), 37.5)

    def test_fewer_than_five_values_is_refused(self):
        with self.assertRaises(ValueError):
            screen.percentile(1, [1, 2, 3, 4], True)


class Industries(unittest.TestCase):
    def test_banks_brokers_and_insurers_are_financial_by_csrc_or_shenwan_name(self):
        for name in ("金融业-货币金融服务", "银行Ⅱ", "证券Ⅱ", "保险Ⅱ", "多元金融"):
            self.assertTrue(screen.is_financial(name), name)
        for name in ("半导体", "通信设备", "制造业-计算机、通信和其他电子设备制造业", None, ""):
            self.assertFalse(screen.is_financial(name), name)


class Scoring(unittest.TestCase):
    def test_ranks_are_dense_and_the_order_does_not_depend_on_the_input_order(self):
        ranked = screen.rank(rows(), screen.WEIGHTS)
        self.assertEqual([r["rank"] for r in ranked], list(range(1, 13)))
        self.assertEqual(
            [r["code"] for r in screen.rank(list(reversed(rows())), screen.WEIGHTS)], [r["code"] for r in ranked]
        )

    def test_a_non_positive_pe_is_unavailable_not_favourable(self):
        data = rows()
        data[0]["pe"] = -5
        comps = screen.component_scores(data)
        self.assertAlmostEqual(
            comps[data[0]["code"]]["valuation"], screen.percentile(data[0]["pb"], sorted(r["pb"] for r in data), False)
        )

    def test_a_name_below_seventy_percent_coverage_is_dropped(self):
        data = rows()
        for key in ("roe", "net_margin", "gross_margin", "liability_to_asset", "net_profit_yoy", "revenue_yoy"):
            data[3][key] = None
        self.assertNotIn(data[3]["code"], [r["code"] for r in screen.rank(data, screen.WEIGHTS)])

    def test_financials_are_ranked_among_themselves(self):
        data = rows(14, financial=range(7, 14))
        comps = screen.component_scores(data)
        self.assertEqual(comps[data[7]["code"]]["liquidity"], 0)
        self.assertEqual(comps[data[0]["code"]]["liquidity"], 0)

    def test_the_weights_are_fixed_and_sum_to_one(self):
        self.assertEqual(screen.WEIGHTS, {"quality": 0.4, "growth": 0.25, "valuation": 0.2, "liquidity": 0.15})
        self.assertAlmostEqual(sum(screen.shifted(screen.WEIGHTS, "valuation", 0.05).values()), 1)

    def test_sensitivity_has_its_parts(self):
        self.assertEqual(set(screen.sensitivity(rows(), screen.WEIGHTS, 3)), {"moved", "unstable", "leave_top_list"})


def fin(code, period, notice, **kw):
    return {"code": code, "period": period, "notice_date": notice, "source": "t", "fetched_at": "t", **kw}


class RunScreen(unittest.TestCase):
    def store(self, announced=12):
        store = Store(":memory:")
        data = rows()
        store.upsert_securities([{"code": r["code"], "name": r["name"], "market": "SZ"} for r in data])
        store.set_profiles(
            [{"code": r["code"], "industry": r["industry"], "profile_at": "2026-10-01T00:00:00Z"} for r in data]
        )
        store.upsert_quotes(
            [
                {
                    "code": r["code"],
                    "date": "2026-10-30",
                    "close": 1.0,
                    "mktcap": 1e10 - i * 1e8,
                    "pe": r["pe"],
                    "pb": r["pb"],
                    "amount": r["amount"],
                    "turnover": r["turnover"],
                    "final": 1,
                    "source": "t",
                    "fetched_at": "t",
                }
                for i, r in enumerate(data)
            ]
        )
        for i, r in enumerate(data):
            m = metrics(i)
            store.upsert_financials(
                [
                    fin(
                        r["code"],
                        "2026-06-30",
                        "2026-08-20",
                        **{
                            k: m[k]
                            for k in (
                                "roe",
                                "net_margin",
                                "gross_margin",
                                "liability_to_asset",
                                "net_profit_yoy",
                                "revenue_yoy",
                            )
                        },
                    )
                ]
            )
            if i < announced:
                store.upsert_financials(
                    [
                        fin(
                            r["code"],
                            "2026-09-30",
                            "2026-10-28",
                            **{
                                k: m[k]
                                for k in (
                                    "roe",
                                    "net_margin",
                                    "gross_margin",
                                    "liability_to_asset",
                                    "net_profit_yoy",
                                    "revenue_yoy",
                                )
                            },
                        )
                    ]
                )
        return store

    def test_a_screen_uses_the_latest_period_most_of_the_universe_announced(self):
        out = screen.run_screen(self.store(), "2026-10-30", 12, 3, None)
        self.assertEqual(
            (out["vintage"], out["universe"], out["scored"], out["quote_date"]), ("2026-09-30", 12, 12, "2026-10-30")
        )
        self.assertEqual(len(out["shortlist"]), 6)  # 2 x list_size
        self.assertEqual([r["rank"] for r in out["shortlist"]], [1, 2, 3, 4, 5, 6])
        self.assertEqual(set(out["shortlist"][0]["components"]), {"quality", "growth", "valuation", "liquidity"})

    def test_when_too_few_announced_the_previous_period_is_the_vintage(self):
        out = screen.run_screen(self.store(announced=5), "2026-10-30", 12, 3, None)
        self.assertEqual(out["vintage"], "2026-06-30")

    def test_a_period_announced_after_the_date_is_not_used(self):
        store = self.store()  # the 2026-09-30 figures were announced on 2026-10-28
        store.upsert_quotes(
            [{**q, "date": "2026-10-26"} for q in store.quotes([f"{300000 + i}.SZ" for i in range(12)], None)]
        )
        out = screen.run_screen(store, "2026-10-27", 12, 3, None)
        self.assertEqual(out["vintage"], "2026-06-30")
        self.assertEqual(
            screen.run_screen(store, "2026-10-30", 12, 3, None)["shortlist"][0]["notice_date"], "2026-10-28"
        )

    def test_names_without_figures_for_the_vintage_are_listed_not_hidden(self):
        out = screen.run_screen(self.store(announced=9), "2026-10-30", 12, 3, None)
        self.assertEqual(out["vintage"], "2026-09-30")
        self.assertEqual(out["scored"], 9)
        self.assertEqual(len(out["unscored"]), 3)
        self.assertIn("no 2026-09-30 figures", out["unscored"][0]["reason"])

    def test_no_quotes_is_an_error_that_says_what_to_check(self):
        with self.assertRaises(common.ToolError):
            screen.run_screen(Store(":memory:"), "2026-10-30", 12, 3, None)

    def test_it_is_deterministic(self):
        store = self.store()
        self.assertEqual(screen.run_screen(store, None, 12, 3, None), screen.run_screen(store, None, 12, 3, None))


class Tool(unittest.TestCase):
    def test_inputs_are_validated_and_the_tool_runs(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"ALPHASEEK_STATE_DIR": tmp}):
            server.service = Service(RunScreen().store(), AkSource(min_interval=0))
            self.addCleanup(setattr, server, "service", None)
            for bad in ({"top_x": 2}, {"list_size": 0}, {"as_of": "x"}, {"industries": "x"}):
                with self.assertRaises(common.ToolError):
                    asyncio.run(server.screen(**bad))
            out = asyncio.run(server.screen(top_x=12, list_size=3, as_of="2026-10-30", industries=["电子"]))
            self.assertEqual((out["vintage"], out["universe"]), ("2026-09-30", 12))


if __name__ == "__main__":
    unittest.main()

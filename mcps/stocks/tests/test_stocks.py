"""Tests with canned AKShare tables, no network: from mcps/stocks, python -m unittest discover -s tests"""

import asyncio
import os
import sys
import tempfile
import threading
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import akshare_source as ak  # noqa: E402
import common  # noqa: E402
import server  # noqa: E402
from akshare_source import AkSource, Blocked, SourceError  # noqa: E402
from service import Service  # noqa: E402
from store import Store  # noqa: E402

CALENDAR = ["2026-10-28", "2026-10-29", "2026-10-30", "2026-11-02", "2026-11-03"]
SPOT = [
    {"代码": "601939", "名称": "建设银行", "最新价": 12.08, "市盈率-动态": 9.29, "市净率": 0.86, "总市值": 3.16e12,
     "成交额": 1.2e9, "换手率": 1.04},
    {"代码": "300308", "名称": "中际旭创", "最新价": 555.7, "市盈率-动态": 26.1, "市净率": 9.5, "总市值": 6.1e11,
     "成交额": 9.0e9, "换手率": 3.2},
    {"代码": "430047", "名称": "北交所股", "最新价": 5.0, "市盈率-动态": 10.0, "市净率": 1.0, "总市值": 1e9,
     "成交额": 1e6, "换手率": 1.0},
    {"代码": "000001", "名称": "平安银行", "最新价": float("nan"), "市盈率-动态": None, "市净率": "-", "总市值": 2.0e11,
     "成交额": 5e8, "换手率": 0.5},
]  # fmt: skip
REPORT = [
    {"股票代码": "300308", "股票简称": "中际旭创", "营业总收入-营业总收入": 1.0e10, "营业总收入-同比增长": 60.0,
     "净利润-净利润": 2.0e9, "净利润-同比增长": 80.0, "净资产收益率": 20.0, "销售毛利率": 40.0,
     "所处行业": "通信设备", "最新公告日期": "2026-10-28 00:00:00"},
    {"股票代码": "601939", "股票简称": "建设银行", "营业总收入-营业总收入": 5.0e11, "营业总收入-同比增长": 1.0,
     "净利润-净利润": 1.5e11, "净利润-同比增长": 2.0, "净资产收益率": 10.0, "销售毛利率": None,
     "所处行业": "银行", "最新公告日期": "2026-10-29"},
]  # fmt: skip
BALANCE = [{"股票代码": "300308", "资产负债率": 35.5, "公告日期": "2026-10-28"}]
VALUE = [
    {"数据日期": "2026-10-28", "当日收盘价": 540.0, "总市值": 5.9e11, "PE(TTM)": 25.0, "市净率": 9.0},
    {"数据日期": "2026-10-29", "当日收盘价": 582.05, "总市值": 6.3e11, "PE(TTM)": 27.0, "市净率": 9.8},
    {"数据日期": "2026-10-30", "当日收盘价": 553.0, "总市值": 6.0e11, "PE(TTM)": 26.0, "市净率": 9.4},
]  # fmt: skip
CLOCK_AFTER_CLOSE = datetime(2026, 10, 30, 16, 30, tzinfo=common.CHINA)  # a Friday


class FakeAk:
    """The akshare functions the source calls, answering from the canned tables; `fail` names calls that raise."""

    def __init__(self, fail=None):
        self.calls, self.fail = [], dict(fail or {})

    def _answer(self, name, rows, **kw):
        self.calls.append((name, kw))
        if name in self.fail:
            raise self.fail[name]
        return rows

    def calendar_trade_date_hist_sina(self):
        return self._answer("calendar", [{"trade_date": d} for d in CALENDAR])

    def stock_zh_a_spot_em(self):
        return self._answer("spot", SPOT)

    def stock_yjbb_em(self, date):
        return self._answer("report", REPORT, date=date)

    def stock_zcfz_em(self, date):
        return self._answer("balance", BALANCE, date=date)

    def stock_value_em(self, symbol):
        return self._answer("value", VALUE, symbol=symbol)

    def count(self, name):
        return sum(1 for n, _ in self.calls if n == name)


def make_service(fail=None, clock=CLOCK_AFTER_CLOSE, raw=None):
    fake = FakeAk(fail)
    source = AkSource(raw, min_interval=0, ak=fake)
    return Service(Store(":memory:"), source, clock=lambda: clock), fake


class Parsers(unittest.TestCase):
    def test_codes_are_shanghai_and_shenzhen_a_shares_only(self):
        self.assertEqual(ak.code_of("601939"), "601939.SH")
        self.assertEqual(ak.code_of(300308), "300308.SZ")
        self.assertEqual(ak.code_of("1"), "000001.SZ")  # a number read without its leading zeros
        self.assertIsNone(ak.code_of("430047"))  # Beijing
        self.assertIsNone(ak.code_of("900901"))  # a B share
        self.assertIsNone(ak.code_of("abc"))

    def test_spot_rows_are_quotes_in_cny_and_a_missing_number_is_none(self):
        securities, quotes = ak.parse_spot(SPOT, "2026-10-30", True, "t")
        self.assertEqual([s["code"] for s in securities], ["601939.SH", "300308.SZ", "000001.SZ"])
        self.assertEqual((quotes[1]["mktcap"], quotes[1]["pe"], quotes[1]["final"]), (6.1e11, 26.1, 1))
        self.assertEqual((quotes[2]["close"], quotes[2]["pe"], quotes[2]["pb"]), (None, None, None))

    def test_financials_join_the_balance_sheet_and_compute_the_net_margin(self):
        rows, industries = ak.parse_financials(REPORT, BALANCE, "20260930", "t")
        by = {r["code"]: r for r in rows}
        self.assertEqual(by["300308.SZ"]["period"], "2026-09-30")
        self.assertEqual(by["300308.SZ"]["notice_date"], "2026-10-28")
        self.assertEqual((by["300308.SZ"]["net_margin"], by["300308.SZ"]["liability_to_asset"]), (20.0, 35.5))
        self.assertIsNone(by["601939.SH"]["liability_to_asset"])
        self.assertEqual({i["code"]: i["industry"] for i in industries}, {"300308.SZ": "通信设备", "601939.SH": "银行"})

    def test_value_history_rows_start_at_the_window(self):
        rows = ak.parse_value(VALUE, "300308.SZ", "t", "2026-10-29")
        self.assertEqual([r["date"] for r in rows], ["2026-10-29", "2026-10-30"])
        self.assertEqual(
            (rows[0]["close"], rows[0]["pe"], rows[0]["mktcap"], rows[0]["final"]), (582.05, 27.0, 6.3e11, 1)
        )
        self.assertEqual(
            [r["date"] for r in ak.parse_value(VALUE, "300308.SZ", "t", "2026-10-28", before="2026-10-30")],
            ["2026-10-28", "2026-10-29"],
        )

    def test_quarter_ends_are_the_last_ones_before_today(self):
        self.assertEqual(ak.quarter_ends(date(2026, 11, 3), 12), ["20260930", "20260630", "20260331", "20251231"])
        self.assertEqual(ak.quarter_ends(date(2026, 2, 1), 8), ["20251231", "20250930", "20250630"])
        self.assertEqual(ak.months_ago(date(2026, 3, 31), 1), date(2026, 2, 28))
        self.assertEqual(ak.months_ago(date(2026, 1, 15), 12), date(2025, 1, 15))

    def test_the_market_day_is_the_latest_trading_day_and_final_after_the_close(self):
        day = lambda h, m, d=30: datetime(2026, 10, d, h, m, tzinfo=common.CHINA)  # noqa: E731
        self.assertEqual(ak.market_day(CALENDAR, day(16, 0)), ("2026-10-30", True))
        self.assertEqual(ak.market_day(CALENDAR, day(11, 30)), ("2026-10-30", False))
        self.assertEqual(
            ak.market_day(CALENDAR, datetime(2026, 11, 1, 12, 0, tzinfo=common.CHINA)), ("2026-10-30", True)
        )
        with self.assertRaises(SourceError):
            ak.market_day(CALENDAR, datetime(2020, 1, 1, tzinfo=common.CHINA))


class SourceTests(unittest.TestCase):
    def source(self, fake=None, **kw):
        now, sleeps = [0.0], []

        def sleep(seconds):
            sleeps.append(seconds)
            now[0] += seconds

        return AkSource(ak=fake or FakeAk(), clock=lambda: now[0], sleep=sleep, **kw), now, sleeps

    def test_calendar_dates_from_the_current_sina_api_are_normalised(self):
        class CurrentAk(FakeAk):
            def calendar_trade_date_hist_sina(self):
                return [
                    {"trade_date": date(2026, 10, 30)},
                    {"trade_date": date(2026, 11, 2)},
                    {"trade_date": None},
                ]

        source, _, _ = self.source(CurrentAk())
        calendar = source.trade_calendar()
        self.assertEqual(calendar, ["2026-10-30", "2026-11-02"])
        self.assertEqual(ak.market_day(calendar, CLOCK_AFTER_CLOSE), ("2026-10-30", True))

    def test_calls_are_spaced(self):
        source, _, sleeps = self.source(min_interval=2.0)
        source.spot(), source.spot(), source.spot()
        self.assertEqual(len([s for s in sleeps if s > 0]), 2)
        self.assertEqual(source.requests, 3)

    def test_a_refusal_stops_all_fetching_for_a_while(self):
        fake = FakeAk({"spot": RuntimeError("HTTP 429 Too Many Requests")})
        source, now, _ = self.source(fake, min_interval=0)
        with self.assertRaises(Blocked):
            source.spot()
        with self.assertRaises(Blocked):  # any other call is refused while the block lasts, without asking the source
            source.report("20260930")
        self.assertEqual(fake.count("report"), 0)
        self.assertGreater(source.blocked_for(), 0)
        now[0] += ak.BLOCK_SECONDS + 1
        self.assertEqual(len(source.report("20260930")), 2)

    def test_a_dropped_connection_is_asked_again_and_a_persistent_one_is_an_error(self):
        class Flaky(FakeAk):
            tries = 0

            def stock_yjbb_em(self, date):
                Flaky.tries += 1
                if Flaky.tries < 3:
                    raise RuntimeError("ChunkedEncodingError: Response ended prematurely")
                return REPORT

        source, _, sleeps = self.source(Flaky(), min_interval=0)
        self.assertEqual(len(source.report("20260630")), 2)
        self.assertEqual(Flaky.tries, 3)
        self.assertEqual(sleeps.count(ak.RETRY_WAIT), 2)
        fake = FakeAk({"value": ConnectionError("connection reset by peer")})
        source, _, _ = self.source(fake, min_interval=0)
        with self.assertRaises(SourceError):
            source.value("300308.SZ")
        self.assertEqual(fake.count("value"), ak.RETRIES + 1)

    def test_any_other_failure_is_a_source_error_and_does_not_block(self):
        fake = FakeAk({"value": ValueError("bad table")})
        source, _, _ = self.source(fake)
        with self.assertRaises(SourceError):
            source.value("300308.SZ")
        self.assertEqual(source.blocked_for(), 0)

    def test_a_dataframe_like_answer_becomes_records(self):
        class Frame:
            def to_dict(self, orient):
                assert orient == "records"
                return [{"代码": "601939"}]

        fake = FakeAk()
        fake.stock_zh_a_spot_em = lambda: Frame()
        self.assertEqual(self.source(fake)[0].spot(), [{"代码": "601939"}])

    def test_downloads_are_saved_as_csv_by_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, _, _ = self.source(raw_dir=Path(tmp))
            source.save(SPOT, "2026-10-30", "spot")
            text = (Path(tmp) / "2026-10-30" / "spot.csv").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("代码,名称,最新价"))
        self.assertIn("建设银行", text)


def quote(code, date, **kw):
    return {"code": code, "date": date, "close": 1.0, "final": 1, "source": "t", "fetched_at": "t", **kw}


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.store.upsert_securities(
            [
                {"code": "A.SH", "name": "a", "market": "SH"},
                {"code": "B.SZ", "name": "b", "market": "SZ"},
                {"code": "C.SZ", "name": "c", "market": "SZ"},
            ]
        )
        self.store.set_profiles(
            [
                {"code": "A.SH", "industry": "制造业-电子", "profile_at": "2026-10-01T00:00:00Z"},
                {"code": "B.SZ", "industry": "金融业-银行", "profile_at": "2026-10-01T00:00:00Z"},
            ]
        )

    def test_the_universe_is_the_top_by_market_cap_on_the_latest_day_not_after_as_of(self):
        self.store.upsert_quotes(
            [
                quote("A.SH", "2026-10-29", mktcap=10),
                quote("B.SZ", "2026-10-29", mktcap=30),
                quote("A.SH", "2026-10-30", mktcap=20),
                quote("B.SZ", "2026-10-30", mktcap=5),
            ]
        )
        u = self.store.universe("2026-10-30", 5, None)
        self.assertEqual((u["quote_date"], [r["code"] for r in u["rows"]]), ("2026-10-30", ["A.SH", "B.SZ"]))
        u = self.store.universe("2026-10-29", 1, None)
        self.assertEqual((u["quote_date"], [r["code"] for r in u["rows"]]), ("2026-10-29", ["B.SZ"]))
        self.assertEqual(self.store.universe("2026-10-28", 5, None)["rows"], [])

    def test_industries_filter_by_substring(self):
        self.store.upsert_quotes([quote("A.SH", "2026-10-30", mktcap=10), quote("B.SZ", "2026-10-30", mktcap=30)])
        self.assertEqual([r["code"] for r in self.store.universe(None, 5, ["电子"])["rows"]], ["A.SH"])

    def test_max_price_keeps_what_a_buyer_can_afford_before_the_top_cut(self):
        self.store.upsert_quotes(
            [
                quote("A.SH", "2026-10-30", mktcap=30, close=120.0),
                quote("B.SZ", "2026-10-30", mktcap=20, close=9.5),
                quote("C.SZ", "2026-10-30", mktcap=10, close=10.0),
            ]
        )
        self.assertEqual([r["code"] for r in self.store.universe(None, 5, None, 10.0)["rows"]], ["B.SZ", "C.SZ"])
        # the cap comes first: the one largest name under it is B.SZ, not nothing (A.SH is the largest overall)
        self.assertEqual([r["code"] for r in self.store.universe(None, 1, None, 10.0)["rows"]], ["B.SZ"])
        self.assertEqual(len(self.store.universe(None, 5, None)["rows"]), 3)
        self.assertEqual(self.store.universe(None, 5, None, 1.0)["rows"], [])

    def test_a_day_is_final_only_when_every_quote_of_it_is(self):
        self.store.upsert_quotes(
            [quote("A.SH", "2026-10-30", mktcap=10), quote("B.SZ", "2026-10-30", mktcap=5, final=0)]
        )
        self.assertFalse(self.store.universe(None, 5, None)["final"])

    def test_a_backfilled_candle_does_not_wipe_a_richer_row(self):
        self.store.upsert_quotes([quote("A.SH", "2026-10-30", mktcap=10, pe=9.5, close=7.0)])
        self.store.upsert_quotes([quote("A.SH", "2026-10-30", close=7.5, source="tencent")])  # no pe, no mktcap
        row = self.store.quotes(["A.SH"], None)[0]
        self.assertEqual((row["mktcap"], row["pe"], row["close"], row["source"]), (10, 9.5, 7.5, "tencent"))

    def test_financials_are_read_as_known_on_the_date(self):
        def fin(period, notice):
            return {
                "code": "A.SH",
                "period": period,
                "notice_date": notice,
                "roe": 1.0,
                "source": "t",
                "fetched_at": "t",
            }

        self.store.upsert_financials(
            [fin("2026-03-31", "2026-04-25"), fin("2026-06-30", "2026-08-20"), fin("2026-09-30", "2026-10-30")]
        )
        got = lambda d, n=4: [r["period"] for r in self.store.financials(["A.SH"], d, n)["A.SH"]]  # noqa: E731
        self.assertEqual(got("2026-10-29"), ["2026-06-30", "2026-03-31"])
        self.assertEqual(got("2026-10-30", 1), ["2026-09-30"])
        self.assertEqual(self.store.financials(["B.SZ"], None, 4)["B.SZ"], [])

    def test_quotes_of_an_unknown_code_have_no_date(self):
        self.assertEqual(self.store.quotes(["Z.SH"], None), [{"code": "Z.SH", "date": None}])

    def test_codes_without_a_fresh_profile(self):
        self.assertEqual(self.store.codes_without_profile(["A.SH", "B.SZ", "C.SZ"], "2026-09-01T00:00:00Z"), ["C.SZ"])
        self.assertEqual(self.store.codes_without_profile(["A.SH"], "2026-11-01T00:00:00Z"), ["A.SH"])


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")

    def test_a_name_never_downloaded_or_with_a_shorter_window_needs_history(self):
        self.store.set_history("A.SH", "2026-10-29", "2026-10-30T08:00:00Z")
        need = self.store.history_needed(["A.SH", "B.SZ"], "2026-10-28", 3, 0.9, "2026-10-30")
        self.assertEqual(need, ["A.SH", "B.SZ"])  # A has a shorter window, B was never downloaded

    def test_a_covered_name_is_left_alone_and_a_gap_is_filled_once_a_day(self):
        self.store.set_history("A.SH", "2026-10-28", "2026-10-29T08:00:00Z")
        self.store.upsert_quotes([quote("A.SH", "2026-10-28"), quote("A.SH", "2026-10-29")])
        args = (["A.SH"], "2026-10-28", 4, 0.9)  # 2 of 4 days are in the cache
        self.assertEqual(self.store.history_needed(*args, "2026-10-30"), ["A.SH"])  # downloaded yesterday: try again
        self.store.set_history("A.SH", "2026-10-28", "2026-10-30T08:00:00Z")
        self.assertEqual(self.store.history_needed(*args, "2026-10-30"), [])  # downloaded today: a suspended name
        self.store.upsert_quotes([quote("A.SH", "2026-10-30"), quote("A.SH", "2026-10-31")])
        self.assertEqual(self.store.history_needed(*args, "2026-11-02"), [])  # now covered

    def test_the_last_refresh_and_the_rows_of_a_period(self):
        self.assertIsNone(self.store.last_refresh())
        self.store.log("2026-10-30T08:00:00Z", "refresh", True, {"universe": {"quote_date": "2026-10-30"}})
        self.store.log("2026-10-30T09:00:00Z", "other", True, {})
        last = self.store.last_refresh()
        self.assertEqual((last["ok"], last["detail"]["universe"]["quote_date"]), (True, "2026-10-30"))
        self.store.log("2026-10-30T10:00:00Z", "refresh", False, "not json object")
        self.assertEqual(self.store.last_refresh()["detail"], {})
        self.assertEqual(self.store.period_rows("2026-09-30"), 0)


class ServiceTests(unittest.TestCase):
    def run_all(self, service, **kw):
        service.job = {"state": "running", "steps": {}}
        return service.run_steps(**{"top_n": 3, "months": 12, "history_names": 3, **kw})

    def test_a_refresh_fills_the_cache_and_reads_come_back_as_of(self):
        service, fake = make_service()
        job = self.run_all(service)
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(job["steps"]["universe"], {"quote_date": "2026-10-30", "final": True, "names": 3})
        u = service.store.universe(None, 5, ["通信设备"])
        self.assertEqual([r["code"] for r in u["rows"]], ["300308.SZ"])
        fin = service.store.financials(["300308.SZ"], "2026-10-29", 4)["300308.SZ"]
        self.assertEqual([r["period"] for r in fin], ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31"])
        past = service.store.universe("2026-10-29", 5, None)  # a past day has close, PE, PB and market cap
        row = next(r for r in past["rows"] if r["code"] == "300308.SZ")
        self.assertEqual((past["quote_date"], row["pe"], row["pb"], row["close"]), ("2026-10-29", 27.0, 9.8, 582.05))
        self.assertEqual(fake.count("calendar"), 1)  # the calendar is asked for once

    def test_a_refusal_stops_the_refresh_keeps_what_was_stored_and_says_so(self):
        service, _ = make_service({"report": RuntimeError("HTTP 403 Forbidden")})
        job = self.run_all(service)
        self.assertEqual(
            (job["state"], "universe" in job["steps"], "financials" in job["steps"]), ("blocked", True, False)
        )
        self.assertEqual(service.store.status()["counts"]["quotes"], 3)
        self.assertFalse(service.store.status()["recent_refreshes"][0]["ok"])

    def test_a_period_the_source_cannot_answer_for_does_not_fail_the_refresh(self):
        service, fake = make_service({"balance": ValueError("no table")})
        job = self.run_all(service)
        self.assertEqual((job["state"], job["partial"]), ("done", ["financials"]))
        self.assertEqual(job["steps"]["financials"]["failed"][0]["item"], "20260930")
        self.assertEqual(len(job["steps"]["financials"]["failed"]), 4)
        self.assertEqual(job["steps"]["universe"]["names"], 3)
        self.assertFalse(service.store.status()["recent_refreshes"][0]["ok"])

    def test_one_name_without_history_is_reported_and_the_rest_goes_on(self):
        service, fake = make_service()
        original = fake.stock_value_em
        fake.stock_value_em = lambda symbol: (
            (_ for _ in ()).throw(ValueError("x")) if symbol == "601939" else original(symbol)
        )
        job = self.run_all(service)
        self.assertEqual((job["state"], job["partial"]), ("done", ["history"]))
        self.assertEqual([f["item"] for f in job["steps"]["history"]["failed"]], ["601939.SH"])

    def test_history_is_downloaded_once_and_the_daily_snapshot_keeps_it_current(self):
        service, fake = make_service()
        self.run_all(service)
        first = fake.count("value")
        self.assertGreater(first, 0)
        self.run_all(service)
        self.assertEqual(fake.count("value"), first)  # nothing missing, so no download

    def test_financial_periods_stored_before_are_not_fetched_again_beyond_the_newest(self):
        service, fake = make_service()
        self.run_all(service)
        self.assertEqual(fake.count("report"), 4)
        self.run_all(service)
        self.assertEqual(fake.count("report"), 4 + 2)  # the two newest only

    def test_the_cache_keeps_twelve_months_and_removes_the_rest(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            (raw / "20250630").mkdir()
            (raw / "20250630" / "results.csv").write_text("x")
            (raw / "20251231").mkdir()
            (raw / "value").mkdir()
            service, _ = make_service(raw=raw)
            service.store.upsert_quotes(
                [quote("A.SH", "2025-09-01"), quote("A.SH", "2025-11-03"), quote("A.SH", "2026-10-01")]
            )
            service.store.upsert_financials(
                [{"code": "A.SH", "period": p, "notice_date": "2026-01-01"} for p in ("2025-06-30", "2025-12-31")]
            )
            job = self.run_all(service)
            self.assertEqual(job["steps"]["prune"]["raw_folders"], 1)
            names = {p.name for p in raw.iterdir()}
            self.assertNotIn("20250630", names)
            self.assertIn("20251231", names)  # the oldest period inside the window is kept
            self.assertIn("value", names)
        days = [
            r["date"] for r in service.store._rows("SELECT DISTINCT date FROM quotes WHERE code = 'A.SH' ORDER BY date")
        ]
        self.assertNotIn("2025-09-01", days)
        self.assertIn("2025-11-03", days)
        periods = [r["period"] for r in service.store._rows("SELECT DISTINCT period FROM financials ORDER BY period")]
        self.assertNotIn("2025-06-30", periods)
        self.assertIn("2025-12-31", periods)

    def test_a_refresh_is_skipped_once_the_final_day_is_stored_unless_forced(self):
        service, fake = make_service()
        self.assertEqual(service.start(top_n=3, months=12, history_names=0)["started"], True)
        for _ in range(100):
            if service.job["state"] != "running":
                break
            threading.Event().wait(0.05)
        self.assertEqual(service.job["state"], "done")
        spots = fake.count("spot")
        again = service.start(top_n=3, months=12, history_names=0)
        self.assertEqual(again["started"], False)
        self.assertIn("2026-10-30", again["skipped"])
        self.assertEqual(fake.count("spot"), spots)
        self.assertTrue(service.start(top_n=3, months=12, history_names=0, force=True)["started"])

    def test_a_session_still_open_is_not_final_and_is_refreshed_again(self):
        service, fake = make_service(clock=datetime(2026, 10, 30, 11, 0, tzinfo=common.CHINA))
        self.run_all(service, history_names=0)
        self.assertFalse(service.store.status()["latest_quote_days"][0]["final"])
        self.assertIsNone(service.done_for_today())

    def test_only_one_refresh_runs_at_a_time(self):
        gate = threading.Event()
        service, fake = make_service()
        original = fake.stock_zh_a_spot_em
        fake.stock_zh_a_spot_em = lambda: (gate.wait(5), original())[1]
        first = service.start(top_n=3, months=12, history_names=0)
        second = service.start(top_n=3, months=12, history_names=0)
        self.assertEqual((first["started"], second["started"]), (True, False))
        gate.set()
        for _ in range(100):
            if service.job["state"] != "running":
                break
            threading.Event().wait(0.05)
        self.assertEqual(service.job["state"], "done")


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.dict(os.environ, {"ALPHASEEK_STATE_DIR": self.tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        server.service = Service(
            Store(Path(self.tmp.name) / "s.db"), AkSource(min_interval=0, ak=FakeAk()), clock=lambda: CLOCK_AFTER_CLOSE
        )
        self.addCleanup(setattr, server, "service", None)

    def test_inputs_are_validated(self):
        for call in (
            lambda: server.universe(top_x=0),
            lambda: server.universe(as_of="10/30"),
            lambda: server.universe(industries="x"),
            lambda: server.universe(max_price=0),
            lambda: server.universe(max_price="10"),
            lambda: server.screen(max_price=True),
            lambda: server.quotes(["300308"]),
            lambda: server.quotes([]),
            lambda: server.financials(["300308.SZ"], periods=99),
            lambda: server.refresh(top_n=-1),
            lambda: server.refresh(months=99),
            lambda: server.refresh(months=0),
            lambda: server.refresh(force="yes"),
        ):
            with self.assertRaises(common.ToolError):
                asyncio.run(call())

    def test_the_tools_read_the_cache_after_a_refresh(self):
        asyncio.run(server.refresh(top_n=3, months=12, history_names=3))
        for _ in range(100):
            if server.service.job["state"] != "running":
                break
            threading.Event().wait(0.05)
        status = asyncio.run(server.status())
        self.assertEqual(status["job"]["state"], "done")
        out = asyncio.run(server.universe(top_x=1, as_of="2026-10-30"))
        self.assertEqual((out["quote_date"], [r["code"] for r in out["rows"]]), ("2026-10-30", ["601939.SH"]))
        fin = asyncio.run(server.financials(["300308.SZ"], as_of="2026-10-30", periods=1))
        self.assertEqual(fin["300308.SZ"][0]["period"], "2026-09-30")

    def test_the_daily_refresh_runs_once_on_a_weekday_after_the_time(self):
        runs, now = [], [datetime(2026, 11, 2, 16, 0, tzinfo=common.CHINA)]  # a Monday
        thread = server.start_daily_refresh(
            "16:20", run=lambda: runs.append(1), clock=lambda: now[0], sleep=lambda s: threading.Event().wait(3600)
        )
        threading.Event().wait(0.1)
        thread.tick()
        self.assertEqual(runs, [])  # before the time
        now[0] = datetime(2026, 11, 2, 16, 21, tzinfo=common.CHINA)
        thread.tick(), thread.tick()
        self.assertEqual(runs, [1])  # once that day
        now[0] = datetime(2026, 11, 7, 17, 0, tzinfo=common.CHINA)  # a Saturday
        thread.tick()
        self.assertEqual(runs, [1])


class AppTests(unittest.TestCase):
    def test_the_token_is_required_except_for_healthz(self):
        try:
            from starlette.testclient import TestClient
        except ImportError:
            self.skipTest("starlette is not installed")
        client = TestClient(server.build_app("s3cret"))
        self.assertEqual(client.get("/healthz").status_code, 200)
        self.assertEqual(client.get("/mcp").status_code, 401)
        self.assertEqual(client.get("/mcp", headers={"Authorization": "Bearer wrong"}).status_code, 401)

    def test_a_token_is_required_to_build_the_app(self):
        with mock.patch.dict(os.environ, {}, clear=True), self.assertRaises(SystemExit):
            server.build_app()


if __name__ == "__main__":
    unittest.main()

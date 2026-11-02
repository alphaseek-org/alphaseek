"""Tests with canned payloads, no network: from mcps/stocks, python -m unittest discover -s tests"""

import asyncio
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import common  # noqa: E402
import server  # noqa: E402
import sources  # noqa: E402
from service import Service  # noqa: E402
from sources import Blocked, Fetcher, SourceError  # noqa: E402
from store import Store  # noqa: E402

SINA = json.dumps(
    [
        {
            "symbol": "sh601939",
            "name": "建设银行",
            "trade": "12.08",
            "per": 9.29,
            "pb": 0.86,
            "mktcap": 316013260.8,
            "amount": 1.2e9,
            "turnoverratio": 1.04,
        },
        {
            "symbol": "sz300308",
            "name": "中际旭创",
            "trade": "555.7",
            "per": 26.1,
            "pb": 7.2,
            "mktcap": 67700000,
            "amount": 9e9,
            "turnoverratio": 3.3,
        },
    ]
)
CLOCK = (
    'v_sh000001="' + "~".join(["1", "上证指数", "000001"] + ["x"] * 27 + ["20261030150000", "0"]) + '";'
)  # the stamp is field 30
PROFILE = json.dumps(
    {
        "result": {
            "data": [
                {
                    "SECUCODE": "300308.SZ",
                    "SECURITY_NAME_ABBR": "中际旭创",
                    "CSRC_INDUSTRY_NAME": "制造业-计算机、通信和其他电子设备制造业",
                    "SWINDUSTRY_NAME2": None,
                    "LISTING_DATE": "2012-04-10 00:00:00",
                }
            ]
        }
    }
)
FIN = json.dumps(
    {
        "result": {
            "data": [
                {
                    "SECUCODE": "300308.SZ",
                    "REPORT_DATE": "2026-09-30 00:00:00",
                    "NOTICE_DATE": "2026-10-30 00:00:00",
                    "TOTALOPERATEREVE": 6.9e10,
                    "PARENTNETPROFIT": 2.2e10,
                    "ROEJQ": 44.3,
                    "XSMLL": 46.4,
                    "XSJLL": 34.6,
                    "TOTALOPERATEREVETZ": 178.1,
                    "PARENTNETPROFITTZ": 211.8,
                    "ZCFZL": 23.5,
                },
                {
                    "SECUCODE": "300308.SZ",
                    "REPORT_DATE": "2026-06-30 00:00:00",
                    "NOTICE_DATE": "2026-08-20 00:00:00",
                    "TOTALOPERATEREVE": 4.0e10,
                    "PARENTNETPROFIT": 1.4e10,
                    "ROEJQ": 30.0,
                    "XSMLL": 45.0,
                    "XSJLL": 33.0,
                    "TOTALOPERATEREVETZ": 150.0,
                    "PARENTNETPROFITTZ": 180.0,
                    "ZCFZL": 22.0,
                },
            ]
        }
    }
)
KLINE = json.dumps(
    {
        "data": {
            "sz300308": {
                "qfqday": [
                    ["2026-10-29", "630", "582.05", "640", "580", "1"],
                    ["2026-10-30", "560", "553.0", "585", "537", "2"],
                ]
            }
        }
    }
)


class Canned(Fetcher):
    """A fetcher that answers from canned payloads by the source named in the URL."""

    def __init__(self):
        super().__init__(min_interval=0)
        self.urls = []

    def get(self, url, *, referer=None, encoding="utf-8"):
        self.urls.append(url)
        self.requests += 1
        if "sinajs" in url or "gtimg.cn/q=" in url:
            return CLOCK
        if "Market_Center" in url:
            return SINA if "page=1&" in url else "[]"
        if "ORG_BASICINFO" in url:
            return PROFILE
        if "FINANCE_MAINFINADATA" in url:
            return FIN
        if "fqkline" in url:
            return KLINE
        raise AssertionError(url)


class Parsers(unittest.TestCase):
    def test_sina_rows_have_cny_market_cap_and_exchange_codes(self):
        rows = sources.parse_sina_list(SINA)
        self.assertEqual((rows[0]["code"], rows[0]["market"]), ("601939.SH", "SH"))
        self.assertAlmostEqual(rows[0]["mktcap"], 316013260.8e4)
        self.assertEqual(sources.parse_sina_list("null"), [])

    def test_codes_round_trip(self):
        self.assertEqual(sources.code_of("sz300308"), "300308.SZ")
        self.assertEqual(sources.tencent_symbol("300308.SZ"), "sz300308")

    def test_the_market_clock_gives_the_trading_day_and_whether_it_is_over(self):
        self.assertEqual(sources.parse_clock(CLOCK), ("2026-10-30", True))
        self.assertEqual(sources.parse_clock(CLOCK.replace("150000", "113000")), ("2026-10-30", False))

    def test_eastmoney_rows_and_an_empty_answer(self):
        row = sources.financial_row(sources.parse_eastmoney(FIN)[0], "t")
        self.assertEqual((row["period"], row["notice_date"], row["roe"]), ("2026-09-30", "2026-10-30", 44.3))
        self.assertEqual(sources.parse_eastmoney(json.dumps({"result": None, "success": False})), [])
        self.assertEqual(sources.profile_row(sources.parse_eastmoney(PROFILE)[0], "t")["listed"], "2012-04-10")

    def test_the_in_filter(self):
        self.assertEqual(sources.in_filter("SECUCODE", ["a", "b"]), '(SECUCODE in ("a","b"))')

    def test_kline_rows_are_closes(self):
        rows = sources.parse_tencent_kline(KLINE, "300308.SZ", "t")
        self.assertEqual([(r["date"], r["close"]) for r in rows], [("2026-10-29", 582.05), ("2026-10-30", 553.0)])


class FetcherTests(unittest.TestCase):
    class Response:
        def __init__(self, body):
            self.body = body

        def read(self):
            return self.body.encode()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fetcher(self, opener, **kwargs):
        self.slept = []
        self.now = [0.0]
        return Fetcher(
            opener=opener,
            sleep=lambda s: (self.slept.append(s), self.now.__setitem__(0, self.now[0] + s)),
            clock=lambda: self.now[0],
            **kwargs,
        )

    def test_requests_are_spaced(self):
        fetcher = self.fetcher(lambda *a, **k: self.Response("ok"), min_interval=2.0)
        fetcher.get("http://x/1")
        fetcher.get("http://x/2")
        self.assertEqual(self.slept, [2.0])

    def test_a_refusal_status_stops_all_fetching_for_a_while(self):
        def refuse(*a, **k):
            raise urllib.error.HTTPError("http://x", 403, "no", {}, None)

        fetcher = self.fetcher(refuse, min_interval=0, block_seconds=100)
        with self.assertRaises(Blocked):
            fetcher.get("http://x/1")
        self.assertGreater(fetcher.blocked_for(), 0)
        with self.assertRaises(Blocked):  # no request is made while stopped
            fetcher.get("http://x/2")
        self.assertEqual(fetcher.requests, 1)
        self.now[0] += 101
        self.assertEqual(fetcher.blocked_for(), 0)

    def test_a_refusal_in_the_body_counts(self):
        fetcher = self.fetcher(lambda *a, **k: self.Response("登录失败 黑名单用户"), min_interval=0)
        with self.assertRaises(Blocked):
            fetcher.get("http://x")

    def test_network_errors_are_retried_then_reported(self):
        calls = []

        def flaky(*a, **k):
            calls.append(1)
            raise urllib.error.URLError("down")

        fetcher = self.fetcher(flaky, min_interval=0)
        with self.assertRaises(SourceError):
            fetcher.get("http://x")
        self.assertEqual(len(calls), 3)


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


class ServiceTests(unittest.TestCase):
    def test_a_refresh_fills_the_cache_and_reads_come_back_as_of(self):
        service = Service(Store(":memory:"), Canned())
        service.job = {"state": "running", "steps": {}}
        job = service.run_steps(top_n=2, financial_names=2, history_days=5)
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(job["steps"]["universe"], {"quote_date": "2026-10-30", "final": True, "names": 2})
        u = service.store.universe(None, 5, ["计算机、通信和其他电子设备制造业"])
        self.assertEqual([r["code"] for r in u["rows"]], ["300308.SZ"])
        fin = service.store.financials(["300308.SZ"], "2026-10-29", 4)["300308.SZ"]
        self.assertEqual([r["period"] for r in fin], ["2026-06-30"])
        self.assertTrue(all(r["pe"] for r in u["rows"]))  # the candle backfill kept PE

    def test_a_refusal_stops_the_refresh_keeps_what_was_stored_and_says_so(self):
        class Refusing(Canned):
            def get(self, url, **kw):
                if "ORG_BASICINFO" in url:
                    raise Blocked("HTTP 403")
                return super().get(url, **kw)

        service = Service(Store(":memory:"), Refusing())
        service.job = {"state": "running", "steps": {}}
        job = service.run_steps(top_n=2, financial_names=2, history_days=0)
        self.assertEqual(
            (job["state"], "universe" in job["steps"], "profiles" in job["steps"]), ("blocked", True, False)
        )
        self.assertEqual(service.store.status()["counts"]["quotes"], 2)
        self.assertFalse(service.store.status()["recent_refreshes"][0]["ok"])

    def test_one_item_the_source_cannot_answer_does_not_fail_the_refresh(self):
        class OneBad(Canned):
            def get(self, url, **kw):
                if "fqkline" in url and "sz300308" in url:
                    raise SourceError("HTTP Error 501: Not Implemented")
                return super().get(url, **kw)

        service = Service(Store(":memory:"), OneBad())
        service.job = {"state": "running", "steps": {}}
        job = service.run_steps(top_n=2, financial_names=2, history_days=5)
        self.assertEqual((job["state"], job["partial"]), ("done", ["history"]))
        self.assertEqual(job["steps"]["history"]["failed"][0]["item"], "300308.SZ")
        self.assertEqual(job["steps"]["universe"]["names"], 2)  # the rest completed
        self.assertFalse(service.store.status()["recent_refreshes"][0]["ok"])  # and the log says it was partial

    def test_a_failed_batch_of_profiles_is_reported_and_the_refresh_goes_on(self):
        class BadProfiles(Canned):
            def get(self, url, **kw):
                if "ORG_BASICINFO" in url:
                    raise SourceError("HTTP Error 500")
                return super().get(url, **kw)

        service = Service(Store(":memory:"), BadProfiles())
        service.job = {"state": "running", "steps": {}}
        job = service.run_steps(top_n=2, financial_names=2, history_days=0)
        self.assertEqual((job["state"], job["partial"]), ("done", ["profiles"]))
        self.assertIn("financials", job["steps"])

    def test_only_one_refresh_runs_at_a_time(self):
        gate = threading.Event()

        class Slow(Canned):
            def get(self, url, **kw):
                gate.wait(5)
                return super().get(url, **kw)

        service = Service(Store(":memory:"), Slow())
        first = service.start(top_n=2, financial_names=2)
        second = service.start(top_n=2, financial_names=2)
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
        server.service = Service(Store(Path(self.tmp.name) / "s.db"), Canned())
        self.addCleanup(setattr, server, "service", None)

    def test_inputs_are_validated(self):
        for call in (
            lambda: server.universe(top_x=0),
            lambda: server.universe(as_of="10/30"),
            lambda: server.universe(industries="x"),
            lambda: server.quotes(["300308"]),
            lambda: server.quotes([]),
            lambda: server.financials(["300308.SZ"], periods=99),
            lambda: server.refresh(top_n=-1),
        ):
            with self.assertRaises(common.ToolError):
                asyncio.run(call())

    def test_the_tools_read_the_cache_after_a_refresh(self):
        asyncio.run(server.refresh(top_n=2, financial_names=2))
        for _ in range(100):
            if server.service.job["state"] != "running":
                break
            threading.Event().wait(0.05)
        status = asyncio.run(server.status())
        self.assertEqual(status["job"]["state"], "done")
        self.assertEqual(status["counts"]["quotes"], 2)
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

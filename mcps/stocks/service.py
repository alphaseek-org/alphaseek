"""Filling and reading the cache: refresh from the outside sources through one Fetcher, read as of a date.

A refresh runs one at a time, in the background, and reports its progress. It lists the largest A-shares by market cap
(Sina), fetches the profile (industry) and the latest financial periods (Eastmoney) of the top names, and can backfill
daily closes (Tencent). Every step stops at once if a source refuses us (Fetcher raises Blocked), keeps what it already
stored, and says so in `status`.
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from typing import Any, Callable

import common
import sources
from sources import Blocked, Fetcher, SourceError
from store import Store

PROFILE_FRESH_DAYS = 30
SINA_PAGE = 80


def chunks(items: list, size: int) -> list[list]:
    return [items[i : i + size] for i in range(0, len(items), size)]


class Service:
    def __init__(self, store: Store, fetcher: Fetcher, *, clock: Callable[[], datetime] = common.now_china):
        self.store, self.fetcher, self._clock = store, fetcher, clock
        self._job_lock = threading.Lock()
        self.job: dict[str, Any] = {"state": "idle"}

    # ---- refresh steps: each returns what it did and raises Blocked/SourceError to stop ----

    def market_day(self) -> tuple[str, bool]:
        return sources.parse_clock(self.fetcher.get("http://qt.gtimg.cn/q=sh000001", encoding="gbk"))

    def refresh_universe(self, top_n: int) -> dict[str, Any]:
        """The top_n A-shares by market cap, with price, PE, PB, market cap and traded value, on the trading day."""
        day, final = self.market_day()
        at, rows = common.utc_stamp(), []
        for page in range(1, (top_n + SINA_PAGE - 1) // SINA_PAGE + 1):
            text = self.fetcher.get(
                sources.sina_list_url(page, SINA_PAGE), referer="https://finance.sina.com.cn", encoding="gbk"
            )
            got = sources.parse_sina_list(text)
            rows += got
            if len(got) < SINA_PAGE:
                break
            self._progress(f"universe page {page}")
        rows = rows[:top_n]
        self.store.upsert_securities([{**r, "updated": at} for r in rows])
        self.store.upsert_quotes(
            [{**r, "date": day, "final": int(final), "source": "sina", "fetched_at": at} for r in rows]
        )
        return {"quote_date": day, "final": final, "names": len(rows)}

    def _try(self, failed: list, what: Any, url: str, **kw: Any) -> str | None:
        """Fetch one item; a source error is recorded and skipped, a refusal (Blocked) ends the refresh."""
        try:
            return self.fetcher.get(url, **kw)
        except Blocked:
            raise
        except SourceError as error:
            failed.append({"item": what, "error": common.redact(str(error))[:160]})
            return None

    def refresh_profiles(self, codes: list[str]) -> dict[str, Any]:
        """Industry and listing date of the codes with no profile or an old one."""
        at = common.utc_stamp()
        old = (datetime.fromisoformat(at.rstrip("Z")) - timedelta(days=PROFILE_FRESH_DAYS)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        todo = self.store.codes_without_profile(codes, old)
        done, failed = 0, []
        for batch in chunks(todo, 40):
            url = sources.eastmoney_url(
                "RPT_F10_ORG_BASICINFO",
                "SECUCODE,SECURITY_NAME_ABBR,CSRC_INDUSTRY_NAME,SWINDUSTRY_NAME2,LISTING_DATE",
                sources.in_filter("SECUCODE", batch),
                len(batch),
            )
            if (text := self._try(failed, batch, url)) is not None:
                done += self.store.set_profiles([sources.profile_row(r, at) for r in sources.parse_eastmoney(text)])
                self._progress(f"profiles {done}/{len(todo)}")
        return {"requested": len(todo), "stored": done, **({"failed": failed} if failed else {})}

    def refresh_financials(self, codes: list[str], periods: int = 6) -> dict[str, Any]:
        """The latest reporting periods of the codes, each with its announcement date."""
        at, done, failed = common.utc_stamp(), 0, []
        columns = "SECUCODE,REPORT_DATE,NOTICE_DATE,TOTALOPERATEREVE,PARENTNETPROFIT,ROEJQ,XSMLL,XSJLL,TOTALOPERATEREVETZ,PARENTNETPROFITTZ,ZCFZL"
        for batch in chunks(codes, 20):
            url = sources.eastmoney_url(
                "RPT_F10_FINANCE_MAINFINADATA",
                columns,
                sources.in_filter("SECUCODE", batch),
                len(batch) * periods,
                "REPORT_DATE",
            )
            if (text := self._try(failed, batch, url)) is not None:
                done += self.store.upsert_financials(
                    [sources.financial_row(r, at) for r in sources.parse_eastmoney(text)]
                )
                self._progress(f"financials {done}")
        return {"codes": len(codes), "rows": done, **({"failed": failed} if failed else {})}

    def refresh_history(self, codes: list[str], days: int) -> dict[str, Any]:
        """Daily closes for the codes, so a past `as_of` can be answered. Today's candle is final only after the close."""
        day, final = self.market_day()
        at, done, failed = common.utc_stamp(), 0, []
        for i, code in enumerate(codes, 1):
            # one code the source cannot answer for (it did answer HTTP 501 for one) does not end the backfill
            if (text := self._try(failed, code, sources.tencent_kline_url(code, days))) is not None:
                rows = sources.parse_tencent_kline(text, code, at)
                for r in rows:
                    if r["date"] == day and not final:
                        r["final"] = 0
                done += self.store.upsert_quotes(rows)
            if i % 20 == 0:
                self._progress(f"history {i}/{len(codes)}")
        return {"codes": len(codes), "rows": done, **({"failed": failed} if failed else {})}

    # ---- the whole refresh, as a background job ----

    def _progress(self, text: str) -> None:
        self.job["progress"] = text

    def start(self, top_n: int = 500, financial_names: int = 300, history_days: int = 0) -> dict[str, Any]:
        """Start a refresh in the background unless one is running; returns the job state."""
        if not self._job_lock.acquire(blocking=False):
            return {**self.job, "started": False}
        self.job = {"state": "running", "started_at": common.utc_stamp(), "top_n": top_n, "steps": {}}
        threading.Thread(target=self._run, args=(top_n, financial_names, history_days), daemon=True).start()
        return {**self.job, "started": True}

    def _run(self, top_n: int, financial_names: int, history_days: int) -> None:
        try:
            self.run_steps(top_n, financial_names, history_days)
        finally:
            self._job_lock.release()

    def run_steps(self, top_n: int, financial_names: int, history_days: int) -> dict[str, Any]:
        steps = self.job.setdefault("steps", {})
        try:
            steps["universe"] = self.refresh_universe(top_n)
            top = [r["code"] for r in self.store.universe(None, financial_names, None)["rows"]]
            steps["profiles"] = self.refresh_profiles(top)
            steps["financials"] = self.refresh_financials(top)
            if history_days:
                steps["history"] = self.refresh_history(top, history_days)
            partial = [name for name, step in steps.items() if step.get("failed")]
            self.job.update(state="done", finished_at=common.utc_stamp(), **({"partial": partial} if partial else {}))
            self.store.log(
                common.utc_stamp(), "refresh", not partial, {"partial": partial, "steps": steps} if partial else steps
            )
        except Blocked as error:
            self.job.update(state="blocked", error=str(error), finished_at=common.utc_stamp())
            self.store.log(common.utc_stamp(), "refresh", False, {"blocked": str(error), "steps": steps})
        except SourceError as error:
            self.job.update(state="failed", error=common.redact(str(error)), finished_at=common.utc_stamp())
            self.store.log(common.utc_stamp(), "refresh", False, {"error": str(error), "steps": steps})
        return self.job

    # ---- reads ----

    def status(self) -> dict[str, Any]:
        return {
            **self.store.status(),
            "job": self.job,
            "blocked_for_seconds": int(self.fetcher.blocked_for()),
            "requests_made": self.fetcher.requests,
        }

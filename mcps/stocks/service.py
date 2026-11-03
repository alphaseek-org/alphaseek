"""Filling and reading the cache: refresh from AKShare once a day, read as of a date.

A refresh runs one at a time, in the background, and reports its progress. It downloads the whole market (the spot table:
price, PE, PB, market cap, traded value), the results and balance sheet of the last reporting periods (every company at
once, with industry and announcement date), and, for the largest names that lack them, the valuation history of the last months,
so a past `as_of` can be answered. The cache keeps the last 12 months: older rows and downloads are removed. Once the day's session is over and the cache holds that final day, a
refresh is skipped unless it is forced: the market is fetched once a day, and a research run only ever reads the cache.
Every step stops at once if the source refuses us (AkSource raises Blocked), keeps what it already stored, and says so in
`status`.
"""

from __future__ import annotations

import threading
from datetime import date, datetime
from typing import Any, Callable

import akshare_source as ak
import common
from akshare_source import AkSource, Blocked, SourceError
from store import Store

LATEST_PERIODS_REFETCHED = 2  # the newest reporting periods change as companies announce; older ones are kept as stored
COVERED = 0.9  # a name with this share of the window's days in the cache needs no history download


def brief(steps: dict[str, Any]) -> dict[str, Any]:
    """The steps for the log, with a failed list shortened to its count so the entry stays small and readable as JSON."""
    return {
        name: {k: v for k, v in step.items() if k != "failed"}
        | ({"failed": len(step["failed"])} if step.get("failed") else {})
        for name, step in steps.items()
    }


def window_of(calendar: list[str], day: str, months: int) -> list[str]:
    """The trading days in the last `months` months up to and including `day`, oldest first."""
    since = ak.months_ago(date.fromisoformat(day), months).isoformat()
    return sorted(d for d in calendar if since < d <= day)


class Service:
    def __init__(self, store: Store, source: AkSource, *, clock: Callable[[], datetime] = common.now_china):
        self.store, self.source, self._clock = store, source, clock
        self._job_lock = threading.Lock()
        self._calendar: list[str] = []
        self.job: dict[str, Any] = {"state": "idle"}

    # ---- refresh steps: each returns what it did and raises Blocked/SourceError to stop ----

    def calendar(self) -> list[str]:
        if not self._calendar:
            self._calendar = self.source.trade_calendar()
        return self._calendar

    def market_day(self) -> tuple[str, bool]:
        return ak.market_day(self.calendar(), self._clock())

    def refresh_universe(self) -> dict[str, Any]:
        """Every SSE and SZSE A-share with price, PE, PB, market cap and traded value, on the latest trading day."""
        day, final = self.market_day()
        at = common.utc_stamp()
        rows = self.source.spot()
        self.source.save(rows, day, "spot")
        securities, quotes = ak.parse_spot(rows, day, final, at)
        if not quotes:
            raise SourceError("the spot table has no A-share rows")
        self.store.upsert_securities(securities)
        self.store.upsert_quotes(quotes)
        return {"quote_date": day, "final": final, "names": len(quotes)}

    def refresh_financials(self, months: int) -> dict[str, Any]:
        """The reporting periods of the last `months` months for every company, each with its announcement date, and the
        industry of each name."""
        at, today = common.utc_stamp(), self._clock().date()
        ends = ak.quarter_ends(today, months)
        stored, industries, failed = 0, [], []
        for i, end in enumerate(ends):
            stamp = f"{end[:4]}-{end[4:6]}-{end[6:8]}"
            if i >= LATEST_PERIODS_REFETCHED and self.store.period_rows(stamp):
                continue
            self._progress(f"financials {end}")
            try:
                report = self.source.report(end)
                balance = self.source.balance(end)
            except Blocked:
                raise
            except SourceError as error:
                failed.append({"item": end, "error": common.redact(str(error))[:160]})
                continue
            self.source.save(report, end, "results")
            self.source.save(balance, end, "balance")
            rows, found = ak.parse_financials(report, balance, end, at)
            stored += self.store.upsert_financials(rows)
            industries = industries or found
        if industries:
            self.store.set_profiles(industries)
        return {
            "periods": len(ends),
            "rows": stored,
            "with_industry": len(industries),
            **({"failed": failed} if failed else {}),
        }

    def refresh_history(self, names: int, months: int) -> dict[str, Any]:
        """Valuation history (close, PE, PB, market cap) of the largest names that lack the last `months` months."""
        day, _ = self.market_day()
        window = window_of(self.calendar(), day, months)
        if not window:
            return {"codes": 0, "rows": 0}
        top = [r["code"] for r in self.store.universe(None, names, None)["rows"]]
        today = self._clock().strftime("%Y-%m-%d")
        todo = self.store.history_needed(top, window[0], len(window), COVERED, today)
        at, done, failed = common.utc_stamp(), 0, []
        for i, code in enumerate(todo, 1):
            try:
                rows = self.source.value(code)
            except Blocked:
                raise
            except SourceError as error:  # one name the source cannot answer for does not end the backfill
                failed.append({"item": code, "error": common.redact(str(error))[:160]})
                continue
            self.source.save(rows, "value", code)
            done += self.store.upsert_quotes(ak.parse_value(rows, code, at, window[0], before=day))
            self.store.set_history(code, window[0], at)
            if i % 10 == 0:
                self._progress(f"history {i}/{len(todo)}")
        return {
            "codes": len(todo),
            "rows": done,
            "window": [window[0], window[-1]],
            **({"failed": failed} if failed else {}),
        }

    def prune(self, months: int) -> dict[str, Any]:
        """Keep a window of `months` months: older quotes, financial periods and dated downloads are removed."""
        day, _ = self.market_day()
        since = ak.months_ago(date.fromisoformat(day), months)
        ends = ak.quarter_ends(self._clock().date(), months)
        oldest = min(ends) if ends else since.strftime("%Y%m%d")
        removed = self.store.prune(since.isoformat(), f"{oldest[:4]}-{oldest[4:6]}-{oldest[6:8]}")
        return {**removed, "raw_folders": self.source.prune_raw(since)}

    # ---- the whole refresh, as a background job ----

    def _progress(self, text: str) -> None:
        self.job["progress"] = text

    def done_for_today(self) -> str | None:
        """The trading day a successful refresh already stored in final form, when it is still the latest one."""
        try:
            day, final = self.market_day()
        except SourceError:
            return None
        last = self.store.last_refresh()
        if final and last and last["ok"] and (last["detail"].get("universe") or {}).get("quote_date") == day:
            if (last["detail"].get("universe") or {}).get("final"):
                return day
        return None

    def start(
        self, top_n: int = 500, months: int = 12, history_names: int = 300, force: bool = False
    ) -> dict[str, Any]:
        """Start a refresh in the background unless one is running or today's is already stored; returns the job state."""
        if not self._job_lock.acquire(blocking=False):
            return {**self.job, "started": False}
        if not force and (day := self.done_for_today()):
            self._job_lock.release()
            return {**self.job, "started": False, "skipped": f"the cache already holds the final quotes of {day}"}
        self.job = {"state": "running", "started_at": common.utc_stamp(), "top_n": top_n, "steps": {}}
        threading.Thread(target=self._run, args=(top_n, months, history_names), daemon=True).start()
        return {**self.job, "started": True}

    def _run(self, top_n: int, months: int, history_names: int) -> None:
        try:
            self.run_steps(top_n, months, history_names)
        finally:
            self._job_lock.release()

    def run_steps(self, top_n: int, months: int, history_names: int) -> dict[str, Any]:
        steps = self.job.setdefault("steps", {})
        try:
            steps["universe"] = self.refresh_universe()
            steps["financials"] = self.refresh_financials(months)
            if months and history_names:
                steps["history"] = self.refresh_history(min(history_names, top_n), months)
            steps["prune"] = self.prune(months)
            partial = [name for name, step in steps.items() if step.get("failed")]
            self.job.update(state="done", finished_at=common.utc_stamp(), **({"partial": partial} if partial else {}))
            self.store.log(common.utc_stamp(), "refresh", not partial, brief(steps))
        except Blocked as error:
            self.job.update(state="blocked", error=str(error), finished_at=common.utc_stamp())
            self.store.log(common.utc_stamp(), "refresh", False, {"blocked": str(error), "steps": brief(steps)})
        except SourceError as error:
            self.job.update(state="failed", error=common.redact(str(error)), finished_at=common.utc_stamp())
            self.store.log(common.utc_stamp(), "refresh", False, {"error": str(error), "steps": brief(steps)})
        return self.job

    # ---- reads ----

    def status(self) -> dict[str, Any]:
        return {
            **self.store.status(),
            "job": self.job,
            "blocked_for_seconds": int(self.source.blocked_for()),
            "requests_made": self.source.requests,
        }

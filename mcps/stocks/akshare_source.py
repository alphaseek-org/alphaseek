"""AKShare as the stocks cache's only source: whole-market downloads, normalised to the store's rows.

AKShare reads public pages (Eastmoney, Sina), so a refusal is still possible: it stops all fetching for a while, as before.
The calls are few and large: one spot table of every A-share, one results table and one balance-sheet table per reporting
period (every company at once), and one valuation history per name. Each download is also written as CSV under
`raw_dir/<date>/`, so the cache can be rebuilt without the network and a person can read what was downloaded.

The parsers work on lists of dicts (what `DataFrame.to_dict("records")` gives), so they and the tests need no pandas.
"""

from __future__ import annotations

import csv
import re
import threading
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable

import common

BLOCK_SECONDS = 1800
RETRIES = 2  # a dropped connection is asked again this many times (after RETRY_WAIT seconds) before it is an error
RETRY_WAIT = 3.0
TRANSIENT = re.compile(
    r"(?i)chunked|connection|timeout|timed out|ended prematurely|incomplete|reset by peer|temporarily"
)
REFUSED = re.compile(r"(?i)\b(403|418|429|456)\b|blacklist|too frequent|rate.?limit|forbidden")
CODE = re.compile(r"^(\d{6})$")


class SourceError(Exception):
    pass


class Blocked(SourceError):
    """The source refused us; fetching stops for a while."""


def market_of(number: str) -> str | None:
    """`SH` for 6xxxxx, `SZ` for 0xxxxx and 3xxxxx; the Beijing and B-share ranges are not in the universe."""
    if number.startswith("6"):
        return "SH"
    if number.startswith(("0", "3")):
        return "SZ"
    return None


def code_of(number: Any) -> str | None:
    """`300308` to `300308.SZ`; None for a number that is not an SSE or SZSE A-share."""
    text = str(number).strip().zfill(6)
    if not CODE.match(text) or (market := market_of(text)) is None:
        return None
    return f"{text}.{market}"


def num(value: Any) -> float | None:
    try:
        result = float(value) if value not in (None, "", "-") else None
    except (TypeError, ValueError):
        return None
    return None if result is None or result != result else result  # NaN is not a number here


def months_ago(today: date, months: int) -> date:
    """The date `months` calendar months before today (the day clipped to the month's length)."""
    index = today.year * 12 + today.month - 1 - months
    year, month = divmod(index, 12)
    month += 1
    for day in (today.day, 30, 29, 28):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    return date(year, month, 28)


def quarter_ends(today: date, months: int) -> list[str]:
    """The quarter ends (`20260930`) after the date `months` months ago and before today, newest first."""
    since, out = months_ago(today, months), []
    for year in range(today.year, since.year - 1, -1):
        for month, day in ((12, 31), (9, 30), (6, 30), (3, 31)):
            end = date(year, month, day)
            if since < end < today:
                out.append(end.strftime("%Y%m%d"))
    return out


def parse_spot(rows: list[dict[str, Any]], day: str, final: bool, at: str) -> tuple[list[dict], list[dict]]:
    """Securities and the quote rows of the day: price, PE (dynamic), PB, market cap (CNY), traded value (CNY), turnover."""
    securities, quotes = [], []
    for r in rows:
        code = code_of(r.get("代码"))
        if code is None:
            continue
        securities.append({"code": code, "name": r.get("名称"), "market": code[-2:], "updated": at})
        quotes.append(
            {
                "code": code,
                "date": day,
                "close": num(r.get("最新价")),
                "pe": num(r.get("市盈率-动态")),
                "pb": num(r.get("市净率")),
                "mktcap": num(r.get("总市值")),
                "amount": num(r.get("成交额")),
                "turnover": num(r.get("换手率")),
                "final": int(final),
                "source": "akshare",
                "fetched_at": at,
            }
        )
    return securities, quotes


def day_of(value: Any) -> str | None:
    text = str(value or "").strip()[:10]
    return text if re.match(r"^\d{4}-\d{2}-\d{2}$", text) else None


def parse_financials(
    report: list[dict[str, Any]], balance: list[dict[str, Any]], period: str, at: str
) -> tuple[list[dict], list[dict]]:
    """Financial rows of one reporting period from the results table and the balance sheet, and each name's industry.

    Net margin is net profit over revenue (the table has none). The announcement date is the results table's latest one.
    """
    liability = {code_of(r.get("股票代码")): num(r.get("资产负债率")) for r in balance}
    rows, industries = [], []
    stamp = f"{period[:4]}-{period[4:6]}-{period[6:8]}"
    for r in report:
        code = code_of(r.get("股票代码"))
        if code is None:
            continue
        revenue, profit = num(r.get("营业总收入-营业总收入")), num(r.get("净利润-净利润"))
        rows.append(
            {
                "code": code,
                "period": stamp,
                "notice_date": day_of(r.get("最新公告日期")),
                "revenue": revenue,
                "net_profit": profit,
                "roe": num(r.get("净资产收益率")),
                "gross_margin": num(r.get("销售毛利率")),
                "net_margin": round(profit / revenue * 100, 4) if revenue and profit is not None else None,
                "revenue_yoy": num(r.get("营业总收入-同比增长")),
                "net_profit_yoy": num(r.get("净利润-同比增长")),
                "liability_to_asset": liability.get(code),
                "source": "akshare",
                "fetched_at": at,
            }
        )
        if r.get("所处行业"):
            # one taxonomy, Shenwan level 2 (半导体, 通信设备, 银行Ⅱ), kept as both the industry and the SW industry
            industries.append(
                {
                    "code": code,
                    "name": r.get("股票简称"),
                    "industry": r["所处行业"],
                    "industry_sw": r["所处行业"],
                    "profile_at": at,
                }
            )
    return rows, industries


def parse_value(rows: list[dict[str, Any]], code: str, at: str, since: str, before: str | None = None) -> list[dict]:
    """Daily quote rows of one name from its valuation history, from `since` on and (when given) before `before`: close,
    PE (TTM), PB, market cap (CNY). The latest day is left to the spot table, which is the day's own snapshot."""
    out = []
    for r in rows:
        day = day_of(r.get("数据日期"))
        if day is None or day < since or (before is not None and day >= before):
            continue
        out.append(
            {
                "code": code,
                "date": day,
                "close": num(r.get("当日收盘价")),
                "pe": num(r.get("PE(TTM)")),
                "pb": num(r.get("市净率")),
                "mktcap": num(r.get("总市值")),
                "final": 1,
                "source": "akshare",
                "fetched_at": at,
            }
        )
    return out


def market_day(calendar: list[str], now: datetime) -> tuple[str, bool]:
    """The latest trading day not after today (China time), and whether its session is over (15:00 or later, or earlier)."""
    today = now.strftime("%Y-%m-%d")
    days = sorted(d for d in calendar if d <= today)
    if not days:
        raise SourceError("the trading calendar has no day up to today")
    day = days[-1]
    return day, day < today or now.strftime("%H%M") >= "1500"


class AkSource:
    """The AKShare calls behind one spacing and one refusal rule, each returning a list of dicts."""

    def __init__(
        self,
        raw_dir: Path | None = None,
        *,
        min_interval: float = 1.0,
        ak: Any = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.raw_dir, self.min_interval, self._ak = raw_dir, min_interval, ak
        self._clock, self._sleep = clock, sleep
        self._lock = threading.Lock()
        self._last = -1e9
        self._blocked_until = 0.0
        self.requests = 0

    def blocked_for(self) -> float:
        return max(0.0, self._blocked_until - self._clock())

    def _module(self) -> Any:
        if self._ak is None:
            import akshare

            self._ak = akshare
        return self._ak

    def _call(self, name: str, **kwargs: Any) -> list[dict[str, Any]]:
        with self._lock:
            if (left := self.blocked_for()) > 0:
                raise Blocked(f"fetching is stopped for {int(left)} more seconds after a refusal")
            wait = self._last + self.min_interval - self._clock()
            if wait > 0:
                self._sleep(wait)
            self._last = self._clock()
            self.requests += 1
        for attempt in range(RETRIES + 1):
            try:
                result = getattr(self._module(), name)(**kwargs)
                break
            except Exception as error:
                message = common.redact(f"{type(error).__name__}: {error}")[:200]
                if REFUSED.search(message):
                    self._blocked_until = self._clock() + BLOCK_SECONDS
                    raise Blocked(f"{name} was refused: {message}") from error
                if attempt < RETRIES and TRANSIENT.search(message):
                    self._sleep(RETRY_WAIT)
                    continue
                raise SourceError(f"{name} failed: {message}") from error
        return result.to_dict("records") if hasattr(result, "to_dict") else list(result or [])

    def save(self, rows: list[dict[str, Any]], day: str, name: str) -> None:
        """The download as CSV under raw_dir/<day>/<name>.csv; a failure to write never fails the refresh."""
        if self.raw_dir is None or not rows:
            return
        try:
            folder = self.raw_dir / day
            folder.mkdir(parents=True, exist_ok=True)
            with open(folder / f"{name}.csv", "w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
        except OSError:
            pass

    def prune_raw(self, before: date) -> int:
        """Remove the dated download folders (`2026-11-03`, `20260930`) older than `before`; the per-name history stays."""
        if self.raw_dir is None or not self.raw_dir.is_dir():
            return 0
        removed = 0
        for folder in self.raw_dir.iterdir():
            stamp = folder.name.replace("-", "")
            if folder.is_dir() and re.fullmatch(r"\d{8}", stamp) and stamp < before.strftime("%Y%m%d"):
                for file in folder.iterdir():
                    file.unlink(missing_ok=True)
                folder.rmdir()
                removed += 1
        return removed

    def trade_calendar(self) -> list[str]:
        rows = self._call("calendar_trade_date_hist_sina")
        return [d for r in rows if (d := day_of(r.get("trade_date")))]

    def spot(self) -> list[dict[str, Any]]:
        return self._call("stock_zh_a_spot_em")

    def report(self, period: str) -> list[dict[str, Any]]:
        return self._call("stock_yjbb_em", date=period)

    def balance(self, period: str) -> list[dict[str, Any]]:
        return self._call("stock_zcfz_em", date=period)

    def value(self, code: str) -> list[dict[str, Any]]:
        return self._call("stock_value_em", symbol=code.split(".")[0])

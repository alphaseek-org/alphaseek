"""The outside sources and one polite way to ask them: parsers, URLs, and a Fetcher that serializes, spaces and stops.

Sources, all read without an account: Sina's market list (every A-share with price, PE, PB, market cap, traded value),
Tencent (the market clock and daily candles), and Eastmoney's company-data API (profile with industry, and the main
financial indicators with the date each period was announced). Eastmoney's quote API (push2) is not used: it refuses
the cluster. Every request goes through one Fetcher, so one connection is open at a time and a refusal stops all fetching.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Callable
from urllib.parse import quote

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
BLOCK_MARKERS = ("黑名单", "访问过于频繁", "Access Denied", "Forbidden")
BLOCK_STATUS = (403, 418, 429, 456)
SINA_LIST = "http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"
EASTMONEY = "https://datacenter.eastmoney.com/securities/api/data/v1/get"


class SourceError(Exception):
    """A source could not be read now (network error, bad answer)."""


class Blocked(SourceError):
    """A source refused us; fetching stops until `blocked_until`."""


class Fetcher:
    def __init__(
        self,
        *,
        min_interval: float = 1.0,
        block_seconds: float = 1800.0,
        opener: Callable[..., Any] = urllib.request.urlopen,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.min_interval, self.block_seconds = min_interval, block_seconds
        self._open, self._sleep, self._clock = opener, sleep, clock
        self._lock = threading.Lock()
        self._last = -1e9
        self.blocked_until = 0.0
        self.requests = 0

    def blocked_for(self) -> float:
        return max(0.0, self.blocked_until - self._clock())

    def get(self, url: str, *, referer: str | None = None, encoding: str = "utf-8") -> str:
        with self._lock:  # one request at a time, spaced
            if self.blocked_for() > 0:
                raise Blocked(f"fetching is stopped for {int(self.blocked_for())} more seconds after a refusal")
            wait = self.min_interval - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)
            headers = {"User-Agent": USER_AGENT, **({"Referer": referer} if referer else {})}
            last_error: Exception | None = None
            for attempt in range(3):
                self._last = self._clock()
                self.requests += 1
                try:
                    with self._open(urllib.request.Request(url, headers=headers), timeout=30) as response:
                        body = response.read().decode(encoding, "replace")
                except urllib.error.HTTPError as error:
                    if error.code in BLOCK_STATUS:
                        self._block(f"HTTP {error.code} from {url.split('?')[0]}")
                    last_error = error
                except (urllib.error.URLError, TimeoutError, OSError) as error:
                    last_error = error
                else:
                    if any(m in body[:2000] for m in BLOCK_MARKERS):
                        self._block(f"a refusal in the answer of {url.split('?')[0]}")
                    return body
                self._sleep(2 * (attempt + 1))
            raise SourceError(f"{type(last_error).__name__}: {last_error} ({url.split('?')[0]})")

    def _block(self, why: str) -> None:
        self.blocked_until = self._clock() + self.block_seconds
        raise Blocked(why)


def code_of(symbol: str) -> str:
    """`sh601939` or `SH601939` to `601939.SH`."""
    symbol = symbol.strip().lower()
    return f"{symbol[2:]}.{symbol[:2].upper()}"


def tencent_symbol(code: str) -> str:
    """`300308.SZ` to `sz300308`."""
    number, market = code.split(".")
    return f"{market.lower()}{number}"


def sina_list_url(page: int, num: int = 80, sort: str = "mktcap", asc: int = 0, node: str = "hs_a") -> str:
    return f"{SINA_LIST}?page={page}&num={num}&sort={sort}&asc={asc}&node={node}&symbol=&_s_r_a=page"


def parse_sina_list(text: str) -> list[dict[str, Any]]:
    """Market-list rows as quote dicts. Sina's market cap is in units of 10,000 CNY; traded value is in CNY."""
    data = json.loads(text) if text.strip() not in ("", "null") else []
    rows = []
    for item in data:
        mktcap = item.get("mktcap")
        rows.append(
            {
                "code": code_of(item["symbol"]),
                "name": item.get("name"),
                "market": item["symbol"][:2].upper(),
                "close": _num(item.get("trade")),
                "pe": _num(item.get("per")),
                "pb": _num(item.get("pb")),
                "mktcap": mktcap * 1e4 if isinstance(mktcap, (int, float)) else None,
                "amount": _num(item.get("amount")),
                "turnover": _num(item.get("turnoverratio")),
            }
        )
    return rows


def parse_clock(text: str) -> tuple[str, bool]:
    """The trading date of the Shanghai index quote and whether the session is over (15:00 or later)."""
    fields = text.split('"')[1].split("~")
    stamp = fields[30]  # YYYYMMDDHHMMSS
    return f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}", stamp[8:14] >= "150000"


def eastmoney_url(report: str, columns: str, flt: str, page_size: int, sort: str | None = None) -> str:
    url = f"{EASTMONEY}?reportName={report}&columns={columns}&filter={quote(flt, safe='()=,')}&pageNumber=1&pageSize={page_size}"
    return url + (f"&sortColumns={sort}&sortTypes=-1" if sort else "")


def parse_eastmoney(text: str) -> list[dict[str, Any]]:
    result = json.loads(text).get("result")
    return list(result["data"]) if result and result.get("data") else []


def in_filter(field: str, codes: list[str]) -> str:
    return f"({field} in ({','.join(f'"{c}"' for c in codes)}))"


def profile_row(item: dict[str, Any], at: str) -> dict[str, Any]:
    return {
        "code": item["SECUCODE"],
        "name": item.get("SECURITY_NAME_ABBR"),
        "industry": item.get("CSRC_INDUSTRY_NAME"),
        "industry_sw": item.get("SWINDUSTRY_NAME2"),
        "listed": (item.get("LISTING_DATE") or "")[:10] or None,
        "profile_at": at,
    }


def financial_row(item: dict[str, Any], at: str) -> dict[str, Any]:
    return {
        "code": item["SECUCODE"],
        "period": item["REPORT_DATE"][:10],
        "notice_date": (item.get("NOTICE_DATE") or "")[:10] or None,
        "revenue": item.get("TOTALOPERATEREVE"),
        "net_profit": item.get("PARENTNETPROFIT"),
        "roe": item.get("ROEJQ"),
        "gross_margin": item.get("XSMLL"),
        "net_margin": item.get("XSJLL"),
        "revenue_yoy": item.get("TOTALOPERATEREVETZ"),
        "net_profit_yoy": item.get("PARENTNETPROFITTZ"),
        "liability_to_asset": item.get("ZCFZL"),
        "source": "eastmoney",
        "fetched_at": at,
    }


def tencent_kline_url(code: str, days: int) -> str:
    return f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={tencent_symbol(code)},day,,,{days},qfq"


def parse_tencent_kline(text: str, code: str, at: str) -> list[dict[str, Any]]:
    """Daily closes as quote rows (no PE, PB or market cap): [date, open, close, high, low, volume, ...]."""
    symbol = tencent_symbol(code)
    data = (json.loads(text).get("data") or {}).get(symbol) or {}
    days = data.get("qfqday") or data.get("day") or []
    return [
        {"code": code, "date": d[0], "close": _num(d[2]), "final": 1, "source": "tencent", "fetched_at": at}
        for d in days
        if len(d) >= 3
    ]


def _num(value: Any) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None

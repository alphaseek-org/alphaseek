"""AlphaSeek stocks MCP server: a cache of A-share market data in the cluster, over Streamable HTTP.

One server downloads the market with AKShare, once a day, and stores it in SQLite on its volume (with the raw downloads as
CSV next to it). The research runs read from this cache and never call the source themselves, so they cannot get the
cluster blocked, and every read is `as_of` a date: only what was known then. Every request needs
`Authorization: Bearer $ALPHASEEK_MCP_TOKEN`; /healthz is open.
"""

from __future__ import annotations

import asyncio
import hmac
import os
import re
import threading
import time
from datetime import datetime
from typing import Any

import common
from common import ToolError
import screen as screen_module
from service import Service
from akshare_source import AkSource
from store import Store

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CODE = re.compile(r"^\d{6}\.(SH|SZ|BJ)$")
MAX_CODES = 400

service: Service | None = None


def get_service() -> Service:
    global service
    if service is None:
        store = Store(common.state_dir() / "stocks" / "stocks.db")
        source = AkSource(
            common.state_dir() / "stocks" / "raw", min_interval=common.env_float("ALPHASEEK_STOCKS_MIN_INTERVAL", 1.0)
        )
        service = Service(store, source)
    return service


def check_date(as_of: Any) -> str | None:
    if as_of is None or as_of == "":
        return None
    if not isinstance(as_of, str) or not DATE.match(as_of):
        raise ToolError("as_of must be a date like 2026-10-30")
    return as_of


def check_codes(codes: Any) -> list[str]:
    if (
        not isinstance(codes, list)
        or not 1 <= len(codes) <= MAX_CODES
        or not all(isinstance(c, str) and CODE.match(c) for c in codes)
    ):
        raise ToolError(f"codes must be a list of 1-{MAX_CODES} codes like 300308.SZ")
    return codes


def check_max_price(max_price: Any) -> float | None:
    if max_price is None:
        return None
    if isinstance(max_price, bool) or not isinstance(max_price, (int, float)) or not 0 < max_price <= 100000:
        raise ToolError("max_price must be a number of CNY per share, above 0 and at most 100000")
    return float(max_price)


async def universe(
    top_x: int = 100, as_of: str | None = None, industries: list[str] | None = None, max_price: float | None = None
) -> dict[str, Any]:
    """The `top_x` largest A-shares by market cap in the cache, as of a date.

    Returns quote_date (the latest trading day with quotes on or before as_of), final (false when that day's session was
    still open when the quotes were read), and rows: code, name, market, industry, industry_sw, listed, close, pe, pb,
    mktcap (CNY), amount (CNY traded), turnover (percent). `industries` keeps names whose industry (Shenwan level 2, for
    example 半导体 or 通信设备) contains any of the given words. `max_price` (CNY per share) keeps names whose close on
    quote_date is at most that, before the `top_x` cut: use it to find what a small budget can buy. Reads only the
    cache; use `refresh` to update it.
    """
    if isinstance(top_x, bool) or not isinstance(top_x, int) or not 1 <= top_x <= 1000:
        raise ToolError("top_x must be an integer from 1 to 1000")
    if industries is not None and (
        not isinstance(industries, list) or not all(isinstance(i, str) and i for i in industries)
    ):
        raise ToolError("industries must be a list of words")
    return await asyncio.to_thread(
        get_service().store.universe, check_date(as_of), top_x, industries, check_max_price(max_price)
    )


async def quotes(codes: list[str], as_of: str | None = None) -> list[dict[str, Any]]:
    """The latest cached quote of each code on or before as_of: date, close, pe, pb, mktcap, amount, turnover, final.
    A code with no quote comes back with date null."""
    return await asyncio.to_thread(get_service().store.quotes, check_codes(codes), check_date(as_of))


async def financials(codes: list[str], as_of: str | None = None, periods: int = 4) -> dict[str, list[dict[str, Any]]]:
    """For each code, its latest `periods` reporting periods announced on or before as_of, newest first: period,
    notice_date (when it was announced), revenue and net_profit (CNY), roe, gross_margin, net_margin, revenue_yoy,
    net_profit_yoy and liability_to_asset (percent). Reads only the cache."""
    if isinstance(periods, bool) or not isinstance(periods, int) or not 1 <= periods <= 12:
        raise ToolError("periods must be an integer from 1 to 12")
    return await asyncio.to_thread(get_service().store.financials, check_codes(codes), check_date(as_of), periods)


async def screen(
    top_x: int = 100,
    list_size: int = 10,
    as_of: str | None = None,
    industries: list[str] | None = None,
    max_price: float | None = None,
) -> dict[str, Any]:
    """The stage-1 screen of the a-share intent on the cached data, deterministic. Takes the `top_x` largest A-shares
    (optionally only the given industries, and only those whose close is at most `max_price` CNY per share) as of a
    date, uses the latest financial period that at least 70% of them had
    announced by then, scores quality (ROE, net and gross margin, liability ratio), growth (net profit and revenue growth),
    valuation (P/E, P/B) and liquidity (traded value, turnover) as percentiles, with the fixed weights 40, 25, 20 and 15
    (financials ranked among themselves), and returns the top `2 x list_size` names with their component scores and metrics,
    the names left unscored and why, the vintage, quote_date, and a test of each weight moved by 5 points. Names
    with too few metrics are not scored."""
    if isinstance(top_x, bool) or not isinstance(top_x, int) or not 5 <= top_x <= 1000:
        raise ToolError("top_x must be an integer from 5 to 1000")
    if isinstance(list_size, bool) or not isinstance(list_size, int) or not 1 <= list_size <= 50:
        raise ToolError("list_size must be an integer from 1 to 50")
    if industries is not None and (
        not isinstance(industries, list) or not all(isinstance(i, str) and i for i in industries)
    ):
        raise ToolError("industries must be a list of words")
    return await asyncio.to_thread(
        screen_module.run_screen,
        get_service().store,
        check_date(as_of),
        top_x,
        list_size,
        industries,
        check_max_price(max_price),
    )


async def status() -> dict[str, Any]:
    """What the cache holds and how fresh it is: row counts, the latest quote days (and whether final), names with an
    industry, the latest announcement date, recent refreshes, the running refresh job, and whether fetching is stopped
    after a source refused us."""
    return await asyncio.to_thread(get_service().status)


async def refresh(top_n: int = 500, months: int = 12, history_names: int = 300, force: bool = False) -> dict[str, Any]:
    """Start a refresh of the cache in the background and return at once; follow it with `status`. It downloads every
    A-share's price, PE, PB and market cap for the latest trading day, the reporting periods of the last `months` months
    for every company (with industry and announcement date), and, for the `history_names` largest of the `top_n` names
    that lack them, `months` months of daily close, PE, PB and market cap; older rows are removed. Once the day's final
    quotes are stored a refresh is skipped (the market is fetched once a day) unless `force` is true. Only one refresh
    runs at a time."""
    for name, value, low, high in (
        ("top_n", top_n, 0, 1500),
        ("months", months, 1, 24),
        ("history_names", history_names, 0, 600),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise ToolError(f"{name} must be an integer from {low} to {high}")
    if not isinstance(force, bool):
        raise ToolError("force must be true or false")
    return await asyncio.to_thread(get_service().start, top_n, months, history_names, force)


TOOLS = (universe, quotes, financials, screen, status, refresh)


def start_daily_refresh(at: str, run=None, clock=common.now_china, sleep=time.sleep) -> threading.Thread:
    """Refresh once a weekday after `at` (HH:MM, Shanghai time), checking every minute."""
    hour, minute = (int(x) for x in at.split(":"))
    last: list[str] = [""]

    def tick() -> None:
        now: datetime = clock()
        today = now.strftime("%Y-%m-%d")
        if now.weekday() < 5 and (now.hour, now.minute) >= (hour, minute) and last[0] != today:
            last[0] = today
            (run or (lambda: get_service().start()))()

    def loop() -> None:
        while True:
            tick()
            sleep(60)

    thread = threading.Thread(target=loop, daemon=True)
    thread.tick = tick  # type: ignore[attr-defined]
    thread.start()
    return thread


class BearerAuth:
    """ASGI middleware: Bearer token on everything except /healthz."""

    def __init__(self, app: Any, token: str):
        self.app, self.token = app, token.strip().encode()

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        if scope["path"] == "/healthz":
            return await self._reply(send, 200, b"ok")
        supplied = dict(scope["headers"]).get(b"authorization", b"")
        if not (supplied.startswith(b"Bearer ") and hmac.compare_digest(supplied[7:], self.token)):
            return await self._reply(send, 401, b"unauthorized")
        await self.app(scope, receive, send)

    @staticmethod
    async def _reply(send: Any, status: int, body: bytes) -> None:
        await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"text/plain")]})
        await send({"type": "http.response.body", "body": body})


def build_app(token: str | None = None) -> Any:
    token = (token if token is not None else os.environ.get("ALPHASEEK_MCP_TOKEN") or "").strip()
    if not token:
        raise SystemExit("ALPHASEEK_MCP_TOKEN is required")
    from mcp.server.fastmcp import FastMCP
    from mcp.server.transport_security import TransportSecuritySettings

    # The default allow-list only admits localhost Host headers, which rejects the in-cluster Service name.
    # Every request must carry the bearer token and the NetworkPolicy limits who can connect.
    security = TransportSecuritySettings(enable_dns_rebinding_protection=False)
    server = FastMCP("alphaseek-stocks", stateless_http=True, json_response=True, transport_security=security)
    for tool in TOOLS:
        server.tool()(tool)
    return BearerAuth(server.streamable_http_app(), token)


def main() -> None:
    import uvicorn

    if refresh_at := os.environ.get("ALPHASEEK_STOCKS_REFRESH_AT", "").strip():
        start_daily_refresh(refresh_at)
    uvicorn.run(
        build_app(),
        host=os.environ.get("ALPHASEEK_MCP_HOST", "0.0.0.0"),
        port=int(os.environ.get("ALPHASEEK_MCP_PORT", "8080")),
        timeout_graceful_shutdown=30,
    )


if __name__ == "__main__":
    main()

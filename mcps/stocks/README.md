# stocks

MCP server that keeps a cache of A-share market data in the cluster, over Streamable HTTP. It is the only thing that fetches from the outside sources: one request at a time, spaced, and stopped at once if a source refuses it. The research runs read from the cache with `universe`, `quotes` and `financials`, so they never call the sources and cannot get the cluster blocked (`baostock` blocked our address after thousands of calls per run). Every read is as of a date: only what was known then.

| Tool | Does |
|---|---|
| `universe` | The `top_x` largest A-shares by market cap on the latest quoted day on or before `as_of`, with industry, price, PE, PB, market cap and traded value. Optional `industries` keeps names whose CSRC or SW industry contains any given word. Returns `quote_date` and `final` (false when that day's session was still open when read) |
| `screen` | The a-share stage-1 screen on the cache, deterministic: latest period that at least 70% of the universe announced by `as_of`, percentile scores with the fixed weights 40/25/20/15 (financials ranked among themselves), the top `2 x list_size` with their metrics, unscored names with the reason, and a 5-point sensitivity test |
| `quotes` | The latest cached quote of each code on or before `as_of` |
| `financials` | For each code, its latest reporting periods announced on or before `as_of`: revenue, net profit, ROE, margins, growth, liability ratio, with the announcement date |
| `status` | What the cache holds and how fresh it is, recent refreshes, the running refresh, and whether fetching is stopped after a refusal |
| `refresh` | Start a refresh in the background: list the top names, fetch industry and financials of the largest, optionally backfill daily closes |

## Sources and storage

- Sina's market list (all A-shares with price, PE, PB, market cap, traded value), Tencent (the market clock and daily candles) and Eastmoney's company-data API (profile with industry, and the main financial indicators with `NOTICE_DATE`). No account is needed. Eastmoney's quote API (`push2`) refuses the cluster and is not used.
- SQLite on the volume (`/data/stocks/stocks.db`): `securities`, `quotes`, `financials` and a small refresh log. A refresh merges into stored rows, so a backfilled candle never wipes PE or market cap.
- With `ALPHASEEK_STOCKS_REFRESH_AT` (chart `mcp.stocks.refreshAt`, default 16:20 Shanghai) the server refreshes once each weekday after that time.

## The screen

Quality is ROE, net margin, gross margin and the liability ratio (lower is better); growth is net profit growth and revenue growth; valuation is P/E and P/B (lower is better; a non-positive one is unavailable, never favourable); liquidity is traded value and turnover. A metric is a percentile of the universe, a component is the mean of its available metrics, a name needs components worth at least 70% of the weight, and ties break by average rank and then by code. The data has no operating-cash-flow ratio and no equity growth, so those are not scored.

## Limits to know

- Sina and Tencent give current quotes. The cache builds up one snapshot per day (the daily refresh), so `universe` for a past `as_of` works for days that were refreshed; for an earlier day it returns the nearest earlier snapshot and says so in `quote_date`. Check `quote_date` against the date you asked for.
- A source error on one item (a code Tencent cannot answer for, a batch Eastmoney fails) does not end the refresh: the item is recorded under `failed` in that step, the job finishes `done` with `partial` naming the steps, and the log marks it not ok. Only a refusal ends a refresh.
- A refresh stopped by a refusal keeps what it stored; `status` shows `blocked_for_seconds`. A refusal is a 403, 418, 429 or 456 status, or a body that says blacklisted or too frequent, and it stops all fetching for 30 minutes.
- Scraped data is for internal use. The server is reachable only from pods of its namespace.

## Settings

| Variable | Meaning |
|---|---|
| `ALPHASEEK_MCP_TOKEN` | Bearer token (required); `/healthz` is open |
| `ALPHASEEK_STATE_DIR` | Volume root (default `/data`) |
| `ALPHASEEK_STOCKS_MIN_INTERVAL` | Seconds between two requests to the outside sources (default 1) |
| `ALPHASEEK_STOCKS_REFRESH_AT` | `HH:MM` Shanghai time of the weekday refresh; empty for none |

## Tests

From this directory: `python -m unittest discover -s tests` (needs `mcp`, `httpx`, `starlette` and `uvicorn`).

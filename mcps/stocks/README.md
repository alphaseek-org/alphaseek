# stocks

MCP server that keeps a cache of A-share market data in the cluster, over Streamable HTTP. It is the only thing that downloads from the outside source, [AKShare](https://akshare.akfamily.xyz): the whole market once a day, spaced, and stopped at once if the source refuses it. The research runs read from the cache with `universe`, `quotes` and `financials`, so they never call the sources and cannot get the cluster blocked (`baostock` blocked our address after thousands of calls per run). Every read is as of a date: only what was known then.

| Tool | Does |
|---|---|
| `universe` | The `top_x` largest A-shares by market cap on the latest quoted day on or before `as_of`, with industry, price, PE, PB, market cap and traded value. Optional `industries` keeps names whose CSRC or SW industry contains any given word, and `max_price` (CNY per share) keeps names whose close is at most that, before the `top_x` cut (what a small budget can buy). Returns `quote_date` and `final` (false when that day's session was still open when read) |
| `screen` | The a-share stage-1 screen on the cache (`max_price` limits the universe to names a buyer can afford, as in `universe`), deterministic: latest period that at least 70% of the universe announced by `as_of`, percentile scores with the fixed weights 40/25/20/15 (financials ranked among themselves), the top `2 x list_size` with their metrics, unscored names with the reason, and a 5-point sensitivity test |
| `quotes` | The latest cached quote of each code on or before `as_of` |
| `financials` | For each code, its latest reporting periods announced on or before `as_of`: revenue, net profit, ROE, margins, growth, liability ratio, with the announcement date |
| `status` | What the cache holds and how fresh it is, recent refreshes, the running refresh, and whether fetching is stopped after a refusal |
| `refresh` | Start a refresh in the background: every A-share's price, PE, PB and market cap for the latest trading day, the reporting periods of the last `months` months (12 by default) of every company (with industry and announcement date), and `months` months of valuation history for the largest names that lack it; older rows are removed. Skipped once the day's final quotes are stored, unless `force` |

## Sources and storage

- AKShare, which reads Eastmoney and Sina pages. A refresh makes few, large calls: the spot table of every A-share (`stock_zh_a_spot_em`: price, dynamic PE, PB, market cap, traded value, turnover), the results table and the balance sheet of each reporting period of the last 12 months for every company at once (`stock_yjbb_em`, `stock_zcfz_em`: revenue, net profit, ROE, gross margin, liability ratio, industry, announcement date), the trading calendar, and one valuation history per name that lacks the recent days (`stock_value_em`: close, PE (TTM), PB, market cap). Industry is Shenwan level 2 (半导体, 通信设备, 银行Ⅱ).
- SQLite on the volume (`/data/stocks/stocks.db`): `securities`, `quotes`, `financials`, the history marks and a small refresh log. Each download is also written as CSV under `/data/stocks/raw/<date>/` (`spot.csv`, `results.csv`, `balance.csv` per period, `value/<code>.csv`), so the cache can be rebuilt without the network and a person can read what came in. A refresh merges into stored rows, and keeps only the last 12 months: older quotes, financial periods and dated downloads are removed at the end of each refresh. In Compose the volume is the local `./work`.
- With `ALPHASEEK_STOCKS_REFRESH_AT` (chart `mcp.stocks.refreshAt`, default 16:20 Shanghai) the server refreshes once each weekday after that time. A refresh is skipped when a successful one already stored the final quotes of the latest trading day, so the market is downloaded once a day (`refresh` with `force` overrides). The first refresh also downloads the valuation history of the largest names (about four seconds each); later days need no per-name download, since each daily snapshot adds its own row.

## The screen

Quality is ROE, net margin, gross margin and the liability ratio (lower is better); growth is net profit growth and revenue growth; valuation is P/E and P/B (lower is better; a non-positive one is unavailable, never favourable); liquidity is traded value and turnover. A metric is a percentile of the universe, a component is the mean of its available metrics, a name needs components worth at least 70% of the weight, and ties break by average rank and then by code. The data has no operating-cash-flow ratio and no equity growth, so those are not scored.

## Limits to know

- The spot table is the day's own snapshot (final after the close); a past day comes from the valuation history, which has close, PE (TTM), PB and market cap but no traded value or turnover. PE is the dynamic PE on a snapshot day and the TTM PE on a past day, so compare names within a day, not a name across the two kinds.
- A source error on one item (a name the history call cannot answer for, a period whose table fails) does not end the refresh: the item is recorded under `failed` in that step, the job finishes `done` with `partial` naming the steps, and the log marks it not ok.
- A refresh stopped by a refusal keeps what it stored; `status` shows `blocked_for_seconds`. A refusal is an error that names a 403, 418, 429 or 456 status or says blacklisted, forbidden, too frequent or rate limited, and it stops all fetching for 30 minutes.
- AKShare's data is scraped from public pages and is for internal use. The server is reachable only from pods of its namespace.

## Settings

| Variable | Meaning |
|---|---|
| `ALPHASEEK_MCP_TOKEN` | Bearer token (required); `/healthz` is open |
| `ALPHASEEK_STATE_DIR` | Volume root (default `/data`) |
| `ALPHASEEK_STOCKS_MIN_INTERVAL` | Seconds between two AKShare calls (default 1) |
| `ALPHASEEK_STOCKS_REFRESH_AT` | `HH:MM` Shanghai time of the weekday refresh; empty for none |

## Tests

From this directory: `python -m unittest discover -s tests` (needs `mcp`, `httpx`, `starlette` and `uvicorn`).

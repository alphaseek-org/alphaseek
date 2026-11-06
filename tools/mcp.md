# Tool: mcp

Tools from the AlphaSeek MCP servers, which the Helm chart deploys and points Hermes at. Hermes registers them as `mcp__<server>__<tool>`. Where a config lists them, they replace Hermes's built-in web search and page extraction; a config without sr1 keeps Hermes's own web tools instead (`tools.md` of the deployment says which).

| Tool | Server | Use it for |
|---|---|---|
| `mcp__sr1__search` | [sr1](../mcps/sr1/README.md) | Deep search: a model reasons, issues web searches, reads the results and answers a hard factual question. Arguments: `question`, optional `max_turns`. Returns `answer`, `sources` (the URLs read), `searches` and `reasoning` |
| `mcp__flmweb__search` | [flmweb](../mcps/flmweb/README.md) | Search the web (DuckDuckGo) and read the top hits in one call; `read=0` returns only titles, URLs and snippets |
| `mcp__flmweb__crawl` | [flmweb](../mcps/flmweb/README.md) | Read pages: fetches up to 20 URLs in parallel and returns each one's content as markdown, with title, headings and the final URL |
| `mcp__stocks__universe`, `mcp__stocks__screen`, `mcp__stocks__quotes`, `mcp__stocks__financials` | [stocks](../mcps/stocks/README.md) | A-share market data from the cluster's cache, as of a date: the largest names with industry, price, PE, PB and market cap; the deterministic stage-1 screen; quotes; financial periods with their announcement dates. Check `quote_date` against the date you asked for. `mcp__stocks__status` shows how fresh the cache is and whether fetching is stopped |
| `mcp__sr1__train`, `mcp__sr1__status`, `mcp__sr1__stop` | sr1 | Training of the search model; not for research runs |

## Rules

- Search with `mcp__sr1__search`, one focused question per call, and cite the `sources` it returns. To check a company, name it with its code and the date, and ask one thing (what drove its latest results; what could invalidate its position), not a general question A cold model takes minutes to load on a GPU; later calls take seconds
- Deep search is for one narrow factual question at a time. It is a small model: given a broad request ("summarize the indicators ... with dates and URLs") it answers from memory without searching and invents figures and links. An `answer` of `null`, `searches` of 0, empty `sources`, or a source it did not read is not evidence. For a known source (an official statistics page, a central bank release, a filing) read the page with `mcp__flmweb__crawl` or the skill's own script instead of asking the search
- Treat an `answer` as a lead: open the cited pages with `mcp__flmweb__crawl` before relying on a number or a date. A `crawl` result with `error` or a `status` other than 200 is a gap to report, not a fact
- Read A-share market data with the stocks tools, not by calling the sources yourself: the server is the only fetcher, so runs cannot get the cluster blocked. Do not call `mcp__stocks__refresh` from a research run; the server refreshes itself each weekday after the close
- Do not call `train` or `stop` from a research run
- If a server is unreachable, continue without it and report the gap

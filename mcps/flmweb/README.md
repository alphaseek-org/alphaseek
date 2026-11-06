# flmweb

MCP server for the web on Flame: two tools, `crawl` and `search`, over Streamable HTTP. It embeds [`flamepy.app`](https://github.com/xflops/flame) and stays up, so the server holds the Flame application and the crawler service session itself (the same pattern as [`sr1`](../sr1/README.md)). Based on Flame's `examples/crawler`, moved from `flamepy.serving` to `flamepy.app` with the `@service` decorator.

| Tool | Does |
|---|---|
| `search` | Searches DuckDuckGo with the `ddgs` package in the server process, then reads the top hits in parallel on Flame executors through the same crawler session |
| `crawl` | Fetches up to 20 URLs in parallel on Flame executors and returns each page's content as markdown, with a quick overview of it. Reads HTML, PDF, and plain text |

`crawl(urls, max_chars=30000)` returns one object per URL, in order:

| Field | Meaning |
|---|---|
| `url`, `final_url`, `status`, `content_type` | The request and where redirects ended up |
| `title`, `description` | The page's `<title>` and its own meta description (`og:` and `twitter:` descriptions too); empty when the page has none |
| `outline` | The page's headings (`h1`-`h4`, up to 60, without navigation headings like "Contents"), to find the part worth reading |
| `extraction`, `content`, `truncated`, `chars` | The markdown and which reader produced it: `trafilatura` (main content only: navigation, headers, footers and sidebars dropped) or `markitdown` |

`search(query, max_results=10, read=10, max_chars=30000)` returns `{query, results}`: one `{title, url, snippet}` per hit (at most `ALPHASEEK_SEARCH_MAX_RESULTS`, 10), and for the first `read` hits a `page` with the crawl result of that URL (or `{url, error}`). `read=0` returns only titles, URLs and snippets, to choose what to `crawl`. A failed search is `{query, error}`. The free engines are unofficial and rate limit, so a search tries ddgs's own rotation, then DuckDuckGo, Startpage, Yahoo and Mojeek one by one with a pause, until one answers; a failure names each engine and why. An answer is cached for 20 minutes (by query and result count), at most 3 searches run at once, and the server pod needs outbound network access to those engines. Search results are leads: the pages are fetched with the same safety checks as `crawl`.

A failed page is `{url, error}`; one failure never hides the others. `content` is cut at `max_chars` (at most 100000), and each result is also trimmed to fit Flame's 128 KB task output limit, with `truncated` set. Hermes names the tools `mcp_flmweb_crawl` and `mcp_flmweb_search`.

## How a page is fetched

`src/fetch.py` runs on the executor: it downloads (capped at 10 MB), reads the title, description and headings from the HTML, then reads HTML and XML with [trafilatura](https://github.com/adbar/trafilatura) (main content as markdown) and everything else it cannot read with [markitdown](https://github.com/microsoft/markitdown): PDF, Word, Excel, PowerPoint, CSV, JSON, plain text and markdown. A page trafilatura finds under 200 characters of article in (a sparse page, a small XML file) also goes to markitdown, with scripts, styles and forms removed first. The `Crawler` service is declared with `@service` (CPU executors, autoscaled with the pending calls, `ALPHASEEK_CRAWLER_WARMUP` up front).

## Safety

URLs come from a model, so the fetcher refuses anything that is not public http(s): the host must resolve only to public addresses (no loopback, private, link-local or cloud-metadata ranges), URLs with credentials are rejected, and redirects are followed by hand with every hop checked. One gap remains: the name is resolved again when the connection opens, so restrict the executors' network egress as well (a NetworkPolicy blocking internal ranges). The crawler does not read `robots.txt`; it identifies itself with a `User-Agent` and does not render JavaScript, so script-built pages come back thin.

## Layout

```
server.py   MCP app, bearer auth, the crawl and search tools
flame.py    the process-wide Flame application and the shared service session
websearch.py   the ddgs search (server side)
src/        executor side: crawler.py (@service class), fetch.py (safe fetch and conversion), runtime.py
tests/      no Flame cluster needed
```

`flamepy.app` packages the working directory, so the server runs with this directory as its cwd (`server.py` enforces it); the application name carries a hash of `src/` and `pyproject.toml`.

| Environment | Purpose |
|---|---|
| `ALPHASEEK_MCP_TOKEN` | Bearer token clients must send (secret, required) |
| `ALPHASEEK_CRAWL_MAX_URLS`, `ALPHASEEK_CRAWL_MAX_INFLIGHT`, `ALPHASEEK_CRAWL_TIMEOUT` | URLs per call (20), pages fetched at once across calls (32), seconds per page (120) |
| `ALPHASEEK_SEARCH_TIMEOUT`, `ALPHASEEK_SEARCH_MAX_RESULTS`, `ALPHASEEK_SEARCH_MAX_CONCURRENT` | Seconds for the search itself (90), most results and pages read per search (10), searches at once across calls (3) |
| `ALPHASEEK_CRAWLER_WARMUP`, `ALPHASEEK_CRAWLER_RESREQ` | Executors up front (1) and their resources (`cpu=1,mem=1g`) |
| `FLAME_ENDPOINT`, `FLAME_CACHE_ENDPOINT`, `FLAME_CA_FILE`, ... | The Flame cluster. Package storage can only be set in `~/.flame/flame.yaml`; the chart mounts one |

Run the tests: `cd mcps/flmweb && python3 -m unittest discover -s tests -v` (fetch tests need `requests`, `beautifulsoup4`, `markitdown`, `trafilatura`; the HTTP test needs `mcp<2`, `httpx`, `starlette`).

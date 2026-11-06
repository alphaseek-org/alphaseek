# MCP servers

The MCP servers of AlphaSeek, an investment research platform built on [Flame](https://xflops.io). They give the research agent (Hermes) access to Flame compute over [MCP](https://modelcontextprotocol.io) and Streamable HTTP. A server stays up, so it can hold what its tools need alive across calls and across Hermes pods: Flame applications, loaded models, and background jobs. Each server is its own Deployment, installed by the [`helm/alphaseek`](../helm/alphaseek) chart together with the Hermes CronJobs that call them; the chart also points Hermes at them and generates their bearer token.

| Server | Tools | Purpose |
|---|---|---|
| [sr1](sr1/README.md) | `train`, `search`, `status`, `stop` | Search-R1 on Flame: train a model and publish it to Hugging Face, and answer questions with a Hugging Face model it keeps loaded that searches the web (DuckDuckGo), both embedded with `flamepy.app` |
| [flmweb](flmweb/README.md) | `crawl`, `search` | `crawl` fetches web pages in parallel on Flame executors and returns their content as markdown with an overview (title, description, headings); `search` runs a DuckDuckGo search (ddgs) in the server and reads the top hits the same way. Embedded with `flamepy.app` |
| [stocks](stocks/README.md) | `universe`, `quotes`, `financials`, `status`, `refresh` | A cache of A-share market data: the only fetcher of the outside sources, read as of a date by the research runs |

Every server requires `Authorization: Bearer $ALPHASEEK_MCP_TOKEN` and serves `/healthz` without it. Hermes sees the tools prefixed with the server name, e.g. `mcp_sr1_search` or `mcp_flmweb_crawl`. A server embeds what it needs (here `flamepy.app`) rather than launching subprocesses, so it holds its Flame application and sessions for as long as it runs.

## Add a server

Create `mcps/<name>/` with a `server.py` and tests, copy it into [`images/Dockerfile.mcps`](../images/Dockerfile.mcps) (one image holds every server) and add its packages there if the server needs its own, add a template for it in `helm/alphaseek/templates/` (its `command` is `python /app/<name>/server.py`), and point Hermes at it under `mcp:` in `helm/alphaseek/values.yaml`.

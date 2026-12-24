# MCP servers

AlphaSeek uses the [stocks](stocks/README.md) MCP server for cached A-share market data. The research agent, Hermes, connects over [MCP](https://modelcontextprotocol.io) Streamable HTTP. The [`helm/alphaseek`](../helm/alphaseek) chart deploys the server and points Hermes at it with a shared bearer token.

| Server | Tools | Purpose |
|---|---|---|
| [stocks](stocks/README.md) | `universe`, `screen`, `quotes`, `financials`, `status`, `refresh` | A cache of A-share market data: the only fetcher of the outside sources, read as of a date by the research runs |

The server requires `Authorization: Bearer $ALPHASEEK_MCP_TOKEN` and serves `/healthz` without it. Hermes prefixes its tools with the server name, for example `mcp__stocks__quotes`.

Web search and page extraction use Hermes's built-in `web_search` and `web_extract`. Terminal commands run on Flame through the `hermes-flamepy` backend.

## Add a server

Create `mcps/<name>/` with a `server.py` and tests, copy it into [`images/Dockerfile.mcps`](../images/Dockerfile.mcps) and add any required packages, add a template in `helm/alphaseek/templates/`, and list it under the intent's `mcp:` configuration in `helm/alphaseek/values.yaml`.

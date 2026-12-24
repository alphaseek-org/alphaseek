# Tool: mcp

The stocks MCP server supplies cached A-share market data. Hermes registers its tools as `mcp__stocks__<tool>`. Hermes's built-in `web_search` and `web_extract` provide web discovery and page reading separately.

Hermes and stocks run on the Dagu side. MCP calls originate there, outside the remote Flame terminal sandbox. Flame may be in another cloud with access only through Gateway/Envoy; its terminal scripts cannot assume access to the controller's service names. Fetch market data with the MCP tools in Hermes, then pass the needed results into remote scripts through terminal/file tools.

| Tool | Use it for |
|---|---|
| `mcp__stocks__universe`, `mcp__stocks__screen`, `mcp__stocks__quotes`, `mcp__stocks__financials` | A-share market data from the cache, as of a date: the largest names with industry, price, PE, PB and market cap; the deterministic stage-1 screen; quotes; financial periods with their announcement dates |
| `mcp__stocks__status` | Cache freshness and whether fetching is stopped |
| `mcp__stocks__refresh` | Operator-triggered cache refresh; not for research runs |

## Rules

- Read A-share market data with the stocks tools, rather than calling the same sources from each run. The server is the shared fetcher and refreshes itself each weekday after the close
- Check `quote_date` against the requested date; stale data is a gap to report
- Use `web_search` to discover sources and `web_extract` to read them. Search results are leads; read the source before citing its figures or dates
- A failed page extraction is a gap to report, not evidence
- If the server is unreachable, continue without it and report the gap

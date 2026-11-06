# Tools

Capabilities the AlphaSeek research agent can call, documented once and independent of any intent. Intents name the tools they need; tools never refer to intents.

| Tool | Purpose |
|---|---|
| [flame](flame.md) | Hermes tools `run`, `run_code` (stateful sandbox) and `run_codes` (stateless, concurrent) on Flame |
| [mcp](mcp.md) | Deep search (`mcp__sr1__search`) and web search and page reading (`mcp__flmweb__search`, `mcp__flmweb__crawl`) from the MCP servers |

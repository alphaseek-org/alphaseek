# Tools

AlphaSeek uses Hermes's built-in web and terminal tools, plus the stocks MCP server. Intents describe required capabilities; deployment configuration selects the tools that supply them.

| Capability | Implementation |
|---|---|
| Web search and page reading | Hermes `web_search` and `web_extract`, using a configured provider |
| Shell commands and code execution | Hermes native terminal and file tools with the upstream `hermes-flamepy` backend on Flame |
| A-share market data | [stocks MCP tools](mcp.md) |

The thin `alphaseek-flame` adapter transfers intent and step inputs into the remote sandbox and report outputs back to the local workspace. It adds no model-facing tools.

# Tools of this deployment

The intent and the skills ask for capabilities; this is the tool for each. The servers are the ones this run's config lists.

| Capability | Tool |
|---|---|
| Search: one narrow factual question per call | `mcp__flmweb__search`, not `web_search` (Hermes's own search is off here). DuckDuckGo; it reads the top hits in parallel, `read=0` for snippets only. Its results are leads: record a source found this way as found by `web` |
| Read a page | `mcp__flmweb__crawl`, not `web_extract` (off here) |
| Hand independent work to sub-agents | `delegate_task`: one task per piece, each self-contained; up to 4 at a time |
| Run source code or a script at an absolute host path in the sandbox | `run_code` (one at a time, shared files); `run_codes` for independent runs in parallel |
| A-share market data | the `mcp__stocks__*` tools |

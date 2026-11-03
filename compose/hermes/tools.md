# Tools of this deployment

The intent and the skills ask for capabilities; this is the tool for each. The servers are the ones this run's config lists.

| Capability | Tool |
|---|---|
| Search: one narrow factual question per call | `web_search` (Hermes's own). Its results are leads: read the page before citing a figure, and record such a source as found by `web` |
| Read a page | `mcp__crawler__crawl` |
| Run a skill's script or code in the sandbox | `run_code` (one at a time, shared files); `run_codes` for independent runs in parallel |
| A-share market data | the `mcp__stocks__*` tools |

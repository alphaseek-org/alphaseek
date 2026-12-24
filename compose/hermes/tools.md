# Tools of this deployment

The intent and the skills ask for capabilities; this is the tool for each. The servers are the ones this run's config lists.

| Capability | Tool |
|---|---|
| Search: one narrow factual question per call | `web_search` (Hermes's own). Its results are leads: read the page before citing a figure, and record such a source as found by `web` |
| Read a page | `web_extract` (Hermes's own) |
| Hand independent work to sub-agents | `delegate_task`: one task per piece, each self-contained; up to 4 at a time |
| Execute commands and manage research files | Hermes terminal and file tools, backed by Flame; the workflow transfers instructions and reports |
| A-share market data | the `mcp__stocks__*` tools |

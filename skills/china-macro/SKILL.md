---
name: china-macro
description: Use when researching the Chinese mainland macroeconomy as of a date: growth and demand, prices, employment, money and credit, fiscal position, external trade, the exchange rate, and policy direction, as a source-cited, point-in-time macro report with release dates, bases, and scenarios kept apart from facts.
license: Apache-2.0
metadata:
  hermes:
    tags: [china, macro, economy, research]
    category: business-finance
    requires_toolsets: []
---

# China Macro Economy

Standalone source-cited, point-in-time report on China's macroeconomy. Do not load files outside this directory. Each reference below is the source of truth for its topic; do not restate it here.

## Load references

Open each file with the host skill-reference tool:

- [ ] [research-and-sourcing.md](references/research-and-sourcing.md) — shared fetch layer (time contract, tiers, user evidence, ledger, citations)
- [ ] [macro-indicators.md](references/macro-indicators.md) — stage: indicators and sources, China conventions, vintage and basis rules, report template

## Run

- [ ] Stop if there is neither user-provided evidence nor public-research access
- [ ] Write Simplified Chinese unless the user requests another language
- [ ] Delegate only public read-only research when the host can contain it; otherwise run sequential bounded passes
- [ ] Three attempts per artifact, then keep accepted work, mark the run incomplete, and report exact gaps

Fetch every external fact through research-and-sourcing.md. Do not collect data outside that layer.

1. **Collect and analyze** — run macro-indicators.md. Declare the window and indicators first, collect with release dates and bases, then judge each direction.

## Persist

When the host can write safely and the request has no non-public or sensitive material, write:

- `reports/a7k/<report-date>/run-<UTC-time>/china_macro.md`
- `china_macro_evidence.md`
- `china_macro_handoff.md` (first line `status: complete`, `status: incomplete` or `status: failed`; then vintage limits, up to five findings, conclusion and confidence, scenarios, implications, invalidators, gaps, evidence IDs, paths)

Do not overwrite an existing run. Do not persist credentials, private source text, or user-supplied non-public evidence. If persistence is unavailable, return the trio in context and say so.

## Capabilities

- Use the host's public web-reading tools: in AlphaSeek, deep search (`mcp__sr1__search`) to find sources and `mcp__crawler__crawl` to read them; Hermes's `web` toolset when it is enabled
- Do not create an executable collector or install a runtime in the host; computations run where the host provides code execution (in AlphaSeek, the Flame sandbox)
- Hermes: `delegate_task` may delegate; children inherit parent capabilities

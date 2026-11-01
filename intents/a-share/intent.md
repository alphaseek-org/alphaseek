---
skills: [a7k]
---

# Intent: a-share

Runs on the a7k skill, which supplies sourcing, evidence rules, and the report template. This file adds only the A-share scope.

Find and rank the strongest China A-share stocks. Output is a reproducible, source-cited screen, not investment advice.

## Tools

- [mcp](../../tools/mcp.md): research the web with deep search (`mcp__sr1__search`) and read pages with `mcp__crawler__crawl`; Hermes's own web search is not available
- [flame](../../tools/flame.md): run every data pull and calculation in the Flame sandbox (`run_code`, `run_codes`) rather than the local terminal, which has no Python packages

Sourcing and analysis come from the a7k skill. If a tool is missing, continue without it and report the gap.

## Parameters

| Parameter | Default | Notes |
|---|---|---|
| `cutoff` | latest closed trading session, Asia/Shanghai | Point-in-time `as_of`; no later facts |
| `top_x` | 100 | Universe size by total-issuer market capitalization in CNY |
| `theme` | none | Optional, e.g. AI, semiconductors; verify exposure from operating disclosures |
| `horizon` | 12 months | Used only to label the screen |
| `list_size` | 10 | Maximum ranked names; a shorter verified list is correct |

## Universe

- [ ] Verified RMB-denominated A-share on SSE or SZSE at the cutoff (BSE only if requested); venue alone is not enough
- [ ] Exclude ST/*ST, suspended, insufficient listing history, and entities whose identity is unresolved
- [ ] Count each issuer once; use one A-share line for market inputs

## Screen and rank

- [ ] Run the a7k skill: its market stage supplies identity, financial vintages, and prices for each universe member
- [ ] Score each name on quality (profitability, cash conversion, leverage), growth (revenue/earnings trend), valuation context, and liquidity, using the same vintages for every name
- [ ] Publish weights and formulas; rank deterministically with a stated tie-break
- [ ] Per ranked name: three drivers, the strongest counter-evidence, and invalidators
- [ ] Flag A-share constraints that affect accessibility: T+1, price limits, suspensions, lot size, foreign-access rules

## Output

Use the a7k skill's report template. Title the ranking section `## A股优选排名` and state the cutoff, universe size, weights, and evidence IDs. Rankings are screen results, not recommendations: no target prices, allocations, suitability claims, or promised outcomes.

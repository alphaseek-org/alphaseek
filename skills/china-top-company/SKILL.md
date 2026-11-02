---
name: china-top-company
description: Use when identifying, screening, or ranking China's leading AI companies, A-share by default (Hong Kong or US-listed China-based issuers on request), across the AI layers: energy and power, hardware, software and platforms, models, and applications; layer maps, preset views (core, value, high-growth, emerging), and source-cited, non-advisory rankings.
license: Apache-2.0
metadata:
  hermes:
    tags: [china, ai, equities, company-research, ranking]
    category: business-finance
    requires_toolsets: []
---

# China Top AI Companies

Standalone source-cited, point-in-time identification and ranking of China's leading AI companies by AI layer. Do not load files outside this directory. Each reference below is the source of truth for its topic; do not restate it here.

## Load references

Open each file with the host skill-reference tool:

- [ ] [research-and-sourcing.md](references/research-and-sourcing.md) — shared fetch layer for every stage (time contract, tiers, user evidence, ledger, citations)
- [ ] [market-data.md](references/market-data.md) — stage 1: identity, financials, prices
- [ ] [company-ranking.md](references/company-ranking.md) — stage 2: scope, AI layers, ranking, presets, report template

## Run

- [ ] Stop if there is neither user-provided evidence nor public-research access
- [ ] Write Simplified Chinese unless the user requests another language
- [ ] Delegate only public read-only research when the host can contain it; otherwise run sequential bounded passes
- [ ] Three attempts per artifact, then keep accepted work, mark the run incomplete, and report exact gaps

Fetch every external fact through research-and-sourcing.md. Do not collect data outside that layer.

1. **Market** — run market-data.md. Record identity, financial vintages, and prices in the ledger.
2. **Ranking** — run company-ranking.md using that market packet. Fetch any further operating, competitive, or qualitative facts through sourcing. Do not skip stage 1.

## Tools

In AlphaSeek the A-share market packet (stage 1) comes from the cluster's stocks server, which is the only thing that fetches from the outside sources and serves a cache read as of a date. Use its tools (`mcp__stocks__*`), not the sources themselves:

| Tool | What it gives |
| --- | --- |
| `mcp__stocks__universe` | The `top_x` largest A-shares by market cap as of a date, optionally only some industries, with industry, price, P/E, P/B, market cap, traded value and turnover; `quote_date` and `final` say which trading day the quotes are from |
| `mcp__stocks__screen` | The stage-1 screen, deterministic: the latest financial period that at least 70% of the universe had announced by the date, percentile scores for quality (ROE, net and gross margin, liability ratio), growth (net profit and revenue growth), valuation (P/E, P/B) and liquidity (traded value, turnover) with the fixed weights 40, 25, 20 and 15, financials ranked among themselves, the top `2 x list_size` names with their component scores and metrics, the names left unscored and why, and a test of each weight moved by 5 points |
| `mcp__stocks__financials`, `mcp__stocks__quotes` | One company's reporting periods (with the date each was announced) and its latest quote, as of a date |
| `mcp__stocks__status` | How fresh the cache is, and whether fetching is stopped after a source refused it |

Check `quote_date` against the date you asked for: the cache holds one snapshot per refreshed day, so for a past date it can return the nearest earlier one, and the report must say which day the quotes are from. Treat the tool results as the stage-1 market packet and record them in the ledger with the stocks server as the source (its data comes from Sina, Tencent and Eastmoney's company-data API) and the retrieval time. The screen's industries are whatever the caller passes; a name's AI exposure is not decided by the screen: stage 2 confirms it from filings. If a tool is unavailable or the cache is empty or stale, write the gap into the handoff (`status: incomplete`) and say what was used instead.

## Persist

When the host can write safely and the request has no non-public or sensitive material, write:

- `reports/a7k/<report-date>/run-<UTC-time>/china_top_company.md`
- `china_top_company_evidence.md`
- `china_top_company_handoff.md` (first line `status: complete`, `status: incomplete` or `status: failed`; then vintage limits, up to five findings, conclusion and confidence, scenarios, implications, invalidators, gaps, evidence IDs, paths)

Do not overwrite an existing run. Do not persist credentials, private source text, or user-supplied non-public evidence. If persistence is unavailable, return the trio in context and say so.

## Capabilities

- Use the host's public web-reading tools: in AlphaSeek, deep search (`mcp__sr1__search`) to find sources and `mcp__crawler__crawl` to read them; Hermes's `web` toolset when it is enabled
- Do not create an executable collector or install a runtime in the host; read market data with the stocks tools (above) and run other computations where the host provides code execution (in AlphaSeek, the Flame sandbox)
- Hermes: `delegate_task` may delegate; children inherit parent capabilities

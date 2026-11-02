---
name: enterprise-analysis
description: Use when analyzing current or historical public or private enterprises, products, or brands; business models, fundamentals, unit economics, competitive position, management, capital allocation, supply chains, company, product, or brand comparisons, valuation context, or requested named-company screens, scorecards, and rankings, including an optional China A-share AI vendor mode.
license: Apache-2.0
metadata:
  hermes:
    tags: [enterprise-analysis, company-research, equities, private-markets, research]
    category: business-finance
    requires_toolsets: []
---

# Enterprise Analysis

Standalone source-cited, point-in-time analysis of named organizations, products, brands, or peer groups. Do not load files outside this directory. Each reference below is the source of truth for its topic; do not restate it here.

## Load references

Open each file with the host skill-reference tool:

- [ ] [research-and-sourcing.md](references/research-and-sourcing.md) — shared fetch layer for every stage (time contract, tiers, user evidence, ledger, citations)
- [ ] [market-data.md](references/market-data.md) — stage 1: identity, financials, prices
- [ ] [enterprise-analysis.md](references/enterprise-analysis.md) — stage 2: modes, ranking, report template

## Run

- [ ] Stop if there is neither user-provided evidence nor public-research access
- [ ] Write Simplified Chinese unless the user requests another language
- [ ] Delegate only public read-only research when the host can contain it; otherwise run sequential bounded passes
- [ ] Three attempts per artifact, then keep accepted work, mark the run incomplete, and report exact gaps

Fetch every external fact through research-and-sourcing.md. Do not collect market or enterprise data outside that layer.

1. **Market** — run market-data.md. Record identity, financial vintages, and prices in the ledger.
2. **Enterprise** — run enterprise-analysis.md using that market packet. Fetch any further operating, competitive, or qualitative facts through sourcing. Do not skip stage 1.

Synthesize the report only after both stages' evidence is validated.

## Persist

When the host can write safely and the request has no non-public or sensitive material, write:

- `reports/a7k/<report-date>/run-<UTC-time>/enterprise_analysis.md`
- `enterprise_analysis_evidence.md`
- `enterprise_analysis_handoff.md` (first line `status: complete`, `status: incomplete` or `status: failed`; then vintage limits, up to five findings, conclusion and confidence, scenarios, implications, invalidators, gaps, evidence IDs, paths)

Do not overwrite an existing run. Do not persist credentials, private source text, or user-supplied non-public evidence. If persistence is unavailable, return the trio in context and say so.

## Capabilities

- Use the host's public web-reading tools: in AlphaSeek, deep search (`mcp__sr1__search`) to find sources and `mcp__crawler__crawl` to read them; Hermes's `web` toolset when it is enabled
- Do not create an executable collector or install a runtime in the host; computations run where the host provides code execution (in AlphaSeek, the Flame sandbox)
- Hermes: `delegate_task` may delegate; children inherit parent capabilities

---
name: usa-top-company
description: Use when identifying, screening, or ranking the United States' leading AI companies, NYSE and Nasdaq issuers by default, across the AI layers: energy and power, hardware, software and platforms, models, and applications; layer maps, preset views (core, value, high-growth, emerging), and source-cited, non-advisory rankings.
license: Apache-2.0
metadata:
  hermes:
    tags: [usa, ai, equities, company-research, ranking]
    category: business-finance
    requires_toolsets: []
---

# USA Top AI Companies

Standalone source-cited, point-in-time identification and ranking of the United States' leading AI companies by AI layer. Do not load files outside this directory. Each reference below is the source of truth for its topic; do not restate it here.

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

## Scripts

`scripts/sec_filings.py` reads SEC EDGAR from the Flame sandbox (the crawler cannot: sec.gov refuses it). Run it with the `run_code` tool: `script` is `usa-top-company/scripts/sec_filings.py` and `args` is one of the lists below. It needs the support email the chart passes as `ALPHASEEK_SUPPORT_EMAIL` (`support.email`); without it the script stops with a message, and the packet is `failed` for that reason.

| `args` | What it prints |
| --- | --- |
| `["filings", "NVDA", "MSFT", "--as-of", "YYYY-MM-DD", "--forms", "10-K,10-Q,8-K", "--n", "3"]` | The latest filings of each ticker filed on or before the date: form, filing date, period and the document URL |
| `["facts", "NVDA", "MSFT", "--as-of", "YYYY-MM-DD"]` | Capital expenditure and revenue as the filings report them in XBRL: period, value, form and filing date, newest first |
| `["excerpt", "<filing URL>", "--terms", "capital expenditures,backlog,remaining performance obligations,suppliers", "--max", "8"]` | Passages of that filing around the terms, for the capex, demand and dependence statements |

Take each company's capex and demand statement from its latest 10-Q or 10-K (or the 8-K that carries its earnings release), through `facts` and `excerpt`, and record the filing URL, form and filing date in the ledger. A company without a filing on or before the date is a gap.

## Persist

When the host can write safely and the request has no non-public or sensitive material, write:

- `reports/a7k/<report-date>/run-<UTC-time>/usa_top_company.md`
- `usa_top_company_evidence.md`
- `usa_top_company_handoff.md` (first line `status: complete`, `status: incomplete` or `status: failed`; then vintage limits, up to five findings, conclusion and confidence, scenarios, implications, invalidators, gaps, evidence IDs, paths)

Do not overwrite an existing run. Do not persist credentials, private source text, or user-supplied non-public evidence. If persistence is unavailable, return the trio in context and say so.

## Capabilities

- Use the host's public web-reading tools: in AlphaSeek, deep search (`mcp__sr1__search`) to find sources and `mcp__crawler__crawl` to read them; Hermes's `web` toolset when it is enabled
- Do not create an executable collector or install a runtime in the host; computations run where the host provides code execution (in AlphaSeek, the Flame sandbox)
- Hermes: `delegate_task` may delegate; children inherit parent capabilities

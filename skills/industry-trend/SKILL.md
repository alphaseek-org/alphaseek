---
name: industry-trend
description: Use when researching how the AI industry is moving over the last 12 months, from four streams of evidence: arXiv research papers, news and blogs of the major AI companies, acquisitions, investment and startups, and government AI policy, in the United States and China, as a source-cited, point-in-time trend report that keeps evidence, judgment, and scenarios apart.
license: Apache-2.0
metadata:
  hermes:
    tags: [ai, industry, trend, research]
    category: business-finance
    requires_toolsets: []
---

# AI Industry Trend

Standalone source-cited, point-in-time report on trends in the AI industry. Do not load files outside this directory. Each reference below is the source of truth for its topic; do not restate it here.

## Load references

Open each file with the host skill-reference tool:

- [ ] [research-and-sourcing.md](references/research-and-sourcing.md) — shared fetch layer (time contract, tiers, user evidence, ledger, citations)
- [ ] [industry-trend.md](references/industry-trend.md) — stage: scope, four evidence streams, synthesis, report template

## Run

- [ ] Stop if there is neither user-provided evidence nor public-research access
- [ ] Write Simplified Chinese unless the user requests another language
- [ ] Delegate only public read-only research when the host can contain it; otherwise run sequential bounded passes
- [ ] Three attempts per artifact, then keep accepted work, mark the run incomplete, and report exact gaps

Fetch every external fact through research-and-sourcing.md. Do not collect data outside that layer.

1. **Collect and analyze** — run industry-trend.md. Declare the window, regions, and layers first, work the four streams in order (papers, companies, capital, policy), trace each concept from idea to practice, draw the last 12 months as diagrams, then call each layer's trend from the streams together.

## Scripts

`scripts/arxiv_hf.py` reads arXiv and Hugging Face daily papers from the Flame sandbox. Run it with the `run_code` tool: `script` is `industry-trend/scripts/arxiv_hf.py` and `args` is one of:

| `args` | What it prints |
| --- | --- |
| `["counts", "--cat", "cs.AI", "--as-of", "YYYY-MM-DD", "--months", "12"]` | arXiv submissions per month in the category (about a minute; one category per call, for `cs.AI`, `cs.CL`, `cs.LG`, `cs.CV`, `cs.RO`) |
| `["papers", "--month", "YYYY-MM", "--n", "15"]` | The month's most upvoted papers on Hugging Face daily papers: id, title, upvotes, date |

Use the counts for the volume in the papers stream, and the top papers of each month for the themes. Company, deal and policy items come from the official pages named in industry-trend.md, read with `mcp__crawler__crawl`.

## Persist

When the host can write safely and the request has no non-public or sensitive material, write:

- `reports/a7k/<report-date>/run-<UTC-time>/industry_trend.md`
- `industry_trend_evidence.md`
- `industry_trend_handoff.md` (first line `status: complete`, `status: incomplete` or `status: failed`; then vintage limits, up to five findings, conclusion and confidence, scenarios, implications, invalidators, gaps, evidence IDs, paths)

Do not overwrite an existing run. Do not persist credentials, private source text, or user-supplied non-public evidence. If persistence is unavailable, return the trio in context and say so.

## Capabilities

- Use the host's public web-reading tools: in AlphaSeek, deep search (`mcp__sr1__search`) to find sources and `mcp__crawler__crawl` to read them; Hermes's `web` toolset when it is enabled
- Do not create a standing collector or install a runtime in the host; short calls to the public APIs named in industry-trend.md (arXiv, Hugging Face daily papers) and the computations run where the host provides code execution (in AlphaSeek, the Flame sandbox)
- Hermes: `delegate_task` may delegate; children inherit parent capabilities

---
skills: [china-top-company]
---

# Intent: a-share

Runs on the china-top-company skill, which supplies sourcing, evidence rules, the AI layers, the ranking formulas, and the report template. This file adds only the A-share scope.

Find and rank the strongest China A-share stocks in the AI industry. Output is a reproducible, source-cited screen, not investment advice.

## Tools

- [mcp](../../tools/mcp.md): research the web with deep search (`mcp__sr1__search`) and read pages with `mcp__crawler__crawl`; Hermes's own web search is not available
- [flame](../../tools/flame.md): run every data pull and calculation in the Flame sandbox (`run_code`, `run_codes`) rather than the local terminal, which has no Python packages. Keep each call short: it has a hard 420 s ceiling and the work continues after it

Sourcing and analysis come from the china-top-company skill. If a tool is missing, continue without it and report the gap.

## Parameters

| Parameter | Default | Notes |
|---|---|---|
| `cutoff` | latest closed trading session, Asia/Shanghai | Point-in-time `as_of`; no later facts |
| `top_x` | 100 | Universe size: the largest AI-exposed issuers by total-issuer market capitalization in CNY |
| `theme` | AI | The AI industry, defined under AI exposure below. Another theme, e.g. semiconductors, replaces it; `none` means the whole market |
| `horizon` | 12 months | Used only to label the screen |
| `list_size` | 10 | Maximum ranked names; a shorter verified list is correct |

## Budget and sources

- [ ] Work on the `top_x` names only. Take the universe from a ranked market-cap list, then fetch per-company data for those names; never scan every listed stock
- [ ] Time one per-company call, multiply by `top_x` and the number of calls per name, and split the pull into batches that each finish within about 2 minutes
- [ ] A source that fails twice (an error, a 502, a timeout) is dropped for this run and listed as a gap; try the next source instead of retrying. Public sources that can work: Eastmoney's F10 financial summary (`datacenter.eastmoney.com`) for per-company financials, and `baostock` for prices and financials; the Eastmoney quote list (`push2`) is best-effort and may be blocked
- [ ] Take every time from the system clock, never from your own estimate: run `date -u +%FT%TZ` when you start and again just before you write the report, and state those two times. The report's start, end and duration must match them
- [ ] Budget: about 40 minutes, about 15 for stage 1 and up to 25 for stage 2. It is a ceiling for stopping, not a target to stop early: stage 2 ends only when `list_size` names have passed verification, the shortlist is exhausted, or the clock reaches the ceiling. If it ends on the ceiling, say which names were not reached
- [ ] Write reports under the absolute path `/opt/data/reports/a7k/<date>/run-<time>/`; other paths are not writable

## Universe

- [ ] Verified RMB-denominated A-share on SSE or SZSE at the cutoff (BSE only if requested); venue alone is not enough
- [ ] Exclude ST/*ST, suspended, insufficient listing history, and entities whose identity is unresolved
- [ ] Count each issuer once; use one A-share line for market inputs

### AI exposure (theme AI)

The AI industry here is the companies whose disclosed operations materially serve AI, in these layers:

| Layer | Examples of what counts |
|---|---|
| Energy and power | power equipment, cooling and data-centre power for compute |
| Hardware | AI and compute chips, memory, optical and network modules, servers, PCBs and materials for them |
| Software and platforms | cloud, data, tooling and platform software sold for AI workloads |
| Models | foundation and domain models developed or operated by the issuer |
| Applications | products whose revenue comes from AI-based features or services |

- [ ] Build the candidate pool from a wide market-cap list (the top 300 or more) by industry classification and main products, then keep the `top_x` largest candidates by total market capitalization. This is only a candidate pool: exposure is confirmed in stage 2
- [ ] Exposure is shown by the company's own disclosure: a revenue line, product, order or customer that serves AI, in a periodic report or exchange announcement. Concept-index membership, a theme label and news mentions do not count

## Screen and rank

The ranking has two stages. The first is mechanical and cheap; the second is what makes a ranked name defensible.

### Stage 1: screen (Flame sandbox)

- [ ] Run the china-top-company skill: its market stage supplies identity, financial vintages, and prices for each universe member
- [ ] Use one financial vintage for every name: the latest period that at least 70% of the universe had published by the cutoff, stated in the report. Do not mix annual and quarterly figures
- [ ] Score each name on quality (ROE, net margin, gross margin, operating cash flow to net profit, leverage), growth (net profit and equity growth), valuation (P/E, P/B), and liquidity (turnover, traded value), as percentile averages with the china-top-company formulas
- [ ] The weights are fixed by this intent and must not be changed: quality 40%, growth 25%, valuation 20%, liquidity 15%
- [ ] Banks, insurers and brokers have a different balance-sheet and cash-flow meaning: take their percentiles within the financials only, and everyone else's within the non-financials
- [ ] Rank deterministically (ties by average rank, then by security code) and keep the top `2 x list_size` names as the shortlist
- [ ] Test sensitivity in the sandbox: move each weight by 5 points and note which shortlist names change places or leave the top `list_size`; mark ties and gaps under one point as unstable

### Stage 2: verify the shortlist (deep search, crawl, sandbox)

Walk down the shortlist in rank order. A name enters the final ranking only after it passes all three checks below; the final list is the first `list_size` names that pass.

- [ ] **Driver check.** Ask deep search two separate, focused questions with the company name, code and cutoff: what drove its latest results, and what could invalidate its position (regulatory action, ST or delisting risk, suspension, restatement, large disposals, guidance cuts). Do not merge them into one question. Open at least one cited source with `crawl` and confirm it says what you rely on. An answer with no source, or a source that does not say it, is not evidence
- [ ] **Filing check.** Take at least three scored inputs (for example revenue, net profit, operating cash flow, total equity) from the company's own periodic report or an exchange disclosure, opened with `crawl` (cninfo's `static.cninfo.com.cn` PDFs are fetchable), and compare each with the stage-1 value. A re-pull from the data source stage 1 used is not a check. If a figure differs by more than 5%, use the filed figure, recompute the name's score, and rank again
- [ ] **Exposure check.** State the name's AI layer and the disclosed evidence for it (revenue line, product, order or customer) from the company's own report or announcement, opened with `crawl`. A name with no disclosed AI exposure, or only a concept label, is not in the industry and is not ranked
- [ ] A name that fails any check, or whose evidence cannot be obtained, is **not ranked**. List it under `### 未入榜` with the reason, and move on to the next shortlisted name. There is no option to keep an unverified name in the ranking with a note, and the list may be shorter than `list_size`
- [ ] Write the drivers, the strongest counter-evidence, and the invalidators of every ranked name from what stage 2 found, each with its evidence ID. Repeating a sentence across names, restating a score as a driver, or using sector-wide risks as a name's counter-evidence does not count
- [ ] Flag A-share constraints that affect accessibility: T+1, price limits, suspensions, lot size, foreign-access rules

## Output

Use the china-top-company skill's report template. Title the ranking section `## A股优选排名` and state the cutoff, theme, universe size, weights, and evidence IDs. Give each ranked name its AI layer, and say how the ranked names spread across the layers. Add a `### 核验表` with one row per input checked for each ranked name (name, input, stage-1 value, filed value, difference, source URL) and a `### 未入榜` list of shortlisted names that failed verification, with reasons. Rankings are screen results, not recommendations: no target prices, allocations, suitability claims, or promised outcomes.

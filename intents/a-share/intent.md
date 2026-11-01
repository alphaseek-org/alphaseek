---
skills: [a7k]
---

# Intent: a-share

Runs on the a7k skill, which supplies sourcing, evidence rules, and the report template. This file adds only the A-share scope.

Find and rank the strongest China A-share stocks. Output is a reproducible, source-cited screen, not investment advice.

## Tools

- [mcp](../../tools/mcp.md): research the web with deep search (`mcp__sr1__search`) and read pages with `mcp__crawler__crawl`; Hermes's own web search is not available
- [flame](../../tools/flame.md): run every data pull and calculation in the Flame sandbox (`run_code`, `run_codes`) rather than the local terminal, which has no Python packages. Keep each call short: it has a hard 420 s ceiling and the work continues after it

Sourcing and analysis come from the a7k skill. If a tool is missing, continue without it and report the gap.

## Parameters

| Parameter | Default | Notes |
|---|---|---|
| `cutoff` | latest closed trading session, Asia/Shanghai | Point-in-time `as_of`; no later facts |
| `top_x` | 100 | Universe size by total-issuer market capitalization in CNY |
| `theme` | none | Optional, e.g. AI, semiconductors; verify exposure from operating disclosures |
| `horizon` | 12 months | Used only to label the screen |
| `list_size` | 10 | Maximum ranked names; a shorter verified list is correct |

## Budget and sources

- [ ] Work on the `top_x` names only. Take the universe from a ranked market-cap list, then fetch per-company data for those names; never scan every listed stock
- [ ] Time one per-company call, multiply by `top_x` and the number of calls per name, and split the pull into batches that each finish within about 2 minutes
- [ ] A source that fails twice (an error, a 502, a timeout) is dropped for this run and listed as a gap; try the next source instead of retrying. Public sources that can work: Eastmoney's F10 financial summary (`datacenter.eastmoney.com`) for per-company financials, and `baostock` for prices and financials; the Eastmoney quote list (`push2`) is best-effort and may be blocked
- [ ] Finish within about 40 minutes: about 15 for the screen and 25 for the verification below. If the inputs cover less than the a7k threshold by then, publish the shorter verified result and say what is missing
- [ ] Write reports under the absolute path `/opt/data/reports/a7k/<date>/run-<time>/`; other paths are not writable

## Universe

- [ ] Verified RMB-denominated A-share on SSE or SZSE at the cutoff (BSE only if requested); venue alone is not enough
- [ ] Exclude ST/*ST, suspended, insufficient listing history, and entities whose identity is unresolved
- [ ] Count each issuer once; use one A-share line for market inputs

## Screen and rank

The ranking has two stages. The first is mechanical and cheap; the second is what makes a ranked name defensible.

### Stage 1: screen (Flame sandbox)

- [ ] Run the a7k skill: its market stage supplies identity, financial vintages, and prices for each universe member
- [ ] Use one financial vintage for every name: the latest period that at least 70% of the universe had published by the cutoff, stated in the report. Do not mix annual and quarterly figures
- [ ] Score each name on quality (ROE, net margin, gross margin, operating cash flow to net profit, leverage), growth (net profit and equity growth), valuation (P/E, P/B), and liquidity (turnover, traded value), as percentile averages with the a7k formulas
- [ ] The weights are fixed by this intent and must not be changed: quality 40%, growth 25%, valuation 20%, liquidity 15%
- [ ] Banks, insurers and brokers have a different balance-sheet and cash-flow meaning: take their percentiles within the financials only, and everyone else's within the non-financials
- [ ] Rank deterministically (ties by average rank, then by security code) and keep the top `2 x list_size` names as the shortlist
- [ ] Test sensitivity in the sandbox: move each weight by 5 points and note which shortlist names change places or leave the top `list_size`; mark ties and gaps under one point as unstable

### Stage 2: verify the shortlist (deep search, crawl, sandbox)

- [ ] For each shortlisted name, ask deep search at least two focused questions with the company name, code and cutoff: what drove its latest results, and what could invalidate its position (regulatory action, ST or delisting risk, suspension, restatement, large disposals, guidance cuts). Cite the `sources` it returns
- [ ] Open at least one cited source per name with `crawl` before using a claim from it. An answer with no source, or a source that does not say it, is not evidence: report the gap
- [ ] For each name in the top `list_size`, check at least three scored inputs (for example net profit, operating cash flow, total equity) against the company's periodic report or exchange disclosure. If a figure differs by more than 5%, use the filed figure, recompute, and say so
- [ ] Write the drivers, the strongest counter-evidence, and the invalidators of every ranked name from what stage 2 found, each with its evidence ID. Repeating the same sentence for several names, or restating a score as a driver, does not count
- [ ] A name whose stage-2 evidence cannot be obtained is not ranked; the list may be shorter than `list_size`
- [ ] Flag A-share constraints that affect accessibility: T+1, price limits, suspensions, lot size, foreign-access rules

## Output

Use the a7k skill's report template. Title the ranking section `## A股优选排名` and state the cutoff, universe size, weights, and evidence IDs. Rankings are screen results, not recommendations: no target prices, allocations, suitability claims, or promised outcomes.

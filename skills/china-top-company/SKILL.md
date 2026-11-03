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

# China top AI companies: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Purpose.** Identify and rank China's leading AI companies by AI layer, A-share by default, as a source-cited, point-in-time report. Do not load files outside this directory; each reference is the source of truth for its topic and is not restated here.

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| `as_of` | no | latest closed session, Asia/Shanghai | Point-in-time cutoff; no later facts |
| `scope` | no | A-share (SSE, SZSE) | Hong Kong or US-listed China-based issuers only on request, as a separate cohort |
| `layers` | no | all five | Energy and power, hardware, software and platforms, models, applications |
| `top_x` | no | 100 | Universe size: the largest names by total market cap in CNY |
| `list_size` | no | 10 per layer | Maximum names in the ranking; a shorter verified list is correct |
| `industries` | no | none | Industry words (Shenwan level 2) that restrict the universe (for the AI theme, see the practice) |
| `preset` | no | none | `core`, `value`, `high-growth` or `emerging`; used only when the request asks for one |
| language | no | Simplified Chinese | Language of the report |

## Preconditions

- The request has public-research access or user-provided evidence. If it has neither, stop (see Failure handling).
- Tools: the stocks tools `mcp__stocks__*` for A-share market data, the page-reading tool to read pages, the search tool to find sources (one narrow question per call), and the Flame sandbox for other calculations.
- Open these references before step 1:
  - `references/research-and-sourcing.md`: the fetch layer, the time contract, tiers, the ledger, citations
  - `references/market-data.md`: stage 1, identity, financials, prices
  - `references/company-ranking.md`: stage 2, scope, AI layers, ranking, presets, the report template

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Report | `reports/a7k/<report-date>/run-<UTC-time>/china_top_company.md` | Simplified Chinese unless asked otherwise; the template and the 12,000 code-point limit are in `company-ranking.md` |
| Evidence ledger | `china_top_company_evidence.md` (same directory) | One row per fact, with source, tier, verification, and for a public page the excerpt and what it says |
| Handoff | `china_top_company_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then vintage limits, up to five findings, conclusion and confidence, scenarios, implications, invalidators, gaps, evidence IDs, paths |

## Expectations

- Every fact is fetched through `research-and-sourcing.md` and has a ledger row; nothing is collected outside that layer.
- Every ranked name has its AI exposure confirmed from its own disclosure, not from a concept label or the screen.
- The report states which trading day the quotes are from and the financial period used.
- The result is descriptive research: no investment advice, no target prices, no personalized allocation, no promised outcome.
- A name whose identity is unresolved, or that is ST, suspended or newly listed without enough history, is excluded and listed with the reason.

## Procedure

### Step 1: Prepare the run

- **Input:** the inputs above and the three references.
- **Do:** open the three references; record `report_date`, timezone, `as_of`, and the retrieval time of each source, as the time contract in `research-and-sourcing.md` says; declare the universe, formula and weights before collecting.
- **Output:** the declared setup, written at the top of the ledger.
- **Done when:** `as_of`, scope, layers, `top_x`, `list_size` and the formula with its original weights are stated.
- **If it fails:** a reference cannot be opened: stop with `status: failed` and name the reference.

### Step 2: Collect the market packet (stage 1)

- **Input:** `as_of`, `top_x`, `industries`.
- **Do:**
  1. Call `mcp__stocks__status`. If the cache is empty, or fetching is stopped after a refusal, go to Failure handling.
  2. Call `mcp__stocks__universe` with `as_of`, `top_x` and `industries`.
  3. Compare `quote_date` and `final` with the date you asked for. The cache holds one snapshot per refreshed day, so for a past date it can return the nearest earlier one.
  4. Call `mcp__stocks__screen` with the same `as_of`, `top_x`, `industries` and `list_size`. It picks the latest financial period that at least 70% of the universe had announced by `as_of`, scores quality, growth, valuation and liquidity as percentiles with the fixed weights 40, 25, 20 and 15 (financials ranked among themselves), and returns the top `2 x list_size` names with their component scores and metrics, the names left unscored and why, and a test of each weight moved by 5 points.
  5. Use `mcp__stocks__financials` and `mcp__stocks__quotes` for one company's periods (with the date each was announced) or its latest quote.
  6. Record each result in the ledger with the stocks server as the source (its data comes from Sina, Tencent and Eastmoney's company-data API) and the retrieval time.
- **Output:** the stage-1 market packet in the ledger: identities, the financial vintage, prices, the shortlist and the unscored names.
- **Done when:** the ledger has the universe, `vintage`, `quote_date` and the shortlist, and the report will state the trading day of the quotes.
- **If it fails:** see Failure handling.

### Step 3: Rank (stage 2)

- **Input:** the market packet, `company-ranking.md`.
- **Do:** run `company-ranking.md` on the packet. Confirm each name's AI layer and exposure from its own disclosure. Fetch further operating, competitive or qualitative facts through the sourcing layer and add them to the same ledger. Do not skip stage 1.
- **Output:** the ranking, per layer and per requested preset, with drivers, strongest counter-evidence and invalidators per name.
- **Done when:** every ranked name has an opened source for its exposure; every excluded name is listed with its reason.
- **If it fails:** a name cannot be verified: do not rank it; list it as excluded with the check it failed.

### Step 4: Persist

- **Input:** the report, the ledger, the handoff.
- **Do:** when the host can write safely and the request has no non-public or sensitive material, write the three files named under Outputs. Do not overwrite an existing run. Do not persist credentials, private source text or user-supplied non-public evidence.
- **Output:** the three files.
- **Done when:** all three exist and the handoff's first line is the status.
- **If it fails:** persistence is unavailable: return the three in the reply and say so.

## Failure handling

| Situation | Action | Status |
|---|---|---|
| No user evidence and no public-research access | Stop before collecting | `failed` |
| A reference cannot be opened | Stop and name it | `failed` |
| `mcp__stocks__status` shows an empty cache, or fetching stopped | Write the gap into the handoff, say what was used instead, rank only what can be verified | `incomplete` |
| `quote_date` is not the date asked for | State the day used in the report and the handoff | `complete` if everything else holds |
| A tool call fails | Retry up to three times in all, then keep the accepted work, report the exact gap | `incomplete` |
| A name cannot be verified | Exclude it, list it with the reason | `complete` if the rest holds |

## Limits

- Use the host's public web-reading tools: in AlphaSeek, the search tool to find sources and the page-reading tool to read them.
- Read A-share market data with the stocks tools, not from the outside sources. Do not create an executable collector or install a runtime in the host; run other computations where the host provides code execution (in AlphaSeek, the Flame sandbox).
- Delegate only public read-only research, and only when the host can contain it (Hermes: `delegate_task`; children inherit the parent's capabilities); otherwise run sequential bounded passes.

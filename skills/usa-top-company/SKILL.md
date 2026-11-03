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

# USA top AI companies: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Purpose.** Identify and rank the United States' leading AI companies by AI layer as a source-cited, point-in-time report; in AlphaSeek's a-share workflow, read what about five of them disclose that bears on Chinese suppliers. Do not load files outside this directory; each reference is the source of truth for its topic and is not restated here.

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| `as_of` | no | the latest release or close by the research-start instant | Point-in-time cutoff, with time and timezone; no later facts |
| `companies` | no | the leading companies by layer | A named list (for example MSFT, GOOGL, META, AMZN, NVDA) or a count |
| `layers` | no | all five | Energy and power, hardware, software and platforms, models, applications |
| `preset` | no | none | `core`, `value`, `high-growth` or `emerging`, only when asked for |
| language | no | Simplified Chinese | Language of the report |

## Preconditions

- The request has public-research access or user-provided evidence. If it has neither, stop (see Failure handling).
- Tool: the script `usa-top-company/scripts/sec_filings.py`, run in the Flame sandbox, which reads SEC EDGAR (the crawler cannot: sec.gov refuses it). It needs the support email the chart passes as `ALPHASEEK_SUPPORT_EMAIL` (`support.email`); without it the script stops with a message.
- Tool: the page-reading tool for company pages.
- Open these references before step 1:
  - `references/research-and-sourcing.md`: the fetch layer: the time contract, tiers, user evidence, the ledger, citations
  - `references/market-data.md`: stage 1: identity, financials, prices
  - `references/company-ranking.md`: stage 2: scope, AI layers, ranking, presets, the report template

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Report | `reports/a7k/<report-date>/run-<UTC-time>/usa_top_company.md` | Simplified Chinese; template in `company-ranking.md`; at most 12,000 code points excluding citations and evidence |
| Evidence ledger | `usa_top_company_evidence.md` (same directory) | One row per fact, with source, tier, verification, and for a public page the excerpt and what it says |
| Handoff | `usa_top_company_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then vintage limits, up to five findings, conclusion and confidence, scenarios, implications, invalidators, gaps, evidence IDs, paths |

## Expectations

- Each company's capex and demand statement comes from its latest 10-Q or 10-K (or the 8-K that carries its earnings release) filed on or before `as_of`, with the filing URL, form and filing date in the ledger.
- Dependence on suppliers or customers is stated only from the filing text, with the passage cited; a company without a filing on or before `as_of` is a gap.
- Every ranked company has its AI exposure confirmed from its own disclosure, not from a concept label.
- The report is a ranking or read-through, not a pick: no investment advice, target prices or personalized allocation.

## Procedure

### Step 1: Prepare the run

- **Input:** the request and the three references.
- **Do:** open the references; record `report_date`, timezone and `as_of`; declare the companies, layers and formula with its weights before collecting.
- **Output:** the declared setup at the top of the ledger.
- **Done when:** the companies and the formula are stated.
- **If it fails:** a reference cannot be opened: stop with `status: failed` and name it.

### Step 2: Collect the market packet from SEC filings (stage 1)

- **Input:** the companies, `as_of`, `market-data.md`.
- **Do:**
  1. List each company's latest filings: run the script `usa-top-company/scripts/sec_filings.py` in the sandbox with the arguments `["filings", "NVDA", "MSFT", "--as-of", "YYYY-MM-DD", "--forms", "10-K,10-Q,8-K", "--n", "3"]`.
  2. Read capital expenditure and revenue as XBRL reports them: `args` `["facts", "NVDA", "MSFT", "--as-of", "YYYY-MM-DD"]`.
  3. Read the passages for capex, demand and dependence: `args` `["excerpt", "<filing URL>", "--terms", "capital expenditures,backlog,remaining performance obligations,suppliers", "--max", "8"]`.
  4. Record each result in the ledger with the filing URL, form and filing date.
- **Output:** the stage-1 packet: identities, financial vintages, and each company's capex, demand and dependence statements.
- **Done when:** every named company has its statements with a filing on or before `as_of`, or is recorded as a gap.
- **If it fails:** the script stops for a missing support email: mark the packet `failed` for that reason and stop.

### Step 3: Rank (stage 2)

- **Input:** the packet and `company-ranking.md`.
- **Do:** run `company-ranking.md` on the packet; fetch further operating or qualitative facts through the sourcing layer and add them to the same ledger. Do not skip stage 1.
- **Output:** the ranking per layer and per requested preset, with drivers, counter-evidence and invalidators.
- **Done when:** every ranked company has an opened source for its exposure.
- **If it fails:** a company cannot be verified: exclude it and list it with the reason.

### Step 4: Write the report

- **Input:** the ranking.
- **Do:** follow the Output contract in `company-ranking.md`.
- **Output:** the report text.
- **Done when:** the report is within its limit and every figure cites an evidence ID.

### Step 5: Persist

- **Input:** the report, the evidence ledger and the handoff.
- **Do:** when the host can write safely and the request has no non-public or sensitive material, write the three files named under Outputs. Do not overwrite an existing run. Do not persist credentials, private source text or user-supplied non-public evidence.
- **Output:** `usa_top_company.md`, `usa_top_company_evidence.md` and `usa_top_company_handoff.md` in `reports/a7k/<report-date>/run-<UTC-time>/`.
- **Done when:** all three exist and the first line of the handoff is the status.
- **If it fails:** persistence is unavailable: return the three in the reply and say so.

## Failure handling

| Situation | Action | Status |
|---|---|---|
| No user-provided evidence and no public-research access | Stop before collecting | `failed` |
| A reference cannot be opened | Stop and name the reference | `failed` |
| A tool call fails | Retry; after three attempts in all for the artifact, keep the accepted work and report the exact gap | `incomplete` |
| The SEC script stops: no support email | Mark the packet failed with that reason | `failed` |
| A company has no filing on or before `as_of` | Record the gap for that company | `incomplete` |
| A name cannot be verified | Exclude it and list it with the reason | `complete` if the rest holds |

## Limits

- Do not create an executable collector or install a runtime in the host; run the skill's own script and other computations where the host provides code execution (in AlphaSeek, the Flame sandbox).
- Find sources with the search tool (one narrow factual question per call; an answer without sources is not evidence) and read them with the page-reading tool; the deployment's tool list (`tools.md`, named in the prompt) says which tools they are.
- Delegate only public read-only research, and only when the host can contain it (Hermes: `delegate_task`; children inherit the parent's capabilities); otherwise run sequential bounded passes.

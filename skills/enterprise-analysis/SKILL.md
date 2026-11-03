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

# Enterprise analysis: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Purpose.** Analyze a named organization, product, brand or peer group as a source-cited, point-in-time report: fundamentals, competitive position, peer comparison and, only when requested, a ranking. Do not load files outside this directory; each reference is the source of truth for its topic and is not restated here.

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| `subject` | yes | one legal entity, a cohort, a product or brand, a peer group | What to analyze |
| `mode` | no | enterprise profile | One of the modes in `enterprise-analysis.md`: profile, peer comparison, product or brand profile or comparison, ecosystem map, screen or rank (only when requested) |
| `as_of` | no | the latest release or close by the research-start instant | Point-in-time cutoff, with time and timezone; no later facts |
| language | no | Simplified Chinese | Language of the report |

## Preconditions

- The request has public-research access or user-provided evidence. If it has neither, stop (see Failure handling).
- Tools: the page-reading tool to read company filings and pages (cninfo's `static.cninfo.com.cn` PDFs are fetchable); for A-share companies the stocks tools `mcp__stocks__financials` and `mcp__stocks__quotes` give periods and quotes as of a date; the Flame sandbox for calculations.
- Open these references before step 1:
  - `references/research-and-sourcing.md`: the fetch layer: the time contract, tiers, user evidence, the ledger, citations
  - `references/market-data.md`: stage 1: identity, financials, prices
  - `references/enterprise-analysis.md`: stage 2: modes, ranking, the legal-entity rubric, the report template

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Report | `reports/a7k/<report-date>/run-<UTC-time>/enterprise_analysis.md` | Simplified Chinese; template in `enterprise-analysis.md`; at most 8,000 code points excluding citations and evidence |
| Evidence ledger | `enterprise_analysis_evidence.md` (same directory) | One row per fact, with source, tier, verification, and for a public page the excerpt and what it says |
| Handoff | `enterprise_analysis_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then vintage limits, up to five findings, conclusion and confidence, scenarios, implications, invalidators, gaps, evidence IDs, paths |

## Expectations

- The subject's identity is resolved and unique before any comparison; an entity whose identity is unresolved is not compared, scored or ranked.
- Product and brand facts are kept apart from the owner's financial, governance and valuation facts, and linked explicitly.
- Every fact has a ledger row whose source was opened this run; estimates for private entities are labelled with source, date, range and method.
- All sections of the template are covered; a single-company analysis has no generic score.
- The report is synthesized only after both stages' evidence is validated.
- Descriptive research only: no investment advice, target prices, personalized allocation or promised outcomes.

## Procedure

### Step 1: Prepare the run

- **Input:** the request and the three references.
- **Do:** open the references; record `report_date`, timezone and `as_of`; state the subject and the mode.
- **Output:** the declared setup at the top of the ledger.
- **Done when:** subject, mode and `as_of` are stated.
- **If it fails:** a reference cannot be opened: stop with `status: failed` and name it.

### Step 2: Collect the market packet (stage 1)

- **Input:** the subject, `market-data.md`.
- **Do:** run `market-data.md`: resolve identity, then collect financial vintages and prices, recording each fact in the ledger.
- **Output:** the stage-1 packet: identity, financials, prices.
- **Done when:** identity is unique and the packet is in the ledger.
- **If it fails:** identity cannot be resolved: continue only as an ambiguity-scoped narrative profile, and say so.

### Step 3: Analyze (stage 2)

- **Input:** the packet and `enterprise-analysis.md`.
- **Do:** run `enterprise-analysis.md` in the chosen mode, using the packet; fetch further operating, competitive or qualitative facts through the sourcing layer. Do not skip stage 1.
- **Output:** the analysis, section by section.
- **Done when:** every template section is covered or states what is missing.

### Step 4: Validate and write

- **Input:** both stages' evidence.
- **Do:** validate that each fact in the analysis has a ledger row; then write the report per the Output contract in `enterprise-analysis.md`.
- **Output:** the report text.
- **Done when:** the report is within its limit and every figure cites an evidence ID.

### Step 5: Persist

- **Input:** the report, the evidence ledger and the handoff.
- **Do:** when the host can write safely and the request has no non-public or sensitive material, write the three files named under Outputs. Do not overwrite an existing run. Do not persist credentials, private source text or user-supplied non-public evidence.
- **Output:** `enterprise_analysis.md`, `enterprise_analysis_evidence.md` and `enterprise_analysis_handoff.md` in `reports/a7k/<report-date>/run-<UTC-time>/`.
- **Done when:** all three exist and the first line of the handoff is the status.
- **If it fails:** persistence is unavailable: return the three in the reply and say so.

## Failure handling

| Situation | Action | Status |
|---|---|---|
| No user-provided evidence and no public-research access | Stop before collecting | `failed` |
| A reference cannot be opened | Stop and name the reference | `failed` |
| A tool call fails | Retry; after three attempts in all for the artifact, keep the accepted work and report the exact gap | `incomplete` |
| Identity cannot be resolved | Write an ambiguity-scoped narrative profile; do not compare or score it | `incomplete` |
| A section's evidence is missing | State what is missing in that section; do not pad it | `incomplete` |

## Limits

- Do not create an executable collector or install a runtime in the host; run computations where the host provides code execution (in AlphaSeek, the Flame sandbox).
- Find sources with the search tool (one narrow factual question per call; an answer without sources is not evidence) and read them with the page-reading tool; the deployment's tool list (`tools.md`, named in the prompt) says which tools they are.
- Delegate only public read-only research, and only when the host can contain it (Hermes: `delegate_task`; children inherit the parent's capabilities); otherwise run sequential bounded passes.

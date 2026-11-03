---
name: usa-macro
description: Use when researching the US macroeconomy as of a date: growth and demand, inflation, the labor market, Federal Reserve policy and financial conditions, fiscal position, and trade, as a source-cited, point-in-time macro report with release dates, revisions, and scenarios kept apart from facts.
license: Apache-2.0
metadata:
  hermes:
    tags: [usa, macro, economy, research]
    category: business-finance
    requires_toolsets: []
---

# USA macro economy: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Purpose.** Report on the US macroeconomy as of a date: growth and demand, inflation, the labor market, Federal Reserve policy and financial conditions, fiscal position and trade, with release dates, revisions and scenarios kept apart from facts. Do not load files outside this directory; each reference is the source of truth for its topic and is not restated here.

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| `as_of` | no | the latest release or close by the research-start instant | Point-in-time cutoff, with time and timezone; no later facts |
| window | no | the latest four quarters and the latest twelve months | The reference window the indicators cover |
| indicators | no | the domains in `macro-indicators.md` that apply | The indicators to collect; declare them before collecting |
| language | no | Simplified Chinese | Language of the report |

## Preconditions

- The request has public-research access or user-provided evidence. If it has neither, stop (see Failure handling).
- Tools: the page-reading tool for the policy text and release pages named in `macro-indicators.md`; the Flame sandbox `run_code` tool with `script` `usa-macro/scripts/fred_series.py` for series (the crawler cannot read FRED's CSV).
- Open these references before step 1:
  - `references/research-and-sourcing.md`: the fetch layer: the time contract, tiers, user evidence, the ledger, citations
  - `references/macro-indicators.md`: indicators and sources, vintage and basis rules, the report template

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Report | `reports/a7k/<report-date>/run-<UTC-time>/usa_macro.md` | Simplified Chinese; template in `macro-indicators.md`; at most 10,000 code points excluding citations and evidence |
| Evidence ledger | `usa_macro_evidence.md` (same directory) | One row per fact, with source, tier, verification, and for a public page the excerpt and what it says |
| Handoff | `usa_macro_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then vintage limits, up to five findings, conclusion and confidence, scenarios, implications, invalidators, gaps, evidence IDs, paths |

## Expectations

- Every figure has its value, unit, reference period, release date and basis (level or change, annualised or not, seasonally adjusted or not, real or nominal), and a ledger row whose source was opened this run.
- Only data released on or before `as_of` is used; a first release and a later revision are different observations. FRED serves the current vintage, so a value that may have been revised is labelled `revised`.
- A direction (`accelerating`, `steady`, `slowing`, `unclear`) is called only from at least three observations on one basis, and the strongest evidence against it is given.
- Forecasts, consensus and projections are labelled and kept out of the facts; a scenario is labelled with its assumptions and never stated as a finding.
- Policy statements are quoted from the official text with its date.
- Descriptive research only: no investment advice, trade recommendations, target levels or promised outcomes.

## Procedure

### Step 1: Prepare the run

- **Input:** the request and the two references.
- **Do:** open both references; record `report_date`, timezone and `as_of`; declare the window and the indicators.
- **Output:** the declared setup at the top of the ledger.
- **Done when:** `as_of`, the window and the list of indicators are stated.
- **If it fails:** a reference cannot be opened: stop with `status: failed` and name it.

### Step 2: Collect the series

- **Input:** the declared indicators.
- **Do:**
  1. Run the `run_code` tool with `script` `usa-macro/scripts/fred_series.py` and `args` such as `["DFF", "DGS10", "DGS2", "DTWEXBGS", "GDPC1", "CPIAUCSL", "PCEPILFE", "UNRATE", "PAYEMS", "INDPRO", "--as-of", "YYYY-MM-DD", "--last", "6"]`. It prints each series with what it is, its publisher and the last observations on or before the date.
  2. Cite the publisher, with FRED as the transparent secondary source.
  3. Record each observation in the ledger with value, unit, reference period, release date and basis.
- **Output:** one ledger row per observation.
- **Done when:** every declared series has its observations, or is marked unavailable with the reason.
- **If it fails:** the script fails or returns nothing for a series: record the gap.

### Step 3: Read the policy and release pages

- **Input:** the page list under "Where to read it" in `macro-indicators.md`.
- **Do:** open with the page-reading tool the FOMC statement of the latest meeting, the BEA release and the Treasury rates page for the month; quote policy text with its date.
- **Output:** ledger rows for each page, with quoted text.
- **Done when:** the latest FOMC statement and the latest GDP release on or before `as_of` are recorded.
- **If it fails:** a page cannot be read: record the gap.

### Step 4: Judge the directions

- **Input:** the ledger.
- **Do:** apply the Rules in `macro-indicators.md`.
- **Output:** a direction, its change and period, and the strongest counter-evidence per indicator.
- **Done when:** each call meets the three-observation rule or is `unclear`.

### Step 5: Write the report

- **Input:** the ledger and the judgments.
- **Do:** follow the Output contract in `macro-indicators.md`.
- **Output:** the report text.
- **Done when:** the report is within its limit and every figure cites an evidence ID.

### Step 6: Persist

- **Input:** the report, the evidence ledger and the handoff.
- **Do:** when the host can write safely and the request has no non-public or sensitive material, write the three files named under Outputs. Do not overwrite an existing run. Do not persist credentials, private source text or user-supplied non-public evidence.
- **Output:** `usa_macro.md`, `usa_macro_evidence.md` and `usa_macro_handoff.md` in `reports/a7k/<report-date>/run-<UTC-time>/`.
- **Done when:** all three exist and the first line of the handoff is the status.
- **If it fails:** persistence is unavailable: return the three in the reply and say so.

## Failure handling

| Situation | Action | Status |
|---|---|---|
| No user-provided evidence and no public-research access | Stop before collecting | `failed` |
| A reference cannot be opened | Stop and name the reference | `failed` |
| A tool call fails | Retry; after three attempts in all for the artifact, keep the accepted work and report the exact gap | `incomplete` |
| The FRED script fails for a series | Mark it unavailable with the reason | `incomplete` if a declared series is missing |
| Fewer than three observations on one basis | Call the direction `unclear` | `complete` |

## Limits

- Do not create an executable collector or install a runtime in the host; run the skill's own script and other computations where the host provides code execution (in AlphaSeek, the Flame sandbox).
- Find sources with the search tool (one narrow factual question per call; an answer without sources is not evidence) and read them with the page-reading tool; the deployment's tool list (`tools.md`, named in the prompt) says which tools they are.
- Delegate only public read-only research, and only when the host can contain it (Hermes: `delegate_task`; children inherit the parent's capabilities); otherwise run sequential bounded passes.

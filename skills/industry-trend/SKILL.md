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

# AI industry trend: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Purpose.** Report on how the AI industry moved over the last 12 months, from four streams of evidence (arXiv papers, major companies' news and blogs, acquisitions and investment, government policy), with a history of concepts and practices drawn as diagrams. Do not load files outside this directory; each reference is the source of truth for its topic and is not restated here.

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| `as_of` | no | the latest release or close by the research-start instant | Point-in-time cutoff, with time and timezone; no later facts |
| window | no | the 12 months before `as_of`, as four quarters | The period the streams cover |
| regions | no | United States and China, side by side | Add the EU when a policy item needs it |
| layers | no | energy and power, hardware, software and platforms, models, applications | The layers the report speaks to |
| language | no | Simplified Chinese | Language of the report |

## Preconditions

- The request has public-research access or user-provided evidence. If it has neither, stop (see Failure handling).
- Tools: the script `industry-trend/scripts/arxiv_hf.py`, run in the Flame sandbox, and the page-reading tool for the company, deal and policy pages listed in `industry-trend.md` ("Where to read it").
- Open these references before step 1:
  - `references/research-and-sourcing.md`: the fetch layer: the time contract, tiers, user evidence, the ledger, citations
  - `references/industry-trend.md`: scope, where to read it, the four streams, concepts and practices, diagrams, synthesis, the report template

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Report | `reports/a7k/<report-date>/run-<UTC-time>/industry_trend.md` | Simplified Chinese; template in `industry-trend.md`; at most 10,000 code points excluding citations and evidence |
| Evidence ledger | `industry_trend_evidence.md` (same directory) | One row per fact, with source, tier, verification, and for a public page the excerpt and what it says |
| Handoff | `industry_trend_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then vintage limits, up to five findings, conclusion and confidence, scenarios, implications, invalidators, gaps, evidence IDs, paths |

## Expectations

- All four streams are worked, in order: papers, companies, capital, policy; each ends in a short list of dated findings.
- A layer's direction (`rising`, `flat`, `falling`, `unclear`) is called only when at least two streams point the same way and none of the evidence outweighs them; otherwise it is `unclear` and the report says which streams disagree.
- Each call states the size of the change and the periods compared, and the strongest evidence against it.
- Facts, judgments and scenarios are kept apart; a scenario is labelled, carries its assumptions and failure conditions, and is never stated as a finding.
- 6 to 10 concepts or practices are traced through idea, demo, product, capital and policy, with dates and evidence IDs.
- The diagrams in `industry-trend.md` are drawn from ledger data, each followed by its source table; no point is drawn without a number.
- Descriptive research only: no investment advice, target prices or promised outcomes.

## Procedure

### Step 1: Prepare the run

- **Input:** the request and the two references.
- **Do:** open both references; record `report_date`, timezone and `as_of`; declare the window, regions and layers.
- **Output:** the declared setup at the top of the ledger.
- **Done when:** `as_of`, window, regions and layers are stated.
- **If it fails:** a reference cannot be opened: stop with `status: failed` and name it.

### Step 2: Work stream 1: research papers

- **Input:** `industry-trend.md`, Stream 1.
- **Do:**
  1. Run the script `industry-trend/scripts/arxiv_hf.py` in the sandbox with the arguments `["counts", "--cat", "cs.AI", "--as-of", "YYYY-MM-DD", "--months", "12"]`, one category per run (about a minute), one after another because arXiv limits its request rate, for `cs.AI`, `cs.CL`, `cs.LG`, `cs.CV` and `cs.RO`.
  2. Run it with `args` `["papers", "--month", "YYYY-MM", "--n", "15"]` for the most upvoted papers of each month. If the Hugging Face endpoint cannot be read, add `"--fallback", "arxiv"` to those arguments: the script then returns the month's latest arXiv submissions, each labelled `arXiv fallback`. Keep the label in the ledger: they are not Hugging Face popularity data, so the missing top papers stay a gap.
  3. Group sampled titles and abstracts into themes and count them per quarter, as Stream 1 says.
- **Output:** monthly counts per category, the top papers per month, and the theme counts per quarter, in the ledger.
- **Done when:** the counts cover the window and each theme finding names two papers with arXiv IDs and dates.
- **If it fails:** the script fails: record the gap; do not estimate counts.

### Step 3: Work stream 2: major companies

- **Input:** `industry-trend.md`, Stream 2 and its page list.
- **Do:** open each listed company newsroom, blog or release page with the page-reading tool; list releases, launches, price changes and compute announcements by quarter, with date and URL; tag each with its layer and as `claim` or `independent`.
- **Output:** dated items per company and quarter in the ledger.
- **Done when:** items from at least 6 companies across the regions are recorded, or the gap is stated.
- **If it fails:** a page refuses the crawler (for example `openai.com/news`): use another source for that company.

### Step 4: Work stream 3: acquisitions, investment and startups

- **Input:** `industry-trend.md`, Stream 3.
- **Do:** collect deals with a named counterparty and an amount, in the four groups Stream 3 lists; confirm each from the company's own announcement or a filing; total by quarter and layer as count and amount.
- **Output:** a deal table and the quarterly totals.
- **Done when:** each deal has date, parties, amount, stage and source.
- **If it fails:** an amount is only reported by the press: label it `reported`.

### Step 5: Work stream 4: government policy

- **Input:** `industry-trend.md`, Stream 4 and its page list.
- **Do:** read the Federal Register API, the export-control pages, the Chinese regulator pages and the EU pages listed; record each measure with date, issuing body, instrument, status (`draft`, `adopted`, `in force`), effective date, and whether it supports or restricts a layer.
- **Output:** a measure table per country.
- **Done when:** each measure has its status and the layer it falls on.

### Step 6: Trace concepts and draw the diagrams

- **Input:** the four streams' findings.
- **Do:** choose 6 to 10 concepts; record the date and evidence ID of each stage reached; mark each `emerging`, `accelerating`, `mature`, `fading` or `stalled`; then draw the diagrams in `industry-trend.md` from the ledger, each followed by its source table.
- **Output:** the concept table and the diagrams.
- **Done when:** every drawn point has a number in the ledger.

### Step 7: Synthesize

- **Input:** everything above.
- **Do:** follow Synthesis in `industry-trend.md`: one table per layer with the four streams across, the direction rule, the size of the change, the strongest counter-evidence, the policy headwind and tailwind per country, and the gaps.
- **Output:** the layer table and the judgments.
- **Done when:** every layer has a direction or `unclear` with the reason.

### Step 8: Write the report

- **Input:** the ledger and the synthesis.
- **Do:** follow the Output contract in `industry-trend.md`.
- **Output:** the report text.
- **Done when:** the report is within its limit and every figure cites an evidence ID.

### Step 9: Persist

- **Input:** the report, the evidence ledger and the handoff.
- **Do:** when the host can write safely and the request has no non-public or sensitive material, write the three files named under Outputs. Do not overwrite an existing run. Do not persist credentials, private source text or user-supplied non-public evidence.
- **Output:** `industry_trend.md`, `industry_trend_evidence.md` and `industry_trend_handoff.md` in `reports/a7k/<report-date>/run-<UTC-time>/`.
- **Done when:** all three exist and the first line of the handoff is the status.
- **If it fails:** persistence is unavailable: return the three in the reply and say so.

## Failure handling

| Situation | Action | Status |
|---|---|---|
| No user-provided evidence and no public-research access | Stop before collecting | `failed` |
| A reference cannot be opened | Stop and name the reference | `failed` |
| A tool call fails | Retry; after three attempts in all for the artifact, keep the accepted work and report the exact gap | `incomplete` |
| A stream cannot be worked (a source is unavailable) | Record the gap, call affected layers `unclear` or from the remaining streams only, say which streams were used | `incomplete` |
| Only one stream speaks for a layer | Call the direction `unclear` | `complete` |

## Limits

- Do not create a standing collector or install a runtime in the host; short calls to the public APIs named in `industry-trend.md` (arXiv, Hugging Face daily papers) and the computations run where the host provides code execution (in AlphaSeek, the Flame sandbox).
- Find sources with the search tool (one narrow factual question per call; an answer without sources is not evidence) and read them with the page-reading tool; the deployment's tool list (`tools.md`, named in the prompt) says which tools they are.
- Delegate only public read-only research, and only when the host can contain it (Hermes: `delegate_task`; children inherit the parent's capabilities); otherwise run sequential bounded passes.

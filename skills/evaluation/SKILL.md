---
name: evaluation
description: Use when evaluating a finished run of a research intent: read its reports, handoffs and the measured health of the tools it used, say what is wrong with the report and which part likely caused it (data source, skill instruction, main model, search model), and decide from the measured calls whether the search model should be retrained.
license: Apache-2.0
metadata:
  hermes:
    tags: [evaluation, quality, research]
    category: business-finance
    requires_toolsets: []
---

# Run evaluation: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Purpose.** Evaluate one finished run of an intent: say what is wrong with its report, which part likely caused it, and whether the search model should be retrained. Do not load files outside this directory; `references/evaluation.md` is the source of truth for the checks, the causes, the decision rule and the report template, and is not restated here.

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| The run's reports | yes | `/opt/inputs/a-share/a7k/<date>/run-<time>/` | The final report and each skill's report, evidence and handoff |
| The run's intent file | yes | `/opt/alphaseek/intents/a-share/intent.md` | Source of the run's `budget_minutes` and of the minimums it had to meet |
| The search model's counters | yes | `$ALPHASEEK_SR1_METRICS_URL` | sr1's cumulative `/metrics` |
| The state file | yes | `/opt/data/eval/state.json` | The counters at the last evaluation, to get this window |
| The decision file | yes | `/opt/data/eval/train` | Where the training decision is written |
| language | no | Simplified Chinese | Language of the evaluation |

## Preconditions

- The files above can be read; the host's file and terminal tools are available. This skill uses no web access and no sandbox.
- Open `references/evaluation.md` before step 2.

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Measurements | `/opt/data/eval/eval.json` | JSON from `eval_run.py`: `report` (checks, `time`, `depth`, issues), `search`, `rates` |
| Evaluation | `reports/a7k/<report-date>/run-<UTC-time>/eval.md` | The template in `evaluation.md`; at most 8,000 code points |
| Evidence | `eval_evidence.md` (same directory) | Every finding with the file, heading or figure it rests on |
| Handoff | `eval_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then the training decision and its reason, the findings in order of weight, gaps, paths |
| Training decision | the decision file | Exactly `true` or `false` and nothing else |

## Expectations

- Every finding names its evidence (file and line or heading) and one likely cause (data source, skill instruction, main model, search model or infrastructure), or `unknown`.
- The run is judged against its own intent's budget and minimums, never against the evaluation's.
- `true` is written only when every condition in the decision rule of `evaluation.md` holds; when unsure, `false`.
- Facts, judgments and recommendations are kept apart; a recommendation names the file, skill or setting to change.
- No new facts are collected; the evaluation uses only the files and numbers named above. Descriptive only: no investment advice and no view on the stock.

## Procedure

### Step 1: Measure

- **Input:** the run's reports, the run's intent file, the metrics URL, the state file.
- **Do:** run `python3 <skills>/evaluation/scripts/eval_run.py --reports <reports dir> --sr1-metrics-url "$ALPHASEEK_SR1_METRICS_URL" --state /opt/data/eval/state.json --intent-file <run intent file> --out /opt/data/eval/eval.json` with the terminal tool, on the host and not in the sandbox. Running it again for the same run returns the same window, so a second run is safe.
- **Output:** `/opt/data/eval/eval.json`.
- **Done when:** the file exists and parses, and `report.run` names a run directory.
- **If it fails:** write `false` to the decision file, write `status: failed` in the handoff with the error, and stop.

### Step 2: Read the run

- **Input:** `eval.json`, the run directory it names, the run's intent file.
- **Do:** read the final report, every skill's report, evidence and handoff, and the intent's minimums and completion check; check each item under "Checks" in `evaluation.md`.
- **Output:** a result for each check: pass, fail or not checkable, with its file and line or figure.
- **Done when:** every check has a result.
- **If it fails:** a file is missing: record it as a finding and go on.

### Step 3: Analyze

- **Input:** the check results.
- **Do:** list the findings, rank them by how much each would change the report's conclusion, and give each one likely cause with its evidence.
- **Output:** the ranked findings.
- **Done when:** every finding has evidence and a cause (or `unknown`).

### Step 4: Decide about training

- **Input:** `search` and `rates` in `eval.json`, the causes from step 3, and the newest `/opt/data/bench/*/summary.json` written in the last 14 days, if any (written by the search benchmark, `scripts/search_bench.py`, which has its own workflow; this skill only reads it).
- **Do:** apply "Decision: retrain the search model?" in `evaluation.md`, including its paragraph on the benchmark.
- **Output:** `true` or `false`, and the reason with the counts and the benchmark's decision when there is one.
- **Done when:** the decision follows the rule and the reason cites the call count, the rates and the benchmark's decision, reason and `bench.md` path.

### Step 5: Write the outputs

- **Input:** everything above.
- **Do:** when the host can write safely, write `eval.md`, `eval_evidence.md` and `eval_handoff.md` to `reports/a7k/<report-date>/run-<UTC-time>/`, and the decision to the decision file. Do not overwrite an existing run.
- **Output:** the three files and the decision file.
- **Done when:** all exist, the template's headings are in `eval.md`, and the handoff's first line is the status.
- **If it fails:** persistence is unavailable: return the three in the reply and say so.

## Failure handling

| Situation | Action | Status |
|---|---|---|
| `eval.json` cannot be produced | Write `false` to the decision file and stop | `failed` |
| The run's reports cannot be read | Record which, write `false`, and stop | `failed` |
| A reference cannot be opened | Stop and name it | `failed` |
| The run has no final report | Make it the top finding; evaluate what exists | `incomplete` |
| Fewer than 10 search calls in the window | Write `false`; say the health cannot be judged | `complete` |
| Evidence for a finding is missing | Mark the finding `not checkable`; do not guess | `complete` |
| A tool call fails | Retry; after three attempts in all, keep the accepted work and report the gap | `incomplete` |

## Limits

- Read local files with the host's file and terminal tools; the script runs where the run's files and the counters are.
- Delegate nothing: the evaluation reads a small set of files and decides once.

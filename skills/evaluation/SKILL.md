---
name: evaluation
description: Use when evaluating a finished run of a research intent as a whole: read its final report, the buy plan in it and every skill's report, evidence and handoff, say what is wrong and which part likely caused it (data source, skill instruction, practice or intent, main model, infrastructure), and judge whether a reader could rely on the plan.
license: Apache-2.0
metadata:
  hermes:
    tags: [evaluation, quality, research]
    category: business-finance
    requires_toolsets: []
---

# Run evaluation: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Purpose.** Evaluate one finished run of an intent as a whole report: say what is wrong with it, which part likely caused it, and whether the plan in it can be relied on. Do not load files outside this directory; `references/evaluation.md` is the source of truth for the checks, the causes and the report template, and is not restated here.

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| The run's reports | yes | `report/<intent>/<run>/` | The final report and every other report of the run, with evidence and handoff |
| The run's intent directory | yes | `intents/<intent>/` | `intent.md`: the run's `budget_minutes`, its reports and headings and what the report had to state |
| The run's practice and references | no | `practice.md` and `references/` in the intent directory | Source of the minimums, the content check and the completion check the run followed |
| language | no | Simplified Chinese | Language of the evaluation |

## Preconditions

- The files above can be read; the host's file and terminal tools are available. This skill uses no web access and no sandbox.
- Open `references/evaluation.md` before step 2.

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Measurements | `eval.json` in the run's directory | JSON from `eval_run.py`: `report` (checks, `plan`, `time`, `depth`, `content`, issues) |
| Evaluation | `eval.md` in the run's directory | The template in `evaluation.md`; at most 8,000 code points |
| Evidence | `eval_evidence.md` (same directory) | Every finding with the file, heading or figure it rests on |
| Handoff | `eval_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then the findings in order of weight, gaps, paths |

## Expectations

- The whole report is read: the final report, the plan, and every other report the run wrote with its handoff and ledger (a run may write only the final one).
- Every finding names its evidence (file and line or heading) and one likely cause (data source, skill instruction, practice or intent, main model or infrastructure), or `unknown`.
- The run is judged against its own intent's budget and minimums, never against the evaluation's.
- Facts, judgments and recommendations are kept apart; a recommendation names the file, skill or setting to change.
- No new facts are collected; the evaluation uses only the files and numbers named above. No view on any security: the plan is judged against the evidence in the run.

## Procedure

### Step 1: Measure

- **Input:** the run's reports, the run's intent directory.
- **Do:** run `python3 <skills>/evaluation/scripts/eval_run.py --reports <the intent's report directory> --intent-dir <intent directory>` with the terminal tool, on the host and not in the sandbox.
- **Output:** `eval.json` in the newest run's directory.
- **Done when:** the file exists and parses, and `report.run` names a run directory.
- **If it fails:** write `status: failed` in the handoff with the error, and stop.

### Step 2: Read the whole report

- **Input:** `eval.json`, the run directory it names, the run's intent and practice files.
- **Do:** read the final report and its plan, every skill's report, evidence and handoff, the intent's definition of success and the minimums in the practice's references; check each item under "Checks" in `evaluation.md`.
- **Output:** a result for each check: pass, fail or not checkable, with its file and line or figure.
- **Done when:** every check has a result.
- **If it fails:** a file is missing: record it as a finding and go on.

### Step 3: Analyze

- **Input:** the check results.
- **Do:** list the findings, rank them by how much each would change the report's conclusion or the plan, give each one likely cause with its evidence, and write the overall assessment: whether a reader could rely on the plan, and the distance from the intent's target.
- **Output:** the ranked findings and the overall assessment.
- **Done when:** every finding has evidence and a cause (or `unknown`).

### Step 4: Write the outputs

- **Input:** everything above.
- **Do:** when the host can write safely, write `eval.md`, `eval_evidence.md` and `eval_handoff.md` to the run's directory. Do not overwrite another run.
- **Output:** the three files.
- **Done when:** all exist, the template's headings are in `eval.md`, and the handoff's first line is the status.
- **If it fails:** persistence is unavailable: return the three in the reply and say so.

## Failure handling

| Situation | Action | Status |
|---|---|---|
| `eval.json` cannot be produced | Stop | `failed` |
| The run's reports cannot be read | Record which, and stop | `failed` |
| A reference cannot be opened | Stop and name it | `failed` |
| The run has no final report | Make it the top finding; evaluate what exists | `incomplete` |
| Evidence for a finding is missing | Mark the finding `not checkable`; do not guess | `complete` |
| A tool call fails | Retry; after three attempts in all, keep the accepted work and report the gap | `incomplete` |

## Limits

- Read local files with the host's file and terminal tools; the script runs where the run's files are.
- Delegate nothing: the evaluation reads a small set of files and decides once.

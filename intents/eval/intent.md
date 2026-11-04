---
reports: [eval.md]
sections: [### 发现, ### 检查结果, ### 搜索模型表现, ### 建议]
budget_minutes: 30
style: internal
---

# Intent: eval

The target of the run. How to reach it is the [practice](practice.md), a suggestion: take another way when every expectation below still holds. Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Goal.** Evaluate the latest run of the a-share intent: say what is wrong with its report and which part likely caused it, and decide whether the search model is retrained. The workflow's training step starts only when this intent writes `true` to the decision file.

## Inputs

| Input | Where | Meaning |
|---|---|---|
| The a-share run's reports | `/opt/inputs/a-share/a7k/<date>/run-<time>/` (read-only) | The run to evaluate: the final report and each sub-report, evidence and handoff |
| The a-share intent | `/opt/alphaseek/intents/a-share/intent.md` | Source of the run's `budget_minutes` and of the minimums the run had to meet |
| The search model's counters | `$ALPHASEEK_SR1_METRICS_URL` | sr1's cumulative `/metrics` |
| The previous evaluation's state | `/opt/data/eval/state.json` | The counters at the last evaluation, to get this window |

## Outputs

| Output | Where | Form |
|---|---|---|
| Measurements | `/opt/data/eval/eval.json` | JSON written by the measuring script: `report` (checks, `time`, `depth`, issues), `search` and `rates` |
| Evaluation | `/opt/data/reports/a7k/<date>/run-<time>/eval.md` | The template in `evaluation.md`; headings `### 发现`, `### 检查结果`, `### 搜索模型表现`, `### 建议` |
| Evidence | `eval_evidence.md` (same directory) | Every finding with the file, heading or figure it rests on |
| Handoff | `eval_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then the decision and its reason, the findings in order of weight, gaps, paths |
| Training decision | `/opt/data/eval/train` | Exactly `true` or `false` and nothing else |

## Expectations

- Finished within 30 minutes.
- Every finding names its evidence (file and line or heading) and one likely cause: data source, skill instruction, main model, search model or infrastructure.
- The run is judged against its own intent's budget and minimums, never against this intent's.
- `true` is written only when all three conditions in `evaluation.md` ("Decision: retrain the search model?") hold; when unsure, write `false`.
- No new facts are collected from the web; the evaluation uses only the files and numbers named above.

## Failure statuses

| Situation | Handoff status | Decision file |
|---|---|---|
| The measurement fails | `failed` | `false` |
| The run directory has no final report | `incomplete` (it is the top finding) | by the rule |
| Fewer than 10 search calls in the window | `complete` (the health cannot be judged) | `false` |
| Evidence for a finding is missing | `complete` (the finding is `not checkable`) | by the rule |
| An output file cannot be written | `incomplete` | by the rule |

---
reports: [eval.md]
sections: [### 总体评价, ### 发现, ### 检查结果, ### 建议]
budget_minutes: 30
---

# Intent: eval

The target of the run and what counts as success.

**Goal.** Evaluate the whole report of the latest run of an intent: its final report, the plan in it when it has one, and everything else the run wrote with its evidence and handoffs. Say what is wrong, which part likely caused it, and whether a reader could rely on the report.

## Inputs

| Input | Where | Meaning |
|---|---|---|
| `intent` | the environment variable `ALPHASEEK_INTENT` | The name of the intent whose latest run is evaluated |
| The run's reports | `report/<intent>/<run>/`, the run named in `ALPHASEEK_RUN` when it is set, else the newest run of the intent | The run to evaluate: everything it wrote, the final report first |
| The intent and its practice | `intents/<intent>/` (`intent.md`, `practice.md`, `references/`) | Source of the run's `budget_minutes`, of what the report had to state, and of the minimums and checks the run followed |

## Outputs

| Output | Where | Form |
|---|---|---|
| Measurements | `report/<intent>/<run>/eval.json` | JSON of measurements: `report` (checks, `plan`, `time`, `depth`, `content`, issues) |
| Evaluation | `report/<intent>/<run>/eval.md` (the evaluated run's directory) | The template in `a7k/eval/references/evaluation.md`; headings `### 总体评价`, `### 发现`, `### 检查结果`, `### 建议` |
| Evidence | `eval_evidence.md` (same directory) | Every finding with the file, heading or figure it rests on |
| Handoff | `eval_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then the findings in order of weight, gaps, paths |

## Definition of success

- Finished within 30 minutes.
- The whole report is read, not a sample: the final report and its plan, and everything else the run wrote with its handoffs and ledgers.
- Every finding names its evidence (file and line or heading) and one likely cause: a data source, the instructions the run followed, the target it was given, the model, or infrastructure.
- When the report holds a plan, it is checked against the intent's definition of success: what it must state, its budget, the rules of the market it trades in, its risks and what would change it.
- The run is judged against its own intent's budget and minimums, never against this intent's.
- No new facts are collected from the web; the evaluation uses only the files and numbers named above, and gives no view of its own on any subject of the report.

## Failure statuses

| Situation | Handoff status |
|---|---|
| The measurement fails | `failed` |
| The run directory has no final report | `incomplete` (it is the top finding) |
| Evidence for a finding is missing | `complete` (the finding is `not checkable`) |
| An output file cannot be written | `incomplete` |

---
skills: [evaluation]
reports: [eval.md]
sections: [### 发现, ### 检查结果, ### 搜索模型表现, ### 建议]
budget_minutes: 30
---

# Intent: eval: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Goal.** Evaluate the latest run of the a-share intent: say what is wrong with its report and which part likely caused it, and decide whether the search model is retrained. The workflow's training step starts only when this intent writes `true` to the decision file.

## Inputs

| Input | Where | Meaning |
|---|---|---|
| The a-share run's reports | `/opt/inputs/a-share/a7k/<date>/run-<time>/` (read-only) | The run to evaluate: the final report and each skill's report, evidence and handoff |
| The a-share intent | `/opt/alphaseek/intents/a-share/intent.md` | Source of the run's `budget_minutes` and of the minimums the run had to meet |
| The search model's counters | `$ALPHASEEK_SR1_METRICS_URL` | sr1's cumulative `/metrics` |
| The previous evaluation's state | `/opt/data/eval/state.json` | The counters at the last evaluation, to get this window |

## Preconditions

- The skill `evaluation` is preloaded; open `references/evaluation.md` before step 2.
- Tools: the terminal and the file tools. The Flame sandbox is not needed.

## Outputs

| Output | Where | Form |
|---|---|---|
| Measurements | `/opt/data/eval/eval.json` | JSON written by `eval_run.py`: `report` (checks, `time`, `depth`, issues), `search` and `rates` |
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

## Procedure

### Step 1: Measure (3 minutes)

- **Input:** the run's reports, the a-share intent file, the metrics URL, the state file.
- **Do:** run, with the terminal tool:

  ```sh
  python3 /opt/alphaseek/skills/evaluation/scripts/eval_run.py \
    --reports /opt/inputs/a-share/a7k --sr1-metrics-url "$ALPHASEEK_SR1_METRICS_URL" \
    --state /opt/data/eval/state.json --intent-file /opt/alphaseek/intents/a-share/intent.md \
    --out /opt/data/eval/eval.json
  ```

  Running it again for the same run returns the same window, so a second run is safe.
- **Output:** `/opt/data/eval/eval.json`.
- **Done when:** the file exists and parses, and `report.run` names a run directory.
- **If it fails:** write `status: failed` in the handoff with the error, write `false` to `/opt/data/eval/train`, and stop.

### Step 2: Read the run (7 minutes)

- **Input:** `eval.json`, the run directory named by `report.run`.
- **Do:** read the final report, every skill's report, evidence and handoff, and the a-share intent's Research depth (under Expectations) and the completion check (step 5).
- **Output:** notes for each check in `evaluation.md` (completeness, time, depth, sourcing, verification, consistency, search model health).
- **Done when:** each check has a result (pass, fail or not checkable) with its file and line or figure.
- **If it fails:** a file is missing: record it as a finding and continue with the rest.

### Step 3: Evaluate (10 minutes)

- **Input:** the notes from step 2.
- **Do:** list the findings, rank them by how much each would change the report's conclusion, and give each one likely cause with its evidence.
- **Output:** the ranked findings.
- **Done when:** every finding has evidence and a cause (or `unknown`), and the order is by impact.

### Step 4: Decide about training (2 minutes)

- **Input:** `search` and `rates` in `eval.json`, the causes from step 3.
- **Do:** apply the rule in `evaluation.md` ("Decision: retrain the search model?"): at least 10 calls in the window, the search model is the likely cause, and the failures are not explained by infrastructure or a data source.
- **Output:** `true` or `false`, and the reason.
- **Done when:** the decision follows the rule and the reason cites the counts.

### Step 5: Write the outputs (8 minutes)

- **Input:** everything above.
- **Do:** write `eval.md`, `eval_evidence.md` and `eval_handoff.md` to `/opt/data/reports/a7k/<date>/run-<time>/`; write the decision, `true` or `false` and nothing else, to `/opt/data/eval/train`.
- **Output:** the four files.
- **Done when:** all exist, the four headings are in `eval.md`, and the handoff's first line is the status.
- **If it fails:** a file cannot be written: put its content in the reply and say so.

## Failure handling

| Situation | Action | Status |
|---|---|---|
| `eval_run.py` fails | Write `false` to the decision file and stop | `failed` |
| The run directory has no final report | Record it as the top finding; evaluate what exists | `incomplete` |
| Fewer than 10 search calls in the window | Write `false`; say the health cannot be judged | `complete` |
| Evidence for a finding is missing | Mark the finding `not checkable`; do not guess | `complete` |
| An output file cannot be written | Return its content in the reply | `incomplete` |

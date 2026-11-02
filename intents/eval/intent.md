---
skills: [evaluation]
reports: [eval.md]
sections: [### 发现, ### 检查结果, ### 搜索模型表现, ### 建议]
budget_minutes: 30
---

# Intent: eval

Evaluate the latest run of the a-share intent: what is wrong with its report and which part likely caused it. Runs on the evaluation skill. It runs after the a-share intent in the Argo workflow. It also decides whether the search model is retrained: the workflow's training step starts only when this intent writes `true` to the decision file.

## Inputs

| What | Where |
|---|---|
| The a-share run's reports | `/opt/inputs/a-share/a7k/<date>/run-<time>/` (read-only) |
| Where the measurements go | `/opt/data/eval/` (state of the window, `eval.json`) |

First measure: run

`python3 /opt/alphaseek/skills/evaluation/scripts/eval_run.py --reports /opt/inputs/a-share/a7k --sr1-metrics-url "$ALPHASEEK_SR1_METRICS_URL" --state /opt/data/eval/state.json --intent-file /opt/alphaseek/intents/a-share/intent.md --out /opt/data/eval/eval.json`

with the terminal tool. If it fails, write `status: failed` in the handoff with the error, write `false` to the decision file, and stop.

## Tools

- [flame](../../tools/flame.md) is not needed. Read files with the file and terminal tools

## Output

Write `eval.md`, `eval_evidence.md` and `eval_handoff.md` to `/opt/data/reports/a7k/<date>/run-<time>/` as the skill says. The first line of the handoff is the status. Write the training decision, `true` or `false`, to `/opt/data/eval/train`.

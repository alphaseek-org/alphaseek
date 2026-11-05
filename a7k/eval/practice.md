---
skills: [evaluation]
---

# Practice: eval

A suggested way to reach the target of the [intent](intent.md). The steps are advice, not rules: take another way when every mark of success in the intent holds; the evaluation states the method a reader needs to judge it, not how the run was carried out. Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

## Preconditions

- The skill `evaluation` is preloaded; open `references/evaluation.md` before step 2.
- Tools: the terminal and the file tools. The Flame sandbox is not needed.

## Procedure

### Step 1: Measure (3 minutes)

- **Input:** `$ALPHASEEK_INTENT`, the name of the intent whose run is evaluated; its run directories in `report/$ALPHASEEK_INTENT/`.
- **Do:** run, with the terminal tool:

  ```sh
  python3 skills/evaluation/scripts/eval_run.py --reports "report/$ALPHASEEK_INTENT" --intent-dir "intents/$ALPHASEEK_INTENT"
  ```

  It measures the newest run and writes `eval.json` in that run's directory. Add `--budget <amount>` when the intent gives the run a budget to spend.

- **Output:** `eval.json` in the run's directory, `report/$ALPHASEEK_INTENT/<run>/`.
- **Done when:** the file exists and parses, and `report.run` names a run directory.
- **If it fails:** write `status: failed` in the handoff with the error, and stop.

### Step 2: Read the whole report (12 minutes)

- **Input:** `eval.json`, the run directory named by `report.run`.
- **Do:** read the final report and its plan, then every other report of the run with its evidence and handoff, and the earlier runs of the intent in `report/$ALPHASEEK_INTENT/` (their `eval.md`, handoffs and `eval.json`), with the minimums and the content check in the references of the intent's practice (`intents/$ALPHASEEK_INTENT/references/`), its completion check, and the intent's definition of success beside them. Go through each check in `evaluation.md`.
- **Output:** notes for each check (completeness, time, depth, sourcing, content, verification, consistency, plan, reading, suggestions, execution, history, other reports).
- **Done when:** each check has a result (pass, fail or not checkable) with its file and line or figure.
- **If it fails:** a file is missing: record it as a finding and continue with the rest.

### Step 3: Evaluate (8 minutes)

- **Input:** the notes from step 2.
- **Do:** list the findings, rank them by how much each would change the report's conclusion or the plan, and give each one likely cause with its evidence. Write the overall assessment: whether a reader could rely on the plan, and how far the report is from the intent's target.
- **Output:** the ranked findings and the overall assessment.
- **Done when:** every finding has evidence and a cause (or `unknown`), and the order is by impact.

### Step 4: Write the outputs (7 minutes)

- **Input:** everything above.
- **Do:** write `eval.md`, `eval_evidence.md` and `eval_handoff.md` to the run's directory, `report/$ALPHASEEK_INTENT/<run>/`.
- **Output:** the three files.
- **Done when:** all exist, the four headings are in `eval.md`, and the handoff's first line is the status.
- **If it fails:** a file cannot be written: put its content in the reply and say so.

## Failure handling

| Situation | Action |
|---|---|
| `eval_run.py` fails | Stop with `status: failed` |
| The run directory has no final report | Record it as the top finding; evaluate what exists |
| Evidence for a finding is missing | Mark the finding `not checkable`; do not guess |
| An output file cannot be written | Return its content in the reply |

The status each situation leaves is in the intent's Failure statuses.

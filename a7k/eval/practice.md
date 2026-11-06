---
skills: []
reports: [eval_evidence.md, eval_handoff.md]
---

# Practice: eval

A suggested way to reach the target of the [intent](intent.md). The steps are advice, not rules: take another way when every mark of success in the intent holds; state the method a reader needs to judge the run, not how it was carried out. Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| The run's reports | yes | `report/<intent>/<run>/` | The final report and every other report with evidence and handoffs |
| The original intent | yes | `intents/<intent>/intent.md` | The report names, required headings, budget, target and definition of success |
| The original practice and references | no | `intents/<intent>/practice.md` and `references/` beside it | The minimums, content check and completion rules the run followed |
| Language | no | Simplified Chinese | Language of the evaluation |

## Preconditions

- The run and intent files can be read. Open `a7k/eval/references/evaluation.md` before step 2: it defines the checks, causes and report template.
- The host's terminal and file capabilities are available. The measurement runs where the run's files are.

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Measurements | `eval.json` in the subject run's directory | JSON from `a7k/eval/scripts/eval_run.py`, with deterministic report checks |
| Evaluation | `eval.md` in the same directory | Template in `a7k/eval/references/evaluation.md`; at most 8,000 Unicode code points |
| Evidence | `eval_evidence.md` in the same directory | Every finding with its source file and line or heading |
| Handoff | `eval_handoff.md` in the same directory | First line `status: complete`, `status: incomplete` or `status: failed`; then ranked findings, gaps and output paths |

## Expectations

- Read the whole report with its plan when present, every other report, each handoff and each evidence ledger. A run may write only the final report.
- Judge the run against its own intent's budget and minimums, never the evaluation's.
- Every finding names evidence and one likely cause, or `unknown`. Keep facts, judgments and recommendations distinct; each recommendation names the file, skill or setting to change.
- Give no independent view on a security; judge a plan against the evidence already in the run.

## Procedure

### Step 1: Measure (3 minutes)

- **Input:** `$ALPHASEEK_INTENT`, the intent whose run is evaluated; its run directories in `report/$ALPHASEEK_INTENT/`.
- **Do:**
  - Run, with the terminal tool:

    ```sh
    python3 a7k/eval/scripts/eval_run.py --reports "report/$ALPHASEEK_INTENT" --intent-dir "intents/$ALPHASEEK_INTENT"
    ```

  - Add `--budget <amount>` when the intent gives the run a budget to spend.
  - It measures the run named in `ALPHASEEK_RUN` when set, else the newest, and writes `eval.json` there.

- **Output:** `eval.json` in the run's directory, `report/$ALPHASEEK_INTENT/<run>/`.
- **Done when:** the file exists and parses, and `report.run` names a run directory.
- **If it fails:** write `status: failed` in the handoff with the error, and stop.

### Step 2: Read the whole report (12 minutes)

- **Input:** `eval.json`, the run directory named by `report.run`.
- **Do:**
  - Read the final report and its plan, then every other report of the run with its evidence and handoff.
  - Read the earlier runs in `report/$ALPHASEEK_INTENT/`: their `eval.md`, handoffs and `eval.json`.
  - Read the minimums and content check in the references of the intent's practice (`intents/$ALPHASEEK_INTENT/references/`), its completion check, and the intent's definition of success.
  - Go through each check in `a7k/eval/references/evaluation.md`.
- **Output:** notes for each check (completeness, time, depth, sourcing, content, verification, consistency, plan, reading, suggestions, execution, history, other reports).
- **Done when:** each check has a result (pass, fail or not checkable) with its file and line or figure.
- **If it fails:** a file is missing: record it as a finding and continue with the rest.

### Step 3: Evaluate (8 minutes)

- **Input:** the notes from step 2.
- **Do:**
  - List the findings, ranked by how much each would change the report's conclusion or the plan.
  - Give each one likely cause with its evidence.
  - Write the overall assessment: whether a reader could rely on the plan, and how far the report is from the intent's target.
- **Output:** the ranked findings and the overall assessment.
- **Done when:** every finding has evidence and a cause (or `unknown`), ordered by impact.

### Step 4: Write the outputs (7 minutes)

- **Input:** everything above.
- **Do:**
  - Write `eval.md`, `eval_evidence.md` and `eval_handoff.md` to the run's directory, `report/$ALPHASEEK_INTENT/<run>/`.
  - Use the template in `a7k/eval/references/evaluation.md`; do not overwrite another run.
  - Read the outputs back to verify them.
- **Output:** the three files.
- **Done when:** all exist, the four headings are in `eval.md`, and the handoff's first line is the status.
- **If it fails:** a file cannot be written: put its content in the reply and say so.

## Failure handling

| Situation | Action |
|---|---|
| `eval_run.py` fails | Stop with `status: failed` |
| The run's reports cannot be read | Name the unreadable files and stop with `status: failed` |
| A required reference cannot be read | Name it and stop with `status: failed` |
| The run directory has no final report | Record it as the top finding; evaluate what exists |
| Evidence for a finding is missing | Mark the finding `not checkable`; do not guess |
| A capability call fails | Retry up to three attempts in all; retain accepted work and report remaining gaps with `status: incomplete` |
| An output file cannot be written | Return its content in the reply and mark persistence incomplete |

The status each situation leaves is in the intent's Failure statuses.

## Limits

- Use local run and intent files only; no web access or new facts.
- Delegate nothing: read the files and make one assessment.

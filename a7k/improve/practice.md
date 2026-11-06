---
skills: [code-review]
reports: [improve_handoff.md]
completion_check: scripts/check_proposals.py
---

# Practice: improve

A suggested way to reach the target of the [intent](intent.md). The steps are advice, not rules: take another way when every mark of success in the intent holds. Follows [`docs/runbook-style.md`](../../docs/runbook-style.md). The rules (what to act on, the inventory, simplifying, proposals, concurrency design, the note) are in [`references/improvement.md`](references/improvement.md); the steps say when to apply them.

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| The run | yes | `report/<intent>/<run>/` | The final report, evidence, handoffs, `notes.md`, and `eval.md`, `oppo.md`, `epsilon.md` when they exist; with several models, the same files of each `<step>-<model>/` folder in the run |
| Earlier runs | no | other directories in `report/<intent>/` | Their `notes.md`, handoffs, `eval.md` and `improve.md`, for repeats |
| The intent's own files | yes | `intents/<intent>/` (read-only) | The practice, references, scripts and skills the proposals may change |
| Language | no | Simplified Chinese | Language of the improvement note |

## Preconditions

- Read the run directory, the intent and `a7k/improve/references/improvement.md`.
- Write only under `report/<intent>/<run>/`. Try to run each proposed script remotely through Flame ([`tools/flame.md`](../../tools/flame.md)): `run_code` with the script, and `run_codes` to test several at once. The executor cannot see the run's files, so give it the inputs inline (or let the script fetch its own data). A script that reads the run's files runs locally instead, and the note says which way each ran.
- Delegate independent read-only reviews when sub-agents are available. Each worker gets the target, cutoff, scope, input paths and a 2,000-character limit; the coordinator alone writes proposals.

## Outputs

| Output | Where | Limit |
|---|---|---|
| Improvement note | `improve.md` | Template in the reference; at most 8,000 Unicode code points |
| Proposals | `proposals/intents/<intent>/` | Whole changed files, one proposal per problem |
| Phase inventory | `improve_phases.json` | Schema in the reference |
| Validation result | `improve_validation.json` | Written by the checker, never by hand |
| Handoff | `improve_handoff.md` | First line `status: complete`, `incomplete` or `failed`; then proposals, review passes, gaps, paths |

## Procedure

### Step 1: Review the run and its methods (6 minutes)

- **Input:** the run, the earlier runs, `intents/$ALPHASEEK_INTENT/`. The run is `report/$ALPHASEEK_INTENT/$ALPHASEEK_RUN` when `ALPHASEEK_RUN` is set, else the newest run.
- **Do:**
  - Read the intent, its practice, and its scripts and skills (run or open the relevant ones).
  - Read the handoffs, ledgers (refused or retried sources), `eval.md`, `oppo.md` and `epsilon.md` with their evidence (of every model, when the run has `<step>-<model>/` folders). Mark each challenge supported, disputed or unresolved, and say which models raised it: a point several models raise on their own evidence is stronger, one only a model raises is weighed on its evidence, and models that differ leave it unresolved; never settle it by counting models. Name any missing report.
  - Split independent reviews (source coverage, candidate coverage, method and concurrency) across workers when possible; otherwise do them in turn and say so.
  - List each problem with its file and line. Mark repeats (earlier runs, work done by hand twice) and each Suggestion of the intent the run did not cover, as "Which problems to act on" says.
- **Output:** a problem list with file and line, the existing scripts and skills, coverage and concurrency gaps, and occurrence positions per research responsibility (distinct events only).
- **Done when:** every problem has a file and a line, and the missing reports and any serial fallback are recorded.
- **If it fails:** a file is missing: record it as a problem and go on.

### Step 2: Choose what to fix (4 minutes)

- **Input:** the problem list and `intents/$ALPHASEEK_INTENT/`.
- **Do:**
  - Keep a problem only when its fix lies in `intents/$ALPHASEEK_INTENT/`; list system, data-source, rate-limit and model problems with the ones that get no proposal, each with its reason.
  - If the intent has no practice, plan one first.
  - Classify each phase of the effective practice and draft its inventory row, including its script, skill or inline decision, as "Phase inventory" says.
  - Apply "Simplify" to what exists and to what you plan to add.
  - Plan what is missing (phases, methods, independent work) as "Proposals" and "Design" say.
- **Output:** the problems worth a proposal, each with its cause, target file, artifact action and design, and the draft inventory rows.
- **Done when:** each added phase answers an evidenced gap and names its dependency, work unit, output, join and check.

### Step 3: Write and test the proposals (10 minutes)

- **Input:** the chosen problems.
- **Do:**
  - Write each proposal as a whole file under `report/$ALPHASEEK_INTENT/<run>/proposals/intents/$ALPHASEEK_INTENT/` at its own path.
  - Write a changed or new practice with its steps, artifacts, work units and serial fallback as "Design" says.
  - Run each script and its test on the run's inputs, remotely through Flame first (inputs inline; independent scripts together with `run_codes`) and locally when it needs the run's files or Flame is unavailable; keep what it printed and where it ran. Record the outcome in the phase's `capability` (availability, evidence, fallback).
  - Write `improve_phases.json` with a row for every Step heading of the effective practice.
  - Declare every used skill in the practice's `skills:` and make a step use it.
- **Output:** the proposals, `improve_phases.json` and the test results.
- **Done when:** each proposal has its test result or says why it has none, every phase has a row, and every artifact exists or is proposed and has a consumer.
- **If it fails:** a test fails: keep the proposal, mark it untested, give the error.

### Step 4: Review and fix the proposals (6 minutes)

- **Input:** the proposals and the run files they answer.
- **Do:**
  - Simplify first: apply "Simplify" to the proposed files and to the intent's existing scripts and skills, proposing whole shortened or merged files. List each file that can be deleted in the note (the apply step deletes nothing).
  - Review the proposals as a set with the `code-review` skill, as a feature (new script, skill or step) or a fix (a changed file).
  - You may edit the proposals: they are this step's own output and nothing is applied until a person reviews. Fix every Blocker, High and Medium finding, rerun the script tests, and review again.
  - Stop when a pass finds no Blocker, High or Medium issue, after four passes, or when the time is used. Keep finding IDs across passes. List Low findings without fixing them.
  - Never fix a finding by lowering a minimum, skipping a check or hiding a gap. A finding that needs the reviewing person's decision stays open with its options.
  - Do not edit the repository.
- **Output:** the revised proposals; each pass's findings by ID and severity, and what was done, for the handoff.
- **Done when:** the last pass has no Blocker, High or Medium finding; otherwise each one left is listed with its ID and reason and the handoff is `incomplete`.
- **If it fails:** the skill cannot be read or run: review the proposals yourself against its severities and say so in the handoff.

### Step 5: Write the outputs (4 minutes)

- **Input:** everything above.
- **Do:**
  - Run the checker, read `improve_validation.json`, fix every issue, and rerun until `ok` is true; rerun after any change to a proposal:

    ```sh
    python3 a7k/improve/scripts/check_proposals.py --run "report/$ALPHASEEK_INTENT/<run>" --intent-dir "intents/$ALPHASEEK_INTENT"
    ```

  - Never edit or fake the validation result. If the checker cannot run, mark the handoff `failed`; if issues remain or time runs out, mark it `incomplete` and keep the issues.
  - Write `improve.md` (template in the reference, with `### 步骤与并发设计`) and `improve_handoff.md`.
  - Read the outputs back and check each proposal path and test result.
- **Output:** the note, the inventory, the validation result and the handoff, beside the proposals.
- **Done when:** the five headings are in `improve.md`, the inventory covers every phase, the checker says `ok: true` for the current proposals, and the handoff status matches the remaining gaps.
- **If it fails:** a file cannot be written: return its content in the reply and say so.

## Failure handling

| Situation | Action |
|---|---|
| The reference cannot be read | Name it and stop with `status: failed` |
| The run has no final report | Record it as the top problem; work from what exists |
| Nothing is fixable in the repository | Write the inventory for the existing practice and the note with no proposal; the checks still run |
| A review pass still finds a Blocker, High or Medium issue after four passes or at the time limit | List each by ID and reason in the note's gaps and the handoff; `incomplete` |
| The inventory, a script or skill file or the practice mapping is invalid | Read the checker's issues, fix and rerun; unresolved issues leave `incomplete` and block application |
| A deployment capability is unavailable or unknown | Record the evidence or the uncertainty and a fallback; a blocked phase is a gap or a system finding, never assumed available |
| The checker cannot run | Keep its error; `failed` |
| A capability call fails | Retry up to three attempts in all; keep accepted work and report the gaps; `incomplete` |
| An output cannot be written | Return its content in the reply; `incomplete` |

The status each situation leaves is in the intent's Failure statuses.

## Limits

- The repository stays read-only. Missing shared capabilities (tools, Flame, servers, the runner, deployment configuration) are findings for development, never proposals.
- Workers return bounded findings; the coordinator alone writes and validates one consistent proposal set. Do not delegate shared proposal writes or dependent work as if it were independent.

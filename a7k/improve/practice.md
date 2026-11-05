---
skills: [improvement]
---

# Practice: improve

A suggested way to reach the target of the [intent](intent.md). The steps are advice, not rules: take another way when every mark of success in the intent holds. Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

## Preconditions

- The skill `improvement` is preloaded; open `references/improvement.md` before step 2.
- Tools: the terminal and file tools to read the run and the repository, and the Flame sandbox ([`tools/flame.md`](../../tools/flame.md)) to test a script.

## Procedure

### Step 1: Read the run (7 minutes)

- **Input:** `$ALPHASEEK_INTENT`, the name of the intent; the newest run directory in `report/$ALPHASEEK_INTENT/`, with its `eval.md` when it exists, and the earlier run directories there (each one's `notes.md`, handoffs, `eval.md` and `improve.md`).
- **Do:** read the handoffs for gaps and failures, the ledgers for refused or retried sources, and the evaluation's findings; list each problem with its file and line, and mark the ones that also occurred in an earlier run (and the work done by hand in more than one run) as "Repeats" in `improvement.md` says. Read the intent's Suggestions section (`intents/$ALPHASEEK_INTENT/intent.md`) and check each suggestion against the reports as "Suggestions not followed" in `improvement.md` says; a suggestion the run did not cover is a problem too.
- **Output:** the problem list.
- **Done when:** every problem has a file and a position.
- **If it fails:** a file is missing: record it as a problem and go on.

### Step 2: Choose what to fix (5 minutes)

- **Input:** the problem list, and `intents/$ALPHASEEK_INTENT/`: its practice, references and instructions.
- **Do:** apply "Which problems to act on" in `improvement.md`: only a problem whose fix lies in `intents/$ALPHASEEK_INTENT/` gets a proposal; one in the system (the steps, the runner, the evaluation, the shared instructions and descriptions) is listed with the problems that get none. If `intents/$ALPHASEEK_INTENT/practice.md` does not exist, the first thing to add is the practice. Whether or not there is one, look for what is missing: a reusable method the run needed and does not exist, or work the run did by hand and repeated, which a skill of its own would do better. Plan what to add with "Generating what is missing" in `improvement.md`, from `notes.md`, the reports and the handoffs of the run, and look first at the skills of the intent that already exist: extend one before adding another.
- **Output:** the problems worth a proposal, each with its cause and target file.
- **Done when:** the rest are listed under the note's heading for problems with no proposal, each with its reason.

### Step 3: Write and test the proposals (13 minutes)

- **Input:** the chosen problems.
- **Do:** for a missing practice, a missing skill or other missing instructions, generate them as "Generating what is missing" in `improvement.md` says, under `report/$ALPHASEEK_INTENT/<run>/proposals/intents/$ALPHASEEK_INTENT/`. For each other problem, write the smallest change: the whole changed file (a skill's too), or a script, under `report/$ALPHASEEK_INTENT/<run>/proposals/intents/$ALPHASEEK_INTENT/` at its own path; run each script in the sandbox on the run's inputs.
- **Output:** the proposals and their test results.
- **Done when:** each proposal has its test result or says why it has none.
- **If it fails:** a test fails: keep the proposal, mark it untested, and give the error.

### Step 4: Write the outputs (5 minutes)

- **Input:** everything above.
- **Do:** write `improve.md` and `improve_handoff.md` to the run's directory.
- **Output:** the two files.
- **Done when:** the four headings are in `improve.md` and the handoff's first line is the status.
- **If it fails:** a file cannot be written: return its content in the reply and say so.

## Failure handling

| Situation | Action |
|---|---|
| The run has no final report | Record it as the top problem; work from what exists |
| Nothing is fixable in the repository | Write the note with no proposal |
| A script test fails | Mark the proposal untested; give the error |
| An output file cannot be written | Return its content in the reply |

The status each situation leaves is in the intent's Failure statuses.

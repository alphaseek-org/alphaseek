---
skills: [improvement]
---

# Practice: improve

A suggested way to reach the target of the [intent](intent.md). The steps are advice, not rules: take another way when it meets every expectation of the intent. Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

## Preconditions

- The skill `improvement` is preloaded; open `references/improvement.md` before step 2.
- Tools: the terminal and file tools to read the run and the repository, the skill tool to stage a skill change, and the Flame sandbox ([`tools/flame.md`](../../tools/flame.md)) to test a script.

## Procedure

### Step 1: Read the run (7 minutes)

- **Input:** the newest run directory under `/opt/data/reports/a7k/`, and its `eval.md` when it exists.
- **Do:** read the handoffs for gaps and failures, the ledgers for refused or retried sources, and the evaluation's findings; list each problem with its file and line.
- **Output:** the problem list.
- **Done when:** every problem has a file and a position.
- **If it fails:** a file is missing: record it as a problem and go on.

### Step 2: Choose what to fix (5 minutes)

- **Input:** the problem list, the skills and tool descriptions the run used.
- **Do:** apply "Which problems to act on" in `improvement.md`.
- **Output:** the problems worth a proposal, each with its cause and target file.
- **Done when:** the rest are listed under the note's heading for problems with no proposal, each with its reason.

### Step 3: Write and test the proposals (13 minutes)

- **Input:** the chosen problems.
- **Do:** for each, write the smallest change: stage a skill edit with the skill tool, or write a script or patch under `/opt/data/proposals/<run>/`; run each script in the sandbox on the run's inputs.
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

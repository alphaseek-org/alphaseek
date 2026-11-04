---
name: improvement
description: Use when turning the findings of an evaluated run into reviewable proposals to improve the skills, the tool descriptions and the sandbox scripts the run used: find the failures that repeat, write each fix as a staged skill change or a patch, test any script in the sandbox, and never apply a change.
license: Apache-2.0
metadata:
  hermes:
    tags: [improvement, quality, skills]
    category: business-finance
    requires_toolsets: []
---

# Run improvement: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Purpose.** Read one finished run and its evaluation, find what went wrong that a change to a skill, a tool description or a script would prevent, and write each change as a proposal a person can review. Do not load files outside this directory; `references/improvement.md` is the source of truth for what a proposal is, how to test one and what never to propose, and is not restated here.

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| The run's reports | yes | `/opt/data/reports/a7k/<date>/run-<time>/` | The final report and each skill's report, evidence and handoff |
| The evaluation | no | `eval.md` in the same directory | Findings with their likely cause; without it, find the problems from the handoffs and ledgers |
| The repository | yes | `/opt/alphaseek/` (read-only) | The skills, the intents and the tool descriptions the run used |
| language | no | Simplified Chinese | Language of the note |

## Preconditions

- The files above can be read. Open `references/improvement.md` before step 2.
- Skill and memory writes are staged for review, not applied (`skills.write_approval`); a script can be tested in the sandbox.

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Improvement note | `reports/a7k/<date>/run-<time>/improve.md` | The template in `improvement.md`; at most 8,000 code points |
| Proposals | staged skill writes (`$HERMES_HOME/pending/skills/`) and patch files in `/opt/data/proposals/<run>/` | One proposal per problem; each names what it fixes |
| Handoff | `improve_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then the proposals, the gaps, the paths |

## Expectations

- Every proposal names the finding it answers, the run file that shows it, the file it changes and the check that would show the change worked.
- A proposal that adds or changes a script has been run in the sandbox on the run's own inputs, and the note says what it printed.
- Nothing is applied: the repository is read-only and a staged write waits for a person.
- No proposal weakens a check (the content check, the completion rule, a minimum) or removes a source's limit.

## Procedure

### Step 1: Read the run

- **Input:** the run's reports and, when it exists, `eval.md`.
- **Do:** list the problems the run reports about itself (gaps, refusals, retries, tasks that failed) and those the evaluation names; keep each with its file and line.
- **Output:** a list of problems.
- **Done when:** each problem has a file and a position.
- **If it fails:** a file is missing: note it and go on.

### Step 2: Find what repeats

- **Input:** the problems, the skills and tool descriptions the run used.
- **Do:** apply "Which problems to act on" in `improvement.md`; open the skill or description that the problem touches and say whether it is silent, wrong or ignored.
- **Output:** the problems worth a proposal, each with its cause.
- **Done when:** every kept problem has a cause and a target file.

### Step 3: Write and test each proposal

- **Input:** the kept problems.
- **Do:** for a skill change, stage it with the skill tool; for a script, write it, run it in the sandbox on the run's inputs, and keep its output; for anything else, write a patch file. Follow "Proposals" in `improvement.md`.
- **Output:** the proposals.
- **Done when:** each proposal has its test result or says why it has none.

### Step 4: Write the note

- **Input:** everything above.
- **Do:** write `improve.md` and `improve_handoff.md` to the run's directory.
- **Output:** the two files.
- **Done when:** the template's headings are in `improve.md` and the handoff's first line is the status.

## Failure handling

| Situation | Action | Status |
|---|---|---|
| A reference cannot be opened | Stop and name it | `failed` |
| The run has no final report | Make it the top problem; work from what exists | `incomplete` |
| No problem repeats or has a fix in the repository | Say so; write no proposal | `complete` |
| A script test fails | Keep the proposal as a draft marked untested, with the error | `complete` |
| A tool call fails | Retry; after three attempts in all, keep the accepted work and report the gap | `incomplete` |

## Limits

- The repository is read-only; a staged skill write is the only way a skill changes.
- Delegate nothing: the note reads a small set of files and decides once.

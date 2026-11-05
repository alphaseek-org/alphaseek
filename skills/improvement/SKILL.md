---
name: improvement
description: Use when turning the findings of an evaluated run into reviewable proposals to improve an intent's own practice, references and skills: find the failures that repeat, write each fix as the whole changed file (a skill of the intent too), test any script in the sandbox, and never apply a change.
license: Apache-2.0
metadata:
  hermes:
    tags: [improvement, quality, skills]
    category: business-finance
    requires_toolsets: []
---

# Run improvement: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Purpose.** Read one finished run and its evaluation, find what went wrong that a change inside the intent would prevent, or what is missing (a practice, the skills it needs), and write each change or addition as a proposal a person can review. Do not load files outside this directory; `references/improvement.md` is the source of truth for what a proposal is, how to test one and what never to propose, and is not restated here.

## Inputs

| Input | Required | Default or example | Meaning |
|---|---|---|---|
| The run's reports | yes | `report/<intent>/<run>/` | The final report and every other report of the run, with evidence and handoff |
| The run's notes | no | `notes.md` in the run's directory | The steps the run took, in order, with the sources and tools that worked and failed: the material a practice is generated from |
| The evaluation | no | `eval.md` in the same directory | Findings with their likely cause; without it, find the problems from the handoffs and ledgers |
| The intent's own | yes | `intents/<intent>/` (read-only) | The practice, references and skills the proposals change; nothing outside it is changed |
| language | no | Simplified Chinese | Language of the note |

## Preconditions

- The files above can be read. Open `references/improvement.md` before step 2: it also says how to generate a practice, a skill or other instructions when the intent has no practice, or the run needed a method that does not exist yet.
- A skill of the intent is a file of `intents/<intent>/skills/` like any other and is proposed as a whole file; a script can be tested in the sandbox.

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Improvement note | `improve.md` in the run's directory | The template in `improvement.md`; at most 8,000 code points |
| Proposals | The changed files, whole, in `proposals/` in the run's directory, at their own paths (`proposals/intents/<intent>/skills/<name>/SKILL.md`) | One proposal per problem; each names what it fixes |
| Handoff | `improve_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then the proposals, the gaps, the paths |

## Expectations

- Every proposal names the finding it answers, the run file that shows it, the file it changes and the check that would show the change worked.
- A proposal that adds or changes a script has been run in the sandbox on the run's own inputs, and the note says what it printed.
- Nothing is applied: the repository is read-only and the proposals wait for a person.
- No proposal weakens a check (the content check, the completion rule, a minimum) or removes a source's limit.

## Procedure

### Step 1: Read the run

- **Input:** the run's reports and, when it exists, `eval.md`.
- **Do:** list the problems the run reports about itself (gaps, refusals, retries, tasks that failed) and those the evaluation names; keep each with its file and line.
- **Output:** a list of problems.
- **Done when:** each problem has a file and a position.
- **If it fails:** a file is missing: note it and go on.

### Step 2: Find what repeats

- **Input:** the problems, and what is in `intents/<intent>/`.
- **Do:** apply "Which problems to act on" in `improvement.md`; open the skill or description that the problem touches and say whether it is silent, wrong or ignored.
- **Output:** the problems worth a proposal, each with its cause.
- **Done when:** every kept problem has a cause and a target file.

### Step 3: Write and test each proposal

- **Input:** the kept problems.
- **Do:** for a script, write it, run it in the sandbox on the run's inputs, and keep its output; for anything else, write the whole changed file at its own path under `proposals/`. Follow "Proposals" in `improvement.md`.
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

- The repository is read-only; a proposal under `proposals/` is the only way a file of the intent changes.
- Delegate nothing: the note reads a small set of files and decides once.

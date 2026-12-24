---
reports: [improve.md, improve_phases.json]
sections: [### 问题与原因, ### 建议, ### 步骤与并发设计, ### 不提出建议的问题, ### 缺口]
budget_minutes: 30
---

# Intent: improve

The target of the run and what counts as success.

**Goal.** Turn the problems of the latest run of an intent into proposals to improve what the run was built on, each a change to the intent's own practice, references and instructions that a person reviews and that would have prevented a problem. The run itself changes nothing.

## Inputs

| Input | Where | Meaning |
|---|---|---|
| `intent` | the environment variable `ALPHASEEK_INTENT` | The name of the intent whose latest run is improved from |
| The run | `report/<intent>/<run>/`, the run named in `ALPHASEEK_RUN` when it is set, else the newest run of the intent | The final report and everything else the run wrote: evidence, handoffs, `notes.md`, and `eval.md`, `oppo.md` and `epsilon.md` with their evidence and handoffs when available (when the steps ran on several models, each model's reports are in `<step>-<model>/` in the run) |
| The intent's own | `intents/<intent>/` (read-only) | The only place the proposals change: its practice, references and instructions. What the run was built on beyond that (the steps, the runner, the evaluation, the shared instructions and descriptions) is read, never changed |

## Outputs

| Output | Where | Form |
|---|---|---|
| Improvement note | `report/<intent>/<run>/improve.md` | The template in `a7k/improve/references/improvement.md`; headings `### 问题与原因`, `### 建议`, `### 步骤与并发设计`, `### 不提出建议的问题`, `### 缺口` |
| Proposals | `report/<intent>/<run>/proposals/`, laid out as in the repository (`proposals/intents/<intent>/practice.md`) | One per problem: a change to, or an addition to, `intents/<intent>/` |
| Phase inventory | `improve_phases.json` (same directory) | Every phase of the effective practice: its inputs and outputs, occurrence evidence, the reusable artifact it uses or adds, and what it needs from the deployment |
| Validation result | `improve_validation.json` (same directory) | The machine check of the inventory and the proposed artifacts, with unresolved issues |
| Handoff | `improve_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then the proposals, the review passes, the gaps, the paths |

## Definition of success

- Finished within 30 minutes.
- Every proposal names the problem it answers, the run file that shows it, the file it changes and the check that would show it worked.
- A proposed script was run on the run's own inputs, and the note says what it printed; one that could not be tested is marked untested.
- Nothing is applied: only the note, the inventory, the validation result, the handoff and the proposals are written, in the run's directory.
- No proposal lowers a minimum, skips a check, relaxes the completion rule or hides a gap. A problem that a data source, a rate limit or the model caused is reported and gets no proposal; nor does a problem in the system itself (the steps, the runner, the evaluation, the shared instructions): it is a finding for the development of AlphaSeek.
- The proposals add what is missing, on every run: a practice when there is none, a method the run needed or did by hand, a phase the target needs and the run lacks, independent work done serially. What they add is generated from what the run did, extends what exists, and does not weaken the intent's definition of success.
- Every research phase with stable inputs and outputs and at least two evidenced occurrences uses a reusable artifact. It is a script (deterministic work in code, returning a short result) or a written method (judgment and a procedure to follow, loaded into the agent's context each time, so kept short); the reason for the choice is stated.
- The inventory covers every phase of the effective practice. Each phase states its kind, inputs, outputs, occurrences cited from real run files, the chosen artifact and the reason, and what it needs from the deployment: identifiers observed in the run, availability evidence, limits and a fallback. Unknown stays unknown; nothing is assumed available.
- Each proposed workflow states its phases, dependencies, independent work units, bounded concurrency, outputs, joins and acceptance checks. Benefits are estimates until measured; where concurrency is unavailable there is a serial fallback.
- The proposals keep the intent as small as it can be: every script and written method does one thing, overlapping ones are merged, one that a script makes needless is dropped from the practice, and nothing in it does nothing for the target. A change that makes the intent larger says what it replaces or why nothing can be removed.
- The proposals are reviewed with the code-review method and fixed, pass after pass, until a pass finds no Blocker, High or Medium issue in them; the handoff gives the number of passes and every finding left, by ID.
- A complete handoff requires a passing machine check of the inventory, the practice and the proposed artifacts; the handoff's own claim does not excuse a failed check, and unresolved issues are not applied.
- Challenges and overlooked candidates are weighed when their reports exist: a disputed finding is resolved against its evidence or left unresolved, an exploratory candidate is never treated as verified, and a failed mandatory criterion never justifies weakening it.
- No new facts are collected from the web.

## Failure statuses

| Situation | Handoff status |
|---|---|
| The run has no final report | `incomplete` (it is the top problem) |
| No supported gap can be fixed inside the intent | `complete`, with no proposal, only when the inventory and the checks pass |
| The inventory or a required artifact is missing or invalid | `incomplete`; the proposals are not applied |
| A review of the proposals still finds a Blocker, High or Medium issue | `incomplete`; the findings left are listed and the proposals are not applied |
| The machine check cannot run | `failed`; no claim of complete validation |
| A proposed script fails its test | `complete` only when the checks pass; the proposal is marked untested |
| An output file cannot be written | `incomplete` |

---
reports: [improve.md]
sections: [### 问题与原因, ### 建议, ### 不提出建议的问题, ### 缺口]
budget_minutes: 30
---

# Intent: improve

The target of the run and what counts as success.

**Goal.** Turn the problems of the latest run of an intent into proposals to improve what the run was built on, each a change to the intent's own practice, references and instructions that a person reviews and that would have prevented a problem. The run itself changes nothing.

## Inputs

| Input | Where | Meaning |
|---|---|---|
| `intent` | the environment variable `ALPHASEEK_INTENT` | The name of the intent whose latest run is improved from |
| The run and its evaluation | `report/<intent>/<run>/`, the newest run of the intent | The final report and everything else the run wrote, with evidence, handoffs and `notes.md` (the steps the run took), and `eval.md` when the run was evaluated |
| The intent's own | `intents/<intent>/` (read-only) | The only place the proposals change: the intent's practice, its references and the instructions that live with it. What the run was built on beyond that (the steps, the runner, the evaluation, the shared instructions and descriptions) is read, never changed |

## Outputs

| Output | Where | Form |
|---|---|---|
| Improvement note | `report/<intent>/<run>/improve.md` (the run's directory) | The template in `improvement.md`; headings `### 问题与原因`, `### 建议`, `### 不提出建议的问题`, `### 缺口` |
| Proposals | Changed files (whole), patches, scripts and new files under `report/<intent>/<run>/proposals/`, laid out as they would be in the repository (`proposals/intents/<intent>/practice.md`) | One per problem; each is a change to, or an addition to, `intents/<intent>/` |
| Handoff | `improve_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then the proposals, the gaps, the paths |

## Definition of success

- Finished within 30 minutes.
- Every proposal names the problem it answers, the run file that shows it, the file it changes and the check that would show it worked.
- A proposed script was run on the run's own inputs, and the note says what it printed; a script that could not be tested is marked untested.
- Nothing is applied: no file of the repository is changed and nothing is written outside the proposals.
- A proposal never lowers a minimum, skips a check, relaxes the completion rule or hides a gap.
- A problem that a data source, a rate limit or the model caused is reported and gets no proposal. So is a problem in the system itself, such as the steps, the runner, the evaluation or the shared instructions: it is reported as a finding for the development of AlphaSeek, and no proposal changes it.
- The proposals add what is missing, on any run and not only the first. When the intent has no practice, they include one; when the run needed a reusable method that does not exist yet, or did by hand work that a method of its own would do better, they include that method and the change that makes the practice use it. What they add is generated from what the run did (its notes, its reports and their handoffs), is checked against the run, does not repeat what already exists (they extend it instead), and does not weaken the intent's definition of success.
- No new facts are collected from the web.

## Failure statuses

| Situation | Handoff status |
|---|---|
| The run has no final report | `incomplete` (it is the top problem) |
| No problem repeats or can be fixed in the repository | `complete`, with no proposal |
| A proposed script fails its test | `complete`, the proposal marked untested |
| An output file cannot be written | `incomplete` |

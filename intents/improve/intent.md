---
reports: [improve.md]
sections: [### 问题与原因, ### 建议, ### 不提出建议的问题, ### 缺口]
budget_minutes: 30
style: internal
---

# Intent: improve

The target of the run. How to reach it is the [practice](practice.md), a suggestion: take another way when every expectation below still holds. Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Goal.** Turn the problems of the latest a-share run into proposals to improve the skills, tool descriptions and scripts it used, as changes a person reviews. The run itself changes nothing.

## Inputs

| Input | Where | Meaning |
|---|---|---|
| The run | `/opt/data/reports/a7k/<date>/run-<time>/` (the newest) | The final report and each sub-report, evidence and handoff |
| The evaluation | `eval.md` in the same directory, when present | Findings with their likely cause |
| The repository | `/opt/alphaseek/` (read-only) | The intents, skills and tool descriptions the run used |

## Outputs

| Output | Where | Form |
|---|---|---|
| Improvement note | `/opt/data/reports/a7k/<date>/run-<time>/improve.md` | The template in `improvement.md`; headings `### 问题与原因`, `### 建议`, `### 不提出建议的问题`, `### 缺口` |
| Proposals | staged skill writes, and patch and script files under `/opt/data/proposals/<run>/` | One per problem |
| Handoff | `improve_handoff.md` (same directory) | First line `status: complete`, `status: incomplete` or `status: failed`; then the proposals, the gaps, the paths |

## Expectations

- Finished within 30 minutes.
- Every proposal names the problem it answers, the run file that shows it, the file it changes and the check that would show it worked.
- A proposed script was run on the run's own inputs, and the note says what it printed; a script that could not be tested is marked untested.
- Nothing is applied: no file of the repository is changed and no skill is written outside the staged writes.
- A proposal never lowers a minimum, skips a check, relaxes the completion rule or hides a gap.
- A problem that a data source, a rate limit or the model caused is reported and gets no proposal.
- No new facts are collected from the web.

## Failure statuses

| Situation | Handoff status |
|---|---|
| The run has no final report | `incomplete` (it is the top problem) |
| No problem repeats or can be fixed in the repository | `complete`, with no proposal |
| A proposed script fails its test | `complete`, the proposal marked untested |
| An output file cannot be written | `incomplete` |

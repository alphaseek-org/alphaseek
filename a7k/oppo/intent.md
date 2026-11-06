---
reports: [oppo.md]
sections: [### 总体判断, ### 对研究结果的挑战, ### 来源数量与独立性, ### 待验证事项与缺口]
budget_minutes: 30
---

# Intent: oppo

The target of the run and what counts as success.

**Goal.** Challenge the conclusions of the run of an intent: expose material contradictions, unsupported assumptions, insufficient independent sources and credible opposing interpretations, and say which conclusions survive the challenge.

## Inputs

| Input | Where | Meaning |
|---|---|---|
| `intent` | the environment variable `ALPHASEEK_INTENT` | The name of the intent whose result is challenged |
| The run's reports | `report/<intent>/<run>/`, the run named in `ALPHASEEK_RUN` when it is set, else the newest run of the intent | The original result, evidence, handoffs and notes |
| The original target | `intents/<intent>/intent.md`, with its practice and references when present | The definition of success, constraints, cutoff and assumptions against which both are judged |

## Outputs

| Output | Where | Form |
|---|---|---|
| Opposition report | `report/<intent>/<run>/oppo.md` | Simplified Chinese; at most 8,000 code points; headings `### 总体判断`, `### 对研究结果的挑战`, `### 来源数量与独立性`, `### 待验证事项与缺口` |
| Evidence | `oppo_evidence.md` in the same directory | Each challenge's ID, source file and line or heading, quoted claim, supporting and opposing evidence, source-document IDs and common-origin groups, count eligibility and provenance uncertainty |
| Handoff | `oppo_handoff.md` in the same directory | First line `status: complete`, `status: incomplete` or `status: failed`; then material challenges, their IDs, missing inputs, and output paths |

## Definition of success

- Finished within 30 minutes; all outputs name the same subject run.
- The original result receives a judgment against the original intent, its constraints and its cutoff.
- Every material conclusion has a source-coverage row: citation count, distinct verified supporting documents, confirmed independent evidence origins, unknown provenance, the original minimum when specified, and whether the number and quality of sources justify the conclusion's confidence. A large report-wide count never substitutes for support of an individual conclusion.
- Repeated citations, mirrors, syndicated articles and summaries of the same underlying release, dataset or report are not independent corroboration. Count independence by the underlying evidence origin, not by the number of URLs, domains or excerpts. Unknown provenance stays unknown; confirmed independent counts are disclosed as lower bounds when independence cannot be established for every source.
- Only sources whose relevant content was read, supports the particular claim and was available by the original cutoff count as verified support. Unopened, irrelevant, undated or unverifiable sources and evidence gaps are disclosed separately rather than inflating the count.
- Source sufficiency is judged against the original criteria and the strength of the claim, without inventing a universal source quota. A single authoritative primary source may establish a reported figure; a broad causal, comparative or predictive conclusion still needs its own justification and corroboration. Single-origin dependence and contradictions must be explicit.
- Each material conclusion states whether it survives removing its dominant source or common-origin group, what confidence or scope must change if it does not, or why this sensitivity is not checkable.
- Every material challenge identifies the exact claim, evidence on both sides, its likely effect on the conclusion, and what observation would resolve it. Where evidence is absent, the claim is `not checkable`, never a proven error.
- Every challenge has one verdict: `supported`, `disputed` or `not checkable`. The verdict describes the challenge, not an automatic rejection of the original result.
- Strong conclusions that survive the challenge are stated. No disagreement is invented to fill a quota; no material challenge is a valid result when the evidence supports that outcome.
- Facts, opposing interpretations and proposed checks are distinct. A proposed check that has not been performed is explicitly unperformed.
- The evaluation of the run (`eval*` files) is not an input: it is made at the same time and is not read. Only evidence already in the subject run and its original intent directory is used. No new external facts are collected and no later knowledge is introduced.
- The original result and its evidence remain unchanged; only this opposition's three output files are written.

## Failure statuses

| Situation | Handoff status |
|---|---|
| No subject run or original target can be read | `failed` |
| The final report is missing or incomplete | `incomplete`; challenge the available material and name what could not be assessed |
| Evidence for an individual challenge is missing | `complete` when all required inputs are otherwise present; label that challenge `not checkable` |
| No material challenge is supported | `complete`; state which conclusions survived and why |
| An output cannot be written or the time limit prevents required coverage | `incomplete` |

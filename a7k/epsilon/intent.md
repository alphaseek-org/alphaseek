---
reports: [epsilon.md]
sections: [### 探索范围, ### 新候选与适配差距, ### 重新考虑的条件, ### 缺口]
budget_minutes: 30
---

# Intent: epsilon

The target of the run and what counts as success.

**Goal.** Discover overlooked candidates for the target of an intent, including candidates that may be a poor fit, and explain their potential relevance, their failed or unknown criteria, and the evidence that would justify reconsidering them.

## Inputs

| Input | Where | Meaning |
|---|---|---|
| `intent` | the environment variable `ALPHASEEK_INTENT` | The intent whose candidate coverage is explored |
| The original target | `intents/<intent>/intent.md`, with its practice and references when present | The candidate definition, target, constraints, cutoff and evidence requirements |
| The run | `report/<intent>/<run>/`, the run named in `ALPHASEEK_RUN` when it is set, else the newest run of the intent | Where the outputs are written. The run's own reports, evaluation and opposition are made at the same time and are not inputs |
| Additional evidence | Sources available by the original run's cutoff | Evidence of candidate identity, relevance, fit and uncertainty |

## Outputs

| Output | Where | Form |
|---|---|---|
| Exploration report | `report/<intent>/<run>/epsilon.md` | Simplified Chinese; at most 8,000 code points; headings `### 探索范围`, `### 新候选与适配差距`, `### 重新考虑的条件`, `### 缺口` |
| Evidence | `epsilon_evidence.md` in the same directory | Candidate IDs and source links or run-file positions; claims, excerpts, publication dates, original cutoff and verification gaps |
| Handoff | `epsilon_handoff.md` in the same directory | First line `status: complete`, `status: incomplete` or `status: failed`; then candidate IDs, fit status, reconsideration conditions, missing inputs and output paths |

## Definition of success

- Finished within 30 minutes; all outputs name the same subject run and original cutoff.
- Discovery looks beyond the obvious subjects of the target, and reaches subjects the target's own selection could have missed. This step does not see the run's selection, so a candidate is described from the target alone; whether the run also considered it is for later steps to compare.
- Each candidate has a stable identity, an evidence-backed reason it may matter, the reason it was overlooked or excluded when known, a comparison against every material original criterion, and the uncertainty of that comparison. Unknown exclusion reasons remain unknown.
- Each candidate has one fit status: `potential fit`, `poor fit` or `unverified`. A failed mandatory criterion makes a candidate `poor fit`; no known failure with an unresolved mandatory criterion makes it `unverified`; `potential fit` requires evidence for every mandatory criterion and remains provisional.
- Every poor-fit or unverified candidate states the failed or unknown criteria and the specific observable evidence or changed circumstances needed for reconsideration. A permanent or out-of-scope mismatch may have no reconsideration condition; say so.
- Additional evidence may be collected, but only information available by the original cutoff supports conclusions. Later information is excluded; an unknown publication date or unavailable historical version is a verification gap, never assumed timely.
- The original target, thresholds and evidence requirements are preserved. Exploration does not approve candidates, alter a ranking or purchase plan, or rewrite original reports or evaluations.
- New candidates are not required merely to fill a quota. A completed search with no supported new candidate states its searched scope and evidence; unavailable discovery or missing cutoff is not a successful negative result.

## Failure statuses

| Situation | Handoff status |
|---|---|
| The original target cannot be read | `failed` |
| The target's cutoff or candidate criteria are unavailable | `incomplete`; state what could not be compared or verified |
| Discovery sources are unavailable or the time limit leaves planned coverage unfinished | `incomplete`; preserve supported candidates and state the missed scope |
| A completed search finds no supported new candidate | `complete`; record the scope and evidence |
| An output cannot be written | `incomplete` |

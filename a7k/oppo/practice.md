---
skills: []
reports: [oppo_evidence.md, oppo_handoff.md]
---

# Practice: oppo

A suggested way to reach the target of the [intent](intent.md). Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

## Preconditions

- The host can read local run and intent files and write the three outputs next to the subject run.
- Read the intent's definition of success before judging the research. This practice collects no external evidence.

## Procedure

### Step 1: Establish the subject and claims (6 minutes)

- **Input:** `$ALPHASEEK_INTENT`, `report/$ALPHASEEK_INTENT/`, and `intents/$ALPHASEEK_INTENT/`.
- **Do:**
  - Choose the run directory once (`ALPHASEEK_RUN` when set, else the newest) and keep its path.
  - Read the original intent, its practice and references when present, the final report named first in the intent's `reports`, the other run reports, notes, evidence and handoffs; not `eval*` files, which are made at the same time.
  - Record the run, cutoff, constraints and original conclusions.
  - Map each material conclusion to its cited evidence rows and source documents.
  - Record any source-count minimum and its scope as the original states it.
  - Do not substitute an earlier run for missing material.
- **Output:** a claim list and a missing-input list.
- **Done when:** each material conclusion has its file and line or heading; missing or incomplete inputs are named.
- **If it fails:** no subject run or original target can be read: stop with `status: failed`; other missing inputs make the handoff incomplete, but continue on what exists.

### Step 2: Challenge the research result (9 minutes)

- **Input:** the original result's claims and the evidence already in the run.
- **Do:**
  - For each material conclusion, count citations, distinct verified supporting documents and confirmed independent evidence origins, using the intent's source rules.
  - Group repeated citations, mirrors, syndicated news and derivative articles by the underlying release, dataset or report.
  - Record source-document IDs, grouping evidence, eligibility decisions and unknown provenance in the evidence file.
  - Judge sufficiency against the original minimum when specified and the claim's strength; set no report-wide total or new universal quota in its place.
  - Test whether the conclusion survives removing its dominant source group; state the confidence/scope change or why it is not checkable.
  - Examine assumptions, excluded alternatives, contradictions, counterexamples, uncertainty and support under the original constraints.
  - For each material challenge, assign `OPPO-R<N>`; record the original claim, the strongest evidence on both sides, its consequence and the observation that would resolve it; mark it `supported`, `disputed` or `not checkable`.
  - Label an unperformed check as unperformed.
  - Keep conclusions that survive; do not force disagreement or relax the original criteria.
- **Output:** research challenges, surviving conclusions, and a source-coverage table with one row per material conclusion and linked evidence rows.
- **Done when:** every material conclusion has source counts, provenance/eligibility gaps, sufficiency judgment and dominant-source sensitivity; each challenge points to local evidence or an explicit gap.

### Step 3: Write and verify the outputs (6 minutes)

- **Input:** the challenge list, surviving conclusions and missing inputs.
- **Do:**
  - Write `oppo.md`, `oppo_evidence.md` and `oppo_handoff.md` in the selected run directory, with the intent's four headings and status rules.
  - Under `### 来源数量与独立性`, add a table with columns for conclusion, citations, verified distinct documents, confirmed independent origins, unknown provenance/gaps, original minimum, sufficiency and dominant-source sensitivity.
  - Link every count and grouping to evidence rows; zero and unknown are distinct.
  - Rank challenges by effect on the original conclusion; distinguish facts, interpretations and unresolved checks.
  - Read all three files back; verify every challenge ID resolves to an evidence row.
  - Write no other file; change no original artifact.
- **Output:** the three files.
- **Done when:** all three files can be read, the report has its required headings, the handoff begins with the correct status, and coverage and the source-coverage table (or their gaps) are stated.
- **If it fails:** return unwritten content in the reply and state the persistence gap.

## Failure handling

| Situation | Action |
|---|---|
| The subject run or target is unreadable | Stop and report failure |
| The result is missing or incomplete | Assess available claims; explicitly mark missing coverage and an incomplete handoff |
| A challenge lacks evidence | Mark it `not checkable`; state what would resolve it |
| No material objection survives | Say so with the supporting evidence; invent no challenge |
| The time limit is reached | Preserve completed coverage and record unfinished claims |
| An output cannot be written | Return its content in the reply and mark persistence incomplete |

The status each situation leaves is in the intent's Failure statuses.

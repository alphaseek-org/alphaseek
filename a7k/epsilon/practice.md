---
skills: []
reports: [epsilon_evidence.md, epsilon_handoff.md]
---

# Practice: epsilon

A suggested way to reach the target of the [intent](intent.md). Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

## Preconditions

- The host can read run and intent files and write the three exploration outputs next to the subject run.
- Source discovery and source reading use the capabilities in the deployment's tool list. Record unavailable capabilities rather than inventing candidate evidence.
- Read the original target and cutoff before gathering evidence. New research is permitted; facts first available after the subject run's cutoff are not evidence for its candidate assessment.

## Procedure

### Step 1: Define the exploration boundary (6 minutes)

- **Input:** `$ALPHASEEK_INTENT`, the run directory (`report/$ALPHASEEK_INTENT/$ALPHASEEK_RUN` when `ALPHASEEK_RUN` is set, else the newest run directory in `report/$ALPHASEEK_INTENT/`), and `intents/$ALPHASEEK_INTENT/`.
- **Do:**
  - Select the run directory once and keep its path; make it when it does not exist yet.
  - Read the original target, practice and references when present; not the run's reports, `eval*` or `oppo*` files, which are made at the same time.
  - Record the original cutoff (the target's own, by default the latest closed session) and mandatory criteria.
  - Choose up to three complementary discovery directions from the target's own scope, at least one beyond the obvious subjects when the intent admits candidates.
- **Output:** a scope note and an original-criteria checklist.
- **Done when:** the cutoff and criteria are explicit, the discovery directions are distinguishable, and missing context is named.
- **If it fails:** no target can be read: stop with failure. A missing cutoff or criteria makes the exploration incomplete; preserve ideas as unverified and do not invent a comparison.

### Step 2: Discover overlooked candidates (12 minutes)

- **Input:** the discovery directions and the cutoff.
- **Do:**
  - Search for overlooked subjects and read the underlying sources with the available discovery and reading capabilities.
  - Include candidates that differ from the original assumptions or may fail its criteria.
  - Collect at most five candidates, prioritizing informative differences over filling the limit.
  - Verify each candidate's identity.
  - Record source links, relevant excerpts, publication dates and whether the information was available by the cutoff in `EPS<N>` evidence rows.
  - Exclude later facts; mark unknown dates or unavailable historical versions as verification gaps.
  - Record the directions searched even when they yield no candidate.
- **Output:** a bounded candidate set and source evidence for the actual discovery coverage.
- **Done when:** each candidate has a distinct identity, its potential relevance and evidence or explicit unknowns, and every planned direction was searched or its missed coverage recorded.
- **If it fails:** source discovery or reading is unavailable: preserve supported work and mark the handoff incomplete; never present unavailable search as no candidates found.

### Step 3: Assess fit and reconsideration (7 minutes)

- **Input:** the candidate set, evidence rows and original-criteria checklist.
- **Do:**
  - Compare every candidate with each material original criterion as `pass`, `fail` or `unknown`, with evidence IDs.
  - Assign the fit status using the intent's rules.
  - Record why the subject was excluded or overlooked, or state unknown.
  - For each failed or unknown criterion, state what observable evidence or changed circumstances would permit reconsideration, or why the mismatch cannot be resolved within the intent.
  - Keep provisional candidate fit separate from inclusion in the original result.
  - Do not change the original criteria or recommendation.
- **Output:** candidate assessments and conditional reconsideration statements.
- **Done when:** every candidate's fit status follows its criterion results, every material claim resolves to evidence, and no candidate is silently promoted to the original plan.

### Step 4: Write and verify the outputs (5 minutes)

- **Input:** searched scope, candidate assessments, evidence and coverage gaps.
- **Do:**
  - Write `epsilon.md`, `epsilon_evidence.md` and `epsilon_handoff.md` in the selected subject run directory, with the intent's four headings and status rules.
  - When no supported new candidate was found, state what was searched and distinguish a completed negative result from unavailable or unfinished discovery.
  - Read the three files back; check candidate IDs, source dates, cutoff, fit statuses and reconsideration conditions.
  - Write no other file.
- **Output:** the three files.
- **Done when:** all three files can be read, required headings exist, evidence IDs resolve, and the handoff starts with the correct status and names remaining gaps.
- **If it fails:** return unwritten content in the reply and state the persistence gap.

## Failure handling

| Situation | Action |
|---|---|
| The target is unreadable | Stop and report failure |
| The target's criteria or cutoff are missing | Mark the handoff incomplete; keep unverifiable ideas explicitly unverified |
| A source cannot be read or dated by the cutoff | Record the gap; do not claim the source verifies timely fit |
| No supported new candidate is found after completed discovery | Report the search scope and negative result |
| Planned discovery is unfinished or unavailable | Preserve results and mark the handoff incomplete |
| An output cannot be written | Return its content in the reply and mark persistence incomplete |

The status each situation leaves is in the intent's Failure statuses.

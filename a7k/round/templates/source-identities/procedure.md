## Inputs
The question, its cutoff and the original statements. Record one row per claim with source ID, subject and event, effective date and exact claim. Mark absent dates unknown.

## Outputs
Cite the relevant claims, identify conflicts or gaps and give the current verdict with a reason. A source count measures coverage only. It cannot establish truth or independence.

## Procedure
1. Identify the exact event and time in the question. Separate a proposed plan from evidence that it remains valid.
2. Compare claims about the same subject and event by effective date, regardless of input order. Exclude later changes to different subjects. Cite the source of each relevant statement.
3. Classify the update. A revision replaces the affected part of the old claim. A reaffirmation preserves it. An unrelated change has no effect. If timing, scope or authority is ambiguous, say what remains unknown.
4. Cite both supporting and contrary evidence. Explain which governs now and why. Check that the verdict follows from it. Do not infer a replacement from silence.
5. For a coverage check only, run python3 scripts/check.py with one stable ID per line or rows formatted as Source ID: claim. The integer on stdout counts unique case-sensitive IDs. Blank lines are ignored. Correct rejected rows before using the count. No script result is evidence for the verdict.

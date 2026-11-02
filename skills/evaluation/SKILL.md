---
name: evaluation
description: Use when evaluating a finished run of a research intent: read its reports, handoffs and the measured health of the tools it used, say what is wrong with the report and which part likely caused it (data source, skill instruction, main model, search model), and decide from the measured calls whether the search model should be retrained.
license: Apache-2.0
metadata:
  hermes:
    tags: [evaluation, quality, research]
    category: business-finance
    requires_toolsets: []
---

# Run evaluation

Standalone evaluation of one finished run: what the report got wrong and why. Do not load files outside this directory. The reference below is the source of truth for its topic; do not restate it here.

## Load references

Open the file with the host skill-reference tool:

- [ ] [evaluation.md](references/evaluation.md) — inputs, checks, cause classification, report template

## Run

- [ ] Stop if `eval.json` cannot be produced or the run's reports cannot be read, and say which
- [ ] Write Simplified Chinese unless the user requests another language
- [ ] Read local files with the host's file and terminal tools; this skill uses no web access and no sandbox
- [ ] Three attempts per artifact, then keep accepted work, mark the run incomplete, and report exact gaps

1. **Measure**: run the script, then read `eval.json` and the run's reports as evaluation.md says.
2. **Analyze** each finding and classify its likely cause.
3. **Decide** whether the search model should be retrained, by the rule in evaluation.md.
4. **Write** the evaluation and the decision file.

## Scripts

`scripts/eval_run.py` makes the deterministic checks and measures the search model. It reads the run's files and the search model's counters, so it runs where those are, on the host (`python3 <skills>/evaluation/scripts/eval_run.py ...`), not in the sandbox. Run it first, with the arguments the intent gives, and read its `eval.json`. It keeps a window between runs; running it again for the same run returns the same window, so it is safe to run twice.

`scripts/search_bench.py` benchmarks our retrieval stack (sr1 `search` plus the crawler) against Hermes's built-in web tools on facts harvested from the evidence ledgers of real runs. It is run by its own workflow, not by this skill; read its `summary.json` under `/opt/data/bench/` as evaluation.md says.

## Persist

When the host can write safely, write:

- `reports/a7k/<report-date>/run-<UTC-time>/eval.md`
- `eval_evidence.md` (every finding with the file, heading or figure it rests on)
- `eval_handoff.md` (first line `status: complete`, `status: incomplete` or `status: failed`; then the training decision and its reason, the findings in order of weight, gaps, paths)
- the training decision file the intent names, `true` or `false` (evaluation.md says how to decide)

Do not overwrite an existing run. If persistence is unavailable, return the trio in context and say so.

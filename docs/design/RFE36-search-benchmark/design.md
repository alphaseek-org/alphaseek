# RFE36: Benchmark the sr1 search model against general search tools on the facts our runs need

- **Issue:** [#36](https://github.com/alphaseek-org/alphaseek/issues/36)
- **Status:** Draft for review. Nothing in this document is implemented.
- **Template:** [`docs/design/templates.md`](../templates.md)

## 1. Motivation

**Background:**

AlphaSeek's runs need facts: indicator values, filings, company figures. Three ways of getting them exist or could exist:

- the **sr1** search model (Search-R1 trained on HotpotQA, used on live web search through its `search` MCP tool);
- a **general LLM with ordinary search tools** (DuckDuckGo results plus the crawler's page reader);
- **Hermes's own built-in web tools** (`web_search`, `web_extract`), which the chart turns off in favour of sr1 and the crawler.

Nothing has measured these against each other. What exists for sr1 is indirect: the call log and `/metrics` (#28) say whether it searched and closed an answer, and the evaluation intent (#29) decides about retraining from those counters. In run 9 the counters caught a real failure (broad questions answered from memory with invented figures); in the latest run they read healthy (31 of 31 calls complete). Complete is not correct, and healthy is not better than the alternatives. sr1 is trained on HotpotQA (short Wikipedia trivia over a BM25 corpus) and used on the live web for recent facts; nothing has measured it on that use.

The platform has to decide whether to keep sr1, train it, or replace it, and that decision needs a direct measurement on the work the runs do.

**Target:**

1. For a set of tasks taken from real runs, measure for each way of searching how many correct facts it returns and how precise it is.
2. Make the tasks, the gold answers and the scoring deterministic and reproducible.
3. Produce a result the evaluation intent can act on: keep sr1, train it on these tasks, replace it, or fix a data source.
4. Keep the task set growing with every run, in the shape sr1 training needs.

"Beat" means **more right data**: more correct facts at no lower precision. More answers with more wrong values is not winning. Success criterion: on a benchmark of at least 30 gold tasks, the report names a winner by the rule in section 3 (Algorithms), reproducibly across two runs of the benchmark on the same tasks.

## 2. Function Specification

**Configuration:**

Chart values (`helm/alphaseek/values.yaml`), a new entry under `workflows`:

| Value | Default | Meaning |
|---|---|---|
| `workflows.search-bench.schedule` | `"0 3 * * 0"` | Weekly, Sunday 03:00 (`timeZone`, default UTC) |
| `workflows.search-bench.source` | `a-share` | The intent whose runs supply the tasks |
| `workflows.search-bench.arms` | `[sr1, general, hermes]` | The arms to run |
| `workflows.search-bench.repeats` | `3` | Repeats per batch and arm; the median counts |
| `workflows.search-bench.callBudget` | `12` | Tool calls an arm may make per batch |
| `workflows.search-bench.batchSize` | `8` | Tasks per batch |
| `workflows.search-bench.minGoldTasks` | `30` | Below this the result is "cannot judge" |
| `workflows.search-bench.margin` | `{facts: 3, share: 0.10, precision: 0.02}` | The decision margin (section 3, Algorithms) |

Environment of the step: the intent's LLM key, `ALPHASEEK_MCP_TOKEN`, the sr1 and crawler MCP URLs, and `ALPHASEEK_BENCH_DIR` (default `/opt/data/bench`).

**API:**

None. The benchmark is a batch job and exposes no endpoint. It calls the existing sr1 `search` and crawler `crawl` MCP tools as a client, with the bearer token the other steps use.

**CLI:**

`python3 /opt/alphaseek/skills/evaluation/scripts/search_bench.py <command>`

| Command | Does |
|---|---|
| `harvest --reports DIR --out DIR` | Build `tasks.jsonl` and `questions.jsonl` from the newest run |
| `run --tasks FILE --arm A\|B\|C --out FILE` | Run one arm over the tasks |
| `score --tasks FILE --results FILE...` | Score the results into per-arm metrics |
| `summarize --dir DIR` | Write `summary.json` and `bench.md`, with the decision |
| `all` | The four steps in order, as the workflow runs it |

Common flags: `--repeats`, `--call-budget`, `--batch-size`, `--min-gold-tasks`, `--dry-run` (harvest and show the tasks, no arm calls). Exit code 0 on a completed benchmark (whatever the decision), 1 on a failure to run, 2 on bad arguments.

**Other Interfaces:**

Data formats, all JSON Lines or JSON under `$ALPHASEEK_BENCH_DIR/<run-date>/`:

- `tasks.jsonl`, one task per line:

  ```json
  {"id": "20261102-064603-AE4", "run": "a7k/2026-11-02/run-064603", "evidence_id": "AE4", "kind": "gold",
   "entity": "中际旭创", "metric": "归母净利润", "period": "2026Q1-Q3", "as_of": "2026-11-02",
   "unit": "亿元", "value": 222.38, "tolerance": {"rel": 0.005},
   "source_url": "https://...", "source_sha256": "...", "question": "As of 2026-11-02, what is ..."}
  ```

  A `gap` task has `"kind": "gap"` and `"value": null`. A no-answer task has `"kind": "none"`.
- `questions.jsonl`: the agent's real sr1 questions from the call log (`question`, `searches`, `answer`, `sources`, `at`).
- `results-<arm>.jsonl`: one line per task per repeat: `{task_id, arm, repeat, value, unit, source_url, not_found, retrieved: [refs], calls, tokens, seconds}`.
- `summary.json`: the metrics per arm and per task type, the decision and its reason, counts of rows parsed and dropped (with reasons), and the versions (Hermes, the LLM name, the sr1 model repo).
- `bench.md`: a short written report.
- Sources are stored as `sources/<sha256>.txt`, referenced by `source_sha256`.

**Scope:**

- **In Scope:** harvesting tasks from the evidence ledgers and the sr1 call log; three arms; deterministic scoring; a decision rule; a weekly workflow; the training-set format of the tasks.
- **Out of Scope:** switching tools automatically (the benchmark reports; a person or the evaluation intent decides); an LLM judge of correctness; the sr1 training task itself and its reward code (it consumes the tasks; a separate RFE); judging the investment content of a report; synthetic question generators (FRED, SEC XBRL, arXiv), which remain a later source of extra tasks.
- **Limitations:** the tasks only cover facts a run needed and found (survivorship), mitigated by gap tasks; web results vary, mitigated by repeats; an arm's quality on Chinese-language sources may differ from English ones, and the report breaks results down by source type but does not equalize them.

**Feature Interaction:**

- **Related Features:** the evaluation skill and the `eval` intent (#29), which decide about training; the sr1 call log and `/metrics` (#28); the a-share workflow and its run reports; the `stocks` server, whose paced fetcher pattern the benchmark's search calls reuse; the Hermes config, for arm C; sr1 training.
- **Updates Required:** the evaluation reference and the `eval` intent read `summary.json` for the training decision, with the counters kept as a live signal and as a trigger for an out-of-schedule benchmark; a new workflow template `templates/workflows/search-bench.yaml`; a config copy for arm C (the `web` toolset on, no MCP servers).
- **Integration Points:** the run directory `/opt/data/reports/a7k/...` (read-only), the sr1 and crawler MCP endpoints, the intent's LLM endpoint, and `/opt/data/bench/`.
- **Compatibility:** additive. No existing interface changes.
- **Breaking Changes:** none.

## 3. Implementation Detail

**Architecture:**

```mermaid
flowchart LR
  run[a-share run<br/>evidence ledgers] --> H[harvester]
  log[sr1 call log] --> H
  H --> T[(tasks.jsonl)]
  T --> A[arm A: agent + sr1]
  T --> B[arm B: agent + search + crawl]
  T --> C[arm C: Hermes built-in web]
  A --> S[scorer]
  B --> S
  C --> S
  S --> R[(summary.json)]
  R --> E[eval intent: training decision]
  T -. same shape .-> TR[sr1 training set]
```

One script, run as its own Argo CronWorkflow, so the a-share workflow is not slowed down and search quota is not spent twice.

**Components:**

- **Harvester.** Reads `*_evidence.md` of the newest run (a tolerant markdown-table parser; the columns vary by skill), selects rows, normalizes them, and writes tasks.
- **Normalizer.** The main LLM turns a selected row into `{entity, metric, period, unit, value, as_of}` under a strict JSON schema; a deterministic check then requires the value to appear in the row's own text. The task question is generated from the fields, not from the LLM's phrasing: "As of {as_of}, what is {metric} of {entity} for {period}? Give the value with its unit and the URL of the source you used."
- **Arm runners.** Arms A and B: a function-calling loop over an OpenAI-compatible chat endpoint. Arm A's tool is the sr1 `search` MCP tool; arm B's tools are DuckDuckGo search (the `ddgs` package, as sr1's web retriever uses it) and the crawler's `crawl`. Arm C: one `hermes -z` run per batch, in a config copy with `platform_toolsets.cli: [web]` and no MCP servers. All arms use the same LLM, the same call budget and the same `as_of`. Tasks are grouped into batches on the same entity or source; the arm returns a JSON list `[{id, value, unit, source_url}]`, with `not_found` allowed. sr1 answers narrow questions, so arm A's loop splits a batch into narrow calls, as the agent does in real runs.
- **Scorer.** Matches, grounds and counts (below).
- **Summarizer.** Aggregates repeats by median, applies the decision rule, writes `summary.json` and `bench.md`.
- **Workflow.** A CronWorkflow step running `search_bench.py all` in the Hermes image.

**Data Structures:**

The task, result and summary records of section 2 (Other Interfaces). A row is selected as a **gold task** when it has a numeric or dated value with a unit and a period; has a source URL (not a tool name) and a verification note saying the source was opened; its source is not `mcp__sr1__search`, a deep-search answer, or a row marked as reused from a search answer; and its tier is P1 or P2. A row marked as a gap or failed becomes a **gap task**. A few tasks per run ask for a value that does not exist (an unannounced period), the **none** tasks.

**Algorithms:**

*Matching.* A returned value matches gold when, after unit normalization (亿元, 万元, 元, billion, million, percent, basis points), the numbers are within the task's tolerance (default relative 0.5%, or rounding to the precision the source reports). Strings and dates are normalized (case, width, punctuation) and compared exactly. `not_found` matches only a none task.

*Grounding.* A match counts as **correct** only if the normalized value appears in text the arm retrieved for that task (arm C: read from its session in `state.db`). A match without that is `ungrounded_correct` and is reported separately; for fresh facts, memory cannot be right, so it is a flag. Fabricated values (no supporting text, or a source URL that does not resolve) are counted as `fabricated`.

*Gap tasks.* An arm's value counts as `gap_found` only if the cited source, opened by the scorer, contains it.

*Metrics per arm and per task type:*

| Metric | Meaning |
|---|---|
| requested | tasks asked |
| answered | tasks with a value returned ("more data") |
| correct | matched gold and grounded ("more right data") |
| wrong | answered, not matching |
| missing | not answered |
| recall | correct / requested |
| precision | correct / answered |
| gap_found, fabricated, ungrounded_correct | as above |
| cost | tool calls, tokens, seconds per task |

*Decision.* With the median over repeats and at least `minGoldTasks` gold tasks:

| Outcome | Condition | Action |
|---|---|---|
| keep sr1 | `correct(A)` exceeds the best of B and C by at least max(`facts`, `share` of requested) and `precision(A)` is at most `precision` below it | no training |
| train | A is level with or behind, and the shortfall is in task types the training set covers | train on these tasks |
| replace | B or C beats A by the same margin | switch the chart back to the better arm's tools |
| fix the source | all arms are poor on a task type | change the skill or the source, not the model |
| cannot judge | fewer than `minGoldTasks` gold tasks | no decision; collect more runs |

The margins are first guesses to be tuned on the first results; with few tasks a gap of one or two facts is noise.

*Edge cases.* A task whose source text cannot be fetched at harvest time is dropped and counted. A row that passes normalization but whose value is not in the row text is dropped and counted. A batch that exceeds the call budget is cut and scored on what was returned.

**System Considerations:**

- **Performance:** about 3 arms by 3 repeats by tens of tasks per run; the Hermes arm is the slowest (one process per batch). Measured in the first run before it is scheduled; the workflow step has an `activeDeadlineSeconds`.
- **Scalability:** the task set grows with each run, but the benchmark samples at most `maxTasks` (default 60) per run, favouring a spread over task types; arms run sequentially so the search rate limit is respected.
- **Reliability:** a failed arm is recorded and the others still score; the summary says which arms ran. Repeats and the median absorb web variance. The job is idempotent per run date (it reuses `tasks.jsonl` if present).
- **Resource Usage:** CPU and memory modest (no model inference locally; the LLM is remote). Disk: tasks, stored source text and results, a few MB per run.
- **Security:** the LLM key and MCP token come from the existing Secret; the job reads the reports read-only. Retrieved web text is untrusted data: it is stored and scored, never executed or followed as instructions, and tool results are bounded in size. The benchmark does not publish anything.
- **Observability:** `summary.json` and `bench.md` per run; the step's logs show per-arm progress; optional Prometheus metrics (arm, correct, precision) could be added with the sr1 `/metrics` pattern; the evaluation intent cites the summary in its report.
- **Operational:** one CronWorkflow and a volume directory; no new service. Pacing: one search at a time, spaced, and a stop on any refusal (the `stocks` fetcher rule), so the benchmark cannot get the cluster blocked. Rerun by hand with `argo submit --from cronwf/<release>-search-bench`.

**Dependencies:**

- **External:** DuckDuckGo (through `ddgs`), the pages the tasks cite, and the LLM endpoint.
- **Internal:** the evaluation skill, the sr1 and crawler MCP servers, Hermes (for arm C), the a-share run reports and sr1 call log.
- **Versions:** the Hermes version and the sr1 model repo are recorded in `summary.json`; a change in either invalidates comparison with earlier results.

## 4. Use Cases

**Basic Use Cases:**

**Example 1: the weekly decision**
- Sunday 03:00 the workflow harvests the latest a-share run, runs the three arms, and writes `summary.json`.
- Say sr1 returns 41 correct of 52 gold tasks at 0.93 precision, the general arm 33 at 0.88, and Hermes's tools 35 at 0.90.
- The rule says keep sr1; the eval intent records "no training" with these numbers in its next report.

**Example 2: sr1 is no better than ordinary search**
- The benchmark finds sr1 at 30 correct against 38 for Hermes's tools.
- The decision is "train" if the shortfall is in covered task types, otherwise "replace". Either way a person sees the numbers and the per-type breakdown before anything changes, and the chart switch back to Hermes's tools is a values change.

**Example 3: a source regresses**
- All three arms score near zero on tasks sourced from one site (it started refusing requests).
- The decision is "fix the source": the skill's source list changes; no model is trained.

**Advanced Use Cases:**

- After a sr1 retrain, run the benchmark on the same tasks with the new model repo and compare with the previous `summary.json` (same task ids, different arm version).
- After a Hermes upgrade, rerun arm C only (`--arm C`) to see whether its tools changed.

## 5. References

**Related Documents:**

- Issue [#36](https://github.com/alphaseek-org/alphaseek/issues/36)
- [Design template](../templates.md) (from xflops/flame)
- Evidence ledger format: `skills/*/references/research-and-sourcing.md`

**External References:**

- [Search-R1](https://github.com/PeterGriffinJin/Search-R1), the method sr1 follows
- [HotpotQA](https://hotpotqa.github.io/), sr1's training data

**Implementation References:**

- sr1 call log and metrics: `mcps/sr1/calls.py`, `mcps/sr1/metrics.py` (#28)
- Evaluation skill and `eval` intent; the a-share workflow: `skills/evaluation`, `intents/eval`, `helm/alphaseek/templates/workflows/a-share.yaml` (#29)
- sr1 training data and format: `mcps/sr1/src/data.py`, `mcps/sr1/src/engine.py`
- The paced fetcher pattern: `mcps/stocks/sources.py`

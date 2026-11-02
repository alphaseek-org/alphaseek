# RFE36: Benchmark the sr1 search model against general search tools on the facts our runs need

- **Issue:** [#36](https://github.com/alphaseek-org/alphaseek/issues/36)
- **Status:** Draft for review. Nothing in this document is implemented.
- **Touches:** `skills/evaluation`, `intents/eval`, `mcps/sr1`, `mcps/crawler`, `helm/alphaseek` (a new workflow), the Hermes config.

## 1. Motivation

AlphaSeek's runs need facts: indicator values, filings, company figures. Three ways of getting them exist or could exist:

- the **sr1** search model (Search-R1 trained on HotpotQA, used on live web search through its `search` MCP tool);
- a **general LLM with ordinary search tools** (DuckDuckGo results plus the crawler's page reader);
- **Hermes's own built-in web tools** (`web_search`, `web_extract`), which the chart turns off in favour of sr1 and the crawler.

Nothing has measured these against each other. What we have for sr1 is indirect: the call log and `/metrics` (#28) say whether it searched and closed an answer, and the evaluation intent (#29) decides about retraining from those counters. In run 9 the counters caught a real failure (broad questions answered from memory with invented figures); in the latest run they read healthy (31 of 31 calls complete). Complete is not correct, and healthy is not better than the alternatives.

The decision the platform has to make, keep sr1, train it, or replace it, needs a direct measurement on the work the runs do.

## 2. Goals and non-goals

**Goals**

1. For a set of tasks taken from real runs, measure for each way of searching how many correct facts it returns and how precise it is.
2. Make the tasks, the gold answers and the scoring deterministic and reproducible.
3. Produce a result the evaluation intent can act on: keep sr1, train it on these tasks, replace it, or fix a data source.
4. Keep the task set growing with every run, in the shape sr1 training needs.

"Beat" means **more right data**: more correct facts at no lower precision. Returning more answers with more wrong values is not winning.

**Non-goals**

- Switching tools automatically. The benchmark reports; a person or the evaluation intent decides.
- An LLM judge of correctness. A model may normalize a ledger row into a task, but gold and scoring are rule-based.
- Judging the investment content of a report.

## 3. Overview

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

One new script, `skills/evaluation/scripts/search_bench.py`, with four parts (harvest, run arms, score, summarize), run as its own Argo CronWorkflow. The a-share workflow is not slowed down.

## 4. Task harvesting

### 4.1 Sources

After an a-share run, the run directory (`/opt/data/reports/a7k/<date>/run-<time>/`) holds an evidence ledger per skill and one for the final report (`<stem>_evidence.md`). The ledger format is defined by `research-and-sourcing.md`: a markdown table whose rows carry an evidence ID, a claim type, the claim or metric, a value and unit, the observation period, publication and retrieval times, a source URL or tool, a tier and a verification note.

A sample of what the latest run wrote (column names vary by skill, which is why the parser must be tolerant):

```
| CTC1 | fact | stocks status | securities 501, quotes 1766 ... | 2026-11-02盘中 | tool 2026-11-02 | mcp__stocks__status | tool/cache | verified output |
```

### 4.2 Selection

A row becomes a **gold task** when all hold:

- it has a numeric or dated value with a unit and a period;
- it has a source URL (not a tool name) and its verification note says the source was opened;
- its source is not `mcp__sr1__search`, a deep-search answer, or any row marked as reused from a search answer. This removes the circularity of grading sr1 on facts sr1 supplied;
- its tier is P1 or P2.

A row marked as a gap or failed becomes a **gap task** without gold.

The **agent's real search questions** are taken from the sr1 call log (`<state>/sr1/search_calls.jsonl`: question, searches, answer, sources). They form a second input set, `questions.jsonl`, used to compare what each arm does with the questions as the agent phrased them.

### 4.3 Normalization

The ledgers are written by the agent, so rows are free text. For each selected row the main LLM, under a strict JSON schema, extracts `{entity, metric, period, unit, value, as_of}`. A deterministic check then requires the extracted value to appear in the row's own text; a row that fails is dropped and counted in the summary. The task text is generated from the fields, not from the LLM's phrasing:

> "As of {as_of}, what is {metric} of {entity} for {period}? Give the value with its unit and the URL of the source you used."

### 4.4 Task record

```json
{
  "id": "20261102-064603-AE4",
  "run": "a7k/2026-11-02/run-064603",
  "evidence_id": "AE4",
  "kind": "gold",
  "entity": "中际旭创",
  "metric": "归母净利润",
  "period": "2026Q1-Q3",
  "as_of": "2026-11-02",
  "unit": "亿元",
  "value": 222.38,
  "tolerance": {"rel": 0.005},
  "source_url": "https://...",
  "source_sha256": "…",
  "question": "As of 2026-11-02, what is 归母净利润 of 中际旭创 for 2026Q1-Q3? ..."
}
```

`source_sha256` and a stored copy of the source text let the scorer verify gold against the page as it was, since pages change. A `gap` task has `value: null`.

Output: `/opt/data/bench/<run-date>/tasks.jsonl` (and `questions.jsonl`).

## 5. The arms

All arms use **the same LLM** (the one Hermes uses), **the same call budget** per task batch, and **the same `as_of`**. Only the search tools differ.

| Arm | Agent loop | Tools |
|---|---|---|
| **A. sr1** | `search_bench.py` function-calling loop | the sr1 `search` MCP tool |
| **B. general** | the same loop | DuckDuckGo search (the `ddgs` package, as sr1's web retriever uses it) and the crawler's `crawl` |
| **C. Hermes built-ins** | `hermes -z` with the `web` toolset on | `web_search`, `web_extract` |

**Batches.** Tasks are grouped into batches of 5 to 10 on the same entity or source, as phase 1 asks for several indicators at once. The agent receives the batch and returns a JSON list `[{id, value, unit, source_url}]`, with `not_found` allowed. sr1 answers narrow questions, so the loop splits a batch into narrow calls, as the agent does in real runs.

**Arms A and B** run in the script: an OpenAI-compatible chat call with tool definitions, up to N tool calls per batch, each tool result truncated to a fixed size. Retrieved text is recorded per task. **Arm C** runs one Hermes one-shot per batch in a copy of the Hermes config with `platform_toolsets.cli: [web]` and no MCP servers; the scorer reads the run's tool results from its session in `state.db` for grounding. Each arm records its tool-call count, model tokens and wall time.

**Repeats.** Web results vary, so each batch runs three times per arm and the median counts per metric.

## 6. Scoring

All deterministic.

**Matching.** A returned value matches gold when, after unit normalization (亿元, 万元, 元, billion, million, percent, basis points), the numbers are within the task's tolerance (default relative 0.5%, or rounding to the precision the source reports). Strings and dates are normalized (case, width, punctuation) and compared exactly. `not_found` matches a task only when the task is a no-answer task.

**Grounded.** A match counts as correct only if the normalized value appears in text the arm retrieved for that task. A correct answer produced from memory is counted separately as `ungrounded_correct` and does not count as correct. This matters for fresh facts, where memory cannot be right.

**Per arm (and per task type):**

| Metric | Meaning |
|---|---|
| requested | tasks asked |
| answered | tasks with a value returned ("more data") |
| correct | matched gold and grounded ("more right data") |
| wrong | answered, not matching |
| missing | not answered |
| recall | correct / requested |
| precision | correct / answered |
| gap_found | gap tasks where the cited source, opened by the scorer, contains the value |
| fabricated | values with no supporting retrieved text or a source URL that does not resolve |
| cost | tool calls, tokens, seconds per task |

## 7. Decision rule

Initial rule, to be tuned after the first results. With the median over repeats:

| Outcome | Condition | Action |
|---|---|---|
| **keep sr1** | `correct(A)` exceeds the best of B and C by at least max(3, 10% of requested) and `precision(A)` is at most 2 points below it | no training |
| **train** | A is level with or behind, and the shortfall is in task types the training set covers | train on these tasks (section 10) |
| **replace** | B or C beats A by the same margin | switch the chart back to the better arm's tools |
| **fix the source** | all arms are poor on a task type | change the skill or the source, not the model |
| **cannot judge** | fewer than 30 gold tasks in total | no decision; collect more runs |

With fewer tasks, a gap of one or two facts is noise, hence the floor and the minimum.

The evaluation intent reads `summary.json` and writes its training decision from it. The counters from #28 stay as a cheap live health signal and as a trigger for an out-of-schedule benchmark.

## 8. Where it runs and what it needs

- **A new CronWorkflow** `<release>-search-bench` in `helm/alphaseek/templates/workflows/search-bench.yaml`, one step running `search_bench.py` in the Hermes image. Weekly by default; also runnable by hand. It reads the a-share volume's reports read-only (like the eval step) and writes `/opt/data/bench/` on its own volume.
- **Inputs:** the LLM key (the intent's model), the sr1 and crawler MCP endpoints and token, outbound search. Arm C needs the Hermes binary, already in the image.
- **Pacing.** DuckDuckGo and Chinese sites refuse bursts: one search at a time, spaced, and a stop on a refusal (the same rule as the `stocks` fetcher). The benchmark must not get the cluster blocked.
- **Time.** About 3 arms by 3 repeats by tens of tasks. Measured in the first run before it is scheduled.

## 9. Outputs

```
/opt/data/bench/<run-date>/
  tasks.jsonl            gold and gap tasks, with source hashes
  questions.jsonl        the agent's real sr1 questions
  results-A.jsonl        one line per task per repeat: returned value, retrieved text refs, calls, tokens, seconds
  results-B.jsonl
  results-C.jsonl
  summary.json           the metrics per arm and per task type, the decision, the dropped-row counts, versions
  bench.md               a short written report
```

`summary.json` records the arms' versions (Hermes, the model name, the sr1 model repo), so results are comparable over time.

## 10. Link to training

A gold task is the training example sr1 needs: `{id, question, answers, value, tolerance, as_of, source_url, kind}`, plus the stored source text as the retrieval corpus for a snapshot stage. If the decision is "train", the tasks are split by date and by source so the evaluation set stays held out, and the reward is the grounded-correct rule used here: correct and found in what the model read, with `not_found` correct only on no-answer tasks. The set grows with every run; the training task of the retraining loop (#33's follow-ups) consumes it.

## 11. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Circular gold (grading sr1 on its own facts) | exclude search-answer-sourced rows; gold is a value read from an opened official source |
| Survivorship (the ledger holds what the run found) | gap tasks; a periodic manual review of dropped rows |
| Ledger drift (agent-written tables vary) | tolerant parser; the summary reports parsed, dropped and why; the schema check on normalization |
| Pages change between the run and the benchmark | store the source text and hash with the task; score against the stored text |
| Web nondeterminism and rate limits | three repeats, median; pacing; stop on refusal |
| Arm C changes with the Hermes version | record the version; rerun when it changes |
| The LLM-assisted normalization adds errors | the deterministic value-in-row check; dropped rows counted; a sample reviewed by hand in the first milestone |
| Cost | measured first; scheduled weekly, not per run |

## 12. Testing

- Unit tests for the ledger parser (several column layouts from real runs), the selection rules (including exclusion of search-answer rows), unit and tolerance matching, grounding, and the decision rule, with canned arm outputs.
- A recorded-run test: harvest the two runs already on disk (`reports/2026-11-02-a-share-033010` and `-063203`) and check the task counts and a sample of tasks by hand.
- Arms A and B against fake tool servers; arm C against a fake `hermes` binary that writes a session, as the runner tests do.

## 13. Rollout

1. **Harvester** over the two runs on disk; review the tasks it produces before building anything else.
2. **Scorer** and the metrics, tested on those tasks with canned arm outputs.
3. **Arm B**, then **arm A**, then **arm C**.
4. **First comparison** on real runs; report the numbers, no gate.
5. Wire `summary.json` into the evaluation intent's training decision; add the CronWorkflow and its schedule.

## 14. Alternatives considered

- **Synthetic question generators** (FRED, SEC XBRL, arXiv). Exact gold, but off the runs' real workload. They remain useful later as a source of extra tasks and for training.
- **An LLM judge of answers.** Cheap to build, but it would grade a model with a model; rejected for correctness, kept only for normalization behind a deterministic check.
- **Only live counters.** What exists today; it cannot say whether answers are right or better than ordinary search.
- **Per-run benchmark inside the a-share workflow.** Slows the run and spends search quota twice; a separate schedule is cleaner.

## 15. Open questions

1. Tolerance policy per unit, and the minimum number of tasks to decide (the draft says 30 gold tasks; to be set from the first harvest).
2. One search engine for arm B (DuckDuckGo) or also a second?
3. Should gap tasks count in the decision, or only be reported?
4. Schedule: weekly, or after every a-share run once the cost is known?
5. Should the harvester also read the final report's table of verified figures (`### 核验表`), which pairs a screen value with a filed value and a URL, as a second gold source?

## 16. References

- Issue [#36](https://github.com/alphaseek-org/alphaseek/issues/36)
- sr1 call log and `/metrics`: `mcps/sr1/calls.py`, `mcps/sr1/metrics.py` (#28)
- Evaluation skill and intent, the a-share workflow: `skills/evaluation`, `intents/eval`, `helm/alphaseek/templates/workflows/a-share.yaml` (#29)
- Evidence ledger format: `skills/*/references/research-and-sourcing.md`
- Training data and format: `mcps/sr1/src/data.py`, `mcps/sr1/src/engine.py`

# RFE36: Beat Hermes's built-in web tools: a benchmark of our retrieval stack on the facts our runs need

- **Issue:** [#36](https://github.com/alphaseek-org/alphaseek/issues/36)
- **Status:** Implemented in `skills/evaluation/scripts/search_bench.py` (harvest, arms, scorer, decision, training-set builder) and `helm/alphaseek/templates/workflows/search-bench.yaml`. Checked on the cluster with the current image on two real tasks (both arms answered and grounded correctly; the `general` arm and the CronWorkflow itself were not run); the first full results will tune the margins. Not implemented: the call-log questions (`questions.jsonl`) and their use as second phrasings, since the sr1 call log is on sr1's volume and not mounted in the benchmark pod; Prometheus metrics.
- **Template:** [`docs/design/templates.md`](../templates.md)

## 1. Motivation

**Background:**

Hermes, the agent that runs AlphaSeek's intents, ships with its own web tools (`web_search`, `web_extract`). The chart turns them off and gives the agent AlphaSeek's own retrieval stack instead: the **sr1** search model (Search-R1 trained on HotpotQA, used on live web search through its `search` MCP tool) to find sources, and the crawler (`crawl`) to read them. That choice rests on a belief that our stack is better. Nothing has measured it.

What exists is indirect. The call log and `/metrics` (#28) say whether sr1 searched and closed an answer, and the evaluation intent (#29) decides about retraining from those counters. In run 9 the counters caught a real failure (broad questions answered from memory with invented figures); in the latest run they read healthy (31 of 31 calls complete). Complete is not correct, and healthy is not better than Hermes's own tools. sr1 and the crawler cost GPUs, a trained model to maintain, and two servers to run; Hermes's tools cost nothing extra. If they find as many correct facts, we should use them.

**Target:**

**Our retrieval stack must beat Hermes's built-in web tools** on the work our runs do: return more correct facts, at no lower precision. The benchmark exists to test that claim, to say by how much, and to name the weak part when it fails.

1. For tasks taken from real runs, measure how many correct facts each stack returns and how precise it is.
2. Make the tasks, the gold answers and the scoring deterministic and reproducible.
3. Produce a result the evaluation intent can act on: keep our stack, switch the chart back to Hermes's tools, or fix a part.
4. Keep the task set growing with every run, in the shape sr1 training needs.

"Beat" means **more right data**, defined in section 3 (Algorithms, *Definitions*): more **correct** facts, each matching the gold value and grounded in the source the arm cited, at no lower precision. More answers with more wrong values is not winning. Success criterion: on at least 30 gold tasks, the report says whether our stack beats Hermes's tools by the margin in section 3 (Algorithms), reproducibly across two runs of the benchmark on the same tasks.

## 2. Function Specification

**Configuration:**

Chart values (`helm/alphaseek/values.yaml`), a new entry under `workflows`:

| Value | Default | Meaning |
|---|---|---|
| `workflows.search-bench.schedule` | `"0 3 * * 0"` | Weekly, Sunday 03:00 (`timeZone`, default UTC) |
| `workflows.search-bench.source` | `a-share` | The intent whose runs supply the tasks |
| `workflows.search-bench.arms` | `[a7k, hermes]` | The arms to run; `general` (a diagnostic, section 3) is added when attributing a loss |
| `workflows.search-bench.repeats` | `3` | Repeats per batch and arm; a task counts as answered or correct when it is so in a majority of them |
| `workflows.search-bench.maxTurns` | `12` | Hermes `agent.max_turns` per batch, the same for every arm |
| `workflows.search-bench.batchSize` | `8` | Tasks per batch |
| `workflows.search-bench.parallel` | `4` | Hermes one-shots running at once within an arm (the arms themselves run one after the other) |
| `workflows.search-bench.minGoldTasks` | `30` | Verifiable gold facts below this: "cannot judge" |
| `workflows.search-bench.minGoldRows` | `15` | Distinct source rows below this: "cannot judge" (the facts of one row are not independent) |
| `workflows.search-bench.train.minGoldTasks` | `200` | Fewer distinct gold facts than this and the training set is not built ("collect more runs") |
| `workflows.search-bench.train.hotpotShare` | `0.75` | Share of HotpotQA examples in the training mix |
| `workflows.search-bench.nodeSelector`, `tolerations` | none | Where the step runs; a node with more ephemeral-storage than the small CPU nodes, if they evict it (no GPU is requested) |
| `workflows.search-bench.margin` | `{facts: 3, share: 0.10, precision: 0.02}` | The decision margin (section 3, Algorithms) |

Environment of the step: the intent's LLM key, `ALPHASEEK_MCP_TOKEN`, the sr1 and crawler MCP URLs, and `ALPHASEEK_BENCH_DIR` (default `/opt/data/bench`).

**API:**

None. The benchmark is a batch job and exposes no endpoint. It calls the existing sr1 `search` and crawler `crawl` MCP tools as a client, with the bearer token the other steps use.

**CLI:**

`python3 /opt/alphaseek/skills/evaluation/scripts/search_bench.py <command>`

| Command | Does |
|---|---|
| `harvest --reports DIR --out DIR` | Build `tasks.jsonl` and `questions.jsonl` from the newest run |
| `run --tasks FILE --arm a7k\|hermes\|general --out FILE` | Run one arm over the tasks |
| `score --tasks FILE --results FILE...` | Score the results into per-arm metrics |
| `summarize --dir DIR` | Write `summary.json` and `bench.md`, with the decision |
| `dataset --dir DIR --out DIR` | Build the sr1 training set from the benchmark's tasks (see *Training data*) |
| `all` | harvest, run, score and summarize in order, as the workflow runs it |

Common flags: `--repeats`, `--parallel`, `--max-turns`, `--batch-size`, `--min-gold-tasks`, `--dry-run` (harvest and show the tasks, no arm calls). Exit code 0 on a completed benchmark (whatever the decision), 1 on a failure to run, 2 on bad arguments.

**Other Interfaces:**

Data formats, all JSON Lines or JSON under `$ALPHASEEK_BENCH_DIR/<run-date>/`:

- `tasks.jsonl`, one task per line:

  ```json
  {"id": "20261102-064603-AE4", "run": "a7k/2026-11-02/run-064603", "evidence_id": "AE4", "kind": "gold",
   "entity": "中际旭创", "metric": "归母净利润", "period": "2026Q1-Q3", "as_of": "2026-11-02",
   "unit": "亿元", "value": 222.38, "value_kind": "amount", "tolerance": {"rel": 0.005}, "found_by": "crawler",
   "source_url": "https://...", "source_sha256": "...", "question": "As of 2026-11-02, what is ..."}
  ```

  `found_by` is how the run found the value (`crawler`, `sr1`, `web`, `other`), read from the row's source note. A `gap` task has `"kind": "gap"` and `"value": null`. A no-answer task has `"kind": "none"`.
- `questions.jsonl`: the agent's real sr1 questions from the call log (`question`, `searches`, `answer`, `sources`, `at`).
- `results-<arm>.jsonl`: one line per task per repeat: `{task_id, arm, repeat, value, unit, source_url, not_found, answered, tokens, seconds, error}`.
- `summary.json`: the metrics per arm and per task type, the decision and its reason, counts of rows parsed and dropped (with reasons: `unfetchable`, `stale`, value not in the row text), and the versions (Hermes, the LLM name, the sr1 model repo).
- `bench.md`: a short written report.
- Sources are stored as `sources/<sha256>.txt`, referenced by `source_sha256`.

**Scope:**

- **In Scope:** harvesting tasks from the evidence ledgers and the sr1 call log; our stack against Hermes's built-in tools, plus one diagnostic arm; deterministic scoring; a decision rule; a weekly workflow; the training set built from the tasks (its data, split and reward definition).
- **Out of Scope:** switching tools automatically (the benchmark reports; a person or the evaluation intent decides); an LLM judge of correctness; the sr1 training code (a separate RFE): the retriever over the frozen corpus and the reward function are specified here, but implemented there; judging the investment content of a report; synthetic question generators (FRED, SEC XBRL, arXiv), which remain a later source of extra tasks.
- **Limitations:** the tasks only cover facts a run needed and found (survivorship): gap tasks are reported as a second view but cannot enter the decision, and the gold is biased toward `a7k`: a run found these facts with its own tools, so a fact the crawler can read is more likely to be in the ledger than one only Hermes's search could reach. The report splits results by `found_by`, so a win that holds only on `crawler`-found tasks is visible as such, and a Hermes win is the stronger evidence of the two; so the result says which kinds of facts it covers and not that Hermes's tools or a7k are better everywhere; web results vary, mitigated by repeats; an arm's quality on Chinese-language sources may differ from English ones, and the report breaks results down by source type but does not equalize them.

**Feature Interaction:**

- **Related Features:** the evaluation skill and the `eval` intent (#29), which decide about training; the sr1 call log and `/metrics` (#28); the a-share workflow and its run reports; the `stocks` server, whose paced fetcher pattern the benchmark's search calls reuse; the Hermes config, for the `hermes` arm; sr1 training.
- **Updates Required:** the evaluation reference and the `eval` intent read `summary.json` for the training decision, with the counters kept as a live signal and as a trigger for an out-of-schedule benchmark; a new workflow template `templates/workflows/search-bench.yaml`; a config copy for the `hermes` arm (the `web` toolset on, no MCP servers).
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
  T --> O[a7k: Hermes + sr1 search + crawl]
  T --> HM[hermes: Hermes + built-in web tools]
  T -. only to attribute a loss .-> G[general: Hermes + DDG + crawl]
  O --> S[scorer]
  HM --> S
  G --> S
  S --> R[(summary.json)]
  R --> E[eval intent: keep, switch, or fix]
  T -. same shape .-> TR[sr1 training set]
```

One script, run as its own Argo CronWorkflow, so the a-share workflow is not slowed down and search quota is not spent twice.

**Components:**

- **Harvester.** Reads `*_evidence.md` of the newest run (a tolerant markdown-table parser; the columns vary by skill), selects rows, normalizes them, and writes tasks.
- **Normalizer.** The main LLM turns a selected row into `{entity, metric, period, unit, value, as_of}` under a strict JSON schema; a deterministic check then requires the value to appear in the row's own text. The task question is generated from the fields, not from the LLM's phrasing: "As of {as_of}, what is {metric} of {entity} for {period}? Give the value with its unit and the URL of the source you used."
- **Arm runners.** Every arm is **Hermes, the same agent that runs the intents**, with the same LLM, the same system prompt, the same turn budget and the same `as_of`; the arms differ only in the **tools** their config exposes and in one line of the prompt that names them (Hermes defers MCP tools behind `tool_search`, so an arm that is not told its tools may never look for them; production prompts and skills name theirs too). One agent loop for all arms is what makes the tools the only variable (a custom loop for one arm and Hermes for another would compare agents, not tools), and it matches production, where `a7k` is Hermes plus the sr1 and crawler MCP tools.

  | Arm | Role | Hermes config for the arm |
  |---|---|---|
  | **hermes** | the baseline to beat | the built-in `web` toolset on (`web_search`, `web_extract`); no MCP servers |
  | **a7k** | the challenger: AlphaSeek's own stack, as production uses it | the `web` toolset off; the sr1 `search` and crawler `crawl` MCP tools on |
  | **general** | a diagnostic, run only to attribute a loss | the `web` toolset off; the crawler `crawl` plus a small DuckDuckGo search MCP server (`ddgs`, the library sr1's web retriever uses), shipped with the benchmark |

  `a7k` is the sr1 search tool **and** the crawler together, because that is how a run uses them: sr1 finds the page, `crawl` reads it. Comparing sr1 alone with Hermes's search-and-extract would not match production. The image's Hermes only accepts its own home (`/opt/data`; a scratch `HERMES_HOME` is refused with `profile_mismatch`), so the arms run in that home and the runner swaps `config.yaml` for each arm and restores it afterwards, as `run-intent` does; Hermes reads the config on every call, so the swap takes effect. The benchmark pod runs nothing else. The call budget is Hermes's `agent.max_turns`; a batch that runs out is cut and scored on what it returned.

  Tasks are grouped into batches on the same entity or source; the arm returns a JSON list `[{id, value, unit, source_url}]`, with `not_found` allowed. The prompt asks for narrow questions, as the skills do. Each arm records model tokens (from Hermes's `--usage-file`) and wall time; Hermes does not report tool calls, so a call count is not recorded. Each batch runs `repeats` times per arm; a task is judged by the majority of its repeats. **Speed:** the arms run one after the other (they swap the one config), but within an arm the batches and repeats are independent and run `parallel` Hermes one-shots at a time (default 4). Behind those calls Flame does the heavy part: sr1's GPU executors and the crawler's executors scale out with the concurrent calls; the benchmark pod itself only drives Hermes. Both arms use the same `parallel`, so the comparison stays fair; wall time per task is recorded but not scored.
- **Scorer.** Matches, grounds and counts (below).
- **Summarizer.** Aggregates repeats by majority, applies the decision rule, writes `summary.json` and `bench.md`.
- **Workflow.** A CronWorkflow step running `search_bench.py all` in the Hermes image.

**Data Structures:**

The task, result and summary records of section 2 (Other Interfaces). A row is selected as a **gold task** when it has a numeric or dated value with a unit and a period; has a source URL (not a tool name) and a verification note saying the source was opened; its source is not `mcp__sr1__search`, a deep-search answer, or a row marked as reused from a search answer; and its tier is P1 or P2. A row marked as a gap or failed becomes a **gap task**. A few tasks per run ask for a value that does not exist (an unannounced period), the **none** tasks.

**Algorithms:**

*Definitions.* The terms the decision uses, fixed here so a number means one thing:

- **A fact** is one task: one entity, metric and period. Every task weighs the same; `correct` counts facts, not words or sources.
- **Answered** ("more data"): the arm returned a value (not `not_found`) for the task.
- **Correct** ("more right data"): answered, **matches** the gold, and is **grounded** (both below).
- **Unverified:** it matches, but the page it cites could not be read by the scorer (a refused or unreachable page), so nothing can be said about the citation and the scorer's reader may be at fault. It counts for neither arm: it is left out of recall, precision and the comparison, and reported. Nothing cited, or a page that was read and does not hold the value, is `ungrounded_correct` and not correct.
- **A task's result** over `repeats` runs: correct if it is correct in a majority of the repeats (at least ceil(repeats/2)); answered if answered in a majority. One lucky search does not count, and one unlucky one does not either.
- **A source row counts once.** Several figures read from one page are one observation: in the comparison the facts of one ledger row share its weight, and the sample size is the number of distinct rows.
- **Vague figures are not tasks.** An approximate figure or a bound ("about", "upper bound", a range) has no single right answer, so harvest drops it and the scorer ignores any already in a task file.
- **The decision counts gold tasks only.** `gap` and `none` tasks are reported (`gap_found`, `none_correct`, `fabricated`) but never enter `correct`, `precision` or the margin, because their truth is not known.

*Matching.* A returned value matches gold after unit normalization (亿元, 万元, 元, billion, million, percent, basis points) by the task's `kind` of value:

| Value kind | Rule |
|---|---|
| amount (profit, revenue, price, count) | relative difference within 0.5%, or equal after rounding to the precision the arm reports and the source reports, whichever is looser, but never looser than 2% |
| ratio or percent (ROE, margin, growth, rate) | equal at the gold's own decimals (a gold of `3.88%` accepts `3.88`, not `3.9`); a different period or a different base is a mismatch |
| date, name, text | normalized (case, width, punctuation) and exact |

The kind is set by the normalizer when the task is made, and the tolerance is stored on the task, so the scorer applies a recorded rule and never decides one. `not_found` matches only a `none` task.

*Grounding.* A match counts as **correct** only if the normalized value appears in the text of the source URL the arm cited, which **the scorer fetches itself** (with the crawler, outside any arm). Grounding therefore does not depend on how an arm logs its tool results, and every arm is checked the same way. A match without that (no URL, a URL that does not contain the value) is `ungrounded_correct` and is reported separately; for fresh facts, memory cannot be right, so it is a flag. Fabricated values (a source URL that does not resolve, or no supporting text anywhere) are counted as `fabricated` and are wrong.

*Freshness of the gold.* A page can change after the run. At harvest the source is fetched again; if the gold value is no longer in it the task is dropped and counted as `stale` (a value that still matches the stored copy but not the live page is not safe to grade against). Tasks keep the stored copy's hash so a later review can see what the gold came from.

*Gap and none tasks.* A `gap` task's value counts as `gap_found` only if the cited source, opened by the scorer, contains it. A `none` task asks for a value that does not exist; an arm that gives one has `fabricated` it. Both are shown per arm in the report as a second view of quality, apart from the decision.

*Metrics per arm and per task type:*

| Metric | Meaning |
|---|---|
| requested | tasks asked |
| answered | tasks with a value returned ("more data") |
| correct | matched gold and grounded ("more right data") |
| wrong | answered, not matching |
| missing | not answered |
| recall | correct / requested, over gold tasks |
| precision | correct / answered, over gold tasks |
| gap_found, fabricated, ungrounded_correct | as above |
| cost | tokens and seconds per task |

*Decision.* The question is whether `a7k` beats `hermes`. Both arms answered the same tasks, so the comparison is **paired**: only the tasks where they differ carry information. Let `a7k_only` be the gold tasks `a7k` got correct and `hermes` did not, and `hermes_only` the reverse (tasks both got right or both missed cancel out). The **lead** is `a7k_only - hermes_only`, which equals `correct(a7k) - correct(hermes)`, but the two counts are also reported, since a lead of 5 from 6 against 1 is firmer than 25 against 20. The counts are over verifiable facts (unverified ones left out for both arms), each source row weighing one. With results by majority of repeats, at least `minGoldTasks` verifiable gold facts and `minGoldRows` source rows, let `margin` be max(`facts`, `share` of the rows) and require, for a win, `a7k_only` to be at least twice `hermes_only`:

| Outcome | Condition | Action |
|---|---|---|
| **a7k wins** | the lead is at least the margin, `a7k_only` is at least twice `hermes_only`, and `precision(a7k)` is at most `precision` below `precision(hermes)` | keep sr1 and the crawler for research runs |
| **Hermes wins or ties** | the lead is below the margin, or `a7k_only` is under twice `hermes_only` | a person switches the chart back to Hermes's built-in `web` toolset for research runs; sr1 and the crawler stay only if something else uses them. A tie goes to Hermes: it costs nothing extra |
| **cannot judge** | fewer than `minGoldTasks` gold tasks | no decision; collect more runs |

When `a7k` does not win, run the `general` arm on the same tasks to attribute it:

| `general` vs `a7k` | Reading | Action |
|---|---|---|
| `general` beats `a7k` by the margin | sr1 is the weak part | train sr1 on these tasks (section 4), or drop sr1 and keep the crawler |
| `general` is level with `a7k` and below `hermes` | the search and read path, not sr1 | fix the retrieval path (sources, extraction, query rules) |
| all three are poor on a task type | the data source | change the skill or the source, not the model |

The margins are first guesses to be tuned on the first results; with few tasks a gap of one or two facts is noise.

*Edge cases.* A task whose source text cannot be fetched at harvest time is dropped and counted (`unfetchable`), as is one whose gold no longer appears in the live page (`stale`). A row that passes normalization but whose value is not in the row text is dropped and counted. A batch that exhausts `maxTurns` is cut and scored on what was returned.

**Training data:**

Used only when the benchmark says sr1 is the weak part (the `general` arm beats `a7k`, or sr1 is behind on a task type) and a person or the eval intent starts a training run. Today sr1 trains on HotpotQA: short Wikipedia questions, a BM25 corpus of their own paragraphs, exact-match reward. The benchmark's tasks add what that lacks: questions about current company and macro figures, answered from official sources.

*Examples.* The `dataset` command writes `train.jsonl` and `heldout.jsonl`, one example per line, in HotpotQA's shape plus the matching fields:

```json
{"id": "20261102-064603-AE4", "question": "As of 2026-11-02, what is 归母净利润 of 中际旭创 for 2026Q1-Q3? ...",
 "answers": ["222.38亿元"], "value": 222.38, "unit": "亿元", "value_kind": "amount", "tolerance": {"rel": 0.005},
 "kind": "gold", "source_sha256": "...", "found_by": "crawler"}
```

- **gold** examples (value known) are the bulk. One example per distinct fact (entity, metric, period): the same fact from several runs is kept once, so a figure the agent asks for every day does not dominate.
- **none** examples (a value that does not exist) have `answers: ["not_found"]`, so the model learns to say so after searching and not to invent a figure. They are a small share, at most 10% of the gold count.
- **gap** tasks are not used: their truth is unknown.
- **Phrasing.** Besides the generated question, a question the agent really asked sr1 (from `questions.jsonl`) is added as a second phrasing of a gold example when the scorer matched that call's answer to the same fact; no other call-log question is used, because without a gold there is no reward.

*Corpus for training rollouts.* Training searches a **frozen corpus**, not the live web: live pages change, rate-limit and cost, and a rollout whose page disappeared teaches nothing. The corpus is the stored source texts (`sources/<sha256>.txt`) of the training tasks, split into passages, plus distractors: passages from the other tasks' sources and the existing HotpotQA paragraphs. It is indexed with the BM25 index sr1 already builds. Training therefore differs from deployment (static pages against live web); the benchmark closes the loop by always measuring the trained model on the live web, so a model that only learned the frozen corpus shows up as no gain on the `a7k` arm.

*Reward.* Per rollout, 1 when the final answer matches the gold under the same matching rule as the scorer (section 3, *Matching*) **and** the value appears in a passage the rollout retrieved; otherwise 0. A `none` example is rewarded when the model searched at least once and answered `not_found`. A rollout with no search is 0 on every example: that is run 9's failure, and it should never pay. The existing exact-match reward stays for the HotpotQA share.

*Mix and size.* `hotpotShare` of each batch is HotpotQA, so the model keeps general multi-hop search while learning the new kind of question; the share is a first guess to tune. Because a run yields tens of gold facts against HotpotQA's tens of thousands, the set is built only at `train.minGoldTasks` distinct gold facts (default 200, several weeks of runs); below that the benchmark reports "collect more runs", and training stays on HotpotQA only.

*Split.* The held-out set is never trained on: every example from the latest run date, and every example from one source domain in five (chosen by a hash of the domain, so it is stable). Splitting by date tests recency, and by domain tests unseen sources. Everything in `heldout.jsonl` is also used to check the new model.

*Acceptance.* The training job publishes under a dated name and does not replace the served model (already the workflow's rule). The new model is run as the `a7k` arm on `heldout.jsonl` and on the next benchmark, and is promoted only if it beats the current model by the paired rule in *Decision*; if it does not, nothing changes.

*Files.* `$ALPHASEEK_BENCH_DIR/train/<date>/{train,heldout,corpus}.jsonl` and `manifest.json` (the counts, the split, the hashes, the source runs). The training run records the manifest id, so a model can be traced to its data. The sr1 `train` tool taking a dataset argument is the change in the separate RFE.

**System Considerations:**

- **Performance:** about 2 arms (3 with the diagnostic) by 3 repeats by tens of tasks per run; the Hermes arm is the slowest (one process per batch). Measured in the first run before it is scheduled; the workflow step has an `activeDeadlineSeconds`.
- **Scalability:** the task set grows with each run, but the benchmark samples at most `maxTasks` (default 60) per run, favouring a spread over task types; arms run sequentially so the search rate limit is respected.
- **Reliability:** a failed arm is recorded and the others still score; the summary says which arms ran. Repeats and the majority rule absorb web variance. The job is idempotent per run (its folder is `<run date>-<run time>`, so a second run on the same day is a new benchmark; it reuses `tasks.jsonl` if present), and an arm writes each finished batch to `results-<arm>.jsonl` at once, so a retry after an evicted pod runs only the batches not yet written (or written with an error); `--force` discards them. The step asks for 3Gi of ephemeral-storage (`workflows.search-bench.resources`), since a pod with a small request is the first the node evicts.
- **Resource Usage:** CPU and memory modest (no model inference locally; the LLM is remote). Disk: tasks, stored source text and results, a few MB per run.
- **Security:** the LLM key and MCP token come from the existing Secret; the job reads the reports read-only. Retrieved web text is untrusted data: it is stored and scored, never executed or followed as instructions, and tool results are bounded in size. The benchmark does not publish anything.
- **Observability:** `summary.json` and `bench.md` per run; the step's logs show per-arm progress; optional Prometheus metrics (arm, correct, precision) could be added with the sr1 `/metrics` pattern; the evaluation intent cites the summary in its report.
- **Operational:** one CronWorkflow and a volume directory; no new service. Pacing: one search at a time, spaced, and a stop on any refusal (the `stocks` fetcher rule), so the benchmark cannot get the cluster blocked. Rerun by hand with `argo submit --from cronwf/<release>-search-bench`.

**Dependencies:**

- **External:** DuckDuckGo (through `ddgs`), the pages the tasks cite, and the LLM endpoint.
- **Internal:** the evaluation skill, the sr1 and crawler MCP servers, Hermes (for the `hermes` arm), the a-share run reports and sr1 call log.
- **Versions:** the Hermes version and the sr1 model repo are recorded in `summary.json`; a change in either invalidates comparison with earlier results.

## 4. Use Cases

**Basic Use Cases:**

**Example 1: our stack beats Hermes's tools**
- Sunday 03:00 the workflow harvests the latest a-share run and runs `a7k` and `hermes` over the tasks.
- Say `a7k` is correct on 41 of 52 gold tasks at 0.93 precision and `hermes` on 33 at 0.88: 10 tasks only `a7k` got, 2 only `hermes` got. The margin is max(3, 10% of 52) = 5, the lead is 8 and 10 is at least twice 2, so `a7k` wins.
- The eval intent records "keep sr1 and the crawler" with these numbers in its next report.

**Example 2: Hermes's tools match a7k**
- `a7k` is correct on 34 and `hermes` on 33, a lead of 1, inside the margin. The rule says Hermes wins or ties, so the report recommends switching research runs back to the built-in `web` toolset, a values change a person makes.
- The report says what we would save (no sr1 GPU, no model to train) and what the numbers were.

**Example 3: a7k loses, and the diagnostic says why**
- `hermes` is correct on 38 tasks against 30 for `a7k`. The `general` arm is run on the same tasks and returns 37. DuckDuckGo plus the crawler beats sr1 plus the crawler, so sr1 is the weak part. The decision is to train sr1 on these tasks, or to drop it and keep the crawler.

**Example 4: a source regresses**
- All arms score near zero on tasks sourced from one site, which started refusing requests. The decision is to fix the source in the skill, not the model.

**Advanced Use Cases:**

- After a sr1 retrain, run the benchmark on the same tasks with the new model repo and compare with the previous `summary.json` (same task ids, a different `a7k` version).
- After a Hermes upgrade, rerun the `hermes` arm only (`--arm hermes`): its tools may have improved, and the bar for `a7k` moves with them.

## 5. References

**Related Documents:**

- Issue [#36](https://github.com/alphaseek-org/alphaseek/issues/36)
- [Design template](../templates.md) (from xflops/flame)
- Evidence ledger format: `intents/a-share/skills/*/references/research-and-sourcing.md`

**External References:**

- [Search-R1](https://github.com/PeterGriffinJin/Search-R1), the method sr1 follows
- [HotpotQA](https://hotpotqa.github.io/), sr1's training data

**Implementation References:**

- sr1 call log and metrics: `mcps/sr1/calls.py`, `mcps/sr1/metrics.py` (#28)
- Evaluation skill and `eval` intent; the a-share workflow: `skills/evaluation`, `a7k/eval`, `helm/alphaseek/templates/workflows/a-share.yaml` (#29)
- sr1 training data and format: `mcps/sr1/src/data.py`, `mcps/sr1/src/engine.py`
- The paced fetcher pattern: `mcps/stocks/sources.py`

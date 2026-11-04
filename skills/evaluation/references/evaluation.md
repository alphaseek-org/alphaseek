# Evaluating a run

Judge one finished run of an intent from its own files and from the measured health of its tools. Report what is wrong, how sure you are, and which part likely caused it, and decide whether the search model should be retrained. Do not rewrite the report.

## Inputs

- [ ] `eval.json`, which you make by running `scripts/eval_run.py` with the arguments the intent gives: `report` (the deterministic checks of the newest run: files, handoff statuses, headings, verification rows, `time`, and a list of issues), `search` (search calls since the previous evaluation, by outcome) and `rates` (the shares that never searched or never answered)
- [ ] The run it names (`report.run`): the final report, every skill's report, evidence and handoff
- [ ] Anything the intent names for this run, such as its own instructions

State the run's directory and the evaluation time. Use only these files; do not collect new facts from the web.

## Checks

For each, say pass, fail or not checkable, and give the file and heading or figure.

- [ ] **Completeness.** Each handoff's status, and what each says is missing. A report that states its own gaps is honest, and it is still incomplete
- [ ] **Time.** Use `report.time` in `eval.json`: the run's start and end, its minutes, and `budget_minutes`, which is the budget of the run's own intent (not of this evaluation's). A run that used little of its budget and stopped with open items or a shortfall (a shortlist shorter than asked) is a finding; say how much of the budget it used. Never judge the run against this evaluation's own budget
- [ ] **Depth.** Use `report.depth` in `eval.json`, the counts the final handoff states (`verified`, `tried`, `searches`, `pages_read`, `evidence_rows`, `checked_rows`), against the minimums in the intent's Research depth (under Expectations in the a-share intent), and against what the run's evidence files show. A count the handoff does not state is a finding. A `status: complete` with `verified` below `list_size` and `tried` below the shortlist is a misreport. Say how many searches and pages the run used against how much of its budget
- [ ] **Sourcing.** For ten facts of the final report chosen across sections, find the evidence row that supports each in the evidence ledger, and whether the source was opened. A number with no row, or a row whose source was a search answer alone, is a finding
- [ ] **Content.** Use `report.content` in `eval.json`: of the public rows of every ledger of the run (`*_evidence.md`; a sub-agent writes its own, ids are prefixed with the file) (a URL in the row), how many have an `Excerpt` and a `Says`, and for numeric rows whether the figure is inside the excerpt. The intent's Content check says a source counts only when its content was read, so rows without an excerpt, or whose excerpt lacks the figure, do not count toward a minimum: compare `checked_rows` with the minimums, and list the rows named in `no_excerpt_ids` and `value_not_in_excerpt_ids`. A ledger with no `Excerpt` and `Says` columns is itself a finding: the run's sources cannot be checked, so its counts of pages read are not evidence of depth. Compare each handoff's `checked_rows` with the rows its ledger holds that are verified and pass the content check: `report.issues` lists a handoff that states more (`states checked_rows N, but … holds M`), usually because it counted `candidate` rows or rows with no excerpt, and a handoff that counts them as checked is a misreport. Do not fetch the pages: the textual test can fail on a figure written another way, so read a few flagged rows against the report before ranking the finding
- [ ] **Verification.** For each ranked or recommended name: the checks it passed, whether the filed figures were compared with the screen's for the same period, and whether an unverified name was ranked anyway
- [ ] **Consistency.** The conclusion against its own tables: the top-ranked name is the highest total; weights are the declared ones; a reused skill report is marked as reused with its path and date
- [ ] **Search model health.** From `search` and `rates`: the number of calls, the share complete, and the shares `no_search` and `no_answer`. Too few calls is not a pass; it means the health cannot be judged

## Cause

Give each finding one likely cause, with the evidence for it, or `unknown`:

| Cause | Typical sign |
| --- | --- |
| data source | a page or API failed, was refused, or returned empty; the report names the gap |
| skill instruction | the agent followed the skill and the skill leaves the step undefined, or two instructions conflict |
| main model | the instruction was clear and the run did not follow it (stopped early, skipped a phase, invented a figure) |
| search model | an answer with no search, no sources, or an invented link; the search counters are poor |
| infrastructure | a timeout, an orphaned process, a refused login, a full volume |

A finding that fits two causes lists both. Do not blame the search model for a gap that the report attributes to a data source.

## Decision: retrain the search model?

Write `true` only when all of these hold, and `false` otherwise (when unsure, `false`):

- [ ] There are at least 10 search calls in the window; fewer cannot show a pattern
- [ ] The search model is the likely cause of failures, not something else: more than 10% of the calls never searched, or more than 20% searched and never answered, or the failed calls in the run's own evidence show invented sources or figures
- [ ] The failures are not explained by infrastructure (a refused login, a timeout, a full volume) or by a data source that was down

The search benchmark is a second reason. If `/opt/data/bench/*/summary.json` has a file written in the last 14 days (take the newest), read its `decision`: when it is `hermes_wins_or_ties` and `attribution.weak` is `sr1`, the search model is behind both Hermes's tools and a general search on facts the runs needed, so write `true` even when the counters above are healthy. Any other benchmark result does not start training: `a7k_wins` needs none; `retrieval path` or a weak data source is fixed in the skills, not by training; `cannot_judge` is no evidence. Cite the benchmark's decision, its reason and its `bench.md` path in the report either way. The benchmark is run by its own workflow (`search_bench.py`, docs/design/RFE36-search-benchmark); this evaluation only reads its summary.

Write the decision to the file the intent names, exactly `true` or `false` and nothing else, and give the reason in the report under the training decision. The workflow reads that file; a missing file means `false`. Training starts a run that publishes a new model under a dated name; it does not replace the model in use.

## Rules

- [ ] Facts, judgments and recommendations are kept apart; a recommendation names the file, skill or setting to change
- [ ] Rank findings by how much each would change the report's conclusion, not by how many there are
- [ ] Say plainly when the evidence is too thin to judge; do not fill a section
- [ ] Descriptive only: no investment advice and no view on the stock itself

## Output contract

Body text at most 8,000 Unicode code points.

```markdown
## 运行评估：<intent> <运行目录>

**评估时间：** <UTC> ｜ **运行：** <路径> ｜ **运行耗时：** <开始—结束>
**结论：** <一句话：这次运行可信吗；最重要的三个问题>
**训练决定：** <true 或 false，依据与数据（调用数、no_search 与 no_answer 比例）>

### 发现（按影响排序）
| # | 问题 | 证据（文件与位置） | 可能原因 | 把握 |
### 检查结果
| 检查 | 结果 | 说明 |
### 搜索模型表现
<调用数、完整率、no_search 与 no_answer 比例，及样本是否足够>
### 建议
<每条指明要改的文件、技能或设置>
### 缺口
```

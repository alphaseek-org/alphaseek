# Evaluating a run

Judge one finished run of an intent as a whole: its final report, the plan in it when it has one, and every other report of the run with its evidence ledger and handoff. Report what is wrong, how sure you are, and which part likely caused it. Do not rewrite the report and do not collect new facts.

## Inputs

- [ ] `eval.json`, which you make by running `a7k/eval/scripts/eval_run.py` with the arguments the intent gives: `report` (the deterministic checks of the newest run: files, handoff statuses, headings, verification rows, the content of the ledgers, `plan`, `time`, `depth`, and a list of issues)
- [ ] The run it names (`report.run`): the final report, every skill's report, evidence and handoff
- [ ] The intent and the practice the run followed (what it had to do and the minimums it had to meet)

State the run's directory and the evaluation time. Use only these files; do not collect new facts from the web. The deterministic content and handoff-count measurements cover the subject's original research ledgers, including undeclared research-worker ledgers. They exclude the reserved `eval`, `oppo`, `epsilon` and `improve` evidence and handoffs, which are later assessments or exploration rather than evidence used by the original research. When an assessment is itself the final subject, only its own evidence and handoff are measured. Re-evaluation must not change the original research counts merely because later artifacts were added.

## Checks

For each, say pass, fail or not checkable, and give the file and heading or figure.

- [ ] **Completeness.** Each handoff's status, and what each says is missing. A report that states its own gaps is honest, and it is still incomplete
- [ ] **Time.** Use `report.time` in `eval.json`: the run's start and end, its minutes, and `budget_minutes`, which is the budget of the run's own intent (not of this evaluation's). A run that used little of its budget and stopped with open items or a shortfall (a shortlist shorter than asked) is a finding; say how much of the budget it used. Never judge the run against this evaluation's own budget
- [ ] **Depth.** Use `report.depth` in `eval.json`, the counts the final handoff states (`verified`, `tried`, `searches`, `pages_read`, `evidence_rows`, `checked_rows`), against the minimums in Research depth (in the intent's `references/`), and against what the run's evidence files show. A count the handoff does not state is a finding. When the subject declares these minimums, a `status: complete` with `verified` below `list_size` and `tried` below the required shortlist is a misreport; do not invent a minimum for an intent that declares none. Say how many searches and pages the run used against how much of its budget
- [ ] **Sourcing.** For ten facts of the final report chosen across sections, find the evidence row that supports each in the evidence ledger, and whether the source was opened. A number with no row, or a row whose source was a search answer alone, is a finding
- [ ] **Content.** Use `report.content` in `eval.json`: of the public rows of every ledger of the run (`*_evidence.md`; a sub-agent writes its own, ids are prefixed with the file) (a URL in the row), how many have an `Excerpt` and a `Says`, and for numeric rows whether the figure is inside the excerpt. The intent says, and the Content check in the intent's `references/` defines, that a source counts only when its content was read, so rows without an excerpt, or whose excerpt lacks the figure, do not count toward a minimum: compare `checked_rows` with the minimums, and list the rows named in `no_excerpt_ids` and `value_not_in_excerpt_ids`. Compare each handoff's `checked_rows` with the rows its ledger holds that are verified and pass the content check: `report.issues` lists a handoff that states more (`states checked_rows N, but … holds M`), usually because it counted `candidate` rows or rows with no excerpt, and a handoff that counts them as checked is a misreport. A ledger with no `Excerpt` and `Says` columns is itself a finding: the run's sources cannot be checked, so its counts of pages read are not evidence of depth. Do not fetch the pages: the textual test can fail on a figure written another way, so read a few flagged rows against the report before ranking the finding
- [ ] **Execution.** How the run was carried out, from the run's `notes.md`, its handoffs and `hermes.md` (the run keeps no trace of its tool calls, so use only what these say). Independent work should run in parallel as far as the tools allow: the evidence for different candidates, sources, pages or data pulls in sub-agents (`delegate_task`, several in one batch) and in independent terminal tasks where the backend supports concurrency, not one after another in the main session. Say what ran in parallel and what ran serially, whether the serial part was independent work that could have run in parallel, and what the serial work cost in minutes or in coverage that the budget did not reach. A run that does not say how it ran is `not checkable`, and that is itself a finding: the run should note it. A run that used few of its minutes for the coverage it reached is not a parallelism problem, but a run that ran out of minutes with independent work done serially is For each ranked name: the checks it passed, whether the filed figures were compared with the screen's for the same period, and whether an unverified name was ranked anyway
- [ ] **Consistency.** The conclusion against its own tables: the ranking follows its declared return criterion and horizon; any weights are the declared ones; any purchase plan is consistent with the ranking; a reused skill report is marked as reused with its path and date
- [ ] **Investment conclusion.** Judge the conclusion against the subject intent. For a total-return ranking, check the common entry date and holding horizon, separately supported price and cash-distribution components, numerical scenarios and assumptions, dividend sustainability, corporate-action adjustments, confidence and downside. Facts and projections remain distinct, and the ordering follows the stated return cases. Require purchase quantities, board-lot checks, allocations and a capital limit only when the subject intent explicitly requests a purchase plan; use `report.plan` for those reports. A ranking-only intent does not require a buy plan. Unsupported leading conclusions or an omitted material downside are top findings
- [ ] **Reading.** The final report reads as a published research report: it describes no agents, sub-agents, intents, practices, skills, tools, files, paths or runs, every source URL is a link, times carry the date in Asia/Shanghai, the disclaimer says it is research and not personalized advice and that no return is guaranteed, and it stays within its length limit
- [ ] **Suggestions.** When the intent has a Suggestions section, for each suggestion say where the final report or another report covers it and with which evidence row (a source that was read), or that it is not covered. A suggestion that is missing or only named in a line is a finding; the suggestions are not part of the definition of success, so rank the finding by what the missing view would change in the conclusion
- [ ] **History.** When the intent has earlier runs (`report/<intent>/`), compare this run with the one before it and with the earlier ones: status, `depth` counts, minutes used, and the findings of their `eval.md`. Say which earlier findings are gone, which came back (a finding that an earlier improve step proposed a fix for and that is still there is a top finding, with the earlier run's name), and whether the counts rose or fell. The first run has no history: say so. Use the earlier runs' files only; do not rerun anything
- [ ] **Other reports.** For each report of the run besides the final one (the reports its steps or skills write), one line: does it meet its minimum in the practice, is its handoff honest, what is its weakest part. A run that wrote only the final report has none: say nothing about them, and do not count their absence as a finding

## Cause

Give each finding one likely cause, with the evidence for it, or `unknown`:

| Cause | Typical sign |
| --- | --- |
| data source | a page or API failed, was refused, or returned empty; the report names the gap |
| skill instruction | the agent followed the skill and the skill leaves the step undefined, or two instructions conflict |
| practice or intent | the agent followed the practice and the practice or the intent is silent, wrong or in conflict with another rule |
| main model | the instruction was clear and the run did not follow it (stopped early, skipped a phase, invented a figure) |
| infrastructure | a timeout, an orphaned process, a refused login, a full volume |

A finding that fits two causes lists both. Do not blame the model for a gap that the report attributes to a data source.

## Rules

- [ ] Facts, judgments and recommendations are kept apart; a recommendation names the file, skill or setting to change
- [ ] Rank findings by how much each would change the report's conclusion or the plan, not by how many there are
- [ ] Say plainly when the evidence is too thin to judge; do not fill a section
- [ ] Judge the ranking or any plan against the evidence in the run, not against what the market later did, and give no view of your own on any security

## Output contract

Body text at most 8,000 Unicode code points.

```markdown
## 运行评估：<运行目录>

**评估时间：** <UTC> ｜ **运行：** <路径> ｜ **运行耗时：** <开始—结束>
**结论：** <一句话：这份报告及其投资结论可信吗；最重要的三个问题>

### 总体评价
<这份报告整体如何：排名或计划是否有依据，回报口径与期限是否符合原目标，证据深度，可读性，与原目标的距离；各子报告一行评语>
### 发现（按影响排序）
| # | 问题 | 证据（文件与位置） | 可能原因 | 把握 |
### 检查结果
| 检查 | 结果 | 说明 |
### 建议
<每条指明要改的文件、技能或设置>
### 缺口
```

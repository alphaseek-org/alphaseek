---
# The runner resumes the session until these exist (see scripts/run-intent.sh): the final report, then each sub-report.
reports: [a_share_pick.md, china_macro.md, usa_macro.md, industry_trend.md, usa_top_company.md, china_top_company.md, enterprise_analysis.md]
sections: [### 综合评分排名, ### 核验表, ### 未入榜, ### 评分表, ### 方法与数据缺口]
budget_minutes: 80
---

# Intent: a-share

The target of the run. How to reach it (the steps, the skills, the tools, the time plan) is the [practice](practice.md), a suggestion: the agent may take another way when every expectation below still holds. Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Goal.** Rank the China A-share stocks of the AI industry by a fixed composite score over the evaluation period, and write the analysis report. The ranking is not a screen result alone: it is decided by a fixed rubric over what six skills found, in order. The output is a source-cited analysis for a reader who decides for themselves. It is not a recommendation to buy, sell or hold any security and not personalized advice, and it states plainly what would change the ranking.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `cutoff` | latest closed trading session, Asia/Shanghai | Point-in-time `as_of`; no later facts |
| `top_x` | 100 | Universe size: the largest AI-exposed issuers by total-issuer market capitalization in CNY |
| `theme` | AI | The AI industry, defined in the Reference below. Another theme, e.g. semiconductors, replaces it; `none` means the whole market |
| `horizon` | 12 months | The evaluation period the ranking looks at (not a holding period) |
| `list_size` | 10 | Maximum names in the verified ranking; a shorter verified list is correct only under the rule in Expectations |
| `finalists` | 5 | Top names of the verified ranking that get a full profile and enter the final scoring |

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Final report | `/opt/data/reports/a7k/<date>/run-<time>/a_share_pick.md` | Simplified Chinese; the template below; at most 14,000 Unicode code points excluding citations and evidence |
| Evidence ledger | `a_share_pick_evidence.md` (same directory) | One row per fact; cites the evidence IDs of the sub-reports, with the path for a reused one. A row from a public page has the columns `Excerpt` and `Says` (see Content check) |
| Handoff | `a_share_pick_handoff.md` (same directory) | First line `status:`, then the counts below, the paths and `as_of` of every sub-report it is built on (reused ones marked) |
| Sub-reports | `china_macro`, `usa_macro`, `industry_trend`, `usa_top_company`, `china_top_company`, `enterprise_analysis` (each `.md`, `_evidence`, `_handoff`) | One per area, with its evidence and handoff; the final report reads their handoffs. `enterprise_analysis` is one report with a profile section for each finalist, headed by the company's name and code, and its handoff lists the finalists it covers |

Write only under `/opt/data/reports/a7k/<date>/run-<time>/`; other paths are not writable.

The handoff's counts, one per line after `status:`: `verified: <names that passed>`, `tried: <names tried>`, `searches: <search calls>`, `pages_read: <pages opened>`, `evidence_rows: <rows in all the run's ledgers>`, `checked_rows: <rows in them that pass the content check>`. `status: complete` only when `verified` equals `list_size` or `tried` equals the shortlist size; otherwise `status: incomplete`.

## Expectations

**Time.**
- The report states its start and end (UTC, taken from the system clock) and its duration, and they match the clock.
- The budget is about 80 minutes, a ceiling for stopping and not a target; the job is killed at 90 minutes. A part cut short is named in the report with what is missing.

**Scope.**
- Work on the `top_x` names only: the universe comes from the market-data source, then per-company data is fetched for those names; never loop over every listed stock.
- A source that fails twice is dropped for this run and listed as a gap; the next source is used instead.
- The universe holds verified RMB-denominated A-shares on SSE or SZSE at the cutoff (BSE only if requested; venue alone is not enough); it excludes ST/*ST, suspended, insufficient listing history and entities whose identity is unresolved; it counts each issuer once, with one A-share line for market inputs. If it is smaller than `top_x`, the report says how many and why. It is a candidate pool: exposure is confirmed in verification.
- Market data is read from the cluster's cache, never from the outside sources. If the cache is empty or stopped, the gap is written and the universe is not built from another source. The report states which trading day the quotes are from; if the cache has no snapshot of the cutoff day, it says so and labels the screen with the day used.
- The screen uses one financial vintage for every name (the latest period that at least 70% of the universe had announced by the cutoff), states it, does not mix annual and quarterly figures, and lists a name that had not announced that period as unscored with the reason, not with an older figure.

**Content check.** A source counts toward a minimum only when its content was read and checked, not when it was merely opened or listed. A ledger row from a public page passes when:
- `Excerpt`: a verbatim passage of at most 200 characters from the page that contains the figure, date or statement the row records (for a PDF, from the page or section named);
- `Says`: one sentence, in the agent's own words, of what the page says, tied to the layer, company or claim the row supports;
- the page is dated, and the date is inside the window the claim needs;
- the row says whether the source is a company's own claim or independent, and primary or secondary.
A row whose excerpt does not contain its figure or statement, or that has no excerpt, does not count and is not `verified`. A search result, snippet or headline that was not opened is not a source. The handoff counts the rows that pass as `checked_rows`.

**Research depth** (minimums; count only items that pass the content check, count them as you go and state the counts in the handoff). The aim is the most useful evidence the budget can buy, not the shortest report that satisfies the rules.
- China macro and US macro: at least 8 indicators each, each from a page or series opened this run and passing the content check, with value, reference period, release date and basis.
- Industry trend: all four streams worked (arXiv counts for at least three categories over 12 months and the top Hugging Face papers of at least three months; at least 10 releases from at least 6 companies across the US and China; at least 10 deals with amounts; at least 8 policy measures across the US, China and the EU; each release, deal and measure is a source that passes the content check, with what it says and its date, not a count of headlines). The arXiv and paper counts are counts of what the source returned, and the top papers named are read as far as their titles and abstracts. Each of the five layers (energy and power, hardware, software and platforms, models, applications) gets a direction (`rising`, `flat`, `falling`, `unclear`) with the reason.
- US read-through: at least 5 leading US AI companies spread across the layers, each with capex, demand and dependence statements from its latest filing or earnings release, each statement passing the content check. It is a read-through to Chinese suppliers, not a US ranking.
- A context packet that falls short after three attempts is `failed`, listed with the reason and what was tried.
- Verification, for each shortlisted name tried: the driver check, the invalidator check, the filing check on at least three inputs, and the exposure check, each with an opened source that passes the content check (defined below).
- Profile, for each finalist: at least 8 sourced facts across revenue drivers by product and region; customers and concentration; capacity and capex plans; orders or backlog; competitors and its position; governance and regulatory exposure; its valuation against layer peers; and the risks. Each fact has a source that passes the content check or says it is missing. A thin profile says so and is not padded.
- Counter-evidence for the top-ranked name and the runner-up: at least three separate searches each for news or filings that would make the ranking wrong (a customer loss, an inventory write-down, a regulatory action, a guidance cut, a competitor's win). For each search the report says what the results were and why they do or do not change the top-ranked name; a search that found nothing names the query and what came back.
- If a minimum is not met, work on it. If all are met and less than 60 minutes have passed, spend the remaining time on the evidence that most affects the decision. Do not finish early because the output rules are satisfied.

**Verification** (what lets a name into the final ranking). A name enters only after all three checks pass, and the final list is the first `list_size` names that pass; the verified list may be shorter only if every shortlisted name was tried and each failure is recorded with the check it failed.
- **Driver check.** What drove the name's latest results, and what could invalidate its position (regulatory action, ST or delisting risk, suspension, restatement, large disposals, guidance cuts), asked as two separate questions, with at least one cited source opened and confirmed to say what is relied on. An answer with no source, or a source that does not say it, is not evidence.
- **Filing check.** At least three scored inputs (for example revenue, net profit, operating cash flow, total equity) taken from the company's own periodic report or an exchange disclosure for the same period as the stage-1 value, each compared with it. A filing of another period is not a check, `not recomputed` is not an allowed result, and a re-pull from the data source stage 1 used is not a check. A figure that differs by more than 5% is replaced by the filed figure, the score is recomputed and the names are ranked again.
- **Exposure check.** The name's AI layer and the disclosed evidence for it (revenue line, product, order or customer), from the company's own report or announcement. A name with no disclosed AI exposure, or only a concept label, is not in the industry and is not ranked; concept-index membership, a theme label and news mentions do not count.
- A name that fails a check, or whose evidence cannot be obtained, is not ranked: it is listed under `### 未入榜` with the reason and the check it failed. An unverified name is never kept in the ranking with a note.
- The drivers, strongest counter-evidence and invalidators of every ranked name come from what verification found, each with its evidence ID. A sentence repeated across names, a restated score, or a sector-wide risk does not count.
- A-share constraints that affect accessibility are flagged: T+1, price limits, suspensions, lot size, foreign-access rules.

**Result.**
- Every name in the final ranking passed all three checks.
- The ranking comes from the scoring rule below; its weights and component definitions are not changed after the scores are seen.
- The report states the financial vintage.
- No target price, no position size, no allocation, no recommendation to buy, sell or hold, and no claim that the ranking suits any particular person.

## Scoring rule

Each finalist (the top `finalists` names of the verified ranking, at least three; with fewer than three the ranking is published with the statement that no ranking can be supported) is scored 0 to 100 on the five components, with these fixed weights, and the weighted sum is its total.

| Component | Weight | How it is scored |
|---|---|---|
| Fundamental quality and growth | 30% | The finalist's quality and growth percentiles from the screen, adjusted only for figures corrected in verification |
| Valuation attractiveness | 25% | The finalist's `valuation` component from the screen (the percentile of its P/E and P/B among the whole universe, lower is better), averaged with its position in its own history when available. Do not rank P/E and P/B among the finalists alone: with a few names that can give every one of them the same average |
| Industry and macro alignment | 20% | 25 points for each yes: its AI layer is favoured in the context verdict; the layer's industry trend is `rising`; the US read-through supports its layer; the macro backdrop is not adverse. A yes needs a complete packet behind it: a missing or failed context packet counts as no |
| Verification and evidence | 10% | The share of its driver, filing and exposure checks that passed, with the strength of its sources |
| Risk | 15% | 25 points for each no: leverage or liquidity stress; customer or supplier concentration; regulatory, export-control or governance exposure; a material invalidator found in verification or profiling |

- The top-ranked name is the finalist with the highest total. Ties are broken by the higher verification score, then by security code. If the top two totals differ by less than 3 points, it is a close call and both are named.
- The report gives the runner-ups in score order and the component scores of every finalist.
- The context verdict is a labelled judgment: whether the backdrop is supportive, neutral or adverse for A-share AI equities and which layers it favours and disfavours, each reason tied to evidence IDs. It feeds this rule only and does not change the screen. If it could not be established, or the top finalist's evidence is thin, the conclusion says so and the stated confidence is lower.
- The report states the conditions that would change the ranking (evidence that would lower its score below the runner-up, such as an earnings miss, a valuation percentile rise or a policy change) and what to watch.

## Failure statuses

| Situation | Handoff status |
|---|---|
| A context packet failed | `incomplete`; its alignment answers count as no |
| The market-data cache is empty or stopped | `incomplete`; the gap is written |
| The cache has no snapshot of the cutoff day | `complete` if the rest holds; the screen is labelled with the day used |
| Fewer than three names pass verification | `incomplete`; the ranking is published with "no ranking can be supported" |
| A source fails twice | `complete` if the rest holds; the gap is listed |
| Time is up with a minimum unmet | `incomplete`; the open items are listed under `### 方法与数据缺口` and the confidence is lowered |

## Definitions

### AI exposure (theme AI)

The AI industry here is the companies whose disclosed operations materially serve AI, in these layers:

| Layer | Examples of what counts |
|---|---|
| Energy and power | power equipment, cooling and data-centre power for compute |
| Hardware | AI and compute chips, memory, optical and network modules, servers, PCBs and materials for them |
| Software and platforms | cloud, data, tooling and platform software sold for AI workloads |
| Models | foundation and domain models developed or operated by the issuer |
| Applications | products whose revenue comes from AI-based features or services |

### Report template

```markdown
## A股AI产业分析：综合评分排名

**报告截至：** <cutoff，北京时间> ｜ **研究时段：** <开始与结束时间，北京时间> ｜ **评估期：** <horizon>
**结论：** <综合评分最高的一只：名称、代码、AI 层、总分；其后依次；与第二名的差距是否在3分以内；评分结论的置信度>
**声明：** 本报告是基于公开资料的行业与公司分析，不构成买入、卖出或持有任何证券的建议，也不是针对任何个人的投资建议；不含目标价、仓位或配置建议；不保证结果。

### 结论与理由
### 环境：宏观与产业（中国宏观、美国宏观、产业趋势、美国龙头外溢）
### 候选筛选
### 综合评分排名
### 入围者概况与估值
### 评分表
| 入围者 | 基本面与成长 | 估值 | 产业与宏观 | 验证 | 风险 | 总分 |
### 使结论改变的条件与观察清单
### 核验表
### 未入榜
### 方法与数据缺口
### 数据来源
```

The ranking section keeps the title `### 综合评分排名` and states the cutoff, theme, universe size, weights and evidence IDs, gives each ranked name its AI layer, and says how the names spread across the layers. The `### 核验表` has one row per input checked for each ranked name (name, input, stage-1 value, filed value, difference, source URL), and `### 未入榜` lists shortlisted names that failed verification, with reasons.

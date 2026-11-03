---
skills: [china-macro, usa-macro, industry-trend, usa-top-company, china-top-company, enterprise-analysis]
# The runner resumes the session until these exist (see scripts/run-intent.sh): the final report, then each skill's report.
reports: [a_share_pick.md, china_macro.md, usa_macro.md, industry_trend.md, usa_top_company.md, china_top_company.md, enterprise_analysis.md]
sections: [## A股优选排名, ### 核验表, ### 未入榜, ### 决策表, ### 方法与数据缺口]
budget_minutes: 80
---

# Intent: a-share: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Goal.** Find the most valuable China A-share stock in the AI industry to buy over the horizon, and write the report that argues for it. The pick is not a screen result alone: it is decided by a fixed rubric over what six skills found, in order. The output is a source-cited research conclusion for a reader who decides for themselves. It is not personalized advice, and it states plainly what would change it.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `cutoff` | latest closed trading session, Asia/Shanghai | Point-in-time `as_of`; no later facts |
| `top_x` | 100 | Universe size: the largest AI-exposed issuers by total-issuer market capitalization in CNY |
| `theme` | AI | The AI industry, defined in the Reference below. Another theme, e.g. semiconductors, replaces it; `none` means the whole market |
| `horizon` | 12 months | The period the pick is judged over |
| `list_size` | 10 | Maximum names in the verified ranking; a shorter verified list is correct only under the rule in Expectations |
| `finalists` | 5 | Top names of the verified ranking that get a full profile and enter the decision |

## Preconditions

- Tools, each checked in step 0:
  - [mcp](../../tools/mcp.md): a search tool (one narrow factual question per call) and a page-reading tool. The deployment's tool list (`tools.md`, named in the prompt) says which tool each is, and the notes of `mcp.md` apply to the MCP ones.
  - [stocks](../../mcps/stocks/README.md): A-share market data and the stage-1 screen from the cluster's cache (`mcp__stocks__universe`, `screen`, `financials`, `quotes`, `status`). Never call the outside market-data sources directly, from the sandbox or anywhere else: one server is their only client, so that no run can get the cluster blocked.
  - [flame](../../tools/flame.md): other data pulls and calculations in the Flame sandbox (`run_code`, `run_codes`), not the local terminal, which has no Python packages. Each call has a hard 420 s ceiling and the work continues after it, so keep each call short.
- Skills (preloaded), each supplying one input and writing its own report, evidence and handoff under `/opt/data/reports/a7k/<date>/run-<time>/`:

  | Step | Skill | Report | Input it supplies |
  |---|---|---|---|
  | 1 | `china-macro` | `china_macro.md` | The state of China's economy and policy as it bears on A-share AI equities |
  | 1 | `usa-macro` | `usa_macro.md` | US rates, the dollar and growth as they bear on global liquidity and AI spending |
  | 1 | `industry-trend` | `industry_trend.md` | How each AI layer moved over the last 12 months in the US and China |
  | 1 | `usa-top-company` | `usa_top_company.md` | What leading US AI companies disclose that reads through to Chinese suppliers |
  | 2 | `china-top-company` | `china_top_company.md` | The A-share AI universe, the screen and the verified ranking |
  | 3 | `enterprise-analysis` | `enterprise_analysis.md`, one run per finalist | A profile of each finalist |

- Sourcing and analysis come from the skills. If a tool is missing, continue without it and report the gap.

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Final report | `/opt/data/reports/a7k/<date>/run-<time>/a_share_pick.md` | Simplified Chinese; the template in the Reference; at most 14,000 Unicode code points excluding citations and evidence |
| Evidence ledger | `a_share_pick_evidence.md` (same directory) | One row per fact; cites each skill's evidence IDs, with the path for a reused report |
| Handoff | `a_share_pick_handoff.md` (same directory) | In the form the skills use: first line `status:`, then the counts (step 5), the paths and `as_of` of every skill report it is built on (reused ones marked) |
| Skill reports | `china_macro`, `usa_macro`, `industry_trend`, `usa_top_company`, `china_top_company`, `enterprise_analysis` (each `.md`, `_evidence`, `_handoff`) | Written by the skills as they say; the final report reads their handoffs |

Write only under `/opt/data/reports/a7k/<date>/run-<time>/`; other paths are not writable.

## Expectations

**Time.**
- Take every time from the system clock: run `date -u +%FT%TZ` at the start and just before writing the report, and state those two times. The report's start, end and duration must match them.
- The budget is about 80 minutes, a ceiling for stopping and not a target; the job is killed at 90 minutes. Plan 20 for step 1, 30 for step 2 (15 for the screen, 15 or more for verification), 15 for step 3 and 10 for step 4. A step ends when its output exists or its share is spent; say in the report which steps were cut short and what is missing.

**Work.**
- Work on the `top_x` names only: take the universe from the stocks tools, then fetch per-company data for those names; never loop over every listed stock.
- A source that fails twice (an error, a 502, a timeout) is dropped for this run and listed as a gap; try the next source instead of retrying. Per-company filings come through `crawl`.

**Research depth** (minimums; count them as you go and state the counts in the handoff). The aim is the most useful evidence the budget can buy, not the shortest report that satisfies the rules.
- Step 1: `china-macro` and `usa-macro` at least 8 indicators each, each from a page or series opened this run. `industry-trend`: all four streams worked (arXiv counts for at least three categories over 12 months and the top Hugging Face papers of at least three months; at least 10 releases from at least 6 companies across the US and China; at least 10 deals with amounts; at least 8 policy measures across the US, China and the EU). `usa-top-company`: at least 5 companies, each with capex, demand and dependence statements from its latest filing.
- Step 2, for each shortlisted name tried: the driver check, the invalidator check, the filing check on at least three inputs, and the exposure check, each with an opened source.
- Step 3, for each finalist: at least 8 sourced facts across revenue drivers by product and region; customers and concentration; capacity and capex plans; orders or backlog; competitors and its position; governance and regulatory exposure; its valuation against layer peers; and the risks. Each fact has an opened source or says it is missing.
- Counter-evidence for the pick and the runner-up: at least three separate searches each for news or filings that would make the pick wrong (a customer loss, an inventory write-down, a regulatory action, a guidance cut, a competitor's win). Report what was found, and what was searched and not found.
- Spend the budget: if a minimum is not met, keep working on it. If all are met and less than 60 minutes have passed, use the remaining time on the evidence that most affects the decision: verify more of the runner-ups, read the finalists' latest announcements, add peer comparisons. Do not finish early because the output rules are satisfied.

**Result.**
- Every name in the final ranking passed all three stage-2 checks. The verified list may be shorter than `list_size` only if every shortlisted name was tried and each failure is recorded with the check it failed.
- The pick comes from the fixed rubric in step 4; its weights and component definitions are not changed after the scores are seen.
- The report states which trading day the quotes are from, and the financial vintage.
- No target price, no position size, no allocation, no claim that the pick suits any particular person.

## Procedure

### Step 0: Start (2 minutes)

- **Input:** the inputs above.
- **Do:**
  1. Run `date -u +%FT%TZ` and record it as the start.
  2. Resolve `cutoff`.
  3. Check each tool: call `mcp__stocks__status`; confirm the search tool and the page-reading tool of the deployment's tool list are available.
  4. For each skill, look for its handoff under `/opt/data/reports/a7k/*/run-*/` and reuse it instead of running the skill when the rule below holds. Say in the final report which reports were reused, with path and date; a reused report's evidence IDs are cited with its path.

     | Report | Reuse when |
     |---|---|
     | `industry_trend` | generated within the last 30 days, and its `as_of` is not after this run's cutoff |
     | `china_macro`, `usa_macro` | generated within the last 7 days, and its `as_of` is not after this run's cutoff |
     | `usa_top_company` | generated within the last 30 days for the same company set, and its `as_of` is not after this run's cutoff |
     | `china_top_company`, `enterprise_analysis` | same cutoff, theme and parameters only; otherwise run the skill |

     A report that is incomplete, or whose handoff lists `failed` or gaps for something this run needs, is not reused.
- **Output:** the start time, the cutoff, the tool check, and the list of reports to reuse.
- **Done when:** all four are stated.
- **If it fails:** `mcp__stocks__status` shows an empty cache or stopped fetching: note it; step 2 handles it. Another tool is missing: continue without it and report the gap.

### Step 1: Gather context (20 minutes)

Step 1 is not optional, and a quote from a company report is not a substitute for a skill: the packets feed the decision. Run the four skills in this order, each on its scope, and stop each when its packet is complete. Each skill's SKILL.md names its pages and its script (`usa-macro/scripts/fred_series.py`, `usa-top-company/scripts/sec_filings.py`, `industry-trend/scripts/arxiv_hf.py`, run with `run_code` as its `script`) and the official pages to open with `crawl`; use those. Deep search answers one narrow factual question; a broad question to it returns invented figures and links, and an answer without sources is not evidence.

- **Input:** the cutoff, the skills.
- **Do:**
  - 1.1 `china-macro`: as of the cutoff, growth and demand, prices, money and credit, and policy direction. Hand over the indicators, each with value, reference period, release date and basis, and one sentence on what it means for A-share AI equities.
  - 1.2 `usa-macro`: policy rate and its guidance, Treasury yields, the dollar, and growth, in the same form, and one sentence on what they mean for global AI spending and for A-shares.
  - 1.3 `industry-trend`: for the last 12 months, in the US and China, from papers, company news, deals and policy, one direction (`rising`, `flat`, `falling`, `unclear`) per AI layer (energy and power, hardware, software and platforms, models, applications), with the size of the change, the strongest evidence against, and the largest policy headwind (for example export controls).
  - 1.4 `usa-top-company`: for about five leading US AI companies spread across the layers, capex guidance, demand and backlog statements, and named supplier or customer dependence, from their latest filings. This is a read-through to Chinese suppliers, not a US ranking and not a US pick.
  - 1.5 Packet gate. A packet is complete only when it meets its minimum, with every fact opened from its source (`crawl`, or a sandbox call to the named API) and dated: `china-macro` at least 8 indicators; `usa-macro` at least 8; `industry-trend` all four streams worked, at least three with dated findings, and each of the five layers with a direction or `unclear` and the reason; `usa-top-company` at least 5 companies, each with a capex or demand statement and a dependence statement from its latest filing (SEC EDGAR) or earnings release. A packet that falls short after three attempts is `failed`: list it with the reason and what was tried. Do not start step 2 until each packet is complete or failed. If less than 12 minutes of the step have passed and a packet is short, keep working on it.
  - 1.6 Context verdict, labelled as judgment: whether the market backdrop is supportive, neutral or adverse for A-share AI equities, which layers it favours and which it disfavours, each reason tied to evidence IDs. It is used in step 4 only and does not change the screen.
- **Output:** the four skill reports with their evidence and handoffs, and the context verdict.
- **Done when:** each packet is complete or `failed` with a reason, and the verdict is stated (or `could not be established`, with the reason).
- **If it fails:** a skill cannot finish: mark its packet `failed`; its yes-answer in the alignment score of step 4 counts as no.

### Step 2: Build and verify the candidates (30 minutes)

- **Input:** the cutoff, `top_x`, `list_size`, the china-top-company skill.
- **Do:**
  - 2.1 **Universe.** Call `mcp__stocks__universe` with `as_of` the cutoff date, `top_x`, and `industries` the CSRC industry words that can serve AI: 计算机、通信和其他电子设备制造业, 软件和信息技术服务业, 互联网和相关服务, 电气机械和器材制造业, 专用设备制造业, 通用设备制造业, 电力、热力生产和供应业 (add a word when a layer needs it). A hand-picked list of well-known names is not a universe. The universe holds verified RMB-denominated A-shares on SSE or SZSE at the cutoff (BSE only if requested; venue alone is not enough); excludes ST/*ST, suspended, insufficient listing history and entities whose identity is unresolved; counts each issuer once, with one A-share line for market inputs.
    - Check `quote_date` and `final`: state in the report which trading day the quotes are from, and that it is the cutoff day. If the cache has no snapshot of the cutoff day, say so as a gap and label the screen with the day it used. If `mcp__stocks__status` shows the cache is empty or fetching is stopped, write the gap and stop the screen: do not build the universe from another source.
    - If the universe is smaller than `top_x`, say how many and why (the cache holds names with an industry only for the largest few hundred by market cap). It is only a candidate pool: exposure is confirmed in 2.3.
  - 2.2 **Screen (stage 1).** Run the china-top-company skill and let it write `china_top_company.md`. Its market stage is `mcp__stocks__screen` with the same `as_of`, `top_x`, `industries` and `list_size`. It picks one financial vintage for every name (the latest period that at least 70% of the universe had announced by the cutoff; state it in the report; do not mix annual and quarterly figures; a name that had not announced that period is unscored and listed with the reason, not given an older figure), scores quality (ROE, net margin, gross margin, liability ratio), growth (net profit and revenue growth), valuation (P/E, P/B) and liquidity (traded value, turnover) as percentile averages with the fixed weights quality 40%, growth 25%, valuation 20%, liquidity 15%, ranks banks, insurers and brokers within the financials only, and ranks deterministically (ties by average rank, then by security code). It returns the top `2 x list_size` names as the shortlist and the sensitivity result (each weight moved by 5 points: the names that change places or leave the top `list_size`, and ties under one point, which are unstable). Operating cash flow to net profit and equity growth are not in the data; 2.3 checks cash flow against the filing.
  - 2.3 **Verify the shortlist (stage 2).** Walk down the whole shortlist in rank order. A name enters the final ranking only after it passes all three checks; the final list is the first `list_size` names that pass. Do not stop after the first few: stop only when `list_size` names have passed or every shortlisted name has been tried. Run the checks of several names at once (one `tool_call` with several searches, one `crawl` of up to 20 URLs), since they are independent.
    - **Driver check.** Ask deep search two separate, focused questions with the company name, code and cutoff: what drove its latest results, and what could invalidate its position (regulatory action, ST or delisting risk, suspension, restatement, large disposals, guidance cuts). Do not merge them. Open at least one cited source with `crawl` and confirm it says what you rely on. An answer with no source, or a source that does not say it, is not evidence.
    - **Filing check.** Take at least three scored inputs (for example revenue, net profit, operating cash flow, total equity) from the company's own periodic report or an exchange disclosure, opened with `crawl` (cninfo's `static.cninfo.com.cn` PDFs are fetchable), and compare each with the stage-1 value for the same period. If the filing is for another period (a half-year report against a Q3 vintage), get the matching report: a comparison across periods is not a check, `not recomputed` is not an allowed result, and a re-pull from the data source stage 1 used is not a check. If a figure differs by more than 5%, use the filed figure, recompute the name's score, and rank again.
    - **Exposure check.** State the name's AI layer and the disclosed evidence for it (revenue line, product, order or customer) from the company's own report or announcement, opened with `crawl`. A name with no disclosed AI exposure, or only a concept label, is not in the industry and is not ranked. Exposure is shown by the company's own disclosure; concept-index membership, a theme label and news mentions do not count.
    - A name that fails any check, or whose evidence cannot be obtained, is **not ranked**: list it under `### 未入榜` with the reason and the check it failed, and move on. An unverified name is never kept in the ranking with a note.
    - Write the drivers, the strongest counter-evidence and the invalidators of every ranked name from what 2.3 found, each with its evidence ID. Repeating a sentence across names, restating a score as a driver, or using sector-wide risks as a name's counter-evidence does not count.
    - Flag A-share constraints that affect accessibility: T+1, price limits, suspensions, lot size, foreign-access rules.
- **Output:** `china_top_company.md` with the verified ranking, the `### 核验表` rows (name, input, stage-1 value, filed value, difference, source URL) and the `### 未入榜` list.
- **Done when:** `list_size` names passed or every shortlisted name was tried, and each failure is recorded.
- **If it fails:** the screen cannot run (empty or stale cache): write the gap and do not rank; if fewer than three names pass, go to step 4 with the statement that no pick can be supported.

### Step 3: Profile the finalists (15 minutes)

- **Input:** the verified ranking, `finalists`.
- **Do:**
  1. Take the first `finalists` names of the verified ranking. If fewer than three names passed verification, stop here and publish the ranking with the statement that no pick can be supported.
  2. Run the enterprise-analysis skill on each finalist as a company profile: business model and revenue drivers, products, customers and regions, market position and moat, financials and unit economics, management, governance and capital allocation, supply chain and key dependencies, catalysts, scenarios and risks. Build on the evidence already collected; do not repeat it.
  3. Add valuation context: each finalist's P/E and P/B against its AI-layer peers in the universe (from `mcp__stocks__universe`), and against its own history if the data is available (`mcp__stocks__quotes` at earlier dates holds only the days the cache has). State the basis and period.
  4. Spend about three minutes per name. A profile that is thin because evidence is missing says so; it is not padded.
- **Output:** one `enterprise_analysis` report per finalist, and the valuation context.
- **Done when:** each finalist has a profile meeting the step-3 minimum under Research depth, or the shortfall is listed.

### Step 4: Decide (10 minutes)

- **Input:** the finalists' profiles, the screen's components, the context verdict.
- **Do:**
  1. Score each finalist 0 to 100 on the five components below, with these fixed weights, and take the weighted sum. The weights and the component definitions must not be changed after the scores are seen.

     | Component | Weight | How it is scored |
     |---|---|---|
     | Fundamental quality and growth | 30% | The finalist's quality and growth percentiles from the step-2 screen, adjusted only for figures corrected in verification |
     | Valuation attractiveness | 25% | The finalist's `valuation` component from the screen (the percentile of its P/E and P/B among the whole universe, lower is better; `mcp__stocks__screen` returns it for every shortlisted name), averaged with its position in its own history when available. Do not rank P/E and P/B among the finalists alone: with a few names that can give every one of them the same average |
     | Industry and macro alignment | 20% | 25 points for each yes: its AI layer is favoured in the context verdict; the layer's industry trend is `rising`; the US read-through supports its layer; the macro backdrop is not adverse. A yes needs a complete packet behind it: a failed or missing packet counts as no |
     | Verification and evidence | 10% | The share of its driver, filing and exposure checks that passed, with the strength of its sources |
     | Risk | 15% | 25 points for each no: leverage or liquidity stress; customer or supplier concentration; regulatory, export-control or governance exposure; a material invalidator from step 2 or 3 |
  2. The pick is the finalist with the highest total. Break ties by higher verification score, then by security code. If the top two totals differ by less than 3 points, call it a close call and name both.
  3. State the runner-ups in score order and, for every finalist, the component scores, so the reader can see why the pick won.
  4. Run the counter-evidence searches for the pick and the runner-up (Research depth).
  5. State the conditions that would change the pick: evidence that would lower its score below the runner-up (an earnings miss, a valuation percentile rise, a policy change) and what to watch.
  6. If the step-1 verdict could not be established, or the top finalist's evidence is thin, say so in the conclusion and lower the stated confidence; do not hide it in the body.
- **Output:** the decision table, the pick, the runner-ups, the conditions and the confidence.
- **Done when:** every finalist has every component, and the pick follows the rule.

### Step 5: Check completion and write the report (5 minutes)

- **Input:** everything above.
- **Do:**
  1. Run `date -u +%FT%TZ` and check each item below. If an item is incomplete and less than 50 minutes have passed, go back and finish it; do not stop early with budget left. If time is up, write the report anyway with the open items under `### 方法与数据缺口` and the confidence lowered.
     - All four step-1 packets are complete, or failed with a stated reason, and each skill's report, evidence and handoff files exist (written this run or reused under the rule in step 0).
     - `china_top_company` and one `enterprise_analysis` report per finalist exist.
     - The universe is the `top_x` names from `mcp__stocks__universe`, or a stated, explained shortfall.
     - Every name in the final ranking passed all three stage-2 checks, and each finalist has at least three filing rows in the verification table with a recomputed difference.
     - Each finalist has a profile and the decision table has every component for every finalist.
     - Every minimum under Research depth is met, or the shortfall is listed under `### 方法与数据缺口` with the reason.
     - The report's start, end and duration match the two `date -u` readings.
  2. Write `a_share_pick.md`, `a_share_pick_evidence.md` and `a_share_pick_handoff.md` to `/opt/data/reports/a7k/<date>/run-<time>/` in the template below.
  3. The handoff begins `status:` and then, one per line, `verified: <names that passed>`, `tried: <names tried>`, `searches: <search calls>`, `pages_read: <pages opened>` and `evidence_rows: <rows in the ledger>`. `status: complete` only when `verified` equals `list_size` or `tried` equals the shortlist size; otherwise `status: incomplete`.
- **Output:** the three files.
- **Done when:** all three exist, the required headings are in the report, and the handoff's first line is the status.
- **If it fails:** a file cannot be written: put its content in the reply and say so.

## Failure handling

| Situation | Action | Status |
|---|---|---|
| A step-1 skill cannot finish | Mark its packet `failed` with the reason; its alignment yes-answers count as no | `incomplete` |
| The stocks cache is empty or fetching is stopped | Write the gap; do not build the universe from another source | `incomplete` |
| The cache has no snapshot of the cutoff day | Say so and label the screen with the day used | `complete` if the rest holds |
| Fewer than three names pass verification | Publish the ranking with "no pick can be supported" | `incomplete` |
| A source fails twice | Drop it for this run, list it as a gap, use the next source | `complete` if the rest holds |
| Time is up with a minimum unmet | Write the report with the open items and lower confidence | `incomplete` |

## Reference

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
## A股AI产业：最值得买入的股票

**报告截至：** <cutoff，含时区> ｜ **研究起止：** <date -u 开始与结束时间> ｜ **持有期：** <horizon>
**结论：** <最值得买入的一只：名称、代码、AI 层、总分；备选依次；是否为势均力敌；置信度>
**声明：** 本报告是基于公开资料的研究结论，不是针对任何个人的投资建议；不含目标价、仓位或配置建议；不保证结果。

### 结论与理由
### 环境：宏观与产业（中国宏观、美国宏观、产业趋势、美国龙头外溢）
### 候选筛选与排名（A股优选排名）
### 入围者概况与估值
### 决策表
| 入围者 | 基本面与成长 | 估值 | 产业与宏观 | 验证 | 风险 | 总分 |
### 使结论改变的条件与观察清单
### 核验表
### 未入榜
### 方法与数据缺口
### 数据来源
```

The ranking section keeps the title `## A股优选排名` and states the cutoff, theme, universe size, weights and evidence IDs, gives each ranked name its AI layer, and says how the names spread across the layers. The `### 核验表` has one row per input checked for each ranked name (name, input, stage-1 value, filed value, difference, source URL), and `### 未入榜` lists shortlisted names that failed verification, with reasons.

---
skills: [china-macro, usa-macro, industry-trend, usa-top-company, china-top-company, enterprise-analysis]
# The runner resumes the session until these exist (see scripts/run-intent.sh): the final report, then each skill's report.
reports: [a_share_pick.md, china_macro.md, usa_macro.md, industry_trend.md, usa_top_company.md, china_top_company.md, enterprise_analysis.md]
sections: [## A股优选排名, ### 核验表, ### 未入榜, ### 决策表, ### 方法与数据缺口]
budget_minutes: 80
---

# Intent: a-share

Find the most valuable China A-share stock in the AI industry to buy over the horizon, and write the report that argues for it. The pick is not a screen result alone: it depends on the six skills below for its inputs, in order, and is decided by a fixed rubric over what they found.

Output is a source-cited research conclusion for a reader who decides for themselves. It is not personalized advice, and it states plainly what would change it.

## Skills

Each skill supplies one input and writes its own report. Run its procedure on the narrow scope given in the phase, let it persist its report, evidence and handoff as the skill says, and build this intent on those files: the final report reads each skill's handoff and cites the skill's evidence IDs, not a re-collected copy of the same facts.

| Phase | Skill | Report it writes (under `/opt/data/reports/a7k/<date>/run-<time>/`) | Input it supplies |
|---|---|---|---|
| 1 | `china-macro` | `china_macro.md`, `_evidence`, `_handoff` | The state of China's economy and policy as it bears on A-share AI equities: growth, prices, money and credit, policy direction |
| 1 | `usa-macro` | `usa_macro.md`, `_evidence`, `_handoff` | US rates, the dollar, and growth as they bear on global liquidity and AI spending |
| 1 | `industry-trend` | `industry_trend.md`, `_evidence`, `_handoff` | How each AI layer moved over the last 12 months in the US and China, from papers, company news, deals and policy |
| 1 | `usa-top-company` | `usa_top_company.md`, `_evidence`, `_handoff` | What the leading US AI companies disclose that reads through to Chinese suppliers: capex guidance, demand, supply-chain dependence |
| 2 | `china-top-company` | `china_top_company.md`, `_evidence`, `_handoff` | The A-share AI universe, the screen, and the verified ranking |
| 3 | `enterprise-analysis` | `enterprise_analysis.md`, `_evidence`, `_handoff`, one run per finalist | A profile of each finalist: business, moat, financials, valuation context, governance, risks |

### Reusing a skill's report

Before running a skill, look for its handoff under `/opt/data/reports/a7k/*/run-*/` and reuse it instead of running the skill again when all of these hold. Say in the final report which skill reports were reused, with their paths and dates; a reused report's evidence IDs are cited with its path.

| Report | Reuse when |
|---|---|
| `industry_trend` | generated within the last 30 days, and its `as_of` is not after this run's cutoff |
| `china_macro`, `usa_macro` | generated within the last 7 days, and its `as_of` is not after this run's cutoff |
| `usa_top_company` | generated within the last 30 days for the same company set, and its `as_of` is not after this run's cutoff |
| `china_top_company`, `enterprise_analysis` | same cutoff, theme and parameters only; otherwise run the skill |

A report that is incomplete, or whose handoff lists `failed` or gaps for something this intent needs, is not reused. Run the skill instead.

## Tools

- [mcp](../../tools/mcp.md): research the web with deep search (`mcp__sr1__search`) and read pages with `mcp__crawler__crawl`; Hermes's own web search is not available
- [stocks](../../mcps/stocks/README.md): A-share market data and the stage-1 screen from the cluster's cache (`mcp__stocks__universe`, `screen`, `financials`, `quotes`, `status`); never from the outside market-data sources directly
- [flame](../../tools/flame.md): run other data pulls and calculations in the Flame sandbox (`run_code`, `run_codes`) rather than the local terminal, which has no Python packages. Keep each call short: it has a hard 420 s ceiling and the work continues after it

Sourcing and analysis come from the skills above. If a tool is missing, continue without it and report the gap.

## Parameters

| Parameter | Default | Notes |
|---|---|---|
| `cutoff` | latest closed trading session, Asia/Shanghai | Point-in-time `as_of`; no later facts |
| `top_x` | 100 | Universe size: the largest AI-exposed issuers by total-issuer market capitalization in CNY |
| `theme` | AI | The AI industry, defined under AI exposure below. Another theme, e.g. semiconductors, replaces it; `none` means the whole market |
| `horizon` | 12 months | The period the pick is judged over |
| `list_size` | 10 | Maximum names in the verified ranking; a shorter verified list is correct |
| `finalists` | 5 | Top names of the verified ranking that get a full profile and enter the decision |

## Budget and sources

- [ ] Work on the `top_x` names only. Take the universe from the candidate pool under AI exposure below, then fetch per-company data for those names; never loop over every listed stock
- [ ] Time one per-company call, multiply by `top_x` and the number of calls per name, and split the pull into batches that each finish within about 2 minutes
- [ ] A source that fails twice (an error, a 502, a timeout) is dropped for this run and listed as a gap; try the next source instead of retrying. A-share market data comes from the stocks tools (`mcp__stocks__*`), which read the cluster's cache; do not call the outside market-data sources yourself, from the sandbox or anywhere else: one server is their only client, so that no run can get the cluster blocked. Per-company filings come through `crawl`
- [ ] Take every time from the system clock, never from your own estimate: run `date -u +%FT%TZ` when you start and again just before you write the report, and state those two times. The report's start, end and duration must match them
- [ ] Budget: about 80 minutes in all, as a ceiling for stopping, not a target. Plan about 20 for phase 1, 30 for phase 2 (15 for the screen, 15 or more for verification), 15 for phase 3 and 10 for phase 4. A phase ends when its output exists or its share is spent; say in the report which phases were cut short and what is missing. The job is killed at 90 minutes
- [ ] Write reports under the absolute path `/opt/data/reports/a7k/<date>/run-<time>/`; other paths are not writable

## Phase 1: context

Run the four context skills in this order, each on the scope below, and stop each when its packet is complete. Each skill writes its own report files, and the final report reads those. Phase 1 is not optional and a quote from a company report is not a substitute for a skill: the packets below feed the decision.

- [ ] **china-macro.** As of the cutoff: growth and demand, prices, money and credit, and policy direction. Hand over 5 to 8 indicators, each with value, reference period, release date and basis, and one sentence on what it means for A-share AI equities
- [ ] **usa-macro.** As of the cutoff: policy rate and its guidance, Treasury yields, the dollar, and growth. Hand over 4 to 6 indicators in the same form, and one sentence on what they mean for global AI spending and for A-shares
- [ ] **industry-trend.** For the last 12 months, in the US and China, from papers, company news, deals and policy: one direction (`rising`, `flat`, `falling`, `unclear`) per AI layer (energy and power, hardware, software and platforms, models, applications), with the size of the change, the strongest evidence against, and the largest policy headwind (for example export controls)
- [ ] **usa-top-company.** For about five leading US AI companies spread across the layers: capex guidance, demand and backlog statements, and named supplier or customer dependence, from their latest filings. This is a read-through to Chinese suppliers, not a US ranking and not a US pick
- [ ] **How each skill reads its sources.** Each skill's SKILL.md names its pages and its script (`usa-macro/scripts/fred_series.py`, `usa-top-company/scripts/sec_filings.py`, `industry-trend/scripts/arxiv_hf.py`), which run with `run_code` as its `script`, and the official pages to open with `crawl`. Use those. Deep search answers one narrow factual question; a broad question to it returns invented figures and links, and an answer without sources is not evidence
- [ ] **Packet gate.** A packet is complete only when it meets its minimum, with every fact opened from its source (`crawl`, or a sandbox call to the named API) and dated:
  - china-macro: at least 5 indicators; usa-macro: at least 4
  - industry-trend: all four streams were worked (arXiv papers, major companies' news and blogs, deals and startups, government policy), at least three of them have dated findings, and each of the five layers has a direction or `unclear` with the reason
  - usa-top-company: at least 5 companies, each with a capex or demand statement and a dependence statement taken from its latest filing (SEC EDGAR) or earnings release
  - A packet that falls short after three attempts is `failed`; list it with the reason and what was tried. Do not start phase 2 until each packet is complete or failed. If less than 12 minutes of the phase have passed and a packet is short, keep working on it
- [ ] End the phase with a **context verdict**, labelled as judgment: whether the market backdrop is supportive, neutral or adverse for A-share AI equities, and which layers it favours and which it disfavours, each reason tied to evidence IDs. This verdict is used in phase 4 only. It does not change the screen

## Phase 2: candidates

Run the china-top-company skill. The next two sections, Universe and Screen and rank, are phase 2: they build the universe, screen it, and verify the shortlist.

## Universe

- [ ] Verified RMB-denominated A-share on SSE or SZSE at the cutoff (BSE only if requested); venue alone is not enough
- [ ] Exclude ST/*ST, suspended, insufficient listing history, and entities whose identity is unresolved
- [ ] Count each issuer once; use one A-share line for market inputs

### AI exposure (theme AI)

The AI industry here is the companies whose disclosed operations materially serve AI, in these layers:

| Layer | Examples of what counts |
|---|---|
| Energy and power | power equipment, cooling and data-centre power for compute |
| Hardware | AI and compute chips, memory, optical and network modules, servers, PCBs and materials for them |
| Software and platforms | cloud, data, tooling and platform software sold for AI workloads |
| Models | foundation and domain models developed or operated by the issuer |
| Applications | products whose revenue comes from AI-based features or services |

- [ ] Build the candidate pool and the universe with the stocks tools, not by hand: `mcp__stocks__universe` with `as_of` the cutoff date, `top_x` and `industries` the CSRC industry words that can serve AI: 计算机、通信和其他电子设备制造业, 软件和信息技术服务业, 互联网和相关服务, 电气机械和器材制造业, 专用设备制造业, 通用设备制造业, 电力、热力生产和供应业. Add a word when a layer needs it. A hand-picked list of well-known names is not a universe
- [ ] Check `quote_date` and `final` in the answer: state in the report which trading day the quotes are from, and that it is the cutoff day. If the cache has no snapshot of the cutoff day, say so as a gap and label the screen with the day it used. If `mcp__stocks__status` shows the cache is empty or fetching is stopped, write the gap and stop the screen rather than building the universe from another source
- [ ] If the universe is smaller than `top_x`, say how many and why (the cache holds names with an industry only for the largest few hundred by market cap). This is only a candidate pool: exposure is confirmed in stage 2
- [ ] Exposure is shown by the company's own disclosure: a revenue line, product, order or customer that serves AI, in a periodic report or exchange announcement. Concept-index membership, a theme label and news mentions do not count

## Screen and rank

The ranking has two stages. The first is mechanical and cheap; the second is what makes a ranked name defensible.

### Stage 1: screen (stocks server)

- [ ] Run the china-top-company skill and let it write `china_top_company.md`. Its market stage is `mcp__stocks__screen` with the same `as_of`, `top_x`, `industries` and `list_size`: it picks the financial period, scores, ranks and tests the sensitivity, deterministically, and returns the shortlist, the unscored names with the reason, and `vintage`
- [ ] The financial vintage is one period for every name: the latest that at least 70% of the universe had announced by the cutoff; state it in the report. Do not mix annual and quarterly figures. A name that had not announced that period is unscored and listed with the reason, not given an older figure
- [ ] The screen scores quality (ROE, net margin, gross margin, liability ratio), growth (net profit growth and revenue growth), valuation (P/E, P/B) and liquidity (traded value, turnover) as percentile averages, in the way the china-top-company skill describes. Operating cash flow to net profit and equity growth are not in the data; stage 2 checks cash flow against the filing
- [ ] The weights are fixed by this intent and by the tool and must not be changed: quality 40%, growth 25%, valuation 20%, liquidity 15%
- [ ] Banks, insurers and brokers have a different balance-sheet meaning: the tool takes their percentiles within the financials only, and everyone else's within the non-financials
- [ ] The tool ranks deterministically (ties by average rank, then by security code) and returns the top `2 x list_size` names as the shortlist
- [ ] Use the tool's sensitivity result: each weight moved by 5 points, the shortlist names that change places or leave the top `list_size`, and the ties under one point, which are unstable

### Stage 2: verify the shortlist (deep search, crawl, sandbox)

Walk down the whole shortlist in rank order. A name enters the final ranking only after it passes all three checks below; the final list is the first `list_size` names that pass. Do not stop after the first few: stop only when `list_size` names have passed or every shortlisted name has been tried, and record each name that failed with the check it failed and the evidence. Run the checks of several names at once (one `tool_call` with several searches, one `crawl` of up to 20 URLs), since they are independent.

- [ ] **Driver check.** Ask deep search two separate, focused questions with the company name, code and cutoff: what drove its latest results, and what could invalidate its position (regulatory action, ST or delisting risk, suspension, restatement, large disposals, guidance cuts). Do not merge them into one question. Open at least one cited source with `crawl` and confirm it says what you rely on. An answer with no source, or a source that does not say it, is not evidence
- [ ] **Filing check.** Take at least three scored inputs (for example revenue, net profit, operating cash flow, total equity) from the company's own periodic report or an exchange disclosure, opened with `crawl` (cninfo's `static.cninfo.com.cn` PDFs are fetchable), and compare each with the stage-1 value for the same period. If the filing is for another period (a half-year report against a Q3 vintage), get the matching report; a comparison across periods is not a check, and `not recomputed` is not an allowed result. A re-pull from the data source stage 1 used is not a check. If a figure differs by more than 5%, use the filed figure, recompute the name's score, and rank again
- [ ] **Exposure check.** State the name's AI layer and the disclosed evidence for it (revenue line, product, order or customer) from the company's own report or announcement, opened with `crawl`. A name with no disclosed AI exposure, or only a concept label, is not in the industry and is not ranked
- [ ] A name that fails any check, or whose evidence cannot be obtained, is **not ranked**. List it under `### 未入榜` with the reason, and move on to the next shortlisted name. There is no option to keep an unverified name in the ranking with a note, and the list may be shorter than `list_size`
- [ ] Write the drivers, the strongest counter-evidence, and the invalidators of every ranked name from what stage 2 found, each with its evidence ID. Repeating a sentence across names, restating a score as a driver, or using sector-wide risks as a name's counter-evidence does not count
- [ ] Flag A-share constraints that affect accessibility: T+1, price limits, suspensions, lot size, foreign-access rules

## Research depth

The aim of a run is the most useful evidence the budget can buy, not the shortest report that satisfies the rules. These are minimums. Count them as you go and state the counts in the handoff.

- [ ] **Phase 1.** `china-macro` and `usa-macro`: at least 8 indicators each, each from a page or series opened this run. `industry-trend`: all four streams worked (arXiv counts for at least three categories over 12 months and the top Hugging Face papers of at least three months; at least 10 releases from at least 6 companies across the US and China; at least 10 deals with amounts; at least 8 policy measures across the US, China and the EU). `usa-top-company`: at least 5 companies, each with capex, demand and dependence statements from its latest filing
- [ ] **Stage 2, for each shortlisted name tried.** The driver check, the invalidator check, the filing check on at least three inputs, and the exposure check, each with an opened source
- [ ] **Phase 3, for each finalist.** At least 8 sourced facts across: revenue drivers by product and region; customers and concentration; capacity and capex plans; orders or backlog; competitors and its position; governance and regulatory exposure; its valuation against layer peers; and the risks. Each fact has an opened source or says it is missing
- [ ] **Counter-evidence for the pick and the runner-up.** At least three separate searches each for news or filings that would make the pick wrong (a customer loss, an inventory write-down, a regulatory action, a guidance cut, a competitor's win). Report what was found, and what was searched and not found
- [ ] **Spend the budget.** If a minimum above is not met, keep working on it. If all are met and less than 60 minutes have passed, use the remaining time to deepen the evidence that most affects the decision: verify more of the runner-ups, read the finalists' latest announcements, and add peer comparisons. Do not finish early because the output rules are satisfied

## Phase 3: finalists

- [ ] Take the first `finalists` names of the verified ranking. If fewer than three names passed verification, stop here and publish the ranking with the statement that no pick can be supported
- [ ] Run the enterprise-analysis skill on each finalist as a company profile: business model and revenue drivers, products, customers and regions, market position and moat, financials and unit economics, management, governance and capital allocation, supply chain and key dependencies, catalysts, scenarios and risks. Build on the evidence already collected; do not repeat it
- [ ] Add valuation context: each finalist's P/E and P/B against its AI-layer peers in the universe (from `mcp__stocks__universe`), and against its own history if the data is available (`mcp__stocks__quotes` at earlier dates holds only the days the cache has). State the basis and period
- [ ] Spend about three minutes per name. A profile that is thin because evidence is missing says so; it is not padded

## Phase 4: decision

- [ ] Score each finalist 0 to 100 on the five components below, with these fixed weights, and take the weighted sum. The weights and the component definitions must not be changed after the scores are seen

| Component | Weight | How it is scored |
|---|---|---|
| Fundamental quality and growth | 30% | The finalist's quality and growth percentiles from the phase 2 screen, adjusted only for figures corrected in verification |
| Valuation attractiveness | 25% | The finalist's `valuation` component from the stage-1 screen (the percentile of its P/E and P/B among the whole universe, lower is better; `mcp__stocks__screen` returns it for every shortlisted name), averaged with its position in its own history when that is available. Do not rank P/E and P/B among the finalists alone: with a few names that can give every one of them the same average |
| Industry and macro alignment | 20% | 25 points for each yes: its AI layer is favoured in the context verdict; the layer's industry trend is `rising`; the US read-through supports its layer; the macro backdrop is not adverse. A yes needs a complete packet behind it: a failed or missing packet counts as no |
| Verification and evidence | 10% | The share of its driver, filing and exposure checks that passed, with the strength of its sources |
| Risk | 15% | 25 points for each no: leverage or liquidity stress; customer or supplier concentration; regulatory, export-control or governance exposure; a material invalidator from phase 2 or 3 |

- [ ] The pick is the finalist with the highest total. Break ties by higher verification score, then by security code. If the top two totals differ by less than 3 points, call it a close call and name both
- [ ] The report states the runner-ups in score order, and for every finalist the component scores, so the reader can see why the pick won
- [ ] State the conditions that would change the pick: evidence that would lower its score below the runner-up (an earnings miss, a valuation percentile rise, a policy change) and what to watch. Do not give a target price, a position size, an allocation, or a claim that it suits any particular person
- [ ] If the phase 1 verdict could not be established, or the top finalist's evidence is thin, say so in the conclusion and lower the stated confidence; do not hide it in the body

## Completion check

Before writing the report, run `date -u +%FT%TZ` and check each item. If an item is incomplete and less than 50 minutes have passed, go back and finish it; do not stop early with budget left. If time is up, write the report anyway with the open items under `### 方法与数据缺口` and the confidence lowered.

- [ ] All four phase 1 packets are complete, or failed with a stated reason, and each skill's report, evidence and handoff files exist (written this run or reused under the rules above)
- [ ] `china_top_company` and one `enterprise_analysis` report per finalist exist
- [ ] The universe is the `top_x` names from `mcp__stocks__universe`, or a stated, explained shortfall
- [ ] Every name in the final ranking passed all three stage 2 checks, and each finalist has at least three filing rows in the verification table with a recomputed difference
- [ ] Each finalist has a profile and the decision table has every component for every finalist
- [ ] Every minimum under Research depth is met, or the shortfall is listed under `### 方法与数据缺口` with the reason
- [ ] The handoff of the final report begins `status:` and then, one per line, `verified: <names that passed>`, `tried: <names tried>`, `searches: <search calls>`, `pages_read: <pages opened>` and `evidence_rows: <rows in the ledger>`. `status: complete` only when `verified` equals `list_size` or `tried` equals the shortlist size; otherwise `status: incomplete`
- [ ] The report's start, end and duration match the two `date -u` readings

## Output

Write the final report to `/opt/data/reports/a7k/<date>/run-<time>/` as `a_share_pick.md`, `a_share_pick_evidence.md` and `a_share_pick_handoff.md` (handoff in the form the skills use, listing the paths and `as_of` of every skill report it is built on, reused ones marked). Body text at most 14,000 Unicode code points, excluding citations and evidence. Simplified Chinese.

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

---
skills: [china-macro, usa-macro, industry-trend, usa-top-company, china-top-company, enterprise-analysis]
---

# Intent: a-share

Find the most valuable China A-share stock in the AI industry to buy over the horizon, and write the report that argues for it. The pick is not a screen result alone: it depends on the six skills below for its inputs, in order, and is decided by a fixed rubric over what they found.

Output is a source-cited research conclusion for a reader who decides for themselves. It is not personalized advice, and it states plainly what would change it.

## Skills

Each skill supplies one input. Run its procedure on the narrow scope given in the phase, and hand over the packet named here. Use one evidence ledger and one run of evidence IDs across all phases.

| Phase | Skill | Packet it supplies |
|---|---|---|
| 1 | `china-macro` | The state of China's economy and policy as it bears on A-share AI equities: growth, prices, money and credit, policy direction |
| 1 | `usa-macro` | US rates, the dollar, and growth as they bear on global liquidity and AI spending |
| 1 | `industry-trend` | How each AI layer moved over the last 12 months in the US and China, from papers, company news, deals and policy |
| 1 | `usa-top-company` | What the leading US AI companies disclose that reads through to Chinese suppliers: capex guidance, demand, supply-chain dependence |
| 2 | `china-top-company` | The A-share AI universe, the screen, and the verified ranking |
| 3 | `enterprise-analysis` | A profile of each finalist: business, moat, financials, valuation context, governance, risks |

## Tools

- [mcp](../../tools/mcp.md): research the web with deep search (`mcp__sr1__search`) and read pages with `mcp__crawler__crawl`; Hermes's own web search is not available
- [flame](../../tools/flame.md): run every data pull and calculation in the Flame sandbox (`run_code`, `run_codes`) rather than the local terminal, which has no Python packages. Keep each call short: it has a hard 420 s ceiling and the work continues after it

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
- [ ] A source that fails twice (an error, a 502, a timeout) is dropped for this run and listed as a gap; try the next source instead of retrying. Public sources that work from the cluster: `baostock` for the stock list, industries, prices and financials, and Eastmoney's F10 financial summary (`datacenter.eastmoney.com`) for per-company financials. Do not use the Eastmoney quote list (`push2`): it returns 502 from the cluster
- [ ] Take every time from the system clock, never from your own estimate: run `date -u +%FT%TZ` when you start and again just before you write the report, and state those two times. The report's start, end and duration must match them
- [ ] Budget: about 80 minutes in all, as a ceiling for stopping, not a target. Plan about 20 for phase 1, 30 for phase 2 (15 for the screen, 15 or more for verification), 15 for phase 3 and 10 for phase 4. A phase ends when its output exists or its share is spent; say in the report which phases were cut short and what is missing. The job is killed at 90 minutes
- [ ] Write reports under the absolute path `/opt/data/reports/a7k/<date>/run-<time>/`; other paths are not writable

## Phase 1: context

Run the four context skills in this order, each on the scope below, and stop each when its packet is complete. Their own report files are not written in this intent; only the final report is persisted, and it cites their evidence IDs. Phase 1 is not optional and a quote from a company report is not a substitute for a skill: the packets below feed the decision.

- [ ] **china-macro.** As of the cutoff: growth and demand, prices, money and credit, and policy direction. Hand over 5 to 8 indicators, each with value, reference period, release date and basis, and one sentence on what it means for A-share AI equities
- [ ] **usa-macro.** As of the cutoff: policy rate and its guidance, Treasury yields, the dollar, and growth. Hand over 4 to 6 indicators in the same form, and one sentence on what they mean for global AI spending and for A-shares
- [ ] **industry-trend.** For the last 12 months, in the US and China, from papers, company news, deals and policy: one direction (`rising`, `flat`, `falling`, `unclear`) per AI layer (energy and power, hardware, software and platforms, models, applications), with the size of the change, the strongest evidence against, and the largest policy headwind (for example export controls)
- [ ] **usa-top-company.** For about five leading US AI companies spread across the layers: capex guidance, demand and backlog statements, and named supplier or customer dependence, from their latest filings. This is a read-through to Chinese suppliers, not a US ranking and not a US pick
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

- [ ] Build the candidate pool and the universe in the Flame sandbox with `baostock`, which works from the cluster. A hand-picked list of well-known names is not a universe
  - Industries: list the codes with `bs.query_all_stock(day=<cutoff>)` (about a minute; keep SSE and SZSE A-share codes, not indices, not ST), then get each code's CSRC industry with `bs.query_stock_industry(code=...)` (about 0.2 s per call; do not call it without a code, it hangs). Run the lookups as concurrent batches of at most 500 codes with `run_codes`, each logging in on its own. Keep the industries that can serve AI: 计算机、通信和其他电子设备制造业, 软件和信息技术服务业, 互联网和相关服务, 电气机械和器材制造业, 专用设备制造业, 通用设备制造业, 电力、热力生产和供应业. Add an industry when a layer needs it
  - Market cap: for each pool name, in batches of at most 100 names per sandbox call, take the close on the cutoff session (`query_history_k_data_plus` with fields `date,close,peTTM,pbMRQ,amount,turn`) and `totalShare` from the latest `query_profit_data`; market cap is close times `totalShare`. In every `while rs.next()` loop call `rs.get_row_data()`, or the loop never ends. Write each batch to a file under `/tmp` so later calls reuse it. A name with no value is dropped and counted as a gap
  - Keep the `top_x` largest by total market capitalization. If you end with fewer, say how many and why. This is only a candidate pool: exposure is confirmed in stage 2
- [ ] Exposure is shown by the company's own disclosure: a revenue line, product, order or customer that serves AI, in a periodic report or exchange announcement. Concept-index membership, a theme label and news mentions do not count

## Screen and rank

The ranking has two stages. The first is mechanical and cheap; the second is what makes a ranked name defensible.

### Stage 1: screen (Flame sandbox)

- [ ] Run the china-top-company skill: its market stage supplies identity, financial vintages, and prices for each universe member
- [ ] Use one financial vintage for every name: the latest period that at least 70% of the universe had published by the cutoff, stated in the report. Do not mix annual and quarterly figures
- [ ] Score each name on quality (ROE, net margin, gross margin, operating cash flow to net profit, leverage), growth (net profit and equity growth), valuation (P/E, P/B), and liquidity (turnover, traded value), as percentile averages with the china-top-company formulas
- [ ] The weights are fixed by this intent and must not be changed: quality 40%, growth 25%, valuation 20%, liquidity 15%
- [ ] Banks, insurers and brokers have a different balance-sheet and cash-flow meaning: take their percentiles within the financials only, and everyone else's within the non-financials
- [ ] Rank deterministically (ties by average rank, then by security code) and keep the top `2 x list_size` names as the shortlist
- [ ] Test sensitivity in the sandbox: move each weight by 5 points and note which shortlist names change places or leave the top `list_size`; mark ties and gaps under one point as unstable

### Stage 2: verify the shortlist (deep search, crawl, sandbox)

Walk down the shortlist in rank order. A name enters the final ranking only after it passes all three checks below; the final list is the first `list_size` names that pass.

- [ ] **Driver check.** Ask deep search two separate, focused questions with the company name, code and cutoff: what drove its latest results, and what could invalidate its position (regulatory action, ST or delisting risk, suspension, restatement, large disposals, guidance cuts). Do not merge them into one question. Open at least one cited source with `crawl` and confirm it says what you rely on. An answer with no source, or a source that does not say it, is not evidence
- [ ] **Filing check.** Take at least three scored inputs (for example revenue, net profit, operating cash flow, total equity) from the company's own periodic report or an exchange disclosure, opened with `crawl` (cninfo's `static.cninfo.com.cn` PDFs are fetchable), and compare each with the stage-1 value for the same period. If the filing is for another period (a half-year report against a Q3 vintage), get the matching report; a comparison across periods is not a check, and `not recomputed` is not an allowed result. A re-pull from the data source stage 1 used is not a check. If a figure differs by more than 5%, use the filed figure, recompute the name's score, and rank again
- [ ] **Exposure check.** State the name's AI layer and the disclosed evidence for it (revenue line, product, order or customer) from the company's own report or announcement, opened with `crawl`. A name with no disclosed AI exposure, or only a concept label, is not in the industry and is not ranked
- [ ] A name that fails any check, or whose evidence cannot be obtained, is **not ranked**. List it under `### 未入榜` with the reason, and move on to the next shortlisted name. There is no option to keep an unverified name in the ranking with a note, and the list may be shorter than `list_size`
- [ ] Write the drivers, the strongest counter-evidence, and the invalidators of every ranked name from what stage 2 found, each with its evidence ID. Repeating a sentence across names, restating a score as a driver, or using sector-wide risks as a name's counter-evidence does not count
- [ ] Flag A-share constraints that affect accessibility: T+1, price limits, suspensions, lot size, foreign-access rules

## Phase 3: finalists

- [ ] Take the first `finalists` names of the verified ranking. If fewer than three names passed verification, stop here and publish the ranking with the statement that no pick can be supported
- [ ] Run the enterprise-analysis skill on each finalist as a company profile: business model and revenue drivers, products, customers and regions, market position and moat, financials and unit economics, management, governance and capital allocation, supply chain and key dependencies, catalysts, scenarios and risks. Build on the evidence already collected; do not repeat it
- [ ] Add valuation context from the sandbox: each finalist's P/E and P/B against its AI-layer peers in the universe, and against its own history if the data is available. State the basis and period
- [ ] Spend about three minutes per name. A profile that is thin because evidence is missing says so; it is not padded

## Phase 4: decision

- [ ] Score each finalist 0 to 100 on the five components below, with these fixed weights, and take the weighted sum. The weights and the component definitions must not be changed after the scores are seen

| Component | Weight | How it is scored |
|---|---|---|
| Fundamental quality and growth | 30% | The finalist's quality and growth percentiles from the phase 2 screen, adjusted only for figures corrected in verification |
| Valuation attractiveness | 25% | Lower-is-better percentile of P/E and P/B among the finalists, plus the finalist's position in its own history, averaged |
| Industry and macro alignment | 20% | 25 points for each yes: its AI layer is favoured in the context verdict; the layer's industry trend is `rising`; the US read-through supports its layer; the macro backdrop is not adverse. A yes needs a complete packet behind it: a failed or missing packet counts as no |
| Verification and evidence | 10% | The share of its driver, filing and exposure checks that passed, with the strength of its sources |
| Risk | 15% | 25 points for each no: leverage or liquidity stress; customer or supplier concentration; regulatory, export-control or governance exposure; a material invalidator from phase 2 or 3 |

- [ ] The pick is the finalist with the highest total. Break ties by higher verification score, then by security code. If the top two totals differ by less than 3 points, call it a close call and name both
- [ ] The report states the runner-ups in score order, and for every finalist the component scores, so the reader can see why the pick won
- [ ] State the conditions that would change the pick: evidence that would lower its score below the runner-up (an earnings miss, a valuation percentile rise, a policy change) and what to watch. Do not give a target price, a position size, an allocation, or a claim that it suits any particular person
- [ ] If the phase 1 verdict could not be established, or the top finalist's evidence is thin, say so in the conclusion and lower the stated confidence; do not hide it in the body

## Completion check

Before writing the report, run `date -u +%FT%TZ` and check each item. If an item is incomplete and less than 50 minutes have passed, go back and finish it; do not stop early with budget left. If time is up, write the report anyway with the open items under `### 方法与数据缺口` and the confidence lowered.

- [ ] All four phase 1 packets are complete, or failed with a stated reason
- [ ] The universe is the `top_x` names built in the sandbox, or a stated, explained shortfall
- [ ] Every name in the final ranking passed all three stage 2 checks, and each finalist has at least three filing rows in the verification table with a recomputed difference
- [ ] Each finalist has a profile and the decision table has every component for every finalist
- [ ] The report's start, end and duration match the two `date -u` readings

## Output

Write the final report to `/opt/data/reports/a7k/<date>/run-<time>/` as `a_share_pick.md`, `a_share_pick_evidence.md` and `a_share_pick_handoff.md` (handoff in the form the skills use). Body text at most 14,000 Unicode code points, excluding citations and evidence. Simplified Chinese.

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

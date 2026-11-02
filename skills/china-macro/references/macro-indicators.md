# China macroeconomy

Describe the state and direction of China's economy from official data and official policy text, as of a date. Mainland China is the scope; Hong Kong and Macao are reported separately and only on request. Fetch every fact through research-and-sourcing.md and record it in the ledger.

## Indicators

Pick the indicators for each domain before collecting, and keep them for the whole report.

| Domain | Indicators | Primary sources |
| --- | --- | --- |
| Output and demand | GDP and its growth, industrial value added, retail sales, fixed-asset investment, property investment and sales, 70-city home prices | National Bureau of Statistics (NBS) |
| Prices and inflation | CPI, PPI, core CPI | NBS |
| Labor market | surveyed urban unemployment, youth unemployment | NBS |
| Money and credit | LPR, reserve requirement ratio, open-market and medium-term lending operations, M1, M2, aggregate financing to the real economy, new yuan loans | People's Bank of China (PBoC) |
| Fiscal position | fiscal revenue and expenditure, special and local-government bond issuance | Ministry of Finance |
| External sector | exports, imports, trade balance, foreign direct investment, foreign-exchange reserves, balance of payments | General Administration of Customs, Ministry of Commerce, State Administration of Foreign Exchange, PBoC |
| Exchange rate | the yuan central parity and the onshore and offshore rates | PBoC and CFETS |
| Surveys | official manufacturing and non-manufacturing PMIs; private-sector PMIs | NBS and China Federation of Logistics and Purchasing; private-sector PMIs are P2 |
| Policy direction | Central Economic Work Conference, Politburo meeting readouts, government work report, State Council and NDRC notices | Official texts via Xinhua, gov.cn, and the issuing body |

## Where to read it

Read these with `mcp__crawler__crawl` (all fetched from the cluster in testing). The release pages list the newest items first; open the release for the month and cite its date.

| What | Page |
| --- | --- |
| NBS data releases (GDP, industrial output, retail sales, investment, CPI, PPI, PMI), Chinese | `https://www.stats.gov.cn/sj/zxfb/` |
| NBS press releases, English | `https://www.stats.gov.cn/english/PressRelease/` |
| PBoC financial statistics and their commentary (M1, M2, social financing, loans) | `https://www.pbc.gov.cn/diaochatongjisi/116219/116225/index.html` |
| PBoC interest-rate policy (LPR, policy rates) | `https://www.pbc.gov.cn/zhengcehuobisi/125207/125213/125440/index.html` |

Search is only for finding a page the table does not name. A deep-search answer is not a source.

## China conventions

- [ ] NBS reports many series as year-on-year and as cumulative year-to-date; say which one each figure is, and do not subtract a cumulative figure from a monthly one
- [ ] Most NBS series are not seasonally adjusted: say so, and do not compare month-on-month changes across the Lunar New Year without a stated adjustment
- [ ] Prior-period and prior-year bases are sometimes revised; use the figure the publisher states for the base and say so
- [ ] Money and credit stocks and flows are different series: aggregate financing is a flow in the period, M2 is a stock; keep the units (亿元, 万亿元) as published
- [ ] The government's targets and plans are policy statements, not outcomes

## Rules

- [ ] Declare before collection: `as_of`, the reference window (default: the latest four quarters and the latest twelve months), and the indicators below that apply
- [ ] Use only data released on or before `as_of`. Record each observation's reference period **and** its release date; the first release and later revisions are different observations, so name which you use
- [ ] State the basis of every figure: level or change, month-on-month or year-on-year, annualised or not, seasonally adjusted or not, real or nominal, single period or cumulative year-to-date, and unit
- [ ] Compare like with like: the same basis across periods, and note base effects, calendar effects, and methodology changes when they move the figure
- [ ] Forecasts, consensus, and official projections are labelled as such and kept out of the facts. A scenario is labelled, carries its assumptions, and is never stated as a finding
- [ ] Call a direction (`accelerating`, `steady`, `slowing`, `unclear`) only from at least three observations on one basis, and give the strongest evidence against it
- [ ] Policy statements are quoted from the official text with its date; do not infer a decision that the text does not state
- [ ] Descriptive research only: do not give investment advice, trade recommendations, target levels, or promised outcomes

## Output contract

Body text at most 10,000 Unicode code points, excluding citations and evidence.

```markdown
## 中国宏观经济：<范围与窗口>

**报告截至：** <as_of，含时区>
**资料检索：** <retrieved_at UTC>
**范围与方法：** <窗口、指标、口径（同比/环比、季调、实际/名义）、数据版本>

### 执行摘要
### 增长与需求
### 通胀与价格
### 就业
### 货币、信贷与金融条件
### 财政与对外部门
### 政策取向
### 风险与情景
### 指标一览
| 指标 | 最新值与期间 | 发布日期 | 口径 | 前值与变化 | 方向 | 数据版本 |
### 情景与失效条件
### 方法与数据缺口
### 数据来源
- [来源](URL) — 指标/事实、参考期间/发布日期
## 附录：事后回顾（不纳入截至日判断）
<仅在历史分析且确有截至日后信息时出现>
```

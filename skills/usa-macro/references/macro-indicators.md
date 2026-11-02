# US macroeconomy

Describe the state and direction of the US economy from official data and official policy text, as of a date. Fetch every fact through research-and-sourcing.md and record it in the ledger.

## Indicators

Pick the indicators for each domain before collecting, and keep them for the whole report.

| Domain | Indicators | Primary sources |
| --- | --- | --- |
| Output and demand | real GDP and its components, personal consumption, business investment, industrial production, retail sales, durable goods, housing starts | Bureau of Economic Analysis (BEA), Census Bureau, Federal Reserve (industrial production) |
| Prices and inflation | CPI, PCE price index and its core, PPI, import prices, wage growth | Bureau of Labor Statistics (BLS), BEA |
| Labor market | nonfarm payrolls, unemployment rate, participation, job openings and quits, jobless claims | BLS (Employment Situation, JOLTS), Department of Labor |
| Monetary policy | federal funds target range, FOMC statement, minutes, and Summary of Economic Projections, balance sheet | Federal Reserve Board and FOMC |
| Financial conditions | Treasury yields and curve, credit spreads, the broad dollar index, equity indexes | Federal Reserve (H.15), Treasury, named index providers (P2) |
| Fiscal position | federal deficit and debt, Treasury auctions and issuance, projections | Treasury, Congressional Budget Office |
| External sector | trade balance, current account, capital flows | BEA, Census Bureau, Treasury (TIC) |
| Surveys and sentiment | purchasing-managers and consumer sentiment surveys | publishers' own releases (P2 where the series is licensed) |

FRED and ALFRED (Federal Reserve Bank of St. Louis) are transparent secondary sources that carry the original publisher's name for each series; use ALFRED to recover the value as first published or as known on a date, and cite the originating agency.

## Where to read it

Read these with `mcp__crawler__crawl`; read the series themselves with the skill's script.

| What | Page |
| --- | --- |
| FOMC meeting calendar, statements and minutes | `https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm` |
| BEA GDP release (advance, second and third estimates) | `https://www.bea.gov/data/gdp/gross-domestic-product` |
| Daily Treasury yield curve rates for a month | `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve&field_tdr_date_value_month=YYYYMM` |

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
## 美国宏观经济：<范围与窗口>

**报告截至：** <as_of，含时区>
**资料检索：** <retrieved_at UTC>
**范围与方法：** <窗口、指标、口径（同比/环比、季调、实际/名义）、数据版本>

### 执行摘要
### 增长与需求
### 通胀与价格
### 劳动力市场
### 货币政策与金融条件
### 财政与对外部门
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

# USA top AI companies

Stage 2. Identify and rank the companies that lead the AI industry in the declared scope, by layer. A product, brand, subsidiary, security, and parent are not interchangeable; state which one each claim describes.

Require the stage-1 market packet from market-data.md: identities, financial vintages, and prices. Do not re-resolve identity or pull quotes outside that packet. Fetch additional operating, competitive, supply-chain, or qualitative facts through research-and-sourcing.md and append them to the same ledger.

## Scope and eligibility

- [ ] Default universe: US-based issuers (incorporated or headquartered in the US) whose common stock is listed on NYSE or Nasdaq at the cutoff; venue alone is not enough
- [ ] Foreign private issuers and ADRs only when requested, as a separate cohort; private companies get unranked profiles, never public-market valuation
- [ ] Fiscal years differ across issuers: put every issuer on one financial basis, either the trailing four filed quarters ending on or before the cutoff or the latest filed fiscal year for all, and state which. Use GAAP figures from filings; label any non-GAAP or adjusted value
- [ ] Take exposure and financial inputs from SEC filings (10-K, 10-Q, 8-K, and XBRL company facts) and the issuer's own releases; segment disclosures such as a data-centre or cloud segment are the strongest exposure evidence
- [ ] Exclude issuers under trading halt or delisting notice at the cutoff, and entities whose identity is unresolved
- [ ] Count each issuer once; pick and identify one eligible share line for market inputs; use consolidated financials only when their scope is declared
- [ ] Treat listing recency as eligibility, not a positive score: an issuer without enough listing history to carry the declared financial vintages is excluded and listed with the reason
- [ ] Publish up to 10 core companies per layer and up to three per requested value, high-growth, or emerging view; shorter verified lists are correct

## AI exposure layers

Classify material disclosed exposure from operating disclosures (a revenue line, product, order, or customer that serves AI). Reject theme-only labels, concept-index membership, and news mentions.

| Layer | What counts |
| --- | --- |
| Energy and power | power generation, equipment, cooling and data-centre power sold for AI compute |
| Hardware | AI and compute chips, memory, optical and network modules, servers, and the substrates, boards and materials for them |
| Software and platforms | cloud, data, tooling and platform software sold for AI workloads |
| Models | foundation and domain models the issuer develops or operates |
| Applications | products whose revenue comes from AI-based features or services |

## Ranking setup

Declare before collection: eligible universe and date; subject and owner/control identifiers (unique per market-data.md); peer group; formula and original weights; metric definitions and directions; periods; currencies and FX source/date; market session; missing/suspension treatment; corporate-action method; tie rule.

An ambiguity-scoped profile is narrative-only until uniqueness is established.

Link every material public input to a coordinator-verified evidence ID. Link permitted non-public inputs to `user-provided` rows.

### Quantitative

With at least five comparable subjects, rank raw values ascending:

- Higher is better: `100 * (average_rank - 1) / (n - 1)`
- Lower is better: `100 * (n - average_rank) / (n - 1)`

- [ ] Give ties their average rank
- [ ] Preserve outliers unless a winsorization rule was declared before collection
- [ ] With fewer than five observations, use a predeclared anchored measure or mark the component unavailable
- [ ] Count zero only when eligible evidence explicitly supports zero or absence
- [ ] Treat missing, undisclosed, or ineligible input as unavailable
- [ ] Mark ratios with a zero or negative economic denominator unavailable; never rank negative P/E, EV/EBITDA, price/FCF, or leverage as favorable
- [ ] For net-debt-to-EBITDA: require positive EBITDA; treat net cash as zero net leverage; disclose the net-cash amount; give all net-cash entities the same ratio value

### Qualitative

- [ ] Declare exactly four non-overlapping yes/no tests before collection
- [ ] Assess all four with eligible evidence; otherwise mark the component unavailable
- [ ] Score `25 * passed_tests` (0 / 25 / 50 / 75 / 100)
- [ ] Cite each pass and failure

Default moat: relative market position; retention or switching cost; differentiated capability; entry barrier.

Default governance: independent oversight; minority-owner/control safeguards; audit and disclosure quality; documented capital-allocation discipline.

Define an equivalent four-test set before collection for any other qualitative component.

### Eligibility and coverage

Eligible scoring input: coordinator-verified `P1-primary`; coordinator-verified `P2` that meets the ranking-input corroboration rule; or provenance-complete user evidence (author or issuer, document date, page/section, `provided_at`, enough method/source context). Do not score from `X-ineligible`, `C-context-only`, uncorroborated `P2`, or unverified public evidence.

- [ ] Coverage = sum of original weights whose required inputs are eligible
- [ ] Coverage ≥ 70% → `final_score = sum(weight_i * component_i) / coverage`; publish score and coverage
- [ ] Coverage < 70% → `N/A` and exclude
- [ ] Compare only subjects in the same cohort and schema
- [ ] Break component ties by average rank; break final-score ties by ascending stable subject identifier
- [ ] Never pad a list or reselect metrics after seeing results

Product/brand comparison defaults to unranked. Rank only if the user supplied an exact rubric before research, with every component defined and evidenced at the product/brand layer. Owner-level financial, governance, valuation, or capital-structure inputs may be labeled context only. If the rubric is incomplete, post-hoc, or not comparable, mark ranking unavailable and return the unranked comparison.


## Presets

Use only when the user asks for a preset; otherwise declare the formula and original weights before collection.

| Preset | Weights |
| --- | --- |
| Core | business exposure 25%, moat 20%, financial resilience 20%, disclosed growth 15%, supply-chain importance 15%, evidence quality 5% |
| Value | peer-relative valuation 35%, cash generation 25%, balance-sheet resilience 20%, core score 20% |
| High-growth | comparable revenue CAGR 40%, profit/cash-flow trend 25%, AI-exposure growth 20%, core score 15% |
| Emerging | AI-exposure growth 30%, differentiated capability 30%, commercialization evidence 25%, evidence quality 15% |


## Output contract

Body text at most 12,000 Unicode code points, excluding citations and evidence. Descriptive research only: do not invent exposure, metric, score, or citation; do not direct investment actions, give target prices or personalized allocations, make suitability claims, or promise outcomes. `value`, `growth`, and `emerging` are screen labels, not recommendations.

```markdown
## 美国AI公司排名

**报告截至：** <as_of，含时区>
**资料检索：** <retrieved_at UTC>
**范围与方法：** <宇宙与日期、层、预设或公式与原始权重、财务版本、币种、缺失与并列处理>

### 执行摘要
### 排名
| 排名 | 公司 | 代码与上市地 | AI 层 | 分数与覆盖率 | 主要驱动 | 最强反证 | 失效条件 |
### 层级分布
### 未入榜与排除项
### 方法与数据缺口
### 数据来源
- [来源](URL) — 指标/事实、观察期/发布日期
- 用户文档：<标签>，<页码/章节> — user-provided，未独立验证（无链接）
```

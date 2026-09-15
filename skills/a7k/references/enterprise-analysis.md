# Enterprise analysis

Stage 2. Analyze a resolved legal entity, product, brand, or declared peer group. A product, brand, subsidiary, security, and parent are not interchangeable; state which one each claim describes.

Require the stage-1 market packet from market-data.md: identities, financial vintages, and prices. Do not re-resolve identity or pull quotes outside that packet. Fetch additional operating, competitive, supply-chain, or qualitative facts through research-and-sourcing.md and append them to the same ledger.

Add concise macro or industry context only when it changes demand, costs, financing, competition, or risk.

## Modes

- [ ] Enterprise profile → one legal entity
- [ ] Enterprise peer comparison → a legal-entity cohort
- [ ] Product/brand profile → declare the unit boundary; keep product facts separate from owner financial/governance facts
- [ ] Product/brand comparison → one common category, geography, period, unit, and method; compare like units
- [ ] Ecosystem or supply-chain map when requested
- [ ] Screen or rank only when requested
- [ ] Optional China A-share AI vendor ranking only when requested
- [ ] Keep public and private scoring cohorts separate unless inputs are genuinely comparable under one declared schema

Cover the output-template sections. Do not publish a generic score for a single-company analysis.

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

## Default legal-entity rubric

Use only when the user requests a legal-entity ranking without a rubric. Instantiate each component before collection.

| Cohort | Weights |
| --- | --- |
| Public | operating evidence 20%, moat 20%, growth 15%, financial resilience 20%, governance 10%, valuation/economic attractiveness 10%, evidence quality 5% |
| Private | operating evidence 25%, moat 25%, growth 20%, resilience/runway 15%, governance/execution 10%, evidence quality 5% |

Default metrics:

- Operating evidence: average of operating-margin and FCF-margin percentiles (public), or a declared four-test verified-commercialization set (private)
- Moat / governance: the four tests above
- Growth: reported revenue CAGR over one common period
- Resilience: average of lower-is-better net-debt-to-EBITDA percentile and higher-is-better liquidity percentile (public), or disclosed runway months (private)
- Valuation: one declared peer-comparable multiple

Evidence quality does not change eligibility or coverage:

| Input | Strength |
| --- | --- |
| verified `P1-primary` | 1.00 |
| verified corroborated `P2` | 0.50 |
| provenance-complete user first-party | 0.75 |
| provenance-complete user third-party | 0.25 |

- [ ] Use the weakest indispensable source when an input depends on several sources
- [ ] Average strengths within each non-evidence component, then take the original-weight weighted average, excluding unavailable components and the evidence-quality component; multiply by 100
- [ ] Publish every input tier or user-evidence label and strength
- [ ] If no non-evidence input is eligible, or a default is inapplicable, mark that component unavailable or declare a replacement before collection

## Optional China A-share AI vendor mode

Use only when requested.

- [ ] Limit eligibility to a verified RMB-denominated A-share class on SSE, SZSE, or BSE at the cutoff (venue alone is not enough)
- [ ] For multiple listings, pick and identify one eligible A-share for market inputs; count the entity once; use consolidated financials only when their scope is declared
- [ ] Classify material disclosed exposure across energy, hardware, software, models, and applications; reject theme-only labels
- [ ] Publish up to 10 core vendors per layer and up to three per requested value, high-growth, or emerging view; shorter verified lists are correct
- [ ] Treat listing recency as eligibility, not a positive score
- [ ] Apply the coverage formula above

| Preset | Weights |
| --- | --- |
| Core | business exposure 25%, moat 20%, financial resilience 20%, disclosed growth 15%, supply-chain importance 15%, evidence quality 5% |
| Value | peer-relative valuation 35%, cash generation 25%, balance-sheet resilience 20%, core score 20% |
| High-growth | comparable revenue CAGR 40%, profit/cash-flow trend 25%, AI-exposure growth 20%, core score 15% |
| Emerging | AI-exposure growth 30%, differentiated capability 30%, commercialization evidence 25%, evidence quality 15% |

Title the section `## 中国A股AI供应商排名（可选模式）`. `value`, `growth`, and `emerging` are screen labels, not recommendations.

## Output contract

Body text at most 8,000 Unicode code points, or 12,000 for China A-share AI mode, excluding citations and evidence. Descriptive research only: do not invent exposure, metric, score, or citation; do not direct investment actions, give target prices or personalized allocations, make suitability claims, or promise outcomes.

```markdown
## 企业分析：<法律实体、产品、品牌或同业组>

**报告截至：** <as_of，含时区>
**资料检索：** <retrieved_at UTC>
**主体与标识：** <主体名称与稳定标识；产品/品牌另列所有者或控制法律实体；公开/私有、上市地>
**数据版本：** <财报/行情/估算版本及限制>
**范围与方法：** <模式、同业组、公式、窗口、币种、缺失与并列处理>

### 执行摘要
### 商业模式与收入驱动
### 产品、客户与地区
### 市场地位与护城河
### 经营、财务与单位经济
### 管理层、治理与资本配置
### 供应链与关键依赖
### 催化因素、情景与反证
### 主要风险
### 同业比较或排名（如请求）
### 方法与数据缺口
### 数据来源
- [来源](URL) — 指标/事实、观察期/发布日期
- 用户文档：<标签>，<页码/章节> — user-provided，未独立验证（无链接）
## 附录：事后回顾（不纳入截至日判断）
<仅在历史分析且确有截至日后信息时出现>
```

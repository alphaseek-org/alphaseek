# Enterprise analysis

Analyze a resolved legal entity, product, brand, or declared peer group. A product, brand, subsidiary, security, and parent are not interchangeable; state which one each claim describes.

## General framework

Assess business model and revenue drivers; products, customers, and geography; competitive position and moat; operating and financial quality; management, governance, and capital allocation; supply-chain dependencies; catalysts and scenarios; risks and invalidators; and evidence gaps.

For public companies, prefer regulatory filings and exchange disclosures. Distinguish fiscal from calendar periods and reported, restated, adjusted, consensus, and forecast data. For private companies, never imply public quotes or public-market valuation. Label funding, transaction, and estimated metrics with date, provenance, range, and method; do not silently infer missing financials.

Use an enterprise profile for a single legal entity and an enterprise peer comparison for a legal-entity cohort. For a product or brand profile, declare the product/category or brand boundary and resolve its owner or controlling legal entity at `as_of`; attribute product-level facts and owner-level financial or governance facts separately. For a product or brand comparison, require one common category, geography, period, unit, and comparison method, and compare like units rather than silently comparing a product with a company. Ownership changes are time-varying evidence: identify the effective date and do not project the current owner backward. Add a screen or ranking only when requested. Keep public and private scoring cohorts separate unless genuinely comparable inputs and one declared schema exist.

## Reproducible comparison and ranking

Declare the eligible universe and date, subject and owner/control identifiers, peer group, formula and original weights, exact metric definitions, periods, currencies and FX source/date, market session, missing and suspension treatment, corporate-action method, and tie rule. Every subject admitted to a comparison, screen, score, or ranking must have a unique resolved identity under the enterprise data contract; a product or brand must additionally have a resolved owner/control identity at `as_of`. An ambiguity-scoped profile is narrative-only and ineligible until uniqueness is established.

For a quantitative metric with at least five comparable subjects, rank raw values ascending and use `100 * (average_rank - 1) / (n - 1)` when higher is better or `100 * (n - average_rank) / (n - 1)` when lower is better. Give ties their average rank and preserve outliers unless a winsorization rule was declared before collection. With fewer than five observations, use a predeclared anchored measure or mark the component unavailable. A zero counts only when eligible public or user-provided evidence explicitly supports zero or absence; missing, undisclosed, or ineligible input is unavailable and does not count. Ratios whose economic denominator is zero or negative are unavailable: never rank negative P/E, EV/EBITDA, price/free-cash-flow, or leverage ratios as favorable. A legal-entity valuation cohort may use a different predeclared metric only when its denominator is economically meaningful and positive. For net-debt-to-EBITDA, require positive EBITDA; treat net cash as zero net leverage for scoring, disclose the net-cash amount separately, and give all net-cash entities the same ratio value rather than rewarding increasingly negative ratios.

For every qualitative component, declare exactly four non-overlapping yes/no tests before collection. All four must be assessed with eligible evidence; otherwise the component is unavailable. Score `25 * passed_tests`: 0 = no tests pass, 25 = one, 50 = two, 75 = three, and 100 = four. Cite each pass and failure. Default moat tests are verified relative market position, retention or switching cost, differentiated capability, and entry barrier. Default governance tests are independent oversight, minority-owner/control safeguards, audit and disclosure quality, and documented capital-allocation discipline. Define equivalent four-test sets before collection for any other qualitative component.

An eligible scoring input is either coordinator-verified `P1-primary` evidence, coordinator-verified `P2-transparent-secondary` evidence that satisfies the ranking-input corroboration rule, or provenance-complete user-provided evidence that satisfies the user-evidence and `as_of` contracts. `X-ineligible` evidence is excluded entirely. `C-context-only`, uncorroborated `P2`, and public evidence that is not coordinator-verified contribute neither a component score nor coverage and may appear only where the sourcing contract separately permits context, qualification, conflict disclosure, or a gap. For scoring, `provenance-complete` requires an identifiable author or issuing organization, document date, relevant page or section, provided-at time, and enough disclosed method or source context to interpret the input. User-provided third-party evidence that lacks any of those fields is narrative-only and contributes neither a component score nor coverage. Eligible user-provided evidence remains visibly `user-provided` and is never described as independently verified. Coverage is the sum of original weights whose required inputs are eligible. At coverage of at least 70%, calculate `final_score = sum(weight_i * component_i) / coverage` and publish both score and coverage. Below 70%, mark `N/A` and exclude. Compare only subjects in the same cohort and schema; break component ties by average rank and final-score ties by ascending stable subject identifier. Never pad a list or reselect metrics after seeing results.

For a product or brand comparison, default to an unranked comparison. Rank or score products or brands only when the user supplies an exact rubric before research; every component must be defined and evidenced at the product or brand layer. Owner-level financial, governance, valuation, or capital-structure inputs may appear as separately labeled context but never substitute for subject-level scoring inputs. If the requested product/brand rubric is incomplete, post-hoc, or not supportable with comparable evidence, mark the ranking unavailable and return the validated unranked comparison.

If the user requests a legal-entity ranking without a rubric, use:

- Public companies: operating evidence 20%, moat 20%, growth 15%, financial resilience 20%, governance 10%, valuation/economic attractiveness 10%, evidence quality 5%.
- Private companies: operating evidence 25%, moat 25%, growth 20%, resilience/runway 15%, governance/execution 10%, evidence quality 5%.

For a legal-entity cohort, instantiate each component before collection with one exact metric or anchor set appropriate to the declared peer cohort. Defaults are: operating evidence = average of operating-margin and free-cash-flow-margin percentiles for public firms, or a declared four-test verified-commercialization set for private firms; moat = the four tests above; growth = reported revenue CAGR over one common period; resilience = average of the lower-is-better net-debt-to-EBITDA percentile under the denominator and net-cash rules above and a higher-is-better liquidity percentile for public firms, or disclosed runway months for private firms; governance = the four tests above; valuation = one declared peer-comparable multiple.

Evidence quality is calculated from eligible inputs but does not change their eligibility or coverage. Use the sourcing contract's tier predicate for every public input: assign source strength `1.00` to verified `P1-primary` evidence and `0.50` to verified `P2-transparent-secondary` evidence that also satisfies the ranking-input corroboration rule. `C-context-only` and `X-ineligible` evidence never contributes to a component, coverage, or evidence quality. Assign `0.75` to a provenance-complete user-provided first-party document and `0.25` to a provenance-complete user-provided third-party document. The conservative `0.25` third-party bucket reflects that private evidence cannot be independently opened and verified by the coordinator; do not raise it based on reputation alone. When an input depends on multiple sources, use the weakest indispensable source rather than selecting the most favorable one. Average input strengths within each non-evidence component, then calculate their weighted average using original component weights, excluding unavailable components and the evidence-quality component; multiply by 100 and publish every input tier or user-evidence label and strength. If no non-evidence input is eligible, evidence quality is unavailable. If any default is inapplicable, declare a replacement before collection or mark it unavailable—never choose a favorable substitute afterward.

Avoid a generic score for a single-company analysis.

## Optional China A-share AI vendor mode

Use only when requested. Limit eligibility to a verified, RMB-denominated A-share security class listed on SSE, SZSE, or BSE at the cutoff; venue alone does not establish eligibility. For an entity with multiple listings or security classes, select and identify one eligible A-share instrument for market inputs, use consolidated entity financials only when their scope is declared, and count the entity once. Classify material disclosed exposure across energy, hardware, software, models, and applications. Reject theme-only classifications. Publish up to 10 core vendors per layer and up to three per requested value, high-growth, or emerging view; shorter verified lists are correct.

Core preset: business exposure 25%, moat 20%, financial resilience 20%, disclosed growth 15%, supply-chain importance 15%, evidence quality 5%. Value preset: peer-relative valuation 35%, cash generation 25%, balance-sheet resilience 20%, core score 20%. High-growth preset: comparable revenue CAGR 40%, profit/cash-flow trend 25%, AI-exposure growth 20%, core score 15%. Emerging preset: AI-exposure growth 30%, differentiated capability 30%, commercialization evidence 25%, evidence quality 15%. Apply the general coverage formula; listing recency is an eligibility fact, not a positive score.

## Output contract

Default to no more than 8,000 Unicode code points of body text in any output language, or 12,000 for the China A-share AI mode, excluding citations and evidence:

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

For the optional preset, title the relevant section `## 中国A股AI供应商排名（可选模式）`. The report is descriptive research only. `value`, `growth`, and `emerging` are screen labels, not recommendations. Do not direct investment actions, give target prices or personalized allocations, make suitability claims, or promise outcomes.

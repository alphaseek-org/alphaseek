# AI industry trend

Describe how the AI industry is moving, from evidence: what changed, by how much, over what window, and how sure the evidence is. This is a trend report, not a company ranking and not a forecast. Fetch every fact through research-and-sourcing.md and record it in the ledger.

## Scope and window

- [ ] Declare before collection: `as_of`, the observation window (default: the last 12 months, with the latest quarter in detail), the regions (default: United States and China, reported side by side), and the dimensions below that apply
- [ ] Use only information published on or before `as_of`; keep later facts for the post-hoc appendix

## Dimensions

Pick the indicators for each dimension before collecting, and keep them for the whole report.

| Dimension | Indicators | Primary sources |
| --- | --- | --- |
| Compute and chip supply | accelerator shipments and revenue, memory (HBM) supply, advanced-packaging capacity, foundry revenue, equipment orders | issuer filings and earnings releases (10-K, 10-Q, 8-K; SSE, SZSE and HKEX announcements), foundry monthly revenue reports |
| Capital spending and funding | capex of hyperscalers and leading AI companies, guidance versus reported capex, private funding rounds and valuations | issuer filings and earnings releases, SEC filings, exchange announcements; funding data from named databases is P2 |
| Power and data centres | data-centre power demand and capacity, grid interconnection, announced and energised sites | IEA, EIA, FERC, NERC, national energy administrations, utility filings |
| Models and capability | major model releases, capability on named public benchmarks, training-compute estimates, open versus closed releases | provider release notes and model cards (P1 for their own claims), benchmark organisers' published results, research datasets such as Epoch AI (P2) |
| Price and cost | price per unit of usage of leading models, cost per unit of compute | providers' public price pages with dates |
| Adoption | share of firms and households using AI, enterprise deployments, usage figures | national statistics offices and survey programmes (for example the US Census Bureau's business survey), issuer disclosures, named annual indexes (P2) |
| Policy and regulation | export controls, procurement and subsidy rules, safety and content regulation, standards | official gazettes and regulator sites (Federal Register, BIS, CAC, MIIT, State Council, EUR-Lex) |

## Rules

- [ ] For every indicator collect at least two observations inside the window, or mark it unavailable; state the unit, base period, and whether the figure is reported, adjusted, estimated, or guided
- [ ] Label each trend `rising`, `flat`, `falling`, or `unclear` with the size of the change and the periods compared. Do not call a trend from one observation
- [ ] Separate announced, funded, and deployed: guidance and plans are not spending, and orders are not shipments
- [ ] A provider's own claim about its model or product is evidence of the claim, not of independent performance; say which
- [ ] Corroborate a surprising or market-moving claim with a second independent source
- [ ] Keep facts, judgments, and scenarios apart. A scenario is labelled, carries its assumptions, and is never stated as a finding
- [ ] Report the strongest evidence against each trend you call
- [ ] Descriptive research only: do not give investment advice, target prices, or promised outcomes

## Output contract

Body text at most 10,000 Unicode code points, excluding citations and evidence.

```markdown
## AI产业趋势：<范围与窗口>

**报告截至：** <as_of，含时区>
**资料检索：** <retrieved_at UTC>
**范围与方法：** <窗口、地区、维度与指标、单位与口径>

### 执行摘要
### 算力与芯片供给
### 资本开支与融资
### 电力与数据中心
### 模型与能力
### 价格与成本
### 企业采用
### 政策与监管
### 美国与中国对比
### 趋势判断与置信度
| 维度 | 指标 | 方向 | 变化幅度与期间 | 证据强度 | 最强反证 |
### 情景与失效条件
### 方法与数据缺口
### 数据来源
- [来源](URL) — 指标/事实、观察期/发布日期
## 附录：事后回顾（不纳入截至日判断）
<仅在历史分析且确有截至日后信息时出现>
```

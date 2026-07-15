# Macroeconomic analysis

Convert economic data, policy signals, and cycle evidence into top-down context. Do not turn the report into a sector, company, or general-news roundup.

## Coverage

1. Growth and demand: GDP, PMIs, production, consumption, investment, housing, and trade.
2. Monetary and fiscal policy: rates, balance sheets, liquidity, guidance, budgets, taxation, and stimulus.
3. Financial conditions: sovereign yields, credit, lending standards, FX, liquidity, and capital flows.
4. Labor and inflation: employment, unemployment, wages, CPI, producer prices, and preferred policy measures.
5. Cross-border transmission and the economic-cycle position.
6. Base, upside, and downside scenarios over the requested horizon, defaulting to 3–12 months.
7. Descriptive market implications through discount rates, earnings conditions, sector sensitivity, and risk appetite.

Select overlays from the request rather than fixed roles. For China, emphasize NBS/PBoC data, credit, property, trade, RMB, and fiscal implementation. For the United States, emphasize BEA/BLS releases, Federal Reserve policy, Treasury markets, credit, and the dollar. For other regions, emphasize the relevant official statistical bodies, central banks, trade linkages, and FX transmission.

## Output contract

Default to no more than 5,000 Unicode code points of body text in any output language, excluding citations and evidence:

```markdown
## 宏观经济分析：<范围>

**报告截至：** <as_of，含时区>
**资料检索：** <retrieved_at UTC>
**数据版本：** <原始发布/修订数据及限制>

### 执行摘要
### 增长与需求
### 央行与财政政策
### 金融条件
### 就业与通胀
### 跨区域传导
### 周期判断与情景
- 基准：
- 上行：
- 下行：
### 市场含义（非投资建议）
### 风险、反证与观察项
### 方法、口径与数据缺口
### 数据来源
- [来源](URL) — 指标、观察期/发布日期
- 用户文档：<标签>，<页码/章节> — user-provided，未独立验证（无链接）
## 附录：事后回顾（不纳入截至日判断）
<仅在历史分析且确有截至日后信息时出现>
```

Date every time-sensitive figure. Define scenarios as conditional, state assumptions and confidence, and do not invent consensus estimates. The report is descriptive: it must not tell a reader to buy, sell, hold, avoid, time, size, weight, or allocate an investment; provide target prices, suitability claims, personalized allocations, guarantees, or imperative trading language.

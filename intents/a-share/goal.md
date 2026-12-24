---
# The final report.
reports: [a_share_pick.md, a_share_pick_evidence.md, a_share_pick_handoff.md]
sections: [### 预期总回报排名, ### 方法与数据缺口]
budget_minutes: 120
---

# Intent: a-share

The target of the run and what counts as success. It says what the run must achieve and how a result is judged; it says nothing of how to get there.

**Goal.** Identify and rank the most valuable AI-related China A-shares to own over the next 12 months. Investment value means the evidence-supported prospect of increasing the shareholder's wealth from today's entry price through share-price appreciation and cash dividends or other cash distributions. Compare total percentage returns over the same horizon, with confidence and potential losses visible.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `horizon` | 12 months | Holding period from the cutoff over which shareholder total return is assessed |
| `cutoff` | latest closed trading session, Asia/Shanghai | Point-in-time `as_of`; no later facts |
| `run` | the environment variable `ALPHASEEK_RUN` | The name of this run; its reports are in `report/a-share/<run>/` |
| `theme` | AI | Companies whose disclosed operations materially serve AI; each ranked name has evidence of that exposure. Another theme replaces it; `none` means the whole market |

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Final report | `report/a-share/<run>/a_share_pick.md` | Simplified Chinese; the ranked shortlist under `### 预期总回报排名`, the return cases and risks behind it, and the gaps under `### 方法与数据缺口`; at most 14,000 Unicode code points excluding citations and evidence |
| Evidence ledger | `a_share_pick_evidence.md` (same directory) | One row per fact, with the source; a row from a public page also has the passage it rests on and what the page says |
| Handoff | `a_share_pick_handoff.md` (same directory) | First line `status:`, then the counts that show how much evidence stands behind the report (names verified and tried, searches, pages read, evidence rows, and the rows that passed the content check), and where the evidence is kept (the paths and `as_of` of every report the final one is built on, reused ones marked) |

Write only under `report/a-share/<run>/`; other paths are not writable.

## Definition of success

**Investment value and ranking.**
- The result is a ranked research shortlist. Each row names the company and code, its evidenced AI exposure, the entry price and quote date, the holding-period end date, the estimated price-return component, cash-dividend/distribution component, total-return range, confidence, and principal downside risk.
- Returns use the last close at the cutoff as the entry-price reference. For one original share, gross total return is `(ending value of the shareholding + cash distributions received - entry price) / entry price`. Dividends are held as cash by default. Any reinvestment, transaction-cost or tax assumptions are explicit and applied consistently; investor-specific taxes are not invented.
- Bonus shares and stock splits change the share count and corresponding per-share price; they do not create an additional cash return by themselves. Corporate actions and ex-dividend price effects are reflected consistently so neither price gains nor distributions are counted twice.
- The ranking compares prospective returns at current valuations, supported by earnings and free-cash-flow prospects, valuation assumptions, catalysts within the horizon, balance-sheet strength and shareholder distributions. A quality or dividend-yield score alone does not establish the ordering. Explain why the leaders offer a stronger return case than the closest alternatives and what would reverse their order.
- Each ranked name has a numerical base-case total-return range and downside/upside scenarios, with their material assumptions and supporting facts. Price appreciation and expected cash distributions are separately justified. Probability-weighted expected returns are used only when the probabilities have a defensible basis; otherwise disclose that the comparison uses scenario ranges and judgment. Avoid false precision.
- Cash-distribution estimates distinguish already announced proposals or approvals, historical payouts and future assumptions. Their sustainability is assessed against cash flow, debt, capital needs and payout policy. A high historical yield alone is insufficient evidence of future income.
- Listed securities must be eligible at the cutoff; suspended securities and ST/*ST names are excluded. High nominal share price is not an affordability filter. Coverage and exclusions are stated, and a shortlist drawn from a limited sample does not claim to establish the best stocks across the entire eligible market.
- Every ranked name has its strongest counter-evidence, plausible loss scenario, confidence and conditions that would invalidate the return case. Evidence too weak for a comparative return claim is reported as a gap or an unranked candidate. An empty supported shortlist or a negative overall outlook is a valid finding when the evidence supports it.
- Future returns and distributions are uncertain projections, with no guaranteed profit, minimum gain or assured future price. The report is research and not personalized advice.

**The report.**
- It is a published research report in Simplified Chinese. It states findings, evidence and reasons, and does not describe how the work was done: it names no agents, internal labels, files, paths, runs or time budgets, and it uses the vocabulary of a research note (initial screen, sample, verification table, ranking) in place of working labels (stage 1, universe, pick, finalist). A method note describes the analysis, not the process.
- Every source URL is a Markdown link or an autolink (`<https://...>`), never a bare URL, and every time carries its date in the reader's time zone, Asia/Shanghai, not a raw UTC stamp.
- The ranking is the report's investment conclusion: it names each security and its one-year return case, with the supporting evidence, the risks and what would change the conclusion.

**Evidence.**
- Every observed fact is cited and is true as of the cutoff. Derived figures identify their inputs and calculation; future return and distribution estimates are clearly separated from reported facts and identify their assumptions. A source is never said to state a figure it does not contain.
- A source counts only when its content was read and checked, not when it was merely opened or listed. A search result, snippet or headline that was not opened is not a source.
- A source that fails twice is dropped for the run and listed as a gap. The report states its gaps and their effect on confidence; it never fabricates missing facts or disguises an unsupported guess as an evidenced projection.
- Market data comes from the deployment's own market-data store, never directly from an outside source. The report states which trading day the quotes are from, and says so when the store holds no snapshot of the cutoff day.

**Time.**
- The report states its start and end (in the reader's time zone, from the system clock) and its duration, and they match the clock.
- The research runtime ceiling is about 120 minutes, a stopping limit and not a target; the job is killed at 130 minutes. A part cut short is named in the report with what is missing.

## Suggestions

These are not part of the definition of success. They say what a good decision usually takes into account, so a run that leaves one out says why.

- **Industry trend.** The AI industry's trajectory at the cutoff and plausible developments over the horizon, layer by layer (power, hardware, software and platforms, models, applications), in China and in the United States, and how these could affect shareholder returns. The signals are more than sales and prices, and the earlier ones come first:
  - research papers (e.g. arXiv) that show which techniques are moving from the lab to products, and who is behind them;
  - investment: funding rounds, large capital commitments and acquisitions, in China and in the United States, and what they say about where money expects demand;
  - the news and blogs of the leading AI companies (e.g. OpenAI, Anthropic, Google): model and product releases, pricing, capacity and partnerships;
  - start-ups: what they build, who funds them and who adopts them, as early signs of a layer rising or a leader at risk.
- **Companies.** The leading companies of China and of the United States: what they disclose about demand, spending, orders and dependence, and what that means for the Chinese names that supply or compete with them.
- **Government policy.** The policy of China and of the United States that bears on the industry: regulation, export controls, subsidies and procurement, and what is announced against what is in force.
- **Macro economy.** The state of the Chinese and of the American economy as of the cutoff: growth and demand, prices, rates, money and credit, and the exchange rate, as they bear on A-share AI equities.

## Failure statuses

| Situation | Handoff status |
|---|---|
| The market data is unavailable or stale | `incomplete`; the gap is written and there is no actionable ranking |
| The evidence supports no attractive eligible candidate | `complete`; the report explains the empty shortlist or negative outlook |
| A return or distribution assumption material to the ranking has no evidential basis | `incomplete`; affected names remain unranked and the missing basis is stated |
| Something the decision rests on could not be established | `incomplete`; its effect on the confidence is stated |
| A source fails twice | `complete` if the rest holds; the gap is listed |
| Time is up with the evidence unfinished | `incomplete`; the open items are listed under `### 方法与数据缺口` and the confidence is lowered |

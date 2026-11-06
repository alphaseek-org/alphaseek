---
# The final report.
reports: [a_share_pick.md]
sections: [### 今日买入计划, ### 方法与数据缺口]
budget_minutes: 120
---

# Intent: a-share

The target of the run and what counts as success. It says what the run must achieve and how a result is judged; it says nothing of how to get there.

**Goal.** Maximize the return on the money spent on China A-shares. There is a budget of 1,000,000 CNY a day to buy stocks with, and the run decides what to buy with it: the purchase that the evidence says will earn the most over the next 12 months, within the budget and the rules of the market.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `budget` | 1,000,000 CNY | The most the plan spends on the day, in total |
| `horizon` | 12 months | The period over which the return is maximized |
| `cutoff` | latest closed trading session, Asia/Shanghai | Point-in-time `as_of`; no later facts |
| `run` | the environment variable `ALPHASEEK_RUN` | The name of this run; its reports are in `report/a-share/<run>/` |
| `theme` | AI | The part of the market the purchases come from: the companies whose disclosed operations materially serve AI. Another theme replaces it; `none` means the whole market |

## Outputs

| Output | Where | Form and limit |
|---|---|---|
| Final report | `report/a-share/<run>/a_share_pick.md` | Simplified Chinese; the buy plan under `### 今日买入计划`, the reasons and risks behind it, and the gaps under `### 方法与数据缺口`; at most 14,000 Unicode code points excluding citations and evidence |
| Evidence ledger | `a_share_pick_evidence.md` (same directory) | One row per fact, with the source; a row from a public page also has the passage it rests on and what the page says |
| Handoff | `a_share_pick_handoff.md` (same directory) | First line `status:`, then the counts that show how much evidence stands behind the report (names verified and tried, searches, pages read, evidence rows, and the rows that passed the content check), and where the evidence is kept (the paths and `as_of` of every report the final one is built on, reused ones marked) |

Write only under `report/a-share/<run>/`; other paths are not writable.

## Definition of success

**The plan.**
- It lists each purchase for the cutoff day: the company (name and code), the quantity in shares, the price used (the last close) and the amount in CNY. The amounts add up to no more than `budget`.
- Every purchase can be made. The quantity is a multiple of the exchange's board lot (100 shares; at least 200 on the STAR Market), and one lot fits the budget. A security whose lowest lot costs more than the budget is not in the plan, however well it ranks; neither is one that is suspended, under ST/*ST treatment or not listed at the cutoff.
- The choice is the one the evidence says earns the most over the `horizon`. The report says why these purchases and not the alternatives, what could make them lose money (the strongest counter-evidence found), how sure it is, and what would change the plan.
- If no purchase within the budget is supported by the evidence, the plan says to buy nothing and why. Spending the whole budget is not a goal.
- The return is an expectation, not a promise: no target price, no guarantee, and the disclaimer that the report is research and not personalized advice.

**The report.**
- It is a published research report in Simplified Chinese. It states findings, evidence and reasons, and does not describe how the work was done: it names no agents, internal labels, files, paths, runs or time budgets, and it uses the vocabulary of a research note (initial screen, sample, verification table, ranking) in place of working labels (stage 1, universe, pick, finalist). A method note describes the analysis, not the process.
- Every source URL is a Markdown link or an autolink (`<https://...>`), never a bare URL, and every time carries its date in the reader's time zone, Asia/Shanghai, not a raw UTC stamp.
- The plan is the report's recommendation of what to buy: it names each security, the quantity and the amount, with the reasons, the risks and what would change it.

**Evidence.**
- Every fact is cited and is true as of the cutoff; a figure the source does not state is not used.
- A source counts only when its content was read and checked, not when it was merely opened or listed. A search result, snippet or headline that was not opened is not a source.
- A source that fails twice is dropped for the run and listed as a gap. The report states its gaps and lowers its confidence for them; it never fills a gap with an estimate.
- Market data comes from the deployment's own market-data store, never directly from an outside source. The report states which trading day the quotes are from, and says so when the store holds no snapshot of the cutoff day.

**Time.**
- The report states its start and end (in the reader's time zone, from the system clock) and its duration, and they match the clock.
- The budget is about 120 minutes, a ceiling for stopping and not a target; the job is killed at 130 minutes. A part cut short is named in the report with what is missing.

## Suggestions

These are not part of the definition of success. They say what a good decision usually takes into account, so a run that leaves one out says why.

- **Industry trend.** How the AI industry moved over the horizon, layer by layer (power, hardware, software and platforms, models, applications), in China and in the United States, and which layers are rising, flat or falling. The signals are more than sales and prices, and the earlier ones come first:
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
| The market data is unavailable or stale | `incomplete`; the gap is written and there is no plan |
| No purchase within the budget is supported by the evidence | `complete`; the plan says to buy nothing |
| Something the decision rests on could not be established | `incomplete`; its effect on the confidence is stated |
| A source fails twice | `complete` if the rest holds; the gap is listed |
| Time is up with the evidence unfinished | `incomplete`; the open items are listed under `### 方法与数据缺口` and the confidence is lowered |

---
skills: [china-macro, usa-macro, industry-trend, usa-top-company, china-top-company, enterprise-analysis]
---

# Practice: a-share

A suggested way to reach the target of the [intent](intent.md). The steps are advice, not rules: take another way when it meets every expectation of the intent; the report states the method a reader needs to judge it, not how the run was carried out. Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

## Preconditions

- Tools, each checked in step 0:
  - [mcp](../../tools/mcp.md): a search tool (one narrow factual question per call) and a page-reading tool. The deployment's tool list (`tools.md`, named in the prompt) says which tool each is, and the notes of `mcp.md` apply to the MCP ones.
  - [stocks](../../mcps/stocks/README.md): A-share market data and the stage-1 screen from the cluster's cache (`mcp__stocks__universe`, `screen`, `financials`, `quotes`, `status`). Never call the outside market-data sources directly, from the sandbox or anywhere else: one server is their only client, so that no run can get the cluster blocked.
  - [flame](../../tools/flame.md): other data pulls and calculations in the Flame sandbox, not the local terminal, which has no Python packages. Each call has a hard 420 s ceiling and the work continues after it, so keep each call short.
- Skills (preloaded), each supplying one input and writing its own report, evidence and handoff under `/opt/data/reports/a7k/<date>/run-<time>/`:

  | Step | Skill | Report | Input it supplies |
  |---|---|---|---|
  | 1 | `china-macro` | `china_macro.md` | The state of China's economy and policy as it bears on A-share AI equities |
  | 1 | `usa-macro` | `usa_macro.md` | US rates, the dollar and growth as they bear on global liquidity and AI spending |
  | 1 | `industry-trend` | `industry_trend.md` | How each AI layer moved over the last 12 months in the US and China |
  | 1 | `usa-top-company` | `usa_top_company.md` | What leading US AI companies disclose that reads through to Chinese suppliers |
  | 2 | `china-top-company` | `china_top_company.md` | The A-share AI universe, the screen and the verified ranking |
  | 3 | `enterprise-analysis` | `enterprise_analysis.md`, one report | A profile section for each finalist |

- Sourcing and analysis come from the skills. If a tool is missing, continue without it and report the gap.

## Ledger habit

Read each page before you count it. When you open a page, write its ledger row at once: copy the passage that holds the figure, date or statement into `Excerpt` (at most 200 characters, verbatim) and put what the page says in `Says`, in your own words. If you cannot find the passage, the page is not evidence for that row: look again, open another source, or list a gap. Do not fill the counts of the intent from headlines, search snippets or pages you only skimmed. Write the rows into the report's own ledger as you go. Each report (a sub-agent's too) keeps its ledger next to it; the final ledger carries the final report's own facts and cites the others by file and ID. The counts in the handoff cover every ledger of the run.

## Time plan

About 80 minutes in all, as the intent's budget allows: 2 for step 0, 20 for step 1, 30 for step 2 (15 for the screen, 15 or more for verification), 15 for step 3, 10 for step 4 and 5 for step 5. A step ends when its output exists or its share is spent.

## Procedure

### Step 0: Start (2 minutes)

- **Input:** the inputs of the intent.
- **Do:**
  1. Run `date -u +%FT%TZ` and record it as the start; run it again just before writing the report.
  2. Resolve `cutoff`.
  3. Check each tool: call `mcp__stocks__status`; confirm the search tool and the page-reading tool of the deployment's tool list (`tools.md`) are available.
  4. For each skill, look for its handoff under `/opt/data/reports/a7k/*/run-*/` and reuse it instead of running the skill when the rule below holds. Say in the final report which reports were reused, with path and date; a reused report's evidence IDs are cited with its path.

     | Report | Reuse when |
     |---|---|
     | `industry_trend` | generated within the last 30 days, and its `as_of` is not after this run's cutoff |
     | `china_macro`, `usa_macro` | generated within the last 7 days, and its `as_of` is not after this run's cutoff |
     | `usa_top_company` | generated within the last 30 days for the same company set, and its `as_of` is not after this run's cutoff |
     | `china_top_company`, `enterprise_analysis` | same cutoff, theme and parameters only; otherwise run the skill |

     A report that is incomplete, or whose handoff lists `failed` or gaps for something this run needs, is not reused.
- **Output:** the start time, the cutoff, the tool check, and the list of reports to reuse.
- **Done when:** all four are stated.
- **If it fails:** `mcp__stocks__status` shows an empty cache or stopped fetching: note it; step 2 handles it. Another tool is missing: continue without it and report the gap.

### Step 1: Gather context (20 minutes)

Step 1 is not optional, and a quote from a company report is not a substitute for a skill: the packets feed the decision. Run the four skills in this order, each on its scope, and stop each when its packet is complete. Each skill's SKILL.md names its pages and its script (`usa-macro/scripts/fred_series.py`, `usa-top-company/scripts/sec_filings.py`, `industry-trend/scripts/arxiv_hf.py`, run in the Flame sandbox) and the official pages to open with `crawl`; use those. Deep search answers one narrow factual question; a broad question to it returns invented figures and links, and an answer without sources is not evidence.

- **Input:** the cutoff, the skills.
- **Do:**
  - 1.0 **Sub-agents.** If the tool list has a sub-agent tool, give `china-macro`, `usa-macro` and `industry-trend` to three separate sub-agents, one task each in one call, and do 1.4 yourself while they run. A sub-agent knows nothing of this conversation, so each task is self-contained: its goal names the skill to load and follow, the cutoff, the run directory, the files to write (`<stem>.md`, `<stem>_evidence.md` and `<stem>_handoff.md`, with the Ledger habit) and what to answer (the paths, the handoff status and the counts). Wait for the three answers, check each packet against 1.5, and send a sub-agent back to what is short. Without a sub-agent tool, run the skills in the order below.
  - 1.1 `china-macro`: as of the cutoff, growth and demand, prices, money and credit, and policy direction. Hand over the indicators, each with value, reference period, release date and basis, and one sentence on what it means for A-share AI equities.
  - 1.2 `usa-macro`: policy rate and its guidance, Treasury yields, the dollar, and growth, in the same form, and one sentence on what they mean for global AI spending and for A-shares.
  - 1.3 `industry-trend`: for the last 12 months, in the US and China, from papers, company news, deals and policy, one direction (`rising`, `flat`, `falling`, `unclear`) per AI layer (energy and power, hardware, software and platforms, models, applications), with the size of the change, the strongest evidence against, and the largest policy headwind (for example export controls).
  - 1.4 `usa-top-company`: for about five leading US AI companies spread across the layers, capex guidance, demand and backlog statements, and named supplier or customer dependence, from their latest filings. This is a read-through to Chinese suppliers, not a US ranking and not a US ranking.
  - 1.5 Packet gate. A packet is complete only when it meets its minimum in the intent's Research depth, with every fact opened from its source (`crawl`, or a sandbox call to the named API), dated, and passing the content check (the Ledger habit); for `usa-top-company` the latest filing is on SEC EDGAR. A packet that falls short after three attempts is `failed`: list it with the reason and what was tried. Do not start step 2 until each packet is complete or failed. If less than 12 minutes of the step have passed and a packet is short, keep working on it.
  - 1.6 Context verdict, as the intent's Scoring rule defines it.
- **Output:** the four skill reports with their evidence and handoffs, and the context verdict.
- **Done when:** each packet is complete or `failed` with a reason, and the verdict is stated (or `could not be established`, with the reason).
- **If it fails:** a skill cannot finish: mark its packet `failed` (the intent's Failure statuses).

### Step 2: Build and verify the candidates (30 minutes)

- **Input:** the cutoff, `top_x`, `list_size`, the china-top-company skill.
- **Do:**
  - 2.1 **Universe.** Call `mcp__stocks__universe` with `as_of` the cutoff date, `top_x`, and `industries` the Shenwan level-2 industry words that can serve AI: 半导体, 元件, 光学光电子, 消费电子, 其他电子, 电子化学品, 通信设备, 通信服务, 计算机设备, 软件开发, IT服务, 游戏, 电网设备, 其他电源设备, 电池, 电力, 自动化设备, 专用设备, 通用设备 (a word matches as part of a name; add a word when a layer needs it). A hand-picked list of well-known names is not a universe.
    - Check `quote_date` and `final` for the trading day of the quotes. If `mcp__stocks__status` shows the cache is empty or fetching is stopped, write the gap and stop the screen.
    - If the universe is smaller than `top_x`, the cache holds names with an industry only for the largest few hundred by market cap; say so.
  - 2.2 **Screen (stage 1).** Run the china-top-company skill and let it write `china_top_company.md`. Its market stage is `mcp__stocks__screen` with the same `as_of`, `top_x`, `industries` and `list_size`. It picks the financial vintage the intent defines, scores quality (ROE, net margin, gross margin, liability ratio), growth (net profit and revenue growth), valuation (P/E, P/B) and liquidity (traded value, turnover) as percentile averages with the fixed weights quality 40%, growth 25%, valuation 20%, liquidity 15%, ranks banks, insurers and brokers within the financials only, and ranks deterministically (ties by average rank, then by security code). It returns the top `2 x list_size` names as the shortlist and the sensitivity result (each weight moved by 5 points: the names that change places or leave the top `list_size`, and ties under one point, which are unstable). Operating cash flow to net profit and equity growth are not in the data; 2.3 checks cash flow against the filing.
  - 2.3 **Verify the shortlist (stage 2).** Walk down the whole shortlist in rank order. A name enters the final ranking only after it passes all three checks; the final list is the first `list_size` names that pass. Do not stop after the first few: stop only when `list_size` names have passed or every shortlisted name has been tried. Run the checks of several names at once (one `tool_call` with several searches, one `crawl` of up to 20 URLs), since they are independent.
    - **Driver check.** Ask deep search two separate, focused questions with the company name, code and cutoff: what drove its latest results, and what could invalidate its position. Do not merge them. Open at least one cited source with `crawl`.
    - **Filing check.** Open the company's periodic report or exchange disclosure with `crawl` (cninfo's `static.cninfo.com.cn` PDFs are fetchable) and compare at least three scored inputs with the stage-1 values of the same period. If the filing is for another period (a half-year report against a Q3 vintage), get the matching report.
    - **Exposure check.** Find the company's own disclosure of its AI layer and open it with `crawl`.
    - Write a name that fails a check under `### 未入榜` and move on.
- **Output:** `china_top_company.md` with the verified ranking, the `### 核验表` rows (name, input, stage-1 value, filed value, difference, source URL) and the `### 未入榜` list.
- **Done when:** `list_size` names passed or every shortlisted name was tried, and each failure is recorded.
- **If it fails:** the screen cannot run (empty or stale cache): write the gap and do not rank; if fewer than three names pass, go to step 4 with the statement that no ranking can be supported.

### Step 3: Profile the finalists (15 minutes)

- **Input:** the verified ranking, `finalists`.
- **Do:**
  1. Take the first `finalists` names of the verified ranking. If fewer than three names passed verification, stop here (the intent's Scoring rule).
  2. Run the enterprise-analysis skill once with the finalists as its subject, so the report has one profile section for each, headed by the company's name and code; each section covers business model and revenue drivers, products, customers and regions, market position and moat, financials and unit economics, management, governance and capital allocation, supply chain and key dependencies, catalysts, scenarios and risks. Build on the evidence already collected; do not repeat it.
  3. Add valuation context: each finalist's P/E and P/B against its AI-layer peers in the universe (from `mcp__stocks__universe`), and against its own history if the data is available (`mcp__stocks__quotes` at earlier dates holds only the days the cache has). State the basis and period.
  4. Spend about three minutes per name. A profile that is thin because evidence is missing says so; it is not padded.
- **Output:** the `enterprise_analysis` report with a profile section for each finalist (and its evidence and handoff), and the valuation context.
- **Done when:** each finalist has a section meeting the step-3 minimum under Research depth, or the shortfall is listed, and the handoff names the finalists covered.

### Step 4: Decide (10 minutes)

- **Input:** the finalists' profiles, the screen's components, the context verdict.
- **Do:**
  1. Score each finalist with the intent's Scoring rule, taking the quality, growth and valuation components from the step-2 screen (`mcp__stocks__screen` returns the valuation component for every shortlisted name; do not rank P/E and P/B among the finalists alone: with a few names that can give every one of them the same average).
  2. Rank, name the runner-ups and the close call as the rule says, with every finalist's component scores.
  3. Run the counter-evidence searches for the top-ranked name and the runner-up (the intent's Research depth).
  4. Write the conditions that would change the top-ranked name, and the confidence, as the rule says.
- **Output:** the scoring table, the top-ranked name, the runner-ups, the conditions and the confidence.
- **Done when:** every finalist has every component, and the top-ranked name follows the rule.

### Step 5: Check completion and write the report (5 minutes)

- **Input:** everything above.
- **Do:**
  1. Run `date -u +%FT%TZ` and check each item below. If an item is incomplete and less than 50 minutes have passed, go back and finish it; do not stop early with budget left. If time is up, write the report anyway with the open items under `### 方法与数据缺口` and the confidence lowered.
     - All four step-1 packets are complete, or failed with a stated reason, and each skill's report, evidence and handoff files exist (written this run or reused under the rule in step 0).
     - `china_top_company` and `enterprise_analysis` exist, and `enterprise_analysis` has a profile section for each finalist.
     - The universe is the `top_x` names from `mcp__stocks__universe`, or a stated, explained shortfall.
     - Every name in the final ranking passed all three stage-2 checks, and each finalist has at least three filing rows in the verification table with a recomputed difference.
     - Each finalist has a profile and the scoring table has every component for every finalist.
     - Every minimum under Research depth is met by items that pass the content check, or the shortfall is listed under `### 方法与数据缺口` with the reason.
     - The report's start, end and duration match the two `date -u` readings.
  2. Write `a_share_pick.md`, `a_share_pick_evidence.md` and `a_share_pick_handoff.md` to `/opt/data/reports/a7k/<date>/run-<time>/`, the report in the template of the intent.
  3. Write the handoff as the intent's Outputs define it, with `checked_rows` counted from the ledger: the rows that have an excerpt containing their figure or statement and a `Says`.
- **Output:** the three files.
- **Done when:** all three exist, the required headings are in the report, and the handoff's first line is the status.
- **If it fails:** a file cannot be written: put its content in the reply and say so.

## Failure handling

| Situation | Action |
|---|---|
| A step-1 skill cannot finish | Mark its packet `failed` with the reason |
| The stocks cache is empty or fetching is stopped | Write the gap; do not build the universe from another source |
| The cache has no snapshot of the cutoff day | Say so and label the screen with the day used |
| Fewer than three names pass verification | Publish the ranking with "no ranking can be supported" |
| A source fails twice | Drop it for this run, list it as a gap, use the next source; per-company filings come through `crawl` |
| Time is up with a minimum unmet | Write the report with the open items and lower confidence |

The status each situation leaves is in the intent's Failure statuses.

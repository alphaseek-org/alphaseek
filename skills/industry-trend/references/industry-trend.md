# AI industry trend

Describe how the AI industry is moving, from four streams of evidence read over the last 12 months: research papers, what the major AI companies say and ship, money moving into and between companies, and government policy. This is a trend report, not a company ranking and not a forecast. Fetch every fact through research-and-sourcing.md and record it in the ledger.

## Scope and window

- [ ] Declare before collection: `as_of`, the window (default: the 12 months before `as_of`, split into four quarters), the regions (default: United States and China, side by side; add the EU when a policy item needs it), and the layers the report speaks to (energy and power, hardware, software and platforms, models, applications)
- [ ] Use only information published on or before `as_of`; keep later facts for the post-hoc appendix
- [ ] Work the streams in the order below. Each stream ends in a short list of dated findings; the trend is called only afterwards, in Synthesis

## Where to read it

Read pages with `mcp__crawler__crawl` and the two numeric sources with the skill's script (SKILL.md, Scripts). These were fetched from the cluster in testing; a page that fails is a gap to report, and OpenAI's newsroom (`openai.com/news`) refuses the crawler, so use another source for its releases.

A release, deal or policy measure counts toward a stream's minimum, toward `checked_rows` and toward a `complete` handoff only when its page was opened and its excerpt holds the date and the amount or statement the row records. A row supported only by a search snippet, a headline, an index page or a page that returned an error is `candidate`: discuss it as low-confidence context, list it as a gap, and count it in no minimum. State the counts of verified rows and of candidate rows separately in the handoff.

| Stream | Source |
| --- | --- |
| Papers | the script: arXiv monthly counts and Hugging Face top papers |
| Companies | Anthropic `https://www.anthropic.com/news`; Google DeepMind `https://deepmind.google/discover/blog/`; Meta `https://ai.meta.com/blog/`; NVIDIA `https://blogs.nvidia.com/`; Qwen `https://qwenlm.github.io/blog/`; DeepSeek `https://api-docs.deepseek.com/news/`; each company's own newsroom or release notes for the others |
| Deals | company press releases and filings first; Crunchbase News `https://news.crunchbase.com/` and TechCrunch's AI section `https://techcrunch.com/category/artificial-intelligence/` to find deals and `crawl` the company's own announcement to confirm them; HKEX `https://www.hkexnews.hk/` for Hong Kong listings |
| Policy | United States: the Federal Register API, for example `https://www.federalregister.gov/api/v1/documents.json?conditions[term]=artificial+intelligence&conditions[publication_date][gte]=YYYY-MM-DD&per_page=20&order=newest`, and `https://www.bis.gov/` for export controls; China: `https://www.cac.gov.cn/`; EU: `https://digital-strategy.ec.europa.eu/en/policies/european-approach-artificial-intelligence` |

## Stream 1: research papers

What researchers are working on, and what is getting more of it. Source: arXiv.

- [ ] Volume: for each month in the window and for the categories `cs.AI`, `cs.CL`, `cs.LG`, `cs.CV`, `cs.RO`, read the submission count with the skill's script (`counts`, one category per call; it uses the arXiv API at no more than one request every 3 seconds), and keep the numbers in a table
- [ ] Themes: sample titles and abstracts for each quarter (arXiv API, `sortBy=submittedDate`, 100 per category per quarter, and the script's `papers` for the most upvoted papers of each month). Group them into themes yourself (for example reasoning, agents, multimodal, efficient training and inference, post-training and reinforcement learning, robotics and embodied AI, safety). Count the sampled papers per theme per quarter
- [ ] For the five themes that changed most, read the abstracts of the two most upvoted papers and say in one line what became possible or cheaper
- [ ] Say what a count can and cannot show: arXiv counts submissions, not quality or adoption; a rising theme is attention, not yet product
- [ ] Chinese work: include the same themes from Chinese labs' own technical reports (see Stream 2 sources) because many are published on arXiv under company authors

Finding form: theme, quarters compared, change in count or share, two named papers with arXiv IDs and dates, and what it implies for which layer.

## Stream 2: major companies' news and blogs

What the companies that set the pace announce and ship. Source: their own newsrooms, engineering and research blogs, model cards and release notes; a reputable outlet only to find them or to corroborate a claim.

- [ ] United States: OpenAI, Anthropic, Google (DeepMind and Google Cloud), Microsoft, Meta, NVIDIA, Amazon, xAI, plus Mistral for Europe
- [ ] China: DeepSeek, Alibaba (Qwen), ByteDance (Seed, Doubao), Tencent (Hunyuan), Baidu (ERNIE), Moonshot (Kimi), Zhipu, MiniMax
- [ ] For each company read its blog or release-notes index for the window and list, by quarter: model releases and versions, product and platform launches, price changes, compute and data-centre announcements, partnerships, and outages or retreats. One line each with date and URL
- [ ] Tag every item with the layer it touches and with `claim` (the company's own statement) or `independent` (a benchmark organiser, a regulator, a filing)
- [ ] Count per quarter the releases per layer, and note the direction of price per unit of usage where the company publishes a price page with a date
- [ ] A capability or performance claim is evidence of the claim. Corroborate any surprising or market-moving one with a second independent source before it enters a finding

Finding form: what changed, which companies, which quarter, the layer, and whether it is a claim or independent.

## Stream 3: acquisitions, investment and startups

Where the money went. Source: company press releases and filings first (SEC 8-K and S-1, exchange announcements, HKEX and STAR Market prospectuses); funding databases and news outlets (for example Crunchbase News, company-reported rounds, reputable financial press) as P2 for amounts the company did not publish.

- [ ] Collect every AI deal in the window that you can find with a named counterparty and an amount, in four groups: acquisitions and acqui-hires, funding rounds above US$100 million (or RMB 700 million), new AI listings and IPO filings, and large compute or data-centre commitments
- [ ] For each, record date, parties, amount and currency, stage (`announced`, `signed`, `closed`; a round is `reported` or `confirmed`), layer, and the source
- [ ] Total by quarter and by layer, in one currency at the stated rate; report the number of deals as well as the amount, because one very large deal can hide a falling count
- [ ] Startups: list the new companies and the fastest-growing ones in the window (first large round, valuation step-ups) and say what they build; note which layer is getting new entrants and which is consolidating
- [ ] Acquisitions: say what the buyer gets (talent, models, chips, distribution, data) and whether regulators have acted
- [ ] Do not treat an announced figure as spent, or a valuation as money raised

Finding form: layer, quarters compared, deal count and amount, the three largest deals with sources, and what the pattern says (for example money moving from models to inference hardware).

## Stream 4: government policy on AI

What governments allow, require, fund and restrict. Source: official gazettes and regulator sites only: Federal Register, White House, BIS, NIST, Congress.gov for the United States; CAC, MIIT, NDRC, State Council and the Ministry of Commerce for China; EUR-Lex and the European Commission for the EU. Add the UK, Japan, Korea, India or the Gulf states only when they changed the picture.

- [ ] For each country list the AI measures published in the window: laws, regulations, executive orders, plans and guidance, subsidies and funds, procurement rules, standards, and export or import controls. One line each with date, the issuing body, the instrument, what it requires or funds, its effective date, and the URL
- [ ] State the status of each: `draft`, `adopted`, `in force` or `enforced`; a proposal is not a rule and a rule is not yet enforcement
- [ ] Classify each as `supports` (funding, procurement, permits, standards), `restricts` (controls, licensing, content or safety obligations) or `mixed`, and name the layer it falls on (for example export controls fall on hardware, energy permits on energy and power, content rules on applications)
- [ ] Compare the two countries side by side: where each is pushing and where each is holding back, and any measure that targets the other country
- [ ] Note policy that was due and did not arrive, if an official source says it was delayed

Finding form: country, instrument and status, layer, supports or restricts, and the date it takes effect.

## Concepts and practices over time

The four streams are read together as a history, not a snapshot: how each concept moved from an idea to a practice during the window.

- [ ] List the 6 to 10 concepts or practices that mattered (for example chain-of-thought reasoning models, agents and tool use, mixture-of-experts and efficient inference, small and on-device models, open-weight releases, AI coding assistants, robotics foundation models, test-time compute, data-centre power build-out)
- [ ] For each, record the date and evidence ID of every stage it reached, or `not reached`: `idea` (first papers in the window), `demo` (a company release or model card shows it), `product` (a priced product, API or deployment uses it), `capital` (deals or capacity commitments follow it), `policy` (a measure names or targets it)
- [ ] Mark each concept `emerging`, `accelerating`, `mature`, `fading` or `stalled` by comparing its quarters (paper share, release count, deal count), and say which stage is the bottleneck
- [ ] Note the links between concepts that the evidence supports (for example reasoning models raised inference demand, which raised power and chip orders). Draw a link only if a source states it or two dated items show the order; otherwise leave it out

## Diagrams

Draw the last 12 months as diagrams in the report, as fenced `mermaid` blocks, each built only from ledger data and followed by the table it was drawn from, so it still reads if it is not rendered. Label every axis with the unit and the quarters, and cite evidence IDs in the caption.

- [ ] **Timeline** (`timeline`): the quarters of the window across, and under each the dated events that mattered, grouped by stream (a paper theme that surged, a model or product release, a large deal, a policy measure)
- [ ] **Concept lifecycle** (`gantt` or a table of stages): one row per concept from the section above, with the quarter each stage was reached
- [ ] **Theme share** (`xychart-beta`, lines): share of sampled papers per theme per quarter, for the five themes that changed most
- [ ] **Capital by layer** (`xychart-beta`, bars): deal count or amount per quarter per layer
- [ ] **Concept map** (`flowchart LR`): concepts as nodes, supported links as arrows, nodes grouped by layer, each arrow carrying the evidence ID of the sources that justify it
- [ ] Do not draw a point you have no number for; leave the gap and name it in the data gaps

## Synthesis

- [ ] Put the findings of the four streams in one table per layer: the layers down the side, the streams across, each cell a one-line finding with its evidence ID, or `none found`
- [ ] Call a direction (`rising`, `flat`, `falling`, `unclear`) for a layer only when at least two streams point the same way and none of the evidence outweighs them. When only one stream speaks, or the streams disagree, call it `unclear` and say which streams disagree
- [ ] State for each layer the size of the change with the periods compared (for example deals 14 to 23 per quarter, papers on the theme 4% to 9% of the sample) and the strongest evidence against the call
- [ ] Separate facts, judgments and scenarios. A scenario is labelled, carries its assumptions and failure conditions, and is never stated as a finding
- [ ] Report the largest policy headwind and the largest policy tailwind per country
- [ ] Say what is missing: companies whose pages could not be read, deals reported but not confirmed, themes the sample could not cover
- [ ] Descriptive research only: do not give investment advice, target prices, or promised outcomes

## Output contract

Body text at most 10,000 Unicode code points, excluding citations and evidence.

```markdown
## AI产业趋势：<范围与窗口>

**报告截至：** <as_of，含时区>
**资料检索：** <retrieved_at UTC>
**范围与方法：** <窗口、地区、四类证据、抽样与口径>

### 执行摘要
### 研究论文（arXiv）
### 主要公司动态
### 并购、投资与初创企业
### 各国政策
### 美国与中国对比
### 过去12个月的时间线
```mermaid
<timeline>
```
### 概念与实践的演进
| 概念/实践 | 想法 | 演示 | 产品 | 资本 | 政策 | 状态 | 瓶颈 |
```mermaid
<概念生命周期、主题占比、资本分层、概念关系图>
```
### 趋势判断与置信度
| 层 | 论文 | 公司动态 | 资本 | 政策 | 方向 | 变化幅度与期间 | 最强反证 |
### 情景与失效条件
### 方法与数据缺口
### 数据来源
- [来源](URL) — 事实、发布日期
## 附录：事后回顾（不纳入截至日判断）
<仅在历史分析且确有截至日后信息时出现>
```

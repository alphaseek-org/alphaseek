# Intents

An intent is a named research goal of AlphaSeek, an investment research platform built on [Flame](https://xflops.io), with fixed parameters, scope, and output. Each lives in `intents/<name>/`:

- `intent.md`: the **target**. Parameters, outputs, testable expectations (minimums, time ceiling, what the report may and must not state), the decision rule and the definitions that say what a correct result is. It names no tool, no skill and no step.
- `practice.md`: the **suggested way**. The skills it runs on (`skills: [china-top-company]` in its front matter), the capabilities and tools it uses (from [`tools/`](../tools/README.md)), the steps with their time plan, and what to do when something fails. It is advice: the agent may take another way when every expectation of the intent still holds, and the report states only the method a reader needs, not how the run was carried out.

Intents run on top of the standalone skills in [`skills/`](../skills): the practice tells the agent which skills to call for sourcing and analysis. The skills do not know about intents and never link into this directory. Hermes deployments run an intent by name: `run-intent <name>` preloads the skills the practice declares and tells the agent to read both files; the runner checks only the target (`reports`, `sections` and `budget_minutes` in the intent's front matter). Add an intent by copying [`_template/`](_template).

| Intent | Goal |
|---|---|
| [a-share](a-share/intent.md) | Rank the China A-share AI stocks by a fixed composite score: macro, industry and US read-through context, a verified screen, finalist profiles, then a scoring and the analysis report |
| [eval](eval/intent.md) | Evaluate the latest a-share run: findings ranked by impact with their likely cause, and the health of the search model; run by the Argo workflow after a-share |
| [improve](improve/intent.md) | Turn the problems of the latest a-share run into reviewable proposals for the skills, tool descriptions and scripts it used; nothing is applied by the run |

# Intents

An intent is a named research goal of AlphaSeek, an investment research platform built on [Flame](https://xflops.io), with fixed parameters, scope, and output. Each lives in `intents/<name>/`:

- `intent.md` — front matter naming the skills it runs on (`skills: [china-top-company]`), then parameters, tools used (by name, from [`tools/`](../tools/README.md)), universe, ranking method, output

Intents run on top of the standalone skills in [`skills/`](../skills): they tell the agent what to research and call the skills they name for sourcing and analysis. The skills do not know about intents and never link into this directory. Hermes deployments run an intent by name: `run-intent <name>` reads `intents/<name>/intent.md` and preloads the skills it declares. Add an intent by copying [`_template/intent.md`](_template/intent.md).

| Intent | Goal |
|---|---|
| [a-share](a-share/intent.md) | Find the most valuable China A-share AI stock to buy: macro, industry and US read-through context, a verified screen, finalist profiles, then a decision and the report |
| [eval](eval/intent.md) | Evaluate the latest a-share run: findings ranked by impact with their likely cause, and the health of the search model; run by the Argo workflow after a-share |

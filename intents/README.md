# Intents

An intent is a named research goal with fixed parameters, scope, and output. Each lives in `intents/<name>/`:

- `intent.md` — parameters, tools used (by name, from [`tools/`](../tools/README.md)), universe, ranking method, output

Intents run on top of the standalone `a7k` skill: they tell the agent what to research and call the skill for sourcing and analysis. The skill does not know about intents and never links into this directory. Hermes deployments run an intent by name: `run-intent <name>` reads `intents/<name>/intent.md`. Add an intent by copying [`_template/intent.md`](_template/intent.md).

| Intent | Goal |
|---|---|
| [a-share](a-share/intent.md) | Find and rank the strongest China A-share stocks |

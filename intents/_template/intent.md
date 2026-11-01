---
skills: [enterprise-analysis]  # the skills this intent runs on, from skills/; the runner preloads them
---

# Intent: <name>

One sentence on the research goal. Runs on the skills named above (here enterprise-analysis, which supplies sourcing, evidence rules, and the report template); this file adds only the scope below.

## Tools

List the tools from [`tools/`](../../tools/README.md) this intent uses, or delete this section.

## Parameters

| Parameter | Default | Notes |
|---|---|---|
| `cutoff` | latest closed period | Point-in-time `as_of`; no later facts |

## Scope

- [ ] What is in and out of the universe

## Method

- [ ] How candidates are screened, scored, and ranked, with stated weights and tie-break

## Output

Name the report section and its required fields. Keep results descriptive and non-advisory unless the intent exists to make a recommendation; then say exactly what the report may and may not state.

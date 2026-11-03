---
# Completion rules the runner checks (optional): files and headings that must exist, and the time budget.
reports: [<stem>.md]
sections: [## <heading>]
budget_minutes: 60
---

# Intent: <name>

The target. The way to reach it is the [practice](practice.md), a suggestion.

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

**Goal.** One sentence on the research goal.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `cutoff` | latest closed period | Point-in-time `as_of`; no later facts |

## Outputs

| Output | Where | Form |
|---|---|---|
| The report | `/opt/data/reports/a7k/<date>/run-<time>/<stem>.md` | Sections, language, length limit |

## Expectations

- The time budget, the minimums, the files and headings that must exist, and what the report may and must not state (descriptive and non-advisory unless the intent exists to make a recommendation; then say exactly what it may and may not state)

## Failure statuses

| Situation | Handoff status |
|---|---|
| A required input is unavailable | `incomplete`, and the gap is written |

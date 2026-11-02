---
skills: [enterprise-analysis]  # the skills this intent runs on, from skills/; the runner preloads them
---

# Intent: <name>: runbook

Follows [`docs/runbook-style.md`](../../docs/runbook-style.md): every step states its input, what to do, its output and when it is done.

**Goal.** One sentence on the research goal.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `cutoff` | latest closed period | Point-in-time `as_of`; no later facts |

## Preconditions

- The tools from [`tools/`](../../tools/README.md) this step needs, and how to check each is available

## Outputs

| Output | Where | Form |
|---|---|---|
| The report | `/opt/data/reports/a7k/<date>/run-<time>/<stem>.md` | Sections, language, length limit |

## Expectations

- The time budget, the minimums, the files and headings that must exist, and what the report may and must not state (descriptive and non-advisory unless the intent exists to make a recommendation; then say exactly what it may and may not state)

## Procedure

### Step 1: <verb phrase> (<minutes>)

- **Input:** what this step reads
- **Do:** the actions, in order
- **Output:** the file or field it leaves
- **Done when:** the check that proves it worked
- **If it fails:** the standard response

## Failure handling

| Situation | Action | Status |
|---|---|---|
| A required tool is unavailable | Write the gap into the handoff and continue without it | `incomplete` |

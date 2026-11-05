---
skills: [a-skill]  # the skills this practice runs on, from skills/ or this intent's skills/; the runner preloads them
---

# Practice: <name>

A suggested way to reach the target of the [intent](intent.md); advice, not rules. Follows [`docs/runbook-style.md`](../../docs/runbook-style.md).

## Preconditions

- The tools from [`tools/`](../../tools/README.md) these steps need, and how to check each is available

## Procedure

### Step 1: <verb phrase> (<minutes>)

- **Input:** what this step reads
- **Do:** the actions, in order
- **Output:** the file or field it leaves
- **Done when:** the check that proves it worked
- **If it fails:** the standard response

## Failure handling

| Situation | Action |
|---|---|
| A required tool is unavailable | Write the gap into the handoff and continue without it |

The status each situation leaves is in the intent's Failure statuses.

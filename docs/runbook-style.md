# Runbook style for skills and intents

Skills and intents are instructions an agent follows without being able to ask a question. Write them as **runbooks**: a person or an agent who has never seen the task should know what goes in, what to do in what order, what comes out, and how to tell it worked, without guessing.

## Rules

1. **Say the same four things for every step:** the **input** it needs, what to **do**, the **output** it leaves, and **done when** (the check that proves it worked). Add **if it fails** when there is a standard response.
2. **Number the steps and keep them in the order they are done.** A step is one action with one output. A paragraph that says "also remember to..." belongs in a step or in Expectations.
3. **Use imperative sentences.** "Run X." "Write Y to Z." "Stop and write `status: failed`." Not "X should be run" or "it is recommended".
4. **Use must, must not and may, and nothing softer.** A number beats an adjective: "at least 8 indicators", "within 5 minutes", "more than 10%".
5. **Name the thing exactly:** the tool (`mcp__stocks__screen`), the file (`/opt/data/reports/a7k/<date>/run-<time>/eval.md`), the field, the unit, the time zone. Put commands and paths in code blocks. Use `<angle brackets>` for values that change.
6. **Inputs and outputs are tables,** not prose, so a reader can check each one: name, required or not, default or example, what it means.
7. **Expectations are testable:** the minimums, the time budget, the files that must exist, the headings that must appear, the values a field may take. Each is something a reviewer or a script can check.
8. **Say what to do when it goes wrong,** in a table: situation, action, resulting `status`. A run that cannot finish must say so (`status: incomplete` or `failed`) and list what is missing; it must not look complete.
9. **Keep reasoning out of the steps.** One line of why is fine; the long reasoning goes in a reference or a design document and the step links to it.
10. **Do not repeat yourself.** A rule lives in one place; other places link to it.

## Skill (`skills/<name>/SKILL.md`)

Keep the front matter. The body, in this order:

```markdown
# <Name>: runbook

**Purpose.** One sentence: what this skill produces, and for which kind of request.

## Inputs
| Input | Required | Default or example | Meaning |
|---|---|---|---|

## Preconditions
- Tools and access the run needs, and what to do if one is missing (see Failure handling)
- References to open first, and why

## Outputs
| Output | Where | Form and limit |
|---|---|---|

## Expectations
- The minimums, limits and checks the result must meet (each testable)

## Procedure
### Step 1: <verb phrase>
- **Input:** ...
- **Do:** ...
- **Output:** ...
- **Done when:** ...
- **If it fails:** ...

(more steps)

## Failure handling
| Situation | Action | Status |
|---|---|---|

## Limits
- What the skill does not do and what the host must provide
```

Reference files (`references/*.md`) stay as the detailed rules for one topic; a step names the reference it needs and the section.

## Intent (`intents/<name>/intent.md` and `practice.md`)

An intent is two files. The **intent** is the target: what the run must achieve and how a result is judged. The **practice** is the suggestion: the steps, skills and tools that usually get there. The intent names no tool, no skill and no step; the practice may name them and is advice, so the agent may take another way when every expectation of the intent holds and the report states only the method a reader needs, not how the run was carried out.

`intent.md` keeps the front matter the runner checks (`reports`, `sections`, `budget_minutes`). The body, in this order:

```markdown
# Intent: <name>

**Goal.** One sentence.

## Inputs
| Input | Default | Meaning |
|---|---|---|

## Outputs
| Output | Where | Form |
|---|---|---|

## Expectations
- The time ceiling, the minimums, the files and headings that must exist, what the report may and must not state

## Decision rule / Definitions (when the result needs them)

## Failure statuses
| Situation | Handoff status |
|---|---|
```

`practice.md` keeps the front matter `skills: [...]`. The body, in this order:

```markdown
# Practice: <name>

## Preconditions
- The capabilities and tools the steps need, and how to check each is there

## Procedure
### Step 1: <verb phrase>   (time budget)
- **Input / Do / Output / Done when / If it fails**

## Failure handling
| Situation | Action |
|---|---|
```

An intent's phases are its steps; sub-steps are numbered `1.1`, `1.2`.

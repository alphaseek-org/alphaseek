# Runbook style for skills and practices

Skills and practices are instructions an agent follows without being able to ask a question. Write them as **runbooks**: a person or an agent who has never seen the task should know what goes in, what to do in what order, what comes out, and how to tell it worked, without guessing.

## Rules

1. **Say the same four things for every step:** the **input** it needs, what to **do**, the **output** it leaves, and **done when** (the check that proves it worked). Add **if it fails** when there is a standard response.
2. **Number the steps and keep them in the order they are done.** A step is one action with one output. A paragraph that says "also remember to..." belongs in a step or in Expectations.
3. **Use imperative sentences.** "Run X." "Write Y to Z." "Stop and write `status: failed`." Not "X should be run" or "it is recommended".
4. **Use must, must not and may, and nothing softer.** A number beats an adjective: "at least 8 indicators", "within 5 minutes", "more than 10%".
5. **Name the thing exactly:** the tool (`mcp__stocks__screen`), the file (`report/<intent>/<run>/eval.md`), the field, the unit, the time zone. Put commands and paths in code blocks. Use `<angle brackets>` for values that change.
6. **Inputs and outputs are tables,** not prose, so a reader can check each one: name, required or not, default or example, what it means.
7. **Expectations are testable:** the minimums, the time budget, the files that must exist, the headings that must appear, the values a field may take. Each is something a reviewer or a script can check.
8. **Say what to do when it goes wrong,** in a table: situation, action, resulting `status`. A run that cannot finish must say so (`status: incomplete` or `failed`) and list what is missing; it must not look complete.
9. **Keep reasoning out of the steps.** One line of why is fine; the long reasoning goes in a reference or a design document and the step links to it.
10. **Do not repeat yourself.** A rule lives in one place; other places link to it.

## Skill (`SKILL.md`, in `intents/<name>/skills/<skill>/`)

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

## Intent and practice (`intent.md` and `practice.md`, in `intents/<name>/` or `a7k/<step>/`)

An intent requires `intent.md` and may have `practice.md`; only the practice is a runbook. The assessment steps in `a7k/` each keep a practice, their detailed rules under `references/`, and any executable helpers under `scripts/`. Evaluation and improvement use those files directly rather than loading standalone skills.

The **intent** is the target: the final target of the run and what counts as success. It is not a runbook: it has no phases, no steps and no procedure, and it is not written in the step form above. It does not know of any skill or tool, and it says nothing of how to get there. Every line of it is a target or a mark of success a reviewer or a script can check (rule 7), and the rules on testable wording, numbers and naming (rules 4, 5, 6 and 7) apply to it.

The **practice** is the runbook: the steps, skills and tools that usually get there, in the form of this document. It is advice, so the agent may take another way when every mark of success in the intent holds, and the report states only the method a reader needs, not how the run was carried out. It names the skills and the tools; the detailed rules of a topic go in `references/` beside it, and a step names the reference it needs.

`intent.md` keeps the front matter the runner checks (`reports`, `sections`, `budget_minutes`). Its body is the system prompt of the run: the runner passes it as it is, and `practice.md` as the prompt, and writes no prompt of its own, so everything the agent must know about the target, including how the report reads, is in the intent. The body, in this order:

```markdown
# Intent: <name>

The target of the run and what counts as success.

**Goal.** One sentence.

## Inputs
| Input | Default | Meaning |
|---|---|---|

## Outputs
| Output | Where | Form |
|---|---|---|

## Definition of success
- The time ceiling, what the result must be, the files and headings that must exist, what the report may and must not state

## Failure statuses
| Situation | Handoff status |
|---|---|
```

`practice.md` may keep the front matter `skills: [...]` for the intent-local skills (`skills/` beside it); omit it or use `skills: []` when the practice is self-contained. It may also list `reports: [...]`, the reports its steps produce besides the final one: the runner resumes the session until they exist. The body, in the same order as a skill's:

```markdown
# Practice: <name>

## Preconditions
- The capabilities and tools the steps need, how to check each is there, and the references to open first

## Procedure
### Step 1: <verb phrase>   (time budget)
- **Input / Do / Output / Done when / If it fails**

## Failure handling
| Situation | Action |
|---|---|
```

A practice's phases are its steps; sub-steps are numbered `1.1`, `1.2`.

A self-contained step may declare `completion_check: scripts/check_proposals.py` in its practice front matter. The path is relative to the step directory. The shared runner invokes the Python check with `--run <subject run>` and `--intent-dir <subject intent>`, resumes after a failed check, and returns failure if checked work remains incomplete after its resume/time limit. The practice must explain how to inspect the check's diagnostics and repair its artifacts. The improvement workflow applies proposals only after improvement succeeds.

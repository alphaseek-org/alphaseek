# Improving from a run

Turn the problems of one finished run into proposals a person can review and merge. The run changes nothing itself.

## Which problems to act on

- [ ] **Repeats.** The same failure at least twice in the run (the same source refused, the same step redone, the same parser fixed by hand), or once in this run and again in any earlier run of the intent (its `notes.md`, handoffs, `eval.md` and `improve.md` in `report/<intent>/`): read the earlier runs, oldest to newest, before you list problems. A finding an earlier improve step already proposed a fix for and that came back is a fix that did not work: say so and change the fix, do not repeat it. Work that the runs did by hand in two or more runs (the same lookup, parse, calculation or check) is a candidate for a skill or a script of the intent: propose it as in "Generating what is missing", and extend an existing skill before adding another
- [ ] **Fixable inside the intent.** The fix is in `intents/<intent>/`: its practice, a reference, a skill or a script of the intent. A problem in the system, such as a step, the runner, the evaluation, a shared skill or a tool description, is not fixed by a proposal: report it as a finding for the development of AlphaSeek and write none. A data source that was down, a rate limit or a model that ignored a clear instruction is not fixed by a proposal: report it as a finding and write none
- [ ] **Silent, wrong or ignored.** Say which: the skill does not cover the case, says the wrong thing, or says the right thing and the run did not follow it. Only the first two are fixed by editing; for the third, say so in the note
- [ ] **Suggestions not followed.** The intent's Suggestions section (what a good decision usually takes into account) is a part of the target. For each suggestion, find where the run's reports cover it, with a source read; a suggestion the run did not cover, or covered in a line with no evidence, is a problem even when the evaluation did not list it, and its fix is the practice, a reference or a skill that makes the run cover it. Propose these together with the failures: do not let the failures crowd them out
- [ ] **Serial execution.** The evaluation's Execution check found independent work (candidates, sources, data pulls) done one after another in the main session, or the run does not say how it ran. The fix is the practice, a reference or a skill that tells the run to split that work into sub-agents and Flame sandbox tasks run in parallel (and to note which ran how), not a longer time budget
- [ ] **Worth the change.** A proposal that would save time or lift a count the intent measures; not a rewording

- [ ] **Something is missing.** The intent has no practice; or the run needed a reusable method that does not exist yet; or it did by hand, more than once, work a skill of its own would do the same way each time: generate it as "Generating what is missing" below says, on any run and not only the first. Look at the skills that exist first and extend one before adding another. This is always worth the change

## Proposals

- [ ] **One per problem**, with: the problem and its run file, the cause, the file to change, the change, and the check that shows it worked
- [ ] **A change to a skill of the intent** is the whole changed skill file, at its own path (`proposals/intents/<intent>/skills/<name>/SKILL.md`), with the smallest edit. Do not create a skill that duplicates an existing one; extend it
- [ ] **A script** is written to `proposals/` in the run's directory and run in the sandbox on the run's own inputs before it is proposed; the note gives the command and what it printed. A script that cannot be tested is marked untested
- [ ] **A change to a file of the intent** (its practice, a reference, a skill, a script) is the **whole changed file**, written at its own path under `proposals/intents/<intent>/` in the run's directory: the apply step copies it. Do not type a patch by hand: hunks without real line numbers do not apply, and one bad patch costs the proposal. A new file is written the same way. If you also give a patch, make it with `diff -u` or `git diff` from the real files and check it with `git apply --check` first
- [ ] Read the intent's own file before you write its changed copy, and keep everything you do not mean to change as it is
- [ ] A skill states what to do, not which tool does it: tool advice belongs in the tool's description

## Generating what is missing

When an intent has no practice, or a run needed a method or instructions that do not exist yet, write them from what the run did. This is not only for the first run: a later run can add a new skill, a reference or a step wherever the run showed one is missing. They are proposals: files laid out as they would be in the repository, under `proposals/intents/<intent>/` in the run's directory, which a person reviews and copies in. Nothing is applied.

### What to read

- `notes.md` of the run: the steps in order, what each used and produced, the sources and tools that worked and failed
- Each report of the run, its evidence and its handoff: what was produced, in what order, with what gaps
- `eval.md` when it exists: what the run got wrong
- The intent: the target, the inputs, the outputs and the definition of success. The practice must meet it and must not weaken it

### When a practice already exists

Propose only what is missing, and change as little as possible:

- **A new skill** when the run did a reusable piece of work by hand, or repeated it, or lacked a method it needed, and no skill in `skills/` or `intents/<intent>/skills/` covers it. Write `skills/<name>/SKILL.md` (and its `scripts/`) under `proposals/intents/<intent>/skills/`, and the whole changed `practice.md` that adds the skill to `skills:` and the step that uses it
- **An existing skill that nearly covers it:** extend that skill instead (its whole changed file); do not add a second one that overlaps
- **A reference or a step** when the practice is silent on something the run had to decide

### What to write

- **`practice.md`**: the suggested way to the target. Front matter `skills: [name, ...]` (lowercase letters, digits and hyphens; the skills the practice runs on) and, when the steps produce reports besides the final one, `reports: [file.md, ...]`. Body, in this order:
  1. `# Practice: <name>`
  2. `## Preconditions`: the tools and access the steps need and how to check each, and the references to open first
  3. `## Procedure`: numbered steps in the order they are done, each with a time budget, and **Input**, **Do**, **Output**, **Done when** and, when there is a standard response, **If it fails**. Imperative sentences; numbers instead of adjectives; every output a file in the run's directory
  4. `## Failure handling`: a table of situation and action
- **`references/<topic>.md`**: the detailed rules one topic needs (the minimums of a step, the checks a name passes, a scoring rule, the report template). A step names the reference it needs. Reasoning goes here, not in the steps
- **`skills/<name>/SKILL.md`**: one reusable method, standalone, with front matter (`name`, `description`, `license`, `metadata`) and the body Purpose, Inputs (including a `report directory`), Preconditions, Outputs, Expectations, Procedure (the same step form), Failure handling and Limits. It never mentions the intent, and a script it needs is in its own `scripts/` with a test

### Rules

- The practice may name skills and tools; the intent never does. Do not copy the target or the definition of success into the practice
- Paths are relative: `report/<intent>/<run>/`, `intents/<intent>/`, `skills/`. No absolute path and no secret
- Make a step of each phase the run went through. Turn something the run did by hand into a script only when it repeated and a script would be the same each time
- Use only what the run found: a source that worked is listed with its limits, a source that failed is listed as one to avoid or to try another way. Do not invent a source, a figure or a result

### Check

- The front matter parses: the skill names are lowercase, each is a skill in `skills/` or one you generated, and each file in `reports` is one the steps write
- Every step has its four parts, and every output file is named
- Run each script you write in the sandbox on the run's own inputs, and say what it printed. A script that cannot be tested is marked untested
- Read the practice against the run's reports: following it, would the run have produced the same reports and met the same definition of success?

## Never propose

- A change outside `intents/<intent>/`: the steps, the runner, the evaluation, the shared skills, the tool descriptions and the servers belong to the development of AlphaSeek, not to a run's proposals

- A change that lowers a minimum, skips the content check, relaxes the completion rule or hides a gap
- A change that adds a source the run could not read, or a figure the run did not find
- A change to a secret, a credential, a model or a deployment setting
- A change that makes the run less reproducible (a skill that depends on what an earlier run left in the volume)

## Output contract

Body at most 8,000 Unicode code points.

```markdown
## 改进建议：<运行目录>

**运行：** <路径> ｜ **依据：** <评估文件或交接文件>
**结论：** <一句话：有几条建议，最重要的一条是什么>

### 问题与原因
| # | 问题 | 证据（文件与位置） | 原因 | 是否可由仓库修复 |
### 建议
| # | 修改的文件 | 修改 | 如何验证 | 测试结果 |
### 不提出建议的问题
<数据源、限流或模型未遵循指令等，及原因>
### 缺口
```

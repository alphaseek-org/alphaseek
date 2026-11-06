# Improving from a run

Turn the problems and coverage gaps of one finished run into proposals a person can review and merge. On every run, assess whether more analytical phases, reusable methods or concurrent work would improve the research. The run changes nothing itself.

## Which problems to act on

Read `oppo.md` and `epsilon.md` with their evidence and handoffs beside the result and `eval.md`; when the run has `<step>-<model>/` folders, read those of every model, and note for each finding which models agree. Mark each challenge supported, contradicted or unresolved by the files; do not assume opposition is right. An exploration candidate is a hypothesis with its fit failures, not an addition. Never relax a criterion or the cutoff to make a candidate qualify. Name missing or incomplete assessments; do not invent their findings.

- [ ] **Repeats.** The same failure at least twice in the run, or once here and once in an earlier run (its `notes.md`, handoffs, `eval.md`, `improve.md`; read earlier runs oldest to newest first). A fix an earlier improve step proposed that failed again is a fix that did not work: change it. Work done by hand in two or more runs (the same lookup, parse, calculation or check) is a candidate for a script
- [ ] **Fixable inside the intent.** The fix is a file in `intents/<intent>/`. A problem in the system (a step, the runner, the evaluation, a system reference, a tool description), a source that was down, a rate limit or a model that ignored a clear instruction gets no proposal: report it as a finding
- [ ] **Silent, wrong or ignored.** Say which: the script or skill does not cover the case, does the wrong thing, or is right and the run did not follow it. Only the first two are fixed by editing
- [ ] **Suggestions not followed.** For each Suggestion of the intent, find where the reports cover it with a source read. One not covered, or covered in a line with no evidence, is a problem even if the evaluation missed it
- [ ] **Coverage and independence, every run.** Compare the target and its assumptions with the phases, subjects, alternatives and source families in the reports. Find missing phases, narrow candidate breadth, uncovered opposing explanations, and evidence that rests on one original source (mirrors and syndicated copies are not independent). A gap that would change coverage or confidence qualifies on its first occurrence. Keep poor-fit alternatives as hypotheses
- [ ] **Serial execution, every run.** Find independent candidates, source families, data pulls, calculations or checks done serially, and missing phases that admit independent work. Propose dependencies, bounded groups and joins as "Design" says. Do not trade a longer budget for coverage or claim an unmeasured speedup
- [ ] **Methods before validators.** A format validator checks a result; it cannot supply missing research. A validator-only proposal does not close a gap in coverage, corroboration or alternatives
- [ ] **Worth the change.** Saves time or lifts a count the intent measures; not a rewording
- [ ] **Something is missing.** There is no practice, the practice omits a substantive phase, or the run lacked or hand-did a reusable method: generate it ("Proposals"), on every run. Inventory the intent's scripts and skills first: reuse one that fits, extend one that nearly fits, create only when none covers it. Prefer a script

## Phase inventory

Write `improve_phases.json` in the run's directory on every run. The effective practice is `proposals/intents/<intent>/practice.md` when proposed, else `intents/<intent>/practice.md`. Inventory the target intent's practice, not this one. Give each `### Step` heading in its `## Procedure` exactly one row, using the heading text without `### `.

A **research phase** is an analytical responsibility (discovery, source gathering, comparison, verification, synthesis), even when buried in a broad step. A split step becomes several rows. A research phase with stable inputs and outputs and at least two evidenced occurrences **must** use a reusable artifact:

- A **script** (`scripts/<name>.py` or `.sh` of the intent) for deterministic work on files or data: the agent runs it and reads a short output instead of loading a method into its context and redoing the work in turns.
- A **skill** (`skills/<name>/SKILL.md`) for judgment and a procedure to follow (weighing prose evidence, choosing between sources). It is loaded into the context each time, so keep it short.
- Either is accepted; the row's `reason` says why this one.
- Practice prose, a validator or a planned artifact does not count.

Coordination and validation may be `inline` with a reason. Research without two occurrences may be `inline` with an evidence-based reason; document unknown recurrence, never invent it.

```json
{
  "phases": [
    {
      "step": "Step 1: <exact target-practice heading>",
      "kind": "research",
      "inputs": ["<named stable input>"],
      "outputs": ["<named stable output>"],
      "occurrences": [{"file": "<run-name>/notes.md", "line": 1}, {"file": "<earlier-run-name>/notes.md", "line": 8}],
      "action": "create",
      "script": "scripts/<name>.py",
      "skill": null,
      "reason": "<recurrence evidence and the reuse/extend/create decision>",
      "capability": {
        "tools": ["<identifier seen in this deployment's run evidence>"],
        "availability": "available",
        "evidence": [{"file": "<run-name>/notes.md", "line": 1}],
        "constraints": ["<known limit, or unknown>"],
        "fallback": "<concrete alternative, serial procedure, or the blocked phase>"
      }
    }
  ]
}
```

- `kind`: `research`, `coordination` or `validation`. `action`: `create`, `extend`, `reuse` or `inline`. `inputs`, `outputs` and `reason` state the real contract and decision.
- A phase that is not `inline` names exactly one artifact: `script` (path) or `skill` (portable name: lowercase letters, digits, hyphens; same as its directory and front matter). The key `skill` is always present (`null` for a script or an inline phase). `inline` has neither.
- `create`: the whole file is under `proposals/intents/<intent>/` and not live. `extend`: live and proposed. `reuse`: live and not proposed. A script is named in the effective practice step that runs it; a skill is declared in its `skills:`. A manifest entry or intended filename alone does not count. Reuse or extend before creating a duplicate; artifacts follow demonstrated responsibilities, not a quota.
- `occurrences`: at least one, distinct, each `file` relative to `report/<intent>/` starting with the current or an earlier run directory and naming a real file, `line` an existing one-based line that shows the work occurred (not a source-code definition or an inventory's claim). Two independent events in one run, or one in each of two runs, qualify. Check that the lines support the responsibility, not just that they exist.
- `capability` is what the phase needs from the deployment:
  - `tools`: identifiers actually seen in the run's evidence. Never invent one from a capability name or another host.
  - `availability`: `available` (needs a tool identifier and evidence of successful use or a recorded advertisement; say in `reason` which), `unavailable` (needs evidence of the failure) or `unknown` (evidence may be empty; no invented identifiers).
  - `evidence`: cited like `occurrences`.
  - `constraints`: known access, per-source rate, concurrency, retry, storage and cutoff limits; write `unknown` for those the run did not establish. Workers on one source share its budget.
  - `fallback`: a concrete alternative or serial procedure that keeps the acceptance checks, scope, budget, cutoff and limits. If none exists, name the blocked phase. "Use another tool" is not a fallback.
  - A missing system capability is a finding for development (list it under `### 不提出建议的问题`), not a proposal. A capability gap does not exempt a recurring phase from the artifact rule.

## Validate before completion

After writing the inventory and the proposed files, run:

```sh
python3 a7k/improve/scripts/check_proposals.py --run report/<intent>/<run> --intent-dir intents/<intent>
```

- The checker writes `improve_validation.json` with `{"ok": <boolean>, "issues": [...]}`. Fix each issue and rerun after any change; never edit or fake its output.
- It checks the inventory (coverage, evidence lines, enumerated fields, artifacts and consumers) and the practice's declarations. The inventory and files decide acceptance, not the handoff.
- Issues left within the budget keep the handoff `incomplete`; a checker that cannot run makes it `failed`. The runner's `completion_check` rechecks this, and the workflow does not apply an invalid set.
- A pass proves structure, not meaning or a future run's benefit: keep the evidence review and the original acceptance checks.

## Simplify

Everything the intent has costs tokens when read or loaded. Apply these to what exists and to what you add:

- [ ] **Merge.** Scripts or skills with overlapping inputs and outputs become one: extend the better, stop using the other
- [ ] **Script over skill.** Replace a skill whose work a script can do; the practice stops declaring it (an undeclared skill is not loaded)
- [ ] **Drop what nothing uses.** A script, skill, reference, option or step no step calls, or whose output nothing reads, leaves the practice. The apply step deletes nothing: list each deletable file in the note
- [ ] **Shorten.** A skill or reference keeps what the agent needs to act: no restated rules, repeating examples, history, or what the practice and intent already say. A script has the least code that does the job (no unused parameter, branch, dependency or abstraction) and prints a short result
- [ ] **No new layer.** Add no script, skill, step or file for what a line in an existing one covers. A proposal that adds says what it replaces or why nothing can be removed

## Proposals

Write what is missing from the run's evidence and its supported gaps, not just a replay of the steps taken. Omitted analysis, narrow coverage and uncovered alternatives justify new steps on any run. Keep future work and untested benefits explicit.

- [ ] **One per problem**: the problem and its run file, the cause, the file to change, the change, the check that shows it worked
- [ ] **Whole files.** A change or addition is the whole file at its own path under `proposals/intents/<intent>/` in the run's directory; the apply step copies it. Read the intent's file first and keep what you do not mean to change. A hand-typed patch fails (hunks need real line numbers); if you add one, make it with `diff -u` or `git diff` and check it with `git apply --check`
- [ ] **Script.** Write `scripts/<name>.py` and `scripts/test_<name>.py`, run both in the sandbox on the run's inputs, and give the command and what it printed in the note. Keep the printed result short (a count, a table, a list of failures, not the data). One that cannot be tested is marked untested
- [ ] **Skill.** A skill states what to do, not which tool does it (tool advice belongs in the tool's description). It is standalone: front matter (`name`, `description`, `license`, `metadata`), then Purpose, Inputs (with a `report directory`), Preconditions, Outputs, Expectations, Procedure, Failure handling and Limits. It never mentions the intent, and a script it needs is in its own `scripts/` with a test
- [ ] **Practice** (`practice.md`):
  - Front matter `skills: [name, ...]` and, when steps write reports besides the final one, `reports: [file.md, ...]`.
  - Body in order: `# Practice: <name>`; `## Preconditions` (tools and access, how to check each, references to open first); `## Procedure` (numbered substantive steps in dependency order, each with a budget, Input, Do, Output, Done when and, for a standard response, If it fails; each output has a path in the run's directory and one writer); `## Failure handling` (situation and action).
  - A step runs a script by its path and says what its output is used for.
  - The practice may name tools and skills; the intent never does. Do not copy the target or the definition of success into it.
  - Paths are relative: `report/<intent>/<run>/`, `intents/<intent>/`, `a7k/`. No absolute path or secret.
- [ ] **Reference** (`references/<topic>.md`): the detailed rules one topic needs (a minimum, a name check, a scoring rule, a template). A step names the reference it needs. Reasoning goes here, not in the steps
- [ ] **Use only what the run found.** A source that worked is listed with its limits; one that failed is to avoid or retry another way. Invent no source, figure or result
- [ ] **Check before you finish:**
  - the front matter parses, skill names are lowercase and exist or are proposed, every file in `reports` is one the steps write;
  - every step has its four parts, a substantive purpose, named outputs and an owner;
  - the phase graph has no cycle and every dependency and join is defined;
  - no supported gap is dismissed because it occurred once;
  - the benefit of each change is an estimate with a verification comparison, and no test result claims a future run has succeeded;
  - the practice keeps the required outputs and the definition of success, and the added phases answer cited omissions with evidence and handoffs.

## Design

Write this for every run, also when no file changes. Ground each added phase in a target requirement, a supported omission or an execution finding. More steps and workers are not goals: combine work with the same responsibility, add no quota, duplicate analysis or phase whose output has no consumer. When existing coverage already suffices, say so with the evidence.

- [ ] **Dependencies.** Phases form a directed acyclic graph: each has an ID and prerequisite IDs. A phase starts when its inputs pass the predecessor's checks. Evidence gathering is separate from synthesis and final acceptance. Give the reason for each dependency and serial phase
- [ ] **Methods.** Each phase maps to a script or skill as "Phase inventory" requires. A distinct input/output contract and one responsibility per artifact; no differently named artifacts for the same work. Record the existing method inspected and why it suffices or leaves a gap
- [ ] **Work units and groups.** Each unit has its subject, source family or calculation, exact inputs and cutoff, and a bounded response. Only independent units share a group. Cap the units in flight by the host's delegation capacity and the source limits; queue the rest. Give each a deadline inside the phase's budget, with time reserved for its join; record unfinished units rather than extending the budget
- [ ] **Source limits.** State per-source rate, concurrency and retry limits from the source's instructions or the run's failures. Workers on one provider share one budget, across groups. An unknown limit is labelled unknown and that source is accessed serially. Use only sources the run could read, with their limits; invent no provider or quota
- [ ] **Outputs.** Name each unit's report, evidence, handoff, status and consumer. Outputs are disjoint: workers return bounded results for the coordinator to persist, or write only files assigned to them when storage is shared. No worker edits another's file, the final report or the intent. Do not assume paths are shared
- [ ] **Joins.** At each join check identity, scope, cutoff, cited evidence, units, duplicates and handoff status before merging. Resolve contradictions against the sources or leave them explicit. A missing, failed or unverifiable unit is a named gap, not coverage. The coordinator owns synthesis, the final report and the original checks
- [ ] **Fallback.** Without delegation or parallelism, run the same bounded units serially with the same scripts, skills and joins, and disclose unfinished coverage. Do not drop a check, lower a minimum, extend the cutoff or assume a deployment change. A method must work without exact token counts or shared worker storage
- [ ] **Benefit.** State the expected benefit of each change (coverage, corroboration, alternatives, fewer serial bottlenecks, time) and the comparison that would verify it on the same inputs. Unmeasured benefit and timing are estimates; a script test is not a future research run

### Independent review

Delegate independent read-only reviews of existing artifacts when the host supports it and time allows: a coverage and alternatives review, a source-independence and serial-work review, a script and skill inventory review. Assign only reviews that do not depend on each other; respect the host's capacity (no worker quota). If delegation is unavailable, leaves too little time to validate and write, or adds no independence, say so and review locally.

- Give each reviewer its input files, one scope, the cutoff and constraints, a deadline inside the step's budget, and a 2,000-character limit. If it cannot read shared paths, give bounded excerpts labelled with file and line, and disclose what they omit.
- Reviewers return findings with file and line, uncertainty, overlap and a proposed check. They collect no new facts, write nothing, apply nothing and delegate no further.
- A missed deadline is a review gap, not agreement. Responses are suggestions: the coordinator reads the cited evidence, reconciles disagreements and duplicates, and is the only writer of the proposals, the note and the handoff.

## Never propose

- A change outside `intents/<intent>/` (the steps, the runner, the evaluation, system references, tool descriptions, servers)
- A change that lowers a minimum, skips the content check, relaxes the completion rule or hides a gap
- A source the run could not read, or a figure the run did not find
- A change to a secret, a credential, a model or a deployment setting
- A change that makes the run less reproducible (a skill that depends on what an earlier run left in the volume)

## Output contract

Body at most 8,000 Unicode code points.

```markdown
## 改进建议：<运行目录>

**运行：** <路径> ｜ **依据：** <评估文件或交接文件>
**阶段清单：** `improve_phases.json` ｜ **验收：** `improve_validation.json`（当前提案的结果）
**结论：** <一句话：有几条建议，最重要的一条是什么>

### 问题与原因
| # | 问题 | 证据（文件与位置） | 原因 | 是否可由仓库修复 |
### 建议
| # | 修改的文件 | 修改 | 如何验证 | 测试结果 |
### 步骤与并发设计
| 阶段 | 依赖及理由 | 方法（脚本/技能；复用/扩展/新增） | 工作单元与负责人范围 | 并行组与来源限额 | 输出与交接 | 汇合校验 | 预期收益与验证 |
<对应 improve_phases.json 中的每个阶段：输入输出、发生位置、分类和复用/扩展/新增/内联理由；重复研究阶段必须有实际可复用方法文件，优先脚本，技能须说明脚本为何不可行；所需能力的现有接口、可用性证据、限额和回退方案，系统缺口另列。可删除的文件列在此处。无修改时说明现有设计为何足够；未测量收益和耗时标为估计，注明无委派能力时的执行方式>
### 不提出建议的问题
<数据源、限流或模型未遵循指令、系统缺口等，及原因>
### 缺口
```

# Intents

An intent is a named research goal of AlphaSeek, an investment research platform built on [Flame](https://xflops.io). Each is a directory, `intents/<name>/`, and only one file in it is required:

- `intent.md`: the **target**, and what counts as success. The goal, the inputs, the outputs, the definition of success (what the result must be, the time ceiling, what the report may and must not state), the suggestions (what a good decision usually takes into account) and the failure statuses. It is not a runbook, it knows of no skill and no tool, it gives no absolute path, and it says nothing of the method. Its front matter has what the runner checks: `reports` (the final report first), `sections` (headings the final report must have) and `budget_minutes`.
- `practice.md`, optional: the **suggested way**, a runbook ([`docs/runbook-style.md`](../docs/runbook-style.md)). The skills it runs on (`skills: [a-skill]` in its front matter) and the other reports its steps write (`reports: [...]`), the capabilities and tools it uses (from [`tools/`](../tools/README.md)), the steps with their time plan, and what to do when something fails. It is advice: the agent may take another way when every mark of success in the intent holds, and the report states only the method a reader needs, not how the run was carried out.
- `references/`, optional: the detailed rules a practice's steps name (minimums, checks, scoring, the report template).
- `skills/`, optional: the standalone [Agent Skills](https://agentskills.io/) the practice runs on. A skill does not know about its intent and never links out of its own directory. Evaluation and improvement are self-contained steps in [`a7k/`](../a7k/README.md), with their own practices, references and scripts.

An intent need not have a practice. It then runs on its target alone: the agent chooses the steps, and keeps `notes.md` of what it did. The improvement step reads those notes with the run's reports and proposes a practice, references and skills; on later runs it keeps adding what the run showed was missing, such as a new skill, and extends an existing skill before adding another. A person reviews the proposals and applies them with [`a7k/scripts/apply.sh`](../a7k/README.md).

## How an intent runs

`a7k/exec/run.sh <name>` runs an intent, and [`dagu start a7k/workflow.yaml -- INTENT=<name>`](../a7k/README.md) runs it on one machine (exec with epsilon, eval with oppo, then improve and apply). The common script `a7k/scripts/run.sh` does the work:

- The intent's body is the system prompt, followed by the deployment's tool list; the practice's body is the prompt (a start text when there is no practice). The runner writes no prompt of its own.
- The agent works in a workspace: `a7k/` and `intents/` are the repository's and the reports go to `report/<intent>/<run>/`, whose name is in the environment variable `ALPHASEEK_RUN`. Every path in an intent, a practice or a skill is relative to it.
- Only the running intent's own `skills/`, when present, is added to Hermes's skill directories, and the skills its practice declares are preloaded. There is no global skill discovery.
- The runner resumes the session while the reports the intent and the practice list are missing or their handoff says `incomplete`, and time remains.

## Adding an intent

Copy [`_template/`](_template) to `intents/<name>/` and write `intent.md`. Add a `practice.md`, `references/` and `skills/` when you have a way that works, or let a first run and the improvement step suggest one.

| Intent | Goal |
|---|---|
| [a-share](a-share/intent.md) | Maximize the return on a 1,000,000 CNY daily budget spent on China A-shares, and write the day's buy plan. It has only its target: no practice, references or skills yet |

The steps that run on AlphaSeek itself, `exec`, `eval`, `oppo`, `epsilon` and `improve`, are in [`a7k/`](../a7k): `eval` evaluates the whole report of the latest run of an intent, `oppo` challenges the result and its evaluation, `epsilon` explores overlooked candidates and their fit gaps, and `improve` turns supported problems into reviewable proposals.

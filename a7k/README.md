# a7k

Scheduled Jobs use [round/run.py](round/run.py). Its [workflow skill](round/skills/research-round/SKILL.md) guides the coordinator. Read the [design](../docs/design/skill-workflow/design.md) for shared storage and the skill lifecycle.

## Standalone steps and legacy local runs

The steps of a run. Each is a directory with a `run.sh` that the image runs. None is bound to an intent: each is given the intent it works on, so a new intent in [`intents/`](../intents) needs no change here. The steps do not refer to each other; what they share is in [`scripts/`](scripts).

| Step | Run | What it does |
|---|---|---|
| [`exec/`](exec) | `a7k/exec/run.sh INTENT` | Executes an intent from [`intents/`](../intents), for example `a-share` |
| [`eval/`](eval) | `a7k/eval/run.sh INTENT` | Evaluates the whole report of the run; holds `references/evaluation.md` and `scripts/eval_run.py` |
| [`oppo/`](oppo) | `a7k/oppo/run.sh INTENT` | Challenges the result's conclusions, source counts and independence; unresolved objections stay explicit |
| [`epsilon/`](epsilon) | `a7k/epsilon/run.sh INTENT` | Explores overlooked candidates, including poor-fit ones, with failed criteria, missing evidence and conditions for reconsideration |
| [`improve/`](improve) | `a7k/improve/run.sh INTENT` | Turns the run's problems into proposals (details below); holds `references/improvement.md` and `scripts/check_proposals.py` |

Run one step with `a7k/<step>/run.sh INTENT`, or with Compose `STEP=<step> docker compose --profile run run --rm run`.

## Reports

The steps share one directory per run, `report/<intent>/<run>/`:

| Step | Writes |
|---|---|
| exec | the run's reports |
| eval | `eval.json`, `eval.md`, its evidence and handoff |
| oppo | `oppo.md`, `oppo_evidence.md`, `oppo_handoff.md` |
| epsilon | `epsilon.md`, `epsilon_evidence.md`, `epsilon_handoff.md` |
| improve | `improve.md`, `improve_phases.json`, `improve_validation.json`, `improve_handoff.md`, `proposals/` |

- Paths in an intent, practice or skill are relative (`a7k/`, `intents/`, `report/`) to the workspace the runner sets up.
- Oppo reads only the run's result files, never the evaluation, and may find no supported objection.
- Epsilon works from the intent's target alone, keeps its scope and as-of cutoff, and may gather new evidence. A candidate stays exploratory until it passes every original criterion.
- Neither rewrites the final report, its plan or the repository. Both write Simplified Chinese reports and `complete`, `incomplete` or `failed` handoffs.

## Improve

- Proposes, from the latest run: missing research phases, reusable scripts (a skill only for judgment code cannot carry, with the reason), simplification (merge, shorten, drop) and bounded concurrent work. A script saves tokens: the agent runs it and reads a short output.
- Writes `improve_phases.json`: for every phase of the effective practice, its inputs, outputs, occurrence evidence, script or skill action, and the capability it needs (observed tools, availability, limits, fallback). Unknown stays explicit; system gaps are findings for development.
- Reviews its own proposals with the vendored [`code-review`](improve/skills) skill and fixes them until no Blocker, High or Medium finding is left.
- `scripts/check_proposals.py` checks the inventory, the script and skill files and the practice's declarations, writes `improve_validation.json`, and blocks completion on invalid output. The workflow skips application if improvement fails.

## Local workflow

[Dagu](https://dagu.sh) (`brew install dagu`) runs [`workflow.yaml`](workflow.yaml) on one machine: `dagu start a7k/workflow.yaml -- INTENT=a-share ROUNDS="1 2 3"` (ROUNDS default `1`; `DAGU_HOME=work/dagu` keeps the history under `work/`). Each round is exec with epsilon, then eval with oppo, then improve, then apply. The Helm workflow has the same stages (the CPU-only schedule runs exec alone).

- **One container per step** ([`scripts/step.sh`](scripts/step.sh): `podman compose run`, from `compose.yaml`), each with a Hermes home (`a7k_home_<step>`) and a Flame terminal environment of its own, because two Hermes processes cannot share a home.
- **Shared:** the reports, `./work/data/<intent>/<run>/` (the history of the runs), and the intents, `./work/intents`, copied from the checkout's `intents/` the first time an intent is run and then kept, so the improvements last across runs.
- **One run per round:** the round names it up front (`ALPHASEEK_RUN`); the steps do not read each other's reports.
- **Apply** is a container too (`STEP=apply`): `scripts/apply.sh --partial` puts the improve step's proposals into `work/intents`, so the next round runs on the improved intent. The checkout is not changed. `diff -r intents work/intents` shows what the improvements changed; `rm -rf work/intents/<intent>` starts over. It runs only when an evaluation and the improve step both succeeded and left proposals.
- **Models and steps:** [`config.json`](config.json) lists the `models` (`name`, `model`, `api_mode` (`chat_completions`, or `codex_responses` for the `/v1/responses` API), `enabled`; `base_url` for all or per model) and the `workflow`: the model each step runs on. exec and improve name one; eval, oppo and epsilon name any number and run once per model, side by side (at most four at once), each with its own home, sandbox and private copy of the reports. What a variant writes lands in the run as `<step>-<name>/`; improve reads all of them. A step the file does not list runs on `ALPHASEEK_LLM_MODEL`; `CONFIG=none` ignores the file, `CONFIG=path` uses another. The model credential is `ALPHASEEK_LLM_API_KEY`; `.env` also configures the Flame endpoints and MCP token, and can supply `FIRECRAWL_API_KEY` for native web access.
- **A failed step does not stop the next stage** (a run that stopped early is still evaluated); the workflow ends failed with the first failure's status. Dagu shows each step's output and history.

## The common runner

`scripts/run.sh DIR` runs one intent non-interactively, with the intent's own practice and skills:

1. Sets up the workspace (`a7k/`, `intents/`, `report/`). A run of an intent gets a new `report/<intent>/<run>/` named in `ALPHASEEK_RUN`; a step given an intent (`ALPHASEEK_INTENT`) works in that intent's runs.
2. Adds only the running intent's `skills/` to Hermes's skill directories and preloads the skills its practice declares. There is no global skill directory; evaluation and improvement use their step-local references and scripts.
3. Runs Hermes with the body of `goal.md` as the system prompt (`HERMES_EPHEMERAL_SYSTEM_PROMPT`) followed by the deployment's tool list, the body of `practice.md` as the prompt, and `scripts/resume.md` for a resume.
4. Writes the report and resumes while required files are missing and time remains (`scripts/test_run.py` has the tests).

## Applying proposals

`scripts/apply.sh RUN_DIR [--dry-run] [--force] [--partial]` applies an improve run's proposals once you have looked at them. `RUN_DIR` is the run's report directory (`./work/data/<intent>/<run>/` on a laptop).

- Only `proposals/intents/` is applied: its files are copied to the same paths, and patches that change only files under `intents/` (and that no copied file covers) go through `git apply`. Anything outside `intents/` (the steps, the runner, the evaluation, shared instructions, tools) is a finding for development: it is skipped and said so.
- The improve step proposes whole changed files, which cannot be malformed; a patch is only an extra.
- Nothing is committed or pushed; `git diff` shows what changed.
- It stops without changing anything when a file it would overwrite has uncommitted changes (`--force` overwrites) or a patch does not apply. `--partial` (what the workflow uses) applies what it can and says what it left. `--dry-run` only lists what it would do.

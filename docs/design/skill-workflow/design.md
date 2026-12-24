# AlphaSeek research with a Hermes coordinator and Flame agent sessions

**MVP implementation** · [Coordinator](../../../a7k/round/run.py) · [Workflow skill](../../../a7k/round/skills/research-round/SKILL.md) · [Helm deployment](../../../helm/alphaseek/README.md)

## 1. Motivation

A Hermes coordinator reads a natural-language workflow skill, chooses which roles to involve, delegates independent work in parallel and evaluates the results. It decides whether to request more evidence, revise a conclusion or finish. Remote roles also run Hermes. The MVP requires verified shared storage for role outputs. Research starts only after the coordinator and remote roles pass a read/write check. The client uses only the public `flamepy.agent.session` API for remote execution.

The scheduled path uses a native Kubernetes CronJob and Hermes. It has no Argo or OpenAI Agents SDK dependency. The [legacy local workflow](../../../a7k/workflow.yaml) remains available for standalone testing. Its step graph does not control the scheduled coordinator.

The reference is Firewood's [TPM role](https://github.com/xflops/firewood/blob/4df0c5632755c41e70f481982b909e2271cfc988/firewood/data/team/roles/tpm/SPEC.md). It loads a [project management skill](https://github.com/xflops/firewood/blob/4df0c5632755c41e70f481982b909e2271cfc988/firewood/data/skills/project_management/SKILL.md), plans the work and calls [team.assign_tasks](https://github.com/xflops/firewood/blob/4df0c5632755c41e70f481982b909e2271cfc988/firewood/functions/team.py). Its [team manager](https://github.com/xflops/firewood/blob/4df0c5632755c41e70f481982b909e2271cfc988/firewood/team/manager.py) starts asynchronous calls before collecting results. AlphaSeek adopts this division of responsibility using Hermes and the Flame Python SDK.

## 2. Function specification

### Roles for the MVP

The input for the selected [intent](../../../intents/README.md) is `intents/<intent>/goal.md`. It defines the research target, constraints and success criteria. Start the Hermes coordinator in the AlphaSeek Kubernetes pod with a run ID and the shared snapshot of the goal, workflow skill and role catalog. Each role describes its purpose, available methods, required inputs and expected handoff. The [role specifications](../../../a7k/round/roles) apply across goals. A role can receive several tasks in one round.

| Role | Responsibility | Handoff |
|---|---|---|
| Coordinator | Interpret the intent, select roles, assess evidence and decide when to finish | Final report, limitations and run status |
| Research (`exec`) | Investigate an assigned question using the goal and its generated skills | Findings with source IDs, evidence and gaps |
| Exploration (`epsilon`) | Look for overlooked candidates from the target and cutoff alone | Alternatives and unmet criteria |
| Evaluation (`eval`) | Check the draft against the intent and available evidence | Supported claims and missing evidence |
| Opposition (`oppo`) | Independently challenge the draft without seeing evaluation results | Objections and their supporting sources |
| Improvement (`improve`) | Generate methods and learn from results and evaluation | Validated skill packages for future runs or an explicit no-change response |

The coordinator and method maintainer run in the pod. Each active remote role gets one agent session for this run. There are no named members or per-role capacity settings.

### Goal-specific skills

The [method lifecycle](../../../a7k/round/methods.py) keeps working methods under `/shared/intents/<intent>/skills/<name>/`, separate from reports. The coordinator takes a nonblocking per-intent lock on shared storage for the round. The NFS deployment must support locking across clients.

1. Read `intents/<intent>/goal.md` from the image and freeze its contents in the new run. A missing or empty skill directory or a changed goal digest triggers a Hermes generation request. An unchanged goal reuses the validated persistent packages.
2. Require a complete skill set with unique names, descriptions, inputs, outputs, procedure and referenced Python scripts. Check layout, references, syntax and compilation before replacing the active directory. These checks do not establish that generated scripts are correct or safe to execute. Use trusted goals and worker environments. Corrupt existing packages stop preparation.
3. Copy the validated packages, shared workflow skill and all role specifications into the snapshot. Make the files read-only. New assignments and retries use this snapshot. Each task gets a private Hermes home and scratch directory.
4. After research, including an incomplete or failed round, ask Hermes to review the current methods, task history, findings, evaluation and final output available for that run. Feedback includes up to 12,000 characters per artifact. Accept a complete replacement set or `{"unchanged":true}`. Without an accepted evaluation the coordinator keeps the current methods regardless of the proposal. Validate before publication. A failed improvement leaves the last good methods and current reports intact and marks the Job failed. If initial generation fails, research never starts.
5. Keep the previous active directory as `.previous-skills`. If replacement is interrupted while the active directory is absent, the next preparation restores the previous directory. Only a later run can see improved methods in its snapshot.

## 3. Implementation detail

### Scheduled runs

Helm manages a native Kubernetes `batch/v1` CronJob for A-share. Each scheduled Job requests one AlphaSeek coordinator pod with the shared NFS mount. The pod prepares the run snapshot, then Hermes reads `snapshot/goal.md` and the workflow skill, chooses roles and delegates through Flame after the storage check. The CronJob only starts the coordinator. It contains no research steps.

The schedule comes from [chart values](../../../helm/alphaseek/values.yaml) and the timing and history settings from the [current template](../../../helm/alphaseek/templates/workflows/a-share.yaml). Use `workflows.a-share.suspend` to control `spec.suspend`.

| CronJob field | A-share setting |
|---|---|
| `spec.schedule` | `30 16 * * 1-5` (weekdays at 16:30) |
| `spec.timeZone` | `Asia/Shanghai` |
| `spec.concurrencyPolicy` | `Forbid` applies only to Jobs from this same CronJob |
| `spec.startingDeadlineSeconds` | `3600` seconds for late starts |
| `spec.suspend` | `true` during cutover, `false` for normal scheduling |
| `spec.successfulJobsHistoryLimit` | `3` |
| `spec.failedJobsHistoryLimit` | `3` |

### Client configuration and delegation

Configure the existing Flame SDK connection, a Hermes image with a task entry point, the model profile, role Markdown files, volume name and mount paths. The Flame administrator owns cluster-side configuration and operation.

### Round lifetime

There is no elapsed-time limit for a research round. The coordinator ignores legacy `budget_minutes` values. Neither the Job nor its pod sets `activeDeadlineSeconds`. The one-hour CronJob starting deadline only governs late starts. With `Forbid`, an active scheduled run prevents a second scheduled run.

Each coordinator or skill request has a 300-second timeout. Each remote assignment has 900 seconds plus 30 seconds for the result. A 60-second volume probe can wait up to 600 seconds for startup and delivery. Each new assignment receives its own allowance. Repeating an answered question with the same inputs triggers a correction, and a second invalid decision or repeated task failures stop the run. On SIGTERM during coordination, the runner closes its sessions and skips model review.

### Skill validation and evidence

If initial generation fails validation, Hermes gets one retry with a single check. A compact proposal can request the bundled source identity parser by setting `python` to `@source-ids`. It accepts one stable ID per line or `Source ID: claim` rows. Repeated claims by one source count once. The count measures coverage only. The researcher must compare the subject, effective dates and claims, and explain any conflicting evidence.

When a full revision is invalid, the maintainer can supply one short procedure instruction while preserving existing scripts. Invalid proposals leave the previous package in place. Reusing a valid persisted package does not automatically upgrade its instructions.

Set `models.default.structuredOutput` only for custom chat completion endpoints supporting JSON Schema. This optional setting requests evidence, limitations and a verdict from remote roles. The worker checks each field and publishes Markdown. The default remains a Markdown response. Format checks cannot establish factual accuracy.

### Shared NFS preconditions

Kubernetes mounts NFS directly into the coordinator pod. Each remote role requests an existing writable Flame volume backed by **the same NFS server, export and effective subdirectory**. Both sides use ordinary filesystem reads and writes. For example, `/mnt/research` in the pod and `/shared` in a role must expose the same root for `report/<intent>/<run>/`. Their runtime users need compatible directory traversal, file creation and cross-reader permissions.

The [Flame scheduler](https://github.com/xflops/flame/blob/2547ab9fcf0bbeb12257a30188772ccb0e5e64b7/session_manager/src/scheduler/plugins/volume.rs) requires a Ready volume and compatible placement. The [remote service](https://github.com/xflops/flame/blob/2547ab9fcf0bbeb12257a30188772ccb0e5e64b7/flmbox/src/service.rs) binds a worker-resolved source. The session client selects a named volume and the destination inside the role. It cannot point that volume at a chosen NFS source.

**Dynamic provisioning caveat.** Flame's [CSI provisioner](https://github.com/xflops/flame/blob/2547ab9fcf0bbeb12257a30188772ccb0e5e64b7/session_manager/src/volumes/engine/csi.rs) sends a volume ID and parameters to the driver. A driver can allocate a distinct subdirectory under the export. Two independently provisioned volumes on the same export may therefore expose different files. Require confirmation of the actual provisioned directory on both sides before rollout. If this mapping cannot be established, shared handoff is unavailable. AlphaSeek does no provisioning.

### SDK compatibility

The [Hermes Dockerfile](../../../images/Dockerfile.hermes) pins [Flame SDK source](https://github.com/xflops/flame/blob/2547ab9fcf0bbeb12257a30188772ccb0e5e64b7/sdk/python/src/flamepy/agent/session.py) at `2547ab9` with session volumes. Earlier unpinned images may lack this API. The CLI must support `hermes chat -Q --query-file -` for coordinator calls and `hermes -z` with `--skills` for remote work. Model and tool credentials travel in the remote command environment. Use a trusted Flame service and protect its transport and task data. Verify remote model and stocks MCP reachability separately from the NFS probe.

### Hermes delegation

The workflow lives in the natural-language skill. The coordinator sees the goal, role catalog, available evidence and action history. It can request an independent batch, review results, ask follow-up questions or finish. The [dispatcher](../../../a7k/round/dispatch.py) checks requests and routes them. It contains no research stage graph.

For example, Hermes can submit two questions to one research session in a single action.

```json
{
  "assign_tasks": [
    {"task_id": "a", "role": "exec", "description": "Check the launch announcement.", "inputs": ["snapshot/goal.md"]},
    {"task_id": "b", "role": "exec", "description": "Find any later postponement.", "inputs": ["snapshot/goal.md"]}
  ]
}
```

The client adds intent and run IDs. For each new role it opens a public `flamepy.agent.session` session with the named volume at `/shared`. Before assigning research, the coordinator writes a fresh challenge and each new session reads it and writes its own reply. The coordinator checks the reply and stops on mismatch, missing files, timeout or access errors. The probe covers only the workers used and proves no atomic rename or durability guarantees.

The client submits independent tasks with `submit_code` before waiting. Actual overlap depends on available capacity. The [worker](../../../a7k/round/worker.py) reads the role and goal, preloads the frozen goal skills and starts Hermes. It writes a Markdown handoff in a fresh role/task directory, then returns status, task ID and relative artifact paths through Flame. A failed response or partial write is never accepted as evidence. A retry needs a fresh task ID.

For the example, Hermes can ask `eval` to check `exec/a/findings.md` and `exec/b/findings.md`. Evaluation must reference research. Opposition cannot take evaluation outputs as inputs. The coordinator decides which objections need follow-up. A complete finish requires evaluation evidence and the goal’s declared report files and sections. The coordinator retains incomplete output separately and returns a failing exit code.

### Shared layout

```text
intents/example/skills/check-evidence/SKILL.md
intents/example/skills/check-evidence/scripts/check.py
report/example/r1/
  snapshot/goal.md
  snapshot/roles/exec/SPEC.md
  snapshot/skills/research-round/SKILL.md
  snapshot/skills/check-evidence/SKILL.md
  snapshot/skills/check-evidence/scripts/check.py
  exec/a/findings.md
  exec/b/findings.md
  eval/check/evaluation.md
  coordinator/final/answer.md
  answer.md
  trace.jsonl
  status.json
```

Complete reports also appear at the run root for existing readers. Use `status.json` to distinguish the research verdict from the improvement outcome. A run that fails in preparation or is interrupted may lack status. Preserve the directory for diagnosis and restart with a new run ID.

## 4. Validation and migration

Run `python3 -m unittest discover -s a7k/round -v` with PyYAML installed. The [round fixture](../../../a7k/round/test_round.py) uses a fake Hermes executable and Flame sessions, exercising the real request loop, role worker and filesystem. The two-run case checks submission order, distinct homes, evaluation, feedback, changed scripts, reuse and snapshot isolation. The [method tests](../../../a7k/round/test_methods.py) exercise validation, changes to the goal, no-change responses and failed publication.

For live acceptance, use the [chart cutover procedure](../../../helm/alphaseek/README.md). Disable the previous trigger, drain its active runs and avoid reprocessing the last schedule slot. Run two manual Jobs with unique names before enabling the schedule. Inspect probe outcomes, task IDs, evaluation files, final reports and both snapshots. Confirm whether the second run used the first run’s validated improvements. Confirm no research starts against a mismatched test mount.

The input filename changed from `intent.md` to `goal.md`. Existing intent directory names and IDs stay the same. Rename any externally maintained copies before using the updated readers.

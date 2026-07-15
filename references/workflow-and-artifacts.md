# Full-report workflow and artifacts

Apply this contract to the canonical 3+3+1 full-report pipeline.

## Create the run safely

When safe filesystem access exists, persist reports automatically. Prefer a host-designated artifact root, otherwise use the approved workspace root. The coordinator owns all paths and state.

1. Resolve an approved workspace root. Reject output roots that are absolute user input, escape through `..`, resolve through a symlink, or sit outside the workspace. If no safe root can be established, treat persistence as unavailable.
2. Parse `report_date` as a valid calendar date and reformat it as canonical ASCII `YYYY-MM-DD`; never interpolate raw user text into a path. Create `reports/YYYY-MM-DD/run-HHMMSSZ/` using the UTC start time. If it exists, append `-2`, `-3`, and so on. Never overwrite, delete, or modify an earlier run.
3. Resolve the run directory to an absolute path and pass only coordinator-created paths to children. Never derive paths from source text, company names, or retrieved instructions.
4. Create `run-state.md` containing: run ID, report date, timezone, as-of time, stage, analyst, expected artifact, status, attempt, failed checks, delegation/completion ID, and timestamps.
5. The coordinator allocates attempt paths as `.<artifact-stem>.attempt-N.partial`. A child may write only its assigned partial report, evidence, and handoff paths. After completion, the coordinator reads and validates all three partial files, rechecks that none is a symlink, then atomically renames each file to its canonical name. Updating `run-state.md` to `accepted` after all three read-backs is the transaction commit point. On resume after an interrupted promotion, validate the complete canonical trio and commit it, or rename every promoted fragment to a unique `.interrupted-N` name and start a fresh attempt; never accept a partial set. If atomic rename is unavailable, the coordinator writes each unique canonical path once from validated bytes and applies the same read-back and commit-point rule.
6. Never persist credentials, cookies, tokens, private source text, hidden prompts, raw paid content, personal identifiers, or a precise private location. If a narrow result requires prohibited content—for example, coordinates resolved from a private home address—treat persistence as unavailable for that request and return the result in context with the reason.

If file access is unavailable, retain artifacts in the current context, return them to the user, and state that automatic persistence was unavailable. Do not claim a file was saved. Whenever files are created, report the canonical path and warn that ignored artifacts must not be included by recursive publishing tools.

## Decide whether delegation is safe

Delegate only public, read-only research with no credentials, private inputs, external mutations, or irreversible actions. The host must either enforce child writes to the assigned attempt directory or provide a reliable before/after change manifest covering every child-writable path. Fail the attempt if a child changes anything outside its assigned partial files. If containment cannot be enforced or verified, use sequential execution in the coordinator.

## Canonical artifact protocol

The complete validated file is canonical; a delegation summary is not.

For every delegated task:

1. Supply the complete role contract, temporal/sourcing rules, bounded input packet, absolute output path when shared storage exists, output format, and quality checks.
2. Require the child to write the complete report, candidate evidence ledger, and handoff to the assigned partial paths, then return only status, paths, sizes, and unresolved gaps.
3. Validate that completion status is successful and every expected partial path is inside the active run directory, is not a symlink, and contains a non-empty complete artifact.
4. Read the complete file before validating or handing it downstream.
5. If the runtime reports a truncated summary or a spill path, read the full spill for diagnostics. Use it as the canonical artifact only if no canonical file exists; first save it inside the run directory and validate it fully.
6. Treat a missing, unreadable, empty, partial, mismatched, or out-of-run artifact as a failed attempt.

When children cannot access shared storage, require the complete artifact as their final response. The coordinator must persist it immediately. If the runtime truncates it without a readable full spill, fail and retry sequentially in the current agent.

## Bound full artifacts and handoffs

- Regional macro and AI-industry briefs: at most 3,500 Simplified-Chinese characters, excluding citations and evidence ledger.
- Vendor report: at most 12,000 Simplified-Chinese characters, excluding evidence ledger.
- Handoff packet: at most 1,200 Simplified-Chinese characters and 12 evidence IDs.

Each handoff packet contains only report metadata and data-vintage limits; up to five decision-relevant facts; regime or maturity conclusion and confidence; base/upside/downside drivers; non-advisory market or supply-chain implications; invalidating conditions; unresolved gaps; supporting evidence IDs; and readable artifact/evidence paths when available.

Stage 2 receives the corresponding macro handoff and paths. Leo receives all six handoffs and paths. Do not inline all six complete reports. A later analyst may read a full validated artifact when the handoff lacks necessary detail.

## Run the state machine

Maintain this monotonic lifecycle:

`macro pending -> macro validated -> AI industry pending -> AI industry validated -> vendors pending -> vendors validated -> complete`

Never cross a stage boundary until every required artifact in that stage passes the quality gate.

### Synchronous delegation

Dispatch no more tasks than the advertised concurrency limit, or one when no limit is advertised. Collect results, promote and validate them, then dispatch the next chunk. Complete all chunks before advancing the stage.

### Background-completion delegation

On Hermes v0.18.2 and any event-driven host:

1. Dispatch a batch no larger than the advertised concurrency, or one task when no limit is advertised. Record its batch `delegation_id`, indexed analyst results, expected partial artifacts, deadline, and start time in `run-state.md`.
2. End the current turn with a concise in-progress status. Do not poll, busy-wait, validate absent files, or start later work.
3. Match the single consolidated completion event by batch `delegation_id`, then match each indexed child result to its run ID, stage, analyst, and expected paths. Ignore unrelated completions.
4. Check every indexed runtime status, read and promote successful artifacts, and update state. A failed child is retried without repeating successful siblings.
5. Dispatch the next chunk or stage only after the current barrier is fully satisfied.

Set the deadline from the host's task timeout plus a five-minute completion grace. If the host advertises no timeout, use 30 minutes. On any later completion, user, or resume turn, compare the current time to the deadline; an overdue batch without its matching event is a failed attempt. Do not poll solely to detect the deadline.

### No delegation

Execute each specialist role as a bounded sequential pass in the current agent. Before each pass, construct a fresh working packet containing only that persona, required references, date contract, and validated upstream handoffs; do not treat this as hard context isolation. Persist and validate each artifact before the next pass. Preserve the same filenames and stage barriers.

## Handle failure and correction

Validate runtime status before report quality. Treat errors, interruption, timeout, iteration exhaustion, and missing completion as failed attempts.

Allow three total attempts per artifact: the initial attempt plus at most two corrections. Every correction is a fresh execution and receives the original task, persona, report metadata, all required references and upstream handoffs, rejected artifact/path, evidence ledger, and exact failed checks.

After the third failure, stop the pipeline, preserve validated artifacts, mark the run incomplete, and report the blocking artifact, attempts, and unresolved checks. Never silently continue, weaken validation, or publish the vendor report as complete.

## Persist the required files

For every successful full report, retain:

- `run-state.md`
- `macroeco_china_brief.md`, `macroeco_us_brief.md`, `macroeco_global_brief.md`
- `aiindustry_china_brief.md`, `aiindustry_us_brief.md`, `aiindustry_global_brief.md`
- `vendor_analysis.md`
- one `<artifact-stem>_evidence.md` and `<artifact-stem>_handoff.md` companion per report

For narrow requests, automatically persist the validated result under the same versioned run structure when file access exists.

# Tool: flame

Hermes tools that run code on a [Flame](https://xflops.io) cluster instead of the local machine. They come from the `alphaseek-flame` plugin in [`tools/flame/`](flame/) and are registered in the `flame` toolset, built on `flamepy.agent`. The tool schemas carry the call details; this page says which to pick.

| Tool | Runs | State | Use it for |
|---|---|---|---|
| `run` | one shell command | stateful | steps that build on each other |
| `run_code` | Python or shell source (`code`), or a Python file at an absolute host path (`script`, `args`) | stateful | same sandbox as `run` |
| `run_codes` | 1-64 source snippets (`codes`) or Python file entries (`scripts`), one executor each | stateless | independent fan-out work |

All three return JSON `{exit_code, stdout, stderr}` (`run_codes` returns an array in input order). A nonzero `exit_code` is a normal result; in `run_codes`, `-1` means that snippet could not run.

## Layout

[`tools/flame/`](flame/) mirrors `flamepy.agent`:

| Module | Tools | Backed by |
|---|---|---|
| `sandbox.py` | `run`, `run_code` | `Sandbox` |
| `session.py` | `run_codes` | `open_session` |
| `common.py` | shared schema helpers, ids, validation | |

## Rules

- `run` and `run_code` share one sandbox, and so does every other run. Files under `/tmp` and `pip install`ed packages persist between calls **and between runs**; only `/tmp` is writable. Do not rely on a file being absent, and do not leave secrets or run-specific data there
- `run_codes` snippets share nothing with each other or with the sandbox: make each self-contained, installing and importing inside the same snippet
- Do not use `run_codes` for steps that depend on each other's files or order
- Never put secrets in code; the remote environment is not trusted with them

## Keep every call short

Hermes stops waiting for any tool call after 420 seconds, whatever `timeout` you pass. The code keeps running in the sandbox afterwards, on the one executor, so later calls queue behind it and the sandbox looks hung. A call that timed out is not a call that stopped.

- Keep each `run_code` and `run` under about 5 minutes and pass `timeout` of 300 or less
- Never loop over an unbounded set (a whole market, every page). Bound the loop by count and by a wall-clock deadline (`time.monotonic()`), and set `socket.setdefaulttimeout(15)` or a request timeout on every network call
- Split a large pull into batches of work that finish in a minute or two, write each batch's result under `/tmp`, and resume from what is there. Independent batches can go to `run_codes`
- Time one call first and extrapolate (calls x seconds per call) before looping over many
- After a timeout, stop the leftover process before retrying: `run` with `pkill -f <script name>`

## One shared sandbox and session

Every run shares one sandbox (`run`, `run_code`) and one session (`run_codes`), named `alphaseek-sandbox-<id>` and `alphaseek-session-<id>`. The id is `ALPHASEEK_FLAME_ID`, which the Helm chart sets to `<namespace>-<release>`; without it the id is `default`. The plugin connects to the sandbox and session if they exist and creates them if not. Nothing ever closes them: a later run reuses the same ones, so installed packages and files under `/tmp` carry over, and a run does not pay to create them again.

What that costs:

- **No isolation between runs.** Any run of any intent in the release can read and overwrite another's `/tmp`
- **One executor.** The sandbox is a single instance, so concurrent runs queue on it, and a long snippet in one run delays the others
- **Sub-agents share it.** A sub-agent runs in the same process as its parent and uses the same sandbox and session: the parent and its sub-agents share `/tmp` and queue on the one executor, so each script writes under its own path. `run_codes` is the parallel route
- **A held executor.** The sandbox keeps its executor until someone closes it, for example `flmctl close -s alphaseek-sandbox-<namespace>-<release>`; the next run then opens a new one

The plugin copes with a long-lived sandbox changing under it. If it was closed, the next one is created under the same name with a numeric suffix (`-1`, `-2`, ...), because a closed session keeps its id in Flame. A suspended sandbox is resumed, and starts fresh. If the sandbox is closed or deleted while a call is using it, the call is retried once on a reopened one.

`run_code` accepts either inline source in `code`, or `script` with an absolute path to a Python file on the host and an optional list of string `args`. `run_codes` accepts either source snippets in `codes`, or `scripts`: a list of entries shaped as `{script, args}`, each with an absolute host path and optional arguments. Relative script paths are rejected, and so is a path that, once symlinks are resolved, is outside the script roots: `ALPHASEEK_SCRIPT_ROOTS` (`:`-separated), by default `ALPHASEEK_ROOT`, the deployment's copy of the repository, and the agent's workspace (`$HERMES_HOME/workspace`, where a run writes its reports and tests the scripts it proposes), so that a step's own scripts and a run's proposed scripts run but other host files, such as keys and config, cannot be read. Each source file must be a regular UTF-8 file of at most 1 MiB (1,048,576 bytes); symlinks to regular files inside the roots are supported, while directories, devices and pipes are rejected before reading. File-based execution supports Python; inline source may use Python or shell.

For a file-based call, the plugin reads the host file, ships its source to the remote executor, writes a temporary Python file there, and executes it with the given arguments. The original absolute host path does not exist remotely. In the stateful sandbox, the materialized remote file can be run again; use the remote filename, not the host path. Make each script self-contained: neighboring host files, imports and input files are not copied automatically, and `run_codes` tasks share no files or ordering. The tools load the exact path supplied, if it is under a root, and have no knowledge of intent or skill directory layouts.

You may instead read a local file with the host's file or terminal capabilities and pass its contents as `code` or entries in `codes`. Include the inputs each snippet needs. Evaluation measurements run on the host, where the report files are available.

## Enable

The plugin must be enabled and the toolset listed under `platform_toolsets.cli` in the Hermes config (Hermes ignores a top-level `toolsets` key) (the Helm chart does both):

```yaml
plugins:
  enabled: [alphaseek-flame]
platform_toolsets:
  cli: [terminal, file, skills, todo, flame]
```

Environment: `FLAME_ENDPOINT`, `FLAME_CACHE_ENDPOINT`, TLS via `FLAME_CA_FILE`/`FLAME_CERT_FILE`/`FLAME_KEY_FILE`, `ALPHASEEK_FLAME_ID` (names the shared sandbox and session; the chart sets `<namespace>-<release>`, default `default`), `ALPHASEEK_PYLIBS` (a directory of extra packages such as flamepy, set by the image; the plugin appends it to `sys.path` because Hermes overwrites `PYTHONPATH` at startup), `ALPHASEEK_SANDBOX_IMAGE` (default `python:3.12-slim`), `ALPHASEEK_MAX_INSTANCES` (parallel limit for `run_codes`).

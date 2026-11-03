# Tool: flame

Hermes tools that run code on a [Flame](https://xflops.io) cluster instead of the local machine. They come from the `alphaseek-flame` plugin in [`tools/flame/`](flame/) and are registered in the `flame` toolset, built on `flamepy.agent`. The tool schemas carry the call details; this page says which to pick.

| Tool | Runs | State | Use it for |
|---|---|---|---|
| `run` | one shell command | stateful | steps that build on each other |
| `run_code` | one Python or shell script, or a skill's script (`script`, `args`) | stateful | same sandbox as `run` |
| `run_codes` | 1-64 snippets at once, one executor each | stateless | independent fan-out work |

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

A skill that ships a script names it in its `SKILL.md`; `run_code` takes it as `script` (`<skill>/scripts/<name>.py`, read from the installed skills) with a list of `args`, writes it into the sandbox's `/tmp/alphaseek` and runs it there with those arguments. The script can then start itself again as a background process, which is how a step longer than one call is run.

## Enable

The plugin must be enabled and the toolset listed under `platform_toolsets.cli` in the Hermes config (Hermes ignores a top-level `toolsets` key) (the Helm chart does both):

```yaml
plugins:
  enabled: [alphaseek-flame]
platform_toolsets:
  cli: [terminal, file, skills, todo, flame]
```

Environment: `FLAME_ENDPOINT`, `FLAME_CACHE_ENDPOINT`, TLS via `FLAME_CA_FILE`/`FLAME_CERT_FILE`/`FLAME_KEY_FILE`, `ALPHASEEK_FLAME_ID` (names the shared sandbox and session; the chart sets `<namespace>-<release>`, default `default`), `ALPHASEEK_PYLIBS` (a directory of extra packages such as flamepy, default `/opt/alphaseek/pylibs`; the plugin appends it to `sys.path` because Hermes overwrites `PYTHONPATH` at startup), `ALPHASEEK_SANDBOX_IMAGE` (default `python:3.12-slim`), `ALPHASEEK_MAX_INSTANCES` (parallel limit for `run_codes`).

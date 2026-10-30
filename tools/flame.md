# Tool: flame

Hermes tools that run code on a [Flame](https://xflops.io) cluster instead of the local machine. They come from the `alphaseek-flame` plugin in [`tools/flame/`](flame/) and are registered in the `flame` toolset, built on `flamepy.agent`. The tool schemas carry the call details; this page says which to pick.

| Tool | Runs | State | Use it for |
|---|---|---|---|
| `run` | one shell command | stateful | steps that build on each other |
| `run_code` | one Python or shell script | stateful | same sandbox as `run` |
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

- `run` and `run_code` share one sandbox per run. Files under `/tmp` and `pip install`ed packages persist between calls; only `/tmp` is writable
- `run_codes` snippets share nothing with each other or with the sandbox: make each self-contained, installing and importing inside the same snippet
- Do not use `run_codes` for steps that depend on each other's files or order
- Never put secrets in code; the remote environment is not trusted with them
- Both are closed automatically when the Hermes process exits

## Enable

The plugin must be enabled and the toolset turned on in the Hermes config (the Helm chart does both):

```yaml
plugins:
  enabled: [alphaseek-flame]
toolsets: [flame]
```

Environment: `FLAME_ENDPOINT`, `FLAME_CACHE_ENDPOINT`, TLS via `FLAME_CA_FILE`/`FLAME_CERT_FILE`/`FLAME_KEY_FILE`, `ALPHASEEK_RUN_ID` (names this run's sandbox), `ALPHASEEK_SANDBOX_IMAGE` (default `python:3.12-slim`), `ALPHASEEK_MAX_INSTANCES` (parallel limit for `run_codes`).

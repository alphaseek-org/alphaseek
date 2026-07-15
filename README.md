# AlphaSeek Agent Skill

AlphaSeek is a portable, multi-file [Agent Skills](https://agentskills.io/) package for source-cited macroeconomic, AI-industry, public-market vendor, market-data, and weather research. The skill identifier is `a7k`; the package contains instructions and references only, with no Python agent runtime.

## Install from the private repository

Hermes must authenticate through its GitHub source. Use either:

- a fine-grained `GITHUB_TOKEN` or `GH_TOKEN` limited to `alphaseek-org/alphaseek` with repository contents read access; or
- a valid GitHub CLI session from `gh auth login`.

Install the skill directly:

```sh
hermes skills install alphaseek-org/alphaseek/skills/a7k
```

To subscribe to the repository as a reusable tap before installation:

```sh
hermes skills tap add alphaseek-org/alphaseek
hermes skills search a7k
hermes skills install alphaseek-org/alphaseek/skills/a7k
```

Do not use a private `raw.githubusercontent.com` URL. Hermes' direct-URL source does not attach GitHub credentials, while its GitHub source does.

## Other Agent Skills hosts

For another Agent Skills-compatible host, copy a reviewed checkout's `skills/a7k/` directory into that host's skill directory or point its native loader at `skills/a7k/SKILL.md`.

Hosts may differ in delegation, web access, concurrency, and filesystem support. The skill performs a capability preflight and falls back to sequential execution or returned artifacts when a capability is unavailable.

## Published package

The tracked allowlist is:

- `skills/a7k/SKILL.md`
- `skills/a7k/references/*.md`
- `README.md`
- `LICENSE`
- `.github/workflows/validate-skill.yml`
- `.gitignore`

Generated reports are written automatically under `reports/YYYY-MM-DD/run-HHMMSSZ/` when the host permits safe filesystem writes. `reports/` is ignored by Git.

## Publishing safety

Do not run `hermes skills publish` from a development workspace. Hermes' native publisher may recursively include ignored local files that ordinary status output hides. Push only reviewed commits; if native publication is ever needed, use a fresh checkout or archive containing the tracked allowlist. Inspect ignored-file status as well as ordinary status before publishing. Never publish secrets, local configuration, virtual environments, caches, generated reports, or local worktrees.

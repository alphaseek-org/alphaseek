# AlphaSeek Agent Skill

AlphaSeek is a portable, multi-file [Agent Skills](https://agentskills.io/) package for source-cited macroeconomic, AI-industry, public-market vendor, market-data, and weather research. It contains instructions and references only—no Python agent runtime.

## Install

Push a reviewed commit to GitHub, then install the published entrypoint with Hermes:

```sh
hermes skills install https://raw.githubusercontent.com/alphaseek-org/alphaseek/main/SKILL.md
```

Hermes resolves the exact `references/*.md` files explicitly linked by `SKILL.md`, so keep those paths stable and publish them in the same commit. A repository shorthand may also work in Hermes versions that support GitHub sources:

```sh
hermes skills install alphaseek-org/alphaseek
```

For other Agent Skills-compatible hosts, copy a reviewed repository checkout into the host's skill directory and point its native skill loader at `SKILL.md`.

Hosts may differ in delegation, web access, concurrency, and filesystem support. The skill performs a capability preflight and falls back to sequential execution or returned artifacts when a capability is unavailable.

## Published package

The intended GitHub package is the tracked allowlist:

- `SKILL.md`
- `references/*.md`
- `README.md`
- `LICENSE`
- `.github/workflows/validate-skill.yml`
- `.gitignore`

Generated reports are written automatically under `reports/YYYY-MM-DD/run-HHMMSSZ/` when the host permits safe filesystem writes. `reports/` is ignored by Git.

## Publishing safety

Do not run `hermes skills publish` from a development workspace. Hermes' native publisher may recursively include ignored local files that ordinary status output hides. Push only the reviewed commit manually; if native publication is ever needed, use a fresh checkout or archive containing the tracked allowlist. Before publishing, inspect ignored-file status as well as ordinary status. Never publish secrets, local configuration, virtual environments, caches, generated reports, or local worktrees.

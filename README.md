# AlphaSeek Agent Skills

AlphaSeek provides three independent, portable [Agent Skills](https://agentskills.io/) packages. They contain instructions and references only, with no Python agent runtime.

- `a7k-m` — economic cycles, policy, financial conditions, and top-down market implications.
- `a7k-i` — industry structure, maturity, value chains, competition, and regional trends, including an optional AI framework.
- `a7k-e` — public/private enterprise fundamentals, competitive position, peer comparison, and reproducible non-advisory rankings.

Install one skill or combine them in a host that routes multi-domain requests. Each package works independently and has no sibling-file dependency.

## Install from the private repository

Hermes must authenticate through its GitHub source. Use either:

- a fine-grained `GITHUB_TOKEN` or `GH_TOKEN` limited to `alphaseek-org/alphaseek` with repository contents read access; or
- a valid GitHub CLI session from `gh auth login`.

Add the repository as a reusable tap:

```sh
hermes skills tap add alphaseek-org/alphaseek
```

Install only the skills needed:

```sh
hermes skills install alphaseek-org/alphaseek/skills/a7k-m
hermes skills install alphaseek-org/alphaseek/skills/a7k-i
hermes skills install alphaseek-org/alphaseek/skills/a7k-e
```

Do not use a private `raw.githubusercontent.com` URL. Hermes' direct-URL source does not attach GitHub credentials, while its GitHub source does. Never commit access tokens or place literal tokens in installation commands.

## Other Agent Skills hosts

For another compatible host, copy any reviewed `skills/<skill-name>/` directory into that host's skill directory or point its loader at that directory's `SKILL.md`.

Hosts may differ in delegation, web access, concurrency, background completion, and filesystem support. Each skill performs a capability preflight and falls back to sequential execution or returned artifacts when needed.

## Published packages

The tracked allowlist is:

- `skills/a7k-m/SKILL.md`
- `skills/a7k-m/references/*.md`
- `skills/a7k-i/SKILL.md`
- `skills/a7k-i/references/*.md`
- `skills/a7k-e/SKILL.md`
- `skills/a7k-e/references/*.md`
- `README.md`
- `LICENSE`
- `.github/workflows/validate-skill.yml`
- `.gitignore`

Generated reports are written automatically under `reports/<skill-name>/YYYY-MM-DD/run-HHMMSSZ/` when the host permits safe filesystem writes. `reports/` is ignored by Git.

## Publishing safety

Do not run `hermes skills publish` from a development workspace. Hermes' native publisher may recursively include ignored local files that ordinary status output hides. Push only reviewed commits; if native publication is ever needed, use a fresh checkout or archive containing the tracked allowlist. Inspect ignored-file status as well as ordinary status before publishing. Never publish secrets, local configuration, virtual environments, caches, generated reports, or local worktrees.

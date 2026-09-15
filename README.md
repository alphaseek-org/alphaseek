# AlphaSeek Agent Skills

AlphaSeek provides a portable [Agent Skills](https://agentskills.io/) package. It contains instructions and references only, with no Python agent runtime.

- `a7k` — public/private enterprise fundamentals, competitive position, peer comparison, and reproducible non-advisory rankings.

The package works independently and has no sibling-file dependency.

## Install from the private repository

Hermes must authenticate through its GitHub source. Use either:

- a fine-grained `GITHUB_TOKEN` or `GH_TOKEN` limited to `alphaseek-org/alphaseek` with repository contents read access; or
- a valid GitHub CLI session from `gh auth login`.

Add the repository as a reusable tap:

```sh
hermes skills tap add alphaseek-org/alphaseek
```

Install the skill:

```sh
hermes skills install alphaseek-org/alphaseek/skills/a7k
```

Do not use a private `raw.githubusercontent.com` URL. Hermes' direct-URL source does not attach GitHub credentials, while its GitHub source does. Never commit access tokens or place literal tokens in installation commands.

## Other Agent Skills hosts

For another compatible host, copy any reviewed `skills/<skill-name>/` directory into that host's skill directory or point its loader at that directory's `SKILL.md`.

Hosts may differ in delegation, web access, concurrency, background completion, and filesystem support. The skill performs a capability preflight and falls back to sequential execution or returned artifacts when needed.

## Published packages

The tracked allowlist is:

- `skills/a7k/SKILL.md`
- `skills/a7k/references/*.md`
- `README.md`
- `LICENSE`
- `.github/workflows/validate-skill.yml`
- `.gitignore`

Generated reports are written automatically under `reports/<skill-name>/YYYY-MM-DD/run-HHMMSSZ/` when the host permits safe filesystem writes. `reports/` is ignored by Git.

## Publishing safety

Do not run `hermes skills publish` from a development workspace. Hermes' native publisher may recursively include ignored local files that ordinary status output hides. Push only reviewed commits; if native publication is ever needed, use a fresh checkout or archive containing the tracked allowlist. Inspect ignored-file status as well as ordinary status before publishing. Never publish secrets, local configuration, virtual environments, caches, generated reports, or local worktrees.

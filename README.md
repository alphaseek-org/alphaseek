# AlphaSeek Agent Skills

AlphaSeek provides a portable [Agent Skills](https://agentskills.io/) package. The skill package contains instructions and references only.

- `a7k` — public/private enterprise fundamentals, competitive position, peer comparison, and reproducible non-advisory rankings.

The package works independently and has no sibling-file dependency.

## Run an intent

Intents are started through the Helm chart [`helm/alphaseek`](helm/alphaseek), not by installing skills or tools by hand. Each enabled intent becomes a scheduled Kubernetes CronJob that runs Hermes using the AlphaSeek Hermes image (`a7k-hermes`), which bundles the `a7k` skill, the intents, the tools, and flamepy.

```sh
kubectl create namespace alphaseek
TOKEN="$(openssl rand -hex 32)"   # shared by Hermes and the MCP servers
kubectl -n alphaseek create secret generic hermes-tokens \
  --from-literal=ALPHASEEK_LLM_API_KEY=... --from-literal=ALPHASEEK_MCP_TOKEN="$TOKEN"
kubectl -n alphaseek create secret generic mcp-tokens \
  --from-literal=ALPHASEEK_MCP_TOKEN="$TOKEN" --from-literal=HF_TOKEN=...

# MCP server sr1 (train, search, status): a dedicated, long-lived deployment
helm upgrade --install mcps helm/mcps -n alphaseek \
  --set image.tag=TAG \
  --set servers.sr1.huggingface.namespace=NAMESPACE --set-file flame.config=flame.yaml

# Hermes intents

helm upgrade --install alphaseek helm/alphaseek -n alphaseek \
  --set image.tag=TAG --set model.name=MODEL --set model.baseUrl=https://HOST/v1

kubectl -n alphaseek create job --from=cronjob/alphaseek-a-share a-share-manual   # run now
```

Enable or schedule intents under `intents:` in [`helm/alphaseek/values.yaml`](helm/alphaseek/values.yaml). See the [Hermes chart README](helm/alphaseek/README.md), the [MCP chart README](helm/mcps/README.md), and [`intents/`](intents/README.md) for the available intents. [`mcps/`](mcps/README.md) documents the MCP servers.

## Install the skill directly

Only for development or hosts that do not use the chart.

### Install from the private repository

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

### Other Agent Skills hosts

For another compatible host, copy any reviewed `skills/<skill-name>/` directory into that host's skill directory or point its loader at that directory's `SKILL.md`.

Hosts may differ in delegation, web access, concurrency, background completion, and filesystem support. The skill performs a capability preflight and falls back to sequential execution or returned artifacts when needed.

## Repository layout

| Path | Contents |
|---|---|
| `skills/a7k/` | The standalone `a7k` Agent Skill: instructions and references only |
| `intents/`, `tools/` | Research intents that run on the skill, and the tools they use; neither the skill nor the tools know about intents |
| `mcps/` | MCP servers (`sr1`, `crawler`) and the image that holds them |
| `images/` | The image builds: `Dockerfile.hermes` and `Dockerfile.mcps`, each with its own `.dockerignore` |
| `scripts/` | `run-intent.sh`, the intent runner baked into the Hermes image |
| `helm/alphaseek/`, `helm/mcps/` | The Helm charts: Hermes intent CronJobs, and the MCP servers |
| `.github/workflows/ci.yaml` | Checks Python formatting and lint, tests `tools/` and `mcps/`, then builds the two images |

The skill package has no dependency on the rest of the repository.

## Images

Two images are built by the [`ci.yaml`](.github/workflows/ci.yaml) workflow and published to the xflops Docker Hub account:

- `docker.io/xflops/a7k-hermes` from [`images/Dockerfile.hermes`](images/Dockerfile.hermes): Hermes with the `a7k` skill, the intents, the tools, and flamepy
- `docker.io/xflops/a7k-mcps` from [`images/Dockerfile.mcps`](images/Dockerfile.mcps): both MCP servers; each Deployment starts one of them

The workflow checks Python formatting and lint (`ruff format --check .` and `ruff check .`, configured in [`ruff.toml`](ruff.toml); fix with `ruff format .` and `ruff check --fix .`) and runs the unit tests for `tools/` and `mcps/` first, and an image is built only if all of them pass. Pull requests run the checks and build each image without pushing it. Pushes to `main` and `v*` tags run the same, then a separate push step publishes `latest` and a `sha-` tag (`main`) or the version (`v*`). Publishing needs `DOCKER_HUB_USERNAME` (a repository variable or secret) and the secret `DOCKER_HUB_TOKEN`.

## Intents

[`intents/`](intents/README.md) holds research goals that run on top of the skill, and [`tools/`](tools/README.md) documents the tools they use; neither the skill nor the tools know about intents. Intents so far: `a-share` (rank China A-share stocks); more will follow.

## Publishing safety

Do not run `hermes skills publish` from a development workspace. Hermes' native publisher may recursively include ignored local files that ordinary status output hides. Push only reviewed commits; if native publication is ever needed, use a fresh checkout or an archive of only the reviewed files. Inspect ignored-file status as well as ordinary status before publishing. Never publish secrets, local configuration, virtual environments, caches, generated reports, or local worktrees.

# AlphaSeek

**An investment research platform built on [Flame](https://xflops.io).**

AlphaSeek turns research questions into scheduled, source-cited analyses. An AI research agent ([Hermes](https://hermes-agent.nousresearch.com/)) follows a written research goal, an *intent*, and does the analysis with *skills*: reusable research methods packaged as [Agent Skills](https://agentskills.io/). There are six: AI industry trend, US and China macroeconomy, US and China top AI companies, and enterprise analysis. The heavy and parallel work runs on [Flame](https://github.com/xflops/flame), a distributed system for agentic AI: crawling many pages at once, running code in remote sandboxes, and training and serving small search models on GPUs. The output is descriptive research that cites its sources. It is not investment advice, and nothing here gives target prices, allocations, or suitability claims.

## How it works

![AlphaSeek architecture: an Argo CronWorkflow starts the Hermes agent, which runs skills and intents, calls an LLM endpoint, writes reports, and reaches Flame through the Flame tools and through the crawler and sr1 MCP servers. The MCP servers use flamepy.app on Flame executors, and sr1 publishes models to Hugging Face.](docs/architecture.svg)

| Layer | What it is | Where |
|---|---|---|
| Research agent and skills | Hermes running standalone Agent Skills, each a reusable research method. Six so far: AI industry trend, US and China macroeconomy, US and China top AI companies, and enterprise analysis, each source-cited and point-in-time, with reproducible non-advisory rankings | [`skills/`](skills/) |
| Intents | Named research goals with fixed parameters, scope, and output. Each is scheduled as an Argo CronWorkflow, which runs it and then evaluates it. First intent: `a-share`, which finds the most valuable China A-share AI stock to buy, using all six skills for its inputs, and writes the report | [`intents/`](intents/README.md) |
| Flame tools | `run`, `run_code`, and `run_codes`: run code in a stateful remote sandbox, or fan independent snippets out across executors | [`tools/`](tools/README.md) |
| MCP servers | Long-lived servers that embed `flamepy.app` and hold Flame applications, loaded models, and jobs for the agent. `crawler` fetches pages in parallel and returns their content as markdown. `stocks` caches A-share market data, read as of a date. `sr1` trains Search-R1 models and publishes them to Hugging Face, and answers questions with a model it keeps loaded | [`mcps/`](mcps/README.md) |
| Deployment | Two images (`a7k-hermes`, `a7k-mcps`) and one Helm chart that deploys the intent CronWorkflows and the MCP servers they use | [`helm/`](helm/alphaseek/README.md), [`images/`](images/) |

The skills, the tools, and the MCP servers do not know about intents. An intent is a target (`intent.md`) with a suggested practice (`practice.md`, which names the skills it needs: `skills: [china-top-company]` in its front matter), so a new research goal is one file, `intents/<name>/intent.md`, and a new method is one directory, `skills/<name>/`.

## Deploy

You need a Kubernetes cluster with Flame installed ([Flame installation guide](https://xflops.io/docs/installation/)) and an OpenAI-compatible LLM endpoint for Hermes. The `sr1` server also needs a Hugging Face token to publish models.

```sh
# Argo Workflows and Prometheus must be installed first; the script checks for each and installs what is missing:
scripts/install-platform.sh --dry-run   # shows what it would do; run it without --dry-run to install

# The intent CronWorkflows and the MCP servers they use, in one release. The chart generates the token the
# servers and Hermes share. Keep real values out of git: pass them with `--set` or an uncommitted values file.
helm upgrade --install alphaseek helm/alphaseek -n alphaseek-system --set image.tag=TAG \
  --set models.default.name=MODEL --set models.default.baseUrl=https://HOST/v1 \
  --set models.default.apiKey=... \
  --set mcp.sr1.huggingface.namespace=NAMESPACE --set mcp.sr1.huggingface.model=a7k-sr1 \
  --set mcp.sr1.huggingface.token=... --set-file flame.config=flame.yaml

argo -n alphaseek-system submit --from cronwf/alphaseek-a-share   # run now
```

Enable or schedule intents, and set each one's model, resources and storage, under `intents:` in [`helm/alphaseek/values.yaml`](helm/alphaseek/values.yaml). The [chart README](helm/alphaseek/README.md) covers the images, secrets, the MCP servers, the Flame client config, and operations.

## Status

AlphaSeek is early. What has been exercised so far:

- The `crawler` MCP server ran on a staging Flame cluster, fetching HTML, PDF, and text pages through a real MCP client and refusing private and internal addresses. The fixes from that test are merged.
- Both images build in CI and are published to Docker Hub.
- Unit tests cover the Flame tools, the intent runner, and both MCP servers with fakes, so they need no Flame cluster.

Not yet run on a cluster: the intent workflows end to end, the `sr1` server (training and search), the Flame tools against a live Flame, and Hermes calling the MCP servers.

## Skills

Skills live in `skills/<name>/`. Each is a portable [Agent Skills](https://agentskills.io/) package that works on its own, with no dependency on the rest of the repository. Add one by creating `skills/<name>/SKILL.md`, then name it in the `skills:` front matter of the intents that use it.

| Skill | Does |
|---|---|
| [`industry-trend`](skills/industry-trend/SKILL.md) | How the AI industry is moving over 12 months, from arXiv papers, major companies' news and blogs, acquisitions and investment, and government policy, in the US and China |
| [`usa-macro`](skills/usa-macro/SKILL.md) | The US economy as of a date: growth, inflation, labor, Federal Reserve policy, financial conditions, fiscal and trade, with release dates and revisions |
| [`china-macro`](skills/china-macro/SKILL.md) | China's mainland economy as of a date: growth, prices, employment, money and credit, fiscal, trade, exchange rate, and policy direction |
| [`usa-top-company`](skills/usa-top-company/SKILL.md) | The United States' leading AI companies by AI layer, with a reproducible non-advisory ranking |
| [`china-top-company`](skills/china-top-company/SKILL.md) | China's leading AI companies (A-share by default) by AI layer, with a reproducible non-advisory ranking |
| [`enterprise-analysis`](skills/enterprise-analysis/SKILL.md) | Source-cited, point-in-time analysis of public and private companies, products, and brands: fundamentals, competitive position, peer comparison, and ranking |
| [`evaluation`](skills/evaluation/SKILL.md) | Evaluates a finished run: what is wrong with its report, which part likely caused it, and (by counters, not by judgment) whether the search model needs training |

Use a skill directly only for development or on hosts that do not use the Helm charts.

### Install from the private repository

Hermes must authenticate through its GitHub source. Use either:

- a fine-grained `GITHUB_TOKEN` or `GH_TOKEN` limited to `alphaseek-org/alphaseek` with repository contents read access; or
- a valid GitHub CLI session from `gh auth login`.

Add the repository as a reusable tap, then install a skill:

```sh
hermes skills tap add alphaseek-org/alphaseek
hermes skills install alphaseek-org/alphaseek/skills/china-top-company
```

Do not use a private `raw.githubusercontent.com` URL. Hermes' direct-URL source does not attach GitHub credentials, while its GitHub source does. Never commit access tokens or place literal tokens in installation commands.

### Other Agent Skills hosts

Copy any reviewed `skills/<skill-name>/` directory into that host's skill directory, or point its loader at that directory's `SKILL.md`. Hosts differ in delegation, web access, concurrency, background completion, and filesystem support, so a skill checks what the host offers and falls back to sequential execution or returned artifacts when needed.

## Repository layout

| Path | Contents |
|---|---|
| `skills/` | The Agent Skills, one directory each (six so far): instructions and references only, each standalone, with its own copy of the shared sourcing rules |
| `intents/` | Research intents that run on the skills they name |
| `tools/` | Tools the agent can call, starting with the Flame plugin (`tools/flame`) |
| `mcps/` | MCP servers (`sr1`, `crawler`) |
| `images/` | The image builds: `Dockerfile.hermes` and `Dockerfile.mcps`, each with its own `.dockerignore` |
| `scripts/` | `run-intent.sh`, the intent runner baked into the Hermes image, and its tests |
| `helm/alphaseek/` | The Helm chart: intent CronWorkflows and the MCP servers |
| `docs/` | The architecture diagram |
| `.github/workflows/ci.yaml` | Checks Python formatting and lint, tests `tools/`, `scripts/` and `mcps/`, then builds the two images |

## Images and CI

Two images are built by the [`ci.yaml`](.github/workflows/ci.yaml) workflow and published to the xflops Docker Hub account:

- `docker.io/xflops/a7k-hermes` from [`images/Dockerfile.hermes`](images/Dockerfile.hermes): Hermes with the skills, the intents, the tools, and flamepy
- `docker.io/xflops/a7k-mcps` from [`images/Dockerfile.mcps`](images/Dockerfile.mcps): both MCP servers; each Deployment starts one of them

The workflow checks Python formatting and lint (`ruff format --check .` and `ruff check .`, configured in [`ruff.toml`](ruff.toml); fix with `ruff format .` and `ruff check --fix .`) and runs the unit tests for `tools/`, `scripts/` and `mcps/` first. An image is built only if all of them pass. Pull requests run the checks and build each image without pushing it. Pushes to `main` and `v*` tags run the same, then a separate push step publishes `latest` and a `sha-` tag (`main`) or the version (`v*`). Publishing needs `DOCKER_HUB_USERNAME` (a repository variable or secret) and the secret `DOCKER_HUB_TOKEN`.

## Publishing safety

Do not run `hermes skills publish` from a development workspace. Hermes' native publisher may recursively include ignored local files that ordinary status output hides. Push only reviewed commits; if native publication is ever needed, use a fresh checkout or an archive of only the reviewed files. Inspect ignored-file status as well as ordinary status before publishing. Never publish secrets, local configuration, virtual environments, caches, generated reports, or local worktrees.

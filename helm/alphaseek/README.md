# alphaseek Helm chart

One chart for AlphaSeek, an investment research platform built on [Flame](https://xflops.io): the research intents as Argo CronWorkflows, and the long-lived [MCP servers](../../mcps/README.md) they call. Each run starts the AlphaSeek Hermes image, which carries the skills, `intents/`, `tools/`, and extra Python packages (flamepy), runs the intent defined in `intents/<name>/intent.md`, and writes the report to the data volume. The chart points Hermes at the MCP servers it deploys and generates their bearer token, so there is nothing to wire by hand.

| Path | Purpose |
|---|---|
| `values.yaml` | Images, Flame, the `mcp:` servers, and the `intents:` list with each intent's agent, model, resources and storage |
| `templates/` | Per intent a Hermes config ConfigMap and a reports PVC; the a-share Argo CronWorkflow (and, when `workflows.a-share-cpu` is set, the same intent without GPU: no sr1, Hermes's own web tools, no eval or training) and the workflows' service account; per MCP server a Deployment, Service and NetworkPolicy (and a PVC for sr1); the token Secret |
| [`images/Dockerfile.hermes`](../../images/Dockerfile.hermes), [`images/Dockerfile.mcps`](../../images/Dockerfile.mcps) | Image builds: Hermes plus skills, intents, tools, Python packages; and every MCP server |

## Images

The [`ci.yaml`](../../.github/workflows/ci.yaml) workflow builds both images from the same commit and publishes them as `docker.io/xflops/a7k-hermes` and `docker.io/xflops/a7k-mcps`, so they share one tag: `image.tag`. To build them yourself, from the repository root:

```sh
docker build -f images/Dockerfile.hermes -t REGISTRY/a7k-hermes:TAG .
docker build -f images/Dockerfile.mcps -t REGISTRY/a7k-mcps:TAG .
# then --set image.hermes=REGISTRY/a7k-hermes --set image.mcps=REGISTRY/a7k-mcps --set image.tag=TAG
```

- Skills, intents, and tools are copied from `skills/`, `intents/`, and `tools/`. Hermes finds the skills through `skills.external_dirs` in the chart's config, so no GitHub token is needed at run time.
- Python packages come from the `PYTHON_PACKAGES` build arg (default `flamepy`, the newest release at build time), installed into `/opt/alphaseek/pylibs` and exposed through `PYTHONPATH`. Change the set with `--build-arg PYTHON_PACKAGES="flamepy==X pkg==Y"`; pin versions for reproducible production builds.
- Base image: `--build-arg HERMES_IMAGE=...` (default `nousresearch/hermes-agent:latest`; pin a tag or digest).

Adding or changing a skill, intent, tool, or package means rebuilding the image.

## Flame tools

Each run installs the `alphaseek-flame` Hermes plugin from [`tools/flame`](../../tools/flame) and the chart config enables it, giving the model three tools: `run` and `run_code` (stateful sandbox) and `run_codes` (stateless, concurrent). See [`tools/flame.md`](../../tools/flame.md). Point them at your cluster with `--set flame.endpoint=https://HOST:8080 --set flame.cacheEndpoint=grpcs://HOST:9090`. TLS files and tokens must come from the Secret or a mounted volume (`FLAME_CA_FILE`, `FLAME_CERT_FILE`, `FLAME_KEY_FILE`); the chart does not manage them yet.

## Support email

`support.email` is who to contact about this deployment, for the outside services that ask for it. The `usa-top-company` skill reads SEC EDGAR from the Flame sandbox, and SEC refuses clients that do not name a contact, so it defaults to `support@xflops.io`; set your own when you deploy this for others. The chart gives it to the runs as `ALPHASEEK_SUPPORT_EMAIL` and the Flame tools pass it into the sandbox. Set to empty, that skill's filing steps stop with a message and its packet is `failed`.

## MCP servers

The model also gets `train`, `search`, `status` and `stop` from the [`sr1`](../../mcps/sr1/README.md) server (Hermes names them `mcp_sr1_*`) and `crawl` from the [`crawler`](../../mcps/crawler/README.md) server (`mcp_crawler_crawl`). They are under `mcp:` in `values.yaml`, and the chart deploys every enabled one: a Deployment (one replica), a ClusterIP Service `<release>-<server>`, a NetworkPolicy that admits only pods of the release's namespace, and a PVC for sr1. It also writes them into the Hermes config as `http://<release>-<server>.<namespace>.svc:<port>/mcp` with the bearer token, so enabling or disabling a server is one value. `mcp.<server>.toolTimeout` is how long Hermes waits for a call.

Training and loaded search models live in the long-lived server, so a one-shot workflow step can start a job and exit.

### sr1 settings

`mcp.sr1.huggingface.token` publishes the trained models to `mcp.sr1.huggingface.namespace` and needs write access to it; it is also passed to the Flame executors as a constructor argument of the sr1 service so they can load private models. `mcp.sr1.huggingface.model` is the model's name: `train` without a `name` publishes `<namespace>/<model>`, and `search` answers with that model. `search` always searches the web (DuckDuckGo).

```sh
helm upgrade --install alphaseek helm/alphaseek -n alphaseek-system --set image.tag=TAG \
  --set models.default.name=MODEL --set models.default.baseUrl=https://HOST/v1 \
  --set models.default.apiKey=... \
  --set mcp.sr1.huggingface.namespace=NAMESPACE --set mcp.sr1.huggingface.model=a7k-sr1 \
  --set mcp.sr1.huggingface.token="$HF_TOKEN" \
  --set-file flame.config=flame.yaml
```

### Flame client config

The MCP servers embed `flamepy.app`, which reads `~/.flame/flame.yaml`; package storage can only be set there. Put the whole client config in `flame.config` and the chart mounts it into them:

```yaml
flame:
  config: |
    current-context: flame
    contexts:
      - name: flame
        cluster: {endpoint: "http://flame-session-manager:8080"}
        cache: {endpoint: "grpc://flame-object-cache:9090"}
        package: {storage: "file:///var/lib/flame/packages"}
```

`flame.endpoint` and `flame.cacheEndpoint` are optional environment overrides for the servers and the Hermes tools. TLS files and tokens must come from the image or a mounted volume; the chart does not manage them yet.

### Operations

- One server owns the Flame application, the training runs and the search models, so there is one replica and the strategy is `Recreate`. A pod restart ends running jobs and unloads the search models; `terminationGracePeriodSeconds` lets the server close its Flame sessions first
- The crawler has no state: no PVC, and it fetches pages on Flame executors, so put the egress restriction on the executors' network (block private ranges), since the fetcher's checks cannot close a DNS-rebinding race
- A search model's session stays open, and holds a GPU, until the server exits; at most two are loaded, and a third is refused, not swapped in
- One training job runs at a time. `mcp.sr1.rl.trainers` (default 4) is the number of GPU trainers of that job, a gang; rollout executors are not configured: the job starts one and Flame autoscales them. Both are server-wide because the services are declared with the `@service` decorator, which fixes them at import

## Secret

The chart creates the Secret `<release>-tokens`:

| Key | Value | Read by |
|---|---|---|
| `llm-api-key-<model>` (the run sees `ALPHASEEK_LLM_API_KEY` for an intent's first model and `ALPHASEEK_LLM_API_KEY_<MODEL>` for its fallbacks) | `models.<model>.apiKey` (required for each model) | the runs of the intents that use that model |
| `ALPHASEEK_MCP_TOKEN` | `mcp.token`, or generated | Hermes and the MCP servers |
| `HF_TOKEN` | `mcp.sr1.huggingface.token` | sr1 only |

Each pod reads only the keys it needs, as environment variables, with `secretKeyRef`: Hermes never sees the Hugging Face token and the crawler sees only the MCP token. Nothing secret goes into the Hermes config or a ConfigMap; the non-secret endpoint is `models.<model>.name` / `baseUrl`.

The MCP token is generated on the first install and kept on upgrades (the chart reads it back from the Secret). Set `mcp.token` to choose it or to rotate it; the pods restart on a change. Two caveats: `helm template` and a GitOps renderer cannot read the cluster, so they generate a new token on every render, and with them you should set `mcp.token`; and deleting the Secret regenerates the token on the next upgrade.

Keep the values out of git: use `--set` or a values file you do not commit.

The cluster also needs an image pull secret if the registry is private.

## Deploy

```sh
kubectl create namespace alphaseek-system
helm upgrade --install alphaseek helm/alphaseek -n alphaseek-system \
  --set image.tag=TAG --set models.default.name=MODEL --set models.default.baseUrl=https://HOST/v1 \
  --set models.default.apiKey=...
argo -n alphaseek-system submit --from cronwf/alphaseek-a-share   # test run
```

Reports land on the intent's PVC (`<release>-<intent>-data`, sized by `intents.<intent>.storage`) as `/opt/data/reports/<intent>/YYYY-MM-DD/report-YYYYMMDD-HHMMSSZ-<pod>.md`. The name carries the UTC date, the time, and the pod, and a file is never overwritten (a clash in the same second gets `-2`, `-3`, ...), so runs of an intent can share the volume. The a-share schedule is 16:30 Asia/Shanghai on weekdays; it does not know exchange holidays, so a holiday run reports the previous closed session.

## The a-share workflow: run, evaluate, retrain

The chart needs Argo Workflows and its CRDs (the [platform installer](../../scripts/install-platform.sh) installs them). [`templates/workflows/a-share.yaml`](templates/workflows/a-share.yaml) is an Argo CronWorkflow named `<release>-a-share`, scheduled by `workflows.a-share` in the values, and it is specific to a-share: it runs the `a-share` intent, then the `eval` intent, then training, and mounts the run's reports into the eval step. Another workflow gets its own template file. The chart also creates the service account the workflows run as, `argo-workflow` (the name Argo's own chart binds its workflow role to). The steps:

1. **run**: the intent, in the Hermes container. A failed run is still evaluated (`continueOn`). 
2. **eval**: the `eval` intent (with its own `model`, like every intent). It measures with `evaluation/scripts/eval_run.py`, which checks the run's files and reads sr1's `/metrics`, keeping the counters of the previous evaluation in `/opt/data/eval/state.json` to get a window (running it again for the same run returns the same window). It reads the run's reports (the run intent's volume, `reports` directory, mounted read-only at `/opt/inputs/<intent>` by the workflow), writes `eval.md` (findings, likely causes, the search model's health) and decides whether the search model should be retrained, by the rule in the skill: it writes `true` or `false` to `/opt/data/eval/train`.
3. **train**: a workflow condition, `when` the eval's output parameter `train` is `true` (a missing file reads as `false`). `evaluation/scripts/sr1_train.py` starts a `train` job on sr1 (`workflows.a-share.train.steps` steps) under a dated name, `<model>-YYYYMMDD`, so the model in use is not replaced unseen, and waits for it to publish. The run uses sr1's configured training data.

The reports volume of the intent is ReadWriteOnce: the eval step mounts it after the run's pod has ended, which the sequential steps guarantee. The eval intent keeps its own volume (`/opt/data`: `eval/`, its reports and Hermes state).

## Shared Flame sandbox and session

Every run of a release shares one Flame sandbox and one session, named `alphaseek-sandbox-<namespace>-<release>` and `alphaseek-session-<namespace>-<release>` (the chart sets `ALPHASEEK_FLAME_ID`). Nothing closes them. Installed packages and files under `/tmp` carry over between runs, and a run does not pay to create them again. Runs can also see each other's files and queue on the one sandbox, and it holds an executor until you close it (`flmctl close -s <id>`). Details: [`tools/flame.md`](../../tools/flame.md).

## Add an intent

Add `intents/<name>/intent.md` and `practice.md` (start from `intents/_template/`), rebuild and push the image, and add an entry under `intents:` in `values.yaml`. To schedule it, write a workflow template for it in `templates/` (see `workflows/a-share.yaml`) and give it a schedule under `workflows:`:

```yaml
intents:
  a-share:
    agent: hermes # the agent that runs the intent; only hermes for now
    models: [default] # keys of `models`: the first is the primary LLM endpoint, the others are fallbacks tried in order
    resources: {requests: {cpu: 500m, memory: 1Gi}, limits: {cpu: "2", memory: 4Gi}}
    storage: {size: 5Gi, storageClassName: ""} # the reports volume
```

## Status

Not applied to a cluster. Verify first: that the vendored example's executor code runs on your Flame cluster, that executors can install `mcps/sr1/src/pyproject.toml`, the Flame client config (including TLS) from inside the MCP pods, the image pull secret if a registry is private, the NetworkPolicy under your CNI, the base image name, that `uv pip install --target` into `/opt/alphaseek/pylibs` works against the Hermes Python, the Flame endpoint and TLS setup (the plugin loads in Hermes and works against `flamepy` 0.7.0's API, but has not met a live cluster), the `skills.external_dirs` layout, and the `key_env` config key.

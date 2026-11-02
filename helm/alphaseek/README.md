# alphaseek Helm chart

One chart for AlphaSeek, an investment research platform built on [Flame](https://xflops.io): the research intents as Kubernetes CronJobs, and the long-lived [MCP servers](../../mcps/README.md) they call. Each run starts the AlphaSeek Hermes image, which carries the skills, `intents/`, `tools/`, and extra Python packages (flamepy), runs the intent defined in `intents/<name>/intent.md`, and writes the report to the data volume. The chart points Hermes at the MCP servers it deploys and generates their bearer token, so there is nothing to wire by hand.

| Path | Purpose |
|---|---|
| `values.yaml` | Images, Flame, the `mcp:` servers, and the `intents:` list with each intent's agent, model, resources and storage |
| `templates/` | Per enabled intent a `batch/v1` CronJob, a Hermes config ConfigMap and a reports PVC; per enabled MCP server a Deployment, Service and NetworkPolicy (and a PVC for sr1); the token Secret |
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

## SEC contact

The `usa-top-company` skill reads SEC EDGAR from the Flame sandbox, and SEC refuses clients that do not name a contact. Set `sec.contact` to an email address (yours or your team's); the chart gives it to the runs as `ALPHASEEK_SEC_CONTACT` and the Flame tools pass it into the sandbox. Left empty, that skill's filing steps stop with a message and its packet is `failed`.

## MCP servers

The model also gets `train`, `search`, `status` and `stop` from the [`sr1`](../../mcps/sr1/README.md) server (Hermes names them `mcp_sr1_*`) and `crawl` from the [`crawler`](../../mcps/crawler/README.md) server (`mcp_crawler_crawl`). They are under `mcp:` in `values.yaml`, and the chart deploys every enabled one: a Deployment (one replica), a ClusterIP Service `<release>-<server>`, a NetworkPolicy that admits only pods of the release's namespace, and a PVC for sr1. It also writes them into the Hermes config as `http://<release>-<server>.<namespace>.svc:<port>/mcp` with the bearer token, so enabling or disabling a server is one value. `mcp.<server>.toolTimeout` is how long Hermes waits for a call.

Training and loaded search models live in the long-lived server, so a one-shot CronJob pod can start a job and exit.

### sr1 settings

`mcp.sr1.huggingface.token` publishes the trained models to `mcp.sr1.huggingface.namespace` and needs write access to it; it is also passed to the Flame executors as a constructor argument of the sr1 service so they can load private models. `mcp.sr1.huggingface.model` is the model's name: `train` without a `name` publishes `<namespace>/<model>`, and `search` answers with that model. `search` always searches the web (DuckDuckGo).

```sh
helm upgrade --install alphaseek helm/alphaseek -n alphaseek-system --set image.tag=TAG \
  --set intents.a-share.model.name=MODEL --set intents.a-share.model.baseUrl=https://HOST/v1 \
  --set intents.a-share.model.apiKey=... \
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
| `llm-api-key-<intent>` (the run sees `ALPHASEEK_LLM_API_KEY`) | `intents.<intent>.model.apiKey` (required for each enabled intent) | that intent's runs |
| `ALPHASEEK_MCP_TOKEN` | `mcp.token`, or generated | Hermes and the MCP servers |
| `HF_TOKEN` | `mcp.sr1.huggingface.token` | sr1 only |

Each pod reads only the keys it needs, as environment variables, with `secretKeyRef`: Hermes never sees the Hugging Face token and the crawler sees only the MCP token. Nothing secret goes into the Hermes config or a ConfigMap; the non-secret endpoint is `intents.<intent>.model.name` / `baseUrl`.

The MCP token is generated on the first install and kept on upgrades (the chart reads it back from the Secret). Set `mcp.token` to choose it or to rotate it; the pods restart on a change. Two caveats: `helm template` and a GitOps renderer cannot read the cluster, so they generate a new token on every render, and with them you should set `mcp.token`; and deleting the Secret regenerates the token on the next upgrade.

Keep the values out of git: use `--set` or a values file you do not commit.

The cluster also needs an image pull secret if the registry is private.

## Deploy

```sh
kubectl create namespace alphaseek-system
helm upgrade --install alphaseek helm/alphaseek -n alphaseek-system \
  --set image.tag=TAG --set intents.a-share.model.name=MODEL --set intents.a-share.model.baseUrl=https://HOST/v1 \
  --set intents.a-share.model.apiKey=...
kubectl -n alphaseek-system create job --from=cronjob/alphaseek-a-share a-share-manual   # test run
```

Reports land on the intent's PVC (`<release>-<intent>-data`, sized by `intents.<intent>.storage`) as `/opt/data/reports/<intent>/YYYY-MM-DD/report-YYYYMMDD-HHMMSSZ-<pod>.md`. The name carries the UTC date, the time, and the pod, and a file is never overwritten (a clash in the same second gets `-2`, `-3`, ...), so runs of an intent can share the volume. The a-share schedule is 16:30 Asia/Shanghai on weekdays; it does not know exchange holidays, so a holiday run reports the previous closed session.

## Shared Flame sandbox and session

Every run of a release shares one Flame sandbox and one session, named `alphaseek-sandbox-<namespace>-<release>` and `alphaseek-session-<namespace>-<release>` (the chart sets `ALPHASEEK_FLAME_ID`). Nothing closes them. Installed packages and files under `/tmp` carry over between runs, and a run does not pay to create them again. Runs can also see each other's files and queue on the one sandbox, and it holds an executor until you close it (`flmctl close -s <id>`). Details: [`tools/flame.md`](../../tools/flame.md).

## Add an intent

Add `intents/<name>/intent.md` (start from `intents/_template/intent.md`), rebuild and push the image, and add an entry under `intents:` in `values.yaml`:

```yaml
intents:
  a-share:
    enabled: true
    agent: hermes # the agent that runs the intent; only hermes for now
    schedule: "30 16 * * 1-5"
    timeZone: Asia/Shanghai
    model: {name: ..., baseUrl: ..., apiKey: ...} # each intent has its own model endpoint
    resources: {requests: {cpu: 500m, memory: 1Gi}, limits: {cpu: "2", memory: 4Gi}}
    storage: {size: 5Gi, storageClassName: ""} # the reports volume
```

## Status

Not applied to a cluster. Verify first: that the vendored example's executor code runs on your Flame cluster, that executors can install `mcps/sr1/src/pyproject.toml`, the Flame client config (including TLS) from inside the MCP pods, the image pull secret if a registry is private, the NetworkPolicy under your CNI, the base image name, that `uv pip install --target` into `/opt/alphaseek/pylibs` works against the Hermes Python, the Flame endpoint and TLS setup (the plugin loads in Hermes and works against `flamepy` 0.7.0's API, but has not met a live cluster), the `skills.external_dirs` layout, and the `key_env` config key.

# alphaseek Helm chart

Runs the research intents of AlphaSeek, an investment research platform built on [Flame](https://xflops.io), as Kubernetes CronJobs. Each run starts the AlphaSeek Hermes image, which carries the skills, `intents/`, `tools/`, and extra Python packages (flamepy), runs the intent defined in `intents/<name>/intent.md`, and writes the report to the data volume.

| Path | Purpose |
|---|---|
| `values.yaml` | Image, model endpoint, and the `intents:` list |
| `templates/` | PVC, Hermes config ConfigMap, one `batch/v1` CronJob per enabled intent |
| [`images/Dockerfile.hermes`](../../images/Dockerfile.hermes) | Image build: upstream Hermes plus skills, intents, tools, Python packages |

## Image

The [`ci.yaml`](../../.github/workflows/ci.yaml) workflow builds and publishes it as `docker.io/xflops/a7k-hermes`. To build it yourself, from the repository root:

```sh
docker build -f images/Dockerfile.hermes -t REGISTRY/a7k-hermes:TAG .
docker push REGISTRY/a7k-hermes:TAG   # then --set image.repository=REGISTRY/a7k-hermes
```

- Skills, intents, and tools are copied from `skills/`, `intents/`, and `tools/`. Hermes finds the skills through `skills.external_dirs` in the chart's config, so no GitHub token is needed at run time.
- Python packages come from the `PYTHON_PACKAGES` build arg (default `flamepy`, the newest release at build time), installed into `/opt/alphaseek/pylibs` and exposed through `PYTHONPATH`. Change the set with `--build-arg PYTHON_PACKAGES="flamepy==X pkg==Y"`; pin versions for reproducible production builds.
- Base image: `--build-arg HERMES_IMAGE=...` (default `nousresearch/hermes-agent:latest`; pin a tag or digest).

Adding or changing a skill, intent, tool, or package means rebuilding the image.

## Flame tools

Each run installs the `alphaseek-flame` Hermes plugin from [`tools/flame`](../../tools/flame) and the chart config enables it, giving the model three tools: `run` and `run_code` (stateful sandbox) and `run_codes` (stateless, concurrent). See [`tools/flame.md`](../../tools/flame.md). Point them at your cluster with `--set flame.endpoint=https://HOST:8080 --set flame.cacheEndpoint=grpcs://HOST:9090`. TLS files and tokens must come from the Secret or a mounted volume (`FLAME_CA_FILE`, `FLAME_CERT_FILE`, `FLAME_KEY_FILE`); the chart does not manage them yet.

## sr1 MCP

The model also gets `train`, `search`, `status` and `stop` from the sr1 MCP server (Hermes names them `mcp_sr1_*`), deployed on its own by the [`helm/mcps`](../mcps) chart (see [`mcps/sr1`](../../mcps/sr1/README.md)). The [`crawler`](../../mcps/crawler/README.md) server adds `crawl` (`mcp_crawler_crawl`). This chart only points Hermes at them: `mcp.<server>.url` in `values.yaml`, with the bearer token from `ALPHASEEK_MCP_TOKEN` in the Secret. CronJob pods carry the label the server's NetworkPolicy admits. Training and warm models live in the long-lived server, so a one-shot CronJob pod can start a job and exit.

## Secret

| Variable | Purpose |
|---|---|
| `ALPHASEEK_LLM_API_KEY` | Model endpoint key |
| `ALPHASEEK_MCP_TOKEN` | Bearer token for the MCP servers (same value as in the `helm/mcps` Secret) |

They are set as `model.apiKey` and `tokens.mcp`. The chart creates the Secret `<release>-tokens` from them. They reach the container as environment variables and never go into the Hermes config or ConfigMaps. The non-secret endpoint is `model.name` / `model.baseUrl`.

```sh
kubectl create namespace alphaseek
helm upgrade --install alphaseek helm/alphaseek -n alphaseek --set model.apiKey=... --set tokens.mcp="$TOKEN"
```

Keep the values out of git: use `--set` or a values file you do not commit.

The cluster also needs an image pull secret if the registry is private.

## Deploy

```sh
helm upgrade --install alphaseek helm/alphaseek -n alphaseek \
  --set image.tag=TAG --set model.name=MODEL --set model.baseUrl=https://HOST/v1
kubectl -n alphaseek create job --from=cronjob/alphaseek-a-share a-share-manual   # test run
```

Reports land on the PVC as `/opt/data/reports/<intent>/YYYY-MM-DD/report-YYYYMMDD-HHMMSSZ-<pod>.md`. The name carries the UTC date, the time, and the pod, and a file is never overwritten (a clash in the same second gets `-2`, `-3`, ...), so runs of an intent can share the volume. The a-share schedule is 16:30 Asia/Shanghai on weekdays; it does not know exchange holidays, so a holiday run reports the previous closed session.

## Shared Flame sandbox and session

Every run of a release shares one Flame sandbox and one session, named `alphaseek-sandbox-<namespace>-<release>` and `alphaseek-session-<namespace>-<release>` (the chart sets `ALPHASEEK_FLAME_ID`). Nothing closes them. Installed packages and files under `/tmp` carry over between runs, and a run does not pay to create them again. Runs can also see each other's files and queue on the one sandbox, and it holds an executor until you close it (`flmctl close -s <id>`). Details: [`tools/flame.md`](../../tools/flame.md).

## Add an intent

Add `intents/<name>/intent.md` (start from `intents/_template/intent.md`), rebuild and push the image, and add an entry under `intents:` in `values.yaml` with its schedule.

## Status

Not built or applied. Verify first: the base image name, that `uv pip install --target` into `/opt/alphaseek/pylibs` works against the Hermes Python, the Flame endpoint and TLS setup (the plugin loads in Hermes and works against `flamepy` 0.7.0's API, but has not met a live cluster), the `skills.external_dirs` layout, and the `key_env` config key.

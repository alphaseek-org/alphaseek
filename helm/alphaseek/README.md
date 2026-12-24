# alphaseek Helm chart

One chart for AlphaSeek, an investment research platform built on [Flame](https://xflops.io): the research intents as Argo CronWorkflows, and the long-lived [MCP servers](../../mcps/README.md) they call. Each run starts the AlphaSeek Hermes image, which carries `a7k/`, `intents/` (with any intent-local skills), `tools/`, and extra Python packages (flamepy), runs the intent defined in `intents/<name>/intent.md`, and writes the report to the data volume. The chart points Hermes at the MCP servers it deploys and generates their bearer token, so there is nothing to wire by hand.

| Path | Purpose |
|---|---|
| `values.yaml` | Images, Flame, the `mcp:` servers, and the `intents:` list with each intent's agent, model, resources and storage |
| `templates/` | Per intent a Hermes config ConfigMap and a reports PVC; the a-share Argo CronWorkflow (and, when `workflows.a-share-cpu` is set, the same intent without GPU: no sr1, flmweb search in place of deep search, no eval) and the workflows' service account; per MCP server a Deployment, Service and NetworkPolicy (and a PVC for sr1); the token Secret |
| [`images/Dockerfile.hermes`](../../images/Dockerfile.hermes), [`images/Dockerfile.mcps`](../../images/Dockerfile.mcps) | Image builds: Hermes plus research steps, intents, tools, Python packages; and every MCP server |

## Images

The [`ci.yaml`](../../.github/workflows/ci.yaml) workflow builds both images from the same commit and publishes them as `docker.io/xflops/a7k-hermes` and `docker.io/xflops/a7k-mcps`, so they share one tag: `image.tag`. To build them yourself, from the repository root:

```sh
docker build -f images/Dockerfile.hermes -t REGISTRY/a7k-hermes:TAG .
docker build -f images/Dockerfile.mcps -t REGISTRY/a7k-mcps:TAG .
# then --set image.hermes=REGISTRY/a7k-hermes --set image.mcps=REGISTRY/a7k-mcps --set image.tag=TAG
```

- Research steps, intents (with their optional practices and skills), and tools are copied from `a7k/`, `intents/`, and `tools/`. The runner adds only the running intent's local skill directory to `skills.external_dirs`; evaluation and improvement use their own step-local references and scripts directly. No GitHub token is needed at run time.
- Python packages come from the `PYTHON_PACKAGES` build arg (default `flamepy>=0.8.0`, the newest compatible release at build time), installed into `/opt/alphaseek/pylibs` and exposed through `PYTHONPATH`. Change the set with `--build-arg PYTHON_PACKAGES="flamepy==X pkg==Y"`; pin versions for reproducible production builds.
- Base image: `--build-arg HERMES_IMAGE=...` (default `nousresearch/hermes-agent:latest`; pin a tag or digest).

Adding or changing a skill, intent, tool, or package means rebuilding the image.

## Flame tools

Each run installs the `alphaseek-flame` Hermes plugin from [`tools/flame`](../../tools/flame) and the chart config enables it, giving the model three tools: `run` and `run_code` (stateful sandbox) and `run_codes` (stateless, concurrent). See [`tools/flame.md`](../../tools/flame.md). Point them at your cluster with `--set flame.endpoint=https://HOST:8080 --set flame.cacheEndpoint=grpcs://HOST:9090`. TLS files and tokens must come from the Secret or a mounted volume (`FLAME_CA_FILE`, `FLAME_CERT_FILE`, `FLAME_KEY_FILE`); the chart does not manage them yet.

## Support email

`support.email` is who to contact about this deployment, for the outside services that ask for it. A skill that reads SEC EDGAR from the Flame sandbox, and SEC refuses clients that do not name a contact, so it defaults to `support@xflops.io`; set your own when you deploy this for others. The chart gives it to the runs as `ALPHASEEK_SUPPORT_EMAIL` and the Flame tools pass it into the sandbox. Set to empty, that skill's filing steps stop with a message and its packet is `failed`.

## MCP servers

The model also gets `train`, `search`, `status` and `stop` from the [`sr1`](../../mcps/sr1/README.md) server (Hermes names them `mcp_sr1_*`) and `crawl` and `search` from the [`flmweb`](../../mcps/flmweb/README.md) server (`mcp_flmweb_crawl`, `mcp_flmweb_search`). They are under `mcp:` in `values.yaml`, and the chart deploys every enabled one: a Deployment (one replica), a ClusterIP Service `<release>-<server>`, a NetworkPolicy that admits only pods of the release's namespace, and a PVC for sr1. It also writes them into the Hermes config as `http://<release>-<server>.<namespace>.svc:<port>/mcp` with the bearer token, so enabling or disabling a server is one value. `mcp.<server>.toolTimeout` is how long Hermes waits for a call.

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

`flame.endpoint` and `flame.cacheEndpoint` are optional environment overrides for the servers and the Hermes tools. For mutual TLS, set `flame.tlsSecret` to an existing Secret in the release namespace with `ca.crt`, `tls.crt` and `tls.key`. Hermes, flmweb and sr1 mount it read-only. Keep private keys out of `flame.config`, which is stored in a ConfigMap.

### Operations

- One server owns the Flame application, the training runs and the search models, so there is one replica and the strategy is `Recreate`. A pod restart ends running jobs and unloads the search models; `terminationGracePeriodSeconds` lets the server close its Flame sessions first
- flmweb has no state: no PVC, and it fetches pages on Flame executors and runs its DuckDuckGo searches in its own pod (which needs outbound access), so put the egress restriction on the executors' network (block private ranges), since the fetcher's checks cannot close a DNS-rebinding race
- A search model's session stays open, and holds a GPU, until the server exits; at most two are loaded, and a third is refused, not swapped in
- One training job runs at a time. `mcp.sr1.rl.trainers` (default 4) is the number of GPU trainers of that job, a gang; rollout executors are not configured: the job starts one and Flame autoscales them. Both are server-wide because the services are declared with the `@service` decorator, which fixes them at import

## Secret

The chart creates the Secret `<release>-tokens`:

| Key | Value | Read by |
|---|---|---|
| `llm-api-key-<model>` (the run sees `ALPHASEEK_LLM_API_KEY` for an intent's first model and `ALPHASEEK_LLM_API_KEY_<MODEL>` for its fallbacks) | `models.<model>.apiKey` (required for each model) | the runs of the intents that use that model |
| `ALPHASEEK_MCP_TOKEN` | `mcp.token`, or generated | Hermes and the MCP servers |
| `HF_TOKEN` | `mcp.sr1.huggingface.token` | sr1 only |

Each pod reads only the keys it needs, as environment variables, with `secretKeyRef`: Hermes never sees the Hugging Face token and flmweb sees only the MCP token. Nothing secret goes into the Hermes config or a ConfigMap; the non-secret endpoint is `models.<model>.name` / `baseUrl`.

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

Reports land on the intent's PVC (`<release>-<intent>-data`, sized by `intents.<intent>.storage`) in the run's workspace, `/opt/data/workspace/report/<intent>/<run>/`: one directory for each run, named with the UTC date, the time and the pod, and never reused (a clash in the same second gets `-2`, `-3`, ...), so runs of an intent can share the volume. The agent works in that workspace, so the steps, intents and reports are relative paths for it (`a7k/`, `intents/`, `report/`). The a-share schedule is 16:30 Asia/Shanghai on weekdays; it does not know exchange holidays, so a holiday run reports the previous closed session.

## The a-share workflow: run with explore, evaluate with challenge, then improve

The chart needs Argo Workflows and its CRDs (the [platform installer](../../scripts/install-platform.sh) installs them). [`templates/workflows/a-share.yaml`](templates/workflows/a-share.yaml) is an Argo CronWorkflow named `<release>-a-share`, scheduled by `workflows.a-share` in the values, and it is specific to a-share. Another workflow gets its own template file. The chart also creates the service account the workflows run as, `argo-workflow` (the name Argo's own chart binds its workflow role to). The steps do not read each other's reports, so they run in three stages, the steps of a stage side by side. All of them work on one run, named after the workflow (`ALPHASEEK_RUN={{workflow.name}}`), in the a-share reports volume:

0. **prepare** (a short step before them): makes the run's directory in the reports volume as the Hermes user, so that the pods that mount the volume side by side do not have the kubelet make the mount point as root.
1. **run** and **epsilon**, side by side.
   - **run**: the intent, in the Hermes container. A failed run is still assessed (`continueOn`); a pod the node evicted is run once more, in the same run directory.
   - **epsilon**: the `a7k/epsilon` intent explores overlooked candidates from the intent's target alone, including ones that may fail its criteria. It writes `epsilon.md`, `epsilon_evidence.md` and `epsilon_handoff.md` in the run's directory, with each candidate's fit and the evidence that would justify reconsideration. It does not see the run's selection; new evidence must respect the cutoff.
2. **eval** and **oppo**, side by side, when both of the first stage have ended.
   - **eval**: the `a7k/eval` intent (with its own `models`, like every intent). It measures with `a7k/eval/scripts/eval_run.py`, which checks the run's files, ledgers, buy plan and time, then reads the whole report: the final report and its plan, and every sub-report with its evidence and handoff. It writes `eval.json`, `eval.md`, `eval_evidence.md` and `eval_handoff.md` in the run's directory. It reads nothing from sr1 and starts nothing.
   - **oppo**: the `a7k/oppo` intent challenges the research result using its evidence (not the evaluation, which is made at the same time). It writes `oppo.md`, `oppo_evidence.md` and `oppo_handoff.md` in the run's directory, recording opposing interpretations, contradictions and evidence gaps without rewriting the report or manufacturing disagreement.
3. **improve**: the `a7k/improve` intent reads the run's reports, the evaluation, the opposition and the exploration, and writes its proposals under `proposals/` in the run's directory, for review. The workflow does not apply them: applying changes the intent tree of one pod and does not persist into another pod's image; the local `a7k/local.sh` applies them in a container, on a copy of the intents.

Each step uses its own `intents.<step>.models`, resources and ConfigMap, and a data PVC of its own that holds only the Hermes state of the step (no reports), and mounts the a-share reports read-write at `report/a-share/` in its workspace. **The reports volume is ReadWriteOnce, and the steps of a stage mount it at the same time**, which a volume can only do from one node: every step pod has a `podAffinity` (`alphaseek.sameNodeAsWorkflow`) to the other pods of its workflow, so that they land on one node. A stage can wait (Pending) when that node is full; give the reports volume an access mode of ReadWriteMany (a storage class that supports it) if that is a problem. The steps of a stage write different files, so they do not overwrite each other. A step writes `oppo.md` or `epsilon.md` into the run's directory, replacing the file of an earlier submission of the same run. Opposition and exploration each have a 30-minute intent budget and a 3,600-second pod deadline. The CPU-only workflow remains execution only.

## Shared Flame sandbox and session

Every run of a release shares one Flame sandbox and one session, named `alphaseek-sandbox-<namespace>-<release>` and `alphaseek-session-<namespace>-<release>` (the chart sets `ALPHASEEK_FLAME_ID`). Nothing closes them. Installed packages and files under `/tmp` carry over between runs, and a run does not pay to create them again. Runs can also see each other's files and queue on the one sandbox, and it holds an executor until you close it (`flmctl close -s <id>`). Details: [`tools/flame.md`](../../tools/flame.md).

## Add an intent

Add `intents/<name>/intent.md` and `practice.md` (start from `intents/_template/`; the skills of the intent go in `intents/<name>/skills/`), rebuild and push the image, and add an entry under `intents:` in `values.yaml`. To schedule it, write a workflow template for it in `templates/` (see `workflows/a-share.yaml`) and give it a schedule under `workflows:`:

```yaml
intents:
  a-share:
    agent: hermes # the agent that runs the intent; only hermes for now
    models: [default] # keys of `models`: the first is the primary LLM endpoint, the others are fallbacks tried in order
    resources: {requests: {cpu: 500m, memory: 1Gi}, limits: {cpu: "2", memory: 4Gi}}
    storage: {size: 5Gi, storageClassName: ""} # the reports volume
```

## Status

Not applied to a cluster. Verify first: that the vendored example's executor code runs on your Flame cluster, that executors can install `mcps/sr1/src/pyproject.toml`, the Flame client config (including TLS) from inside the MCP pods, the image pull secret if a registry is private, the NetworkPolicy under your CNI, the base image name, that `uv pip install --target` into `/opt/alphaseek/pylibs` works against the Hermes Python, the Flame endpoint and TLS setup (the plugin loads in Hermes and works against `flamepy` 0.7.0's API, but has not met a live cluster), the intent-local `skills.external_dirs` layout, and the `key_env` config key.

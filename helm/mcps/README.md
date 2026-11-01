# alphaseek-mcps Helm chart

Dedicated, long-lived deployments of the [MCP servers](../../mcps/README.md) of AlphaSeek, an investment research platform built on [Flame](https://xflops.io), separate from the Hermes CronJobs in `helm/alphaseek`. Per enabled server it creates a Deployment (one replica), a ClusterIP Service, a PVC, and a NetworkPolicy that admits only pods labelled `alphaseek.org/mcp-client: "true"`. The Hermes chart sets that label on its pods. Servers: [`sr1`](../../mcps/sr1/README.md), [`crawler`](../../mcps/crawler/README.md).

## Secret

`tokens.mcp` (required) is the bearer token of every server and `servers.sr1.huggingface.token` is the Hugging Face token of sr1. The chart creates the Secret `<release>-tokens` from them. Each pod reads only what it needs as environment variables, so the crawler never sees the Hugging Face token.

```sh
helm upgrade --install mcps helm/mcps -n alphaseek --set tokens.mcp="$TOKEN" \
  --set servers.sr1.huggingface.namespace=NAMESPACE --set servers.sr1.huggingface.model=a7k-sr1 \
  --set servers.sr1.huggingface.token="$HF_TOKEN"
```

Or in a values file that stays out of git:

```yaml
tokens:
  mcp: ...
servers:
  sr1:
    huggingface:
      namespace: ...
      model: a7k-sr1
      token: ...
```

The token needs write access to the namespace: it publishes the trained models, and it is also passed to the Flame executors as a constructor argument of the sr1 service so they can load private models. `model` is the default name: `train` without a `name` publishes `<namespace>/<model>`, and `search` without a `model` uses it.

## Flame client config

The server embeds `flamepy.app`, which reads `~/.flame/flame.yaml`; package storage can only be set there. Put the whole client config in `flame.config` and the chart mounts it:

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

`flame.endpoint` and `flame.cacheEndpoint` are optional environment overrides. TLS files and tokens must come from the image or a mounted volume; the chart does not manage them yet.

## Deploy

One image, `docker.io/xflops/a7k-mcps` (built by the [`ci.yaml`](../../.github/workflows/ci.yaml) workflow from [`images/Dockerfile.mcps`](../../images/Dockerfile.mcps)), holds every server; each Deployment starts its server with a command. To build it yourself: `docker build -f images/Dockerfile.mcps -t REGISTRY/a7k-mcps:TAG .` (from the repository root), then `--set image.repository=REGISTRY/a7k-mcps`.

```sh
helm upgrade --install mcps helm/mcps -n alphaseek --set image.tag=TAG \
  --set servers.sr1.huggingface.namespace=NAMESPACE \
  --set servers.sr1.deepSearch.model=NAMESPACE/MODEL --set servers.sr1.deepSearch.corpusDataset=OWNER/CORPUS \
  --set-file flame.config=flame.yaml
```

The server is then at `http://mcps-sr1.alphaseek.svc:8080/mcp` (release `mcps`). Point Hermes at it with `mcp.sr1.url` in the `helm/alphaseek` values.

## Operations

- One server owns the Flame application, the training runs and the warm search models, so there is one replica and the strategy is `Recreate`. A pod restart ends running jobs and unloads warm models; `terminationGracePeriodSeconds` lets the server close its Flame sessions first
- The crawler has no state: no PVC, and it fetches pages on Flame executors, so put the egress restriction on the executors' network (block private ranges), since the fetcher's checks cannot close a DNS-rebinding race
- Warm search models hold a GPU: tune `deepSearch.idleSeconds`, `deepSearch.maxModels` and `maxJobs`
- `trainers` and `rollouts` are server-wide because the services are declared with the `@service` decorator, which fixes them at import

## Status

Not applied to a cluster. Verify first: that the vendored example's executor code runs on your Flame cluster, that executors can install `src/pyproject.toml`, the Flame client config (including TLS) from inside the pod, the image pull secret if the registry is private, and the NetworkPolicy under your CNI.

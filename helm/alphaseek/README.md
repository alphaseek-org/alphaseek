# AlphaSeek Helm chart

The chart deploys one native Kubernetes CronJob for A-share research, the [stocks MCP server](../../mcps/stocks/README.md) with its cache PVC, and the configuration and credentials they use. A scheduled Job starts a single coordinator pod. Hermes follows the workflow skill and delegates to remote Hermes roles through Flame agent sessions.

## Before installing

- Use Kubernetes 1.27 or later for CronJob time zone support. The default schedule is 16:30 Asia/Shanghai on weekdays, including exchange holidays. Late starts are allowed for one hour. The schedule skips overlapping Jobs of the same CronJob and keeps the last three successes and three failures. Manually created Jobs are independent.
- Build the [Hermes image](../../images/Dockerfile.hermes) and [MCP image](../../images/Dockerfile.mcps) with the same tag. The coordinator and remote roles use the same Hermes image. Flame workers need to be able to pull it and reach the model and any required tools.
- Set `shared.nfs.server` and `shared.nfs.path` to the exact directory backing the Ready writable volume named by `flame.volume`. Account for any subdirectory created by the volume driver. Kubernetes mounts that directory at `/shared`. The coordinator and remote users need permission to create and read each other's files. The remote process drops privileges to the coordinator-created run directory owner, falling back to the image UID/GID 10000 for root IDs. A startup probe verifies bidirectional visibility. Keep generated skills and reports on this storage across Jobs.
- Set `flame.config` to a non-secret SDK configuration, or use `flame.endpoint` and `flame.cacheEndpoint`. An optional `flame.credentialsSecret` is mounted at `/etc/alphaseek/flame-tls` and sets `FLAME_CA_FILE`, `FLAME_CERT_FILE` and `FLAME_KEY_FILE`. The previous `flame.tlsSecret` remains a fallback.
- Stocks accepts requests from pods in the release namespace. If Flame workloads run in another Kubernetes namespace, list it in `mcp.stocks.allowedNamespaces` as needed. Verify DNS and network reachability of the in-cluster stocks Service from remote roles.
- Supply `models.default.name`, `models.default.baseUrl`, and `models.default.apiKey` in a private values file. The chart stores model keys, the optional `web.firecrawlApiKey`, and the generated or supplied `mcp.token` in a Secret. Set a stable MCP token for offline renderers that cannot read existing Secrets.

## Install and verify

From the repository root, render first with your deployment values. Keep schedules suspended during the manual test.

```sh
helm lint helm/alphaseek -f private-values.yaml
helm upgrade --install a7k helm/alphaseek -n a7k-system --create-namespace \
  -f private-values.yaml --set workflows.a-share.suspend=true
kubectl -n a7k-system create job --from=cronjob/a7k-a-share a7k-check-001
kubectl -n a7k-system logs -f job/a7k-check-001
```

Choose a fresh Job name each time. Its name becomes the run ID. Check the goal from `intents/a-share/goal.md`, the frozen snapshot, separate task outputs and the final report under `/shared/report/a-share/<run>/`. Enable the schedule by setting `workflows.a-share.suspend=false` on the next Helm upgrade with the same values. A failed Job is retained for inspection without automatic pod retries.

## Cutover

Suspend the old Argo trigger and drain running workflows before upgrading. Back up legacy reports and intents. A connected Helm upgrade retains release-owned legacy report and sr1 claims but does not import their contents into NFS. Migrate any needed files separately. Offline rendering cannot inspect these claims. Check that the previous schedule slot is outside its one-hour late-start window before enabling the new schedule if the old trigger already handled it. For rollback, suspend and drain the CronJob before restoring the previous release. The chart needs no workflow CRDs or workflow executor RBAC.

The optional `-cpu` Hermes configuration is available only for [Compose rendering](../../compose/render.sh). It does not create another scheduled Job.

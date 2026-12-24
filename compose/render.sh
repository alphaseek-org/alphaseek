#!/bin/sh
# Renders the Hermes config and the tool list of the a-share-cpu workflow from the Helm chart into compose/hermes/,
# so compose.yaml runs the same config as the chart: Hermes native web tools, the Flame terminal backend and the stocks server.
# Usage: compose/render.sh   (needs helm and python3 with PyYAML)
set -eu
cd "$(dirname "$0")/.."
out=compose/hermes
mkdir -p "$out"
helm template a7k helm/alphaseek --namespace local --show-only templates/configmap.yaml \
  --set models.default.name='${ALPHASEEK_LLM_MODEL}' \
  --set models.default.baseUrl='${ALPHASEEK_LLM_BASE_URL}' \
  --set shared.nfs.server=unused --set shared.nfs.path=/unused --set models.default.apiKey=unused \
  --set models.default.apiMode='${ALPHASEEK_LLM_API_MODE}' \
  --set flame.volume='${ALPHASEEK_FLAME_VOLUME}' \
  --set 'workflows.a-share-cpu.schedule=0 0 * * *' |
python3 -c '
import re, sys, yaml
for doc in yaml.safe_load_all(sys.stdin):
    if doc and doc["metadata"]["name"] == "a7k-a-share-hermes-cpu":
        for name in ("config.yaml", "tools.md"):
            text = doc["data"][name]
            # the chart reaches a server at <release>-<server>.<namespace>.svc; compose names the service <server>
            text = re.sub(r"http://a7k-([a-z0-9]+)\.local\.svc:", r"http://\1:", text)
            with open(sys.argv[1] + "/" + name, "w") as f:
                f.write(text)
        break
else:
    sys.exit("no a7k-a-share-hermes-cpu ConfigMap")
' "$out"
echo "wrote $out/config.yaml and $out/tools.md"

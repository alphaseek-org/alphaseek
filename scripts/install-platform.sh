#!/bin/sh
# Prepare the AlphaSeek namespace and install Prometheus if needed.
#
#   install-platform.sh [--prometheus-namespace prometheus-system]
#                       [--alphaseek-namespace a7k-system] [--dry-run] [--uninstall]
#
# Uninstall only removes a release in a namespace marked by this script.
set -eu

PROMETHEUS_CHART_VERSION="${PROMETHEUS_CHART_VERSION:-92.17.0}" # kube-prometheus-stack, operator v0.94.2

alphaseek_ns=a7k-system
prometheus_ns=prometheus-system
dry_run=0
uninstall=0

while [ $# -gt 0 ]; do
  case "$1" in
    --alphaseek-namespace) alphaseek_ns="${2:?--alphaseek-namespace needs a value}"; shift 2 ;;
    --prometheus-namespace) prometheus_ns="${2:?--prometheus-namespace needs a value}"; shift 2 ;;
    --dry-run) dry_run=1; shift ;;
    --uninstall) uninstall=1; shift ;;
    -h | --help) sed -n '2,7p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

command -v kubectl > /dev/null || { echo "kubectl is required" >&2; exit 2; }
command -v helm > /dev/null || { echo "helm is required" >&2; exit 2; }

# Run a command, or only print it with --dry-run.
run() {
  if [ "$dry_run" -eq 1 ]; then
    echo "[dry-run] $*"
  else
    "$@"
  fi
}

MARK=alphaseek.org/installed-by
MARK_VALUE=install-platform.sh
marked() { [ "$(kubectl get namespace "$1" -o "jsonpath={.metadata.annotations.alphaseek\\.org/installed-by}" 2> /dev/null)" = "$MARK_VALUE" ]; }
mark() { run kubectl annotate namespace "$1" "$MARK=$MARK_VALUE" --overwrite; }
have_crd() { kubectl get crd "$1" > /dev/null 2>&1; }
have_release() { helm status "$1" -n "$2" > /dev/null 2>&1; }

echo "kubectl context: $(kubectl config current-context 2> /dev/null || echo unknown)"

if [ "$uninstall" -eq 1 ]; then
  if ! have_release kube-prometheus-stack "$prometheus_ns"; then
    echo "prometheus: no release kube-prometheus-stack in $prometheus_ns"
  elif marked "$prometheus_ns"; then
    run helm uninstall kube-prometheus-stack -n "$prometheus_ns"
  else
    echo "prometheus: the release in $prometheus_ns was not installed by this script; leaving it"
  fi
  echo "the Prometheus Operator CRDs are kept"
  exit 0
fi

if [ "$dry_run" -eq 1 ]; then
  echo "[dry-run] kubectl create namespace $alphaseek_ns (if missing)"
elif ! kubectl get namespace "$alphaseek_ns" > /dev/null 2>&1; then
  kubectl create namespace "$alphaseek_ns"
fi

# Prometheus. Left alone when the cluster already has a Prometheus Operator, whoever installed it.
if have_crd prometheuses.monitoring.coreos.com || have_crd prometheusagents.monitoring.coreos.com; then
  echo "prometheus: the cluster already has a Prometheus Operator (and its release is not touched); not installing another"
else
  echo "prometheus: installing kube-prometheus-stack $PROMETHEUS_CHART_VERSION into $prometheus_ns"
  run helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
  run helm repo update prometheus-community
  run helm upgrade --install kube-prometheus-stack prometheus-community/kube-prometheus-stack \
    --version "$PROMETHEUS_CHART_VERSION" -n "$prometheus_ns" --create-namespace \
    --set grafana.enabled=false --set alertmanager.enabled=false \
    --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false --wait --timeout 600s
  mark "$prometheus_ns"
fi

echo "done. Next: helm upgrade --install alphaseek helm/alphaseek -n $alphaseek_ns ..."

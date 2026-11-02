#!/bin/sh
# Install what the AlphaSeek chart needs from the cluster: Argo Workflows and Prometheus.
#
#   install-platform.sh [--argo-namespace argo-system] [--prometheus-namespace prometheus-system]
#                       [--alphaseek-namespace alphaseek-system] [--dry-run] [--uninstall]
#
# It checks for each and installs it when it is missing; idempotent. It prints the kubectl context first. Argo
# Workflows goes into its own namespace, with a controller that only watches the workflow namespace, no web UI, and
# requests for the executor containers (init and wait) that every workflow pod carries: a pod using more of any
# resource than it requests is evicted first when a node runs low on disk, and those containers requested nothing.
# Prometheus (kube-prometheus-stack) goes into its own namespace. A cluster that already has either (their CRDs
# exist) keeps its own, and any release this script did not install is never upgraded or uninstalled. What it installs is marked with the namespace annotation
# alphaseek.org/installed-by=install-platform.sh, and --uninstall only removes marked releases. The CRDs of both stay
# when they are uninstalled, as their charts keep them.
set -eu

ARGO_CHART_VERSION="${ARGO_CHART_VERSION:-2.0.15}"            # Argo Workflows v4.1.6
PROMETHEUS_CHART_VERSION="${PROMETHEUS_CHART_VERSION:-92.17.0}" # kube-prometheus-stack, operator v0.94.2

argo_ns=argo-system
alphaseek_ns=alphaseek-system
prometheus_ns=prometheus-system
dry_run=0
uninstall=0

while [ $# -gt 0 ]; do
  case "$1" in
    --argo-namespace) argo_ns="${2:?--argo-namespace needs a value}"; shift 2 ;;
    --alphaseek-namespace) alphaseek_ns="${2:?--alphaseek-namespace needs a value}"; shift 2 ;;
    --prometheus-namespace) prometheus_ns="${2:?--prometheus-namespace needs a value}"; shift 2 ;;
    --dry-run) dry_run=1; shift ;;
    --uninstall) uninstall=1; shift ;;
    -h | --help) sed -n '2,15p' "$0"; exit 0 ;;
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
  if ! have_release argo "$argo_ns"; then
    echo "argo: no release in $argo_ns"
  elif marked "$argo_ns"; then
    run helm uninstall argo -n "$argo_ns"
  else
    echo "argo: the release in $argo_ns was not installed by this script; leaving it"
  fi
  if ! have_release kube-prometheus-stack "$prometheus_ns"; then
    echo "prometheus: no release kube-prometheus-stack in $prometheus_ns"
  elif marked "$prometheus_ns"; then
    run helm uninstall kube-prometheus-stack -n "$prometheus_ns"
  else
    echo "prometheus: the release in $prometheus_ns was not installed by this script; leaving it"
  fi
  echo "the CRDs of Argo Workflows and the Prometheus Operator are kept"
  exit 0
fi

# Argo Workflows. A release of ours is upgraded; CRDs somebody else installed are left alone.
if have_release argo "$argo_ns"; then
  echo "argo: release found in $argo_ns, upgrading to chart $ARGO_CHART_VERSION"
elif have_crd workflows.argoproj.io; then
  echo "argo: the Workflow CRD exists and no release 'argo' in $argo_ns, so Argo Workflows is installed by someone else; not touching it"
  argo_skip=1
else
  echo "argo: installing chart $ARGO_CHART_VERSION into $argo_ns, watching $alphaseek_ns"
fi
if [ "${argo_skip:-0}" -eq 0 ]; then
  run helm repo add argo https://argoproj.github.io/argo-helm --force-update
  run helm repo update argo
  run helm upgrade --install argo argo/argo-workflows --version "$ARGO_CHART_VERSION" -n "$argo_ns" --create-namespace \
    --set "controller.workflowNamespaces={$alphaseek_ns}" --set server.enabled=false \
    --set executor.resources.requests.cpu=10m --set executor.resources.requests.memory=32Mi \
    --set executor.resources.requests.ephemeral-storage=128Mi --wait --timeout 300s
  mark "$argo_ns"
fi

# The namespace the workflows run in; the AlphaSeek chart creates the workflow service account in it.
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

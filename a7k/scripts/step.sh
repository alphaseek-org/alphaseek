#!/bin/sh
# One step of the workflow on this machine: a7k/scripts/step.sh STEP [NAME] (the workflow, a7k/workflow.yaml, calls it).
# The environment (Dagu passes the parameters of the workflow, no other variable): INTENT, RUN (the run of the round, ALPHASEEK_RUN),
# ROOT (names the status directory of the whole workflow), CONFIG (plan.py's: a path, none, or empty for a7k/config.json) and
# RUNNER (A7K_LOCAL_RUNNER).
#
# The step is its own container, started with `podman compose` from compose.yaml (`compose run`, the a7k-hermes image), with
#   - a Hermes home of its own, the volume a7k_home_<step>[-<name>]: two Hermes processes cannot share one (the gateway lock),
#   - a Flame sandbox id of its own, a7k-local-<step>[-<name>], so the steps do not share a sandbox,
# while all of them share the reports, work/data/<intent>/<run>/ on the host (A7K_REPORTS, the bind mount of compose.yaml), and
# the intents, work/intents/ (A7K_INTENTS) mounted over the image's.
#
# NAME is a model of a7k/config.json (plan.py): the step runs with that model's ALPHASEEK_LLM_MODEL, _API_MODE and _BASE_URL.
# eval, oppo and epsilon, which run once per model, work on a private copy of the reports and what they wrote is put into the run
# as <run>/<step>-<name>/ when they end, so the variants never overwrite one another. The status of the step (the key of it
# is the step, or step-name) is kept in $A7K_TMP/status/$ROOT/<run>/ for the apply gate and for verdict.sh.
#
# apply (a container of its own, scripts/apply.sh --partial) runs only when an evaluation and the improve step both succeeded
# and the improve step left proposals; a failed oppo or epsilon step does not block it.
#
# Also read when set (a direct call): A7K_REPORTS (default work/data), A7K_INTENTS (work/intents), A7K_TMP (work/tmp),
# A7K_COMPOSE (default `podman compose`). RUNNER is a command that runs the step in place of the container: `RUNNER STEP INTENT`,
# with ALPHASEEK_RUN set, and for a variant ALPHASEEK_LLM_MODEL, A7K_VARIANT and A7K_STEP_REPORTS (the tests use it).
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
step="${1:?usage: a7k/scripts/step.sh STEP [NAME]}"
name="${2:--}"
intent="${INTENT:?INTENT is required}"
export ALPHASEEK_RUN="${RUN:?RUN is required}"
reports_base="${A7K_REPORTS:-$root/work/data}"
reports="$reports_base/$intent"
intents="${A7K_INTENTS:-$root/work/intents}"
tmp="${A7K_TMP:-$root/work/tmp}"
compose="${A7K_COMPOSE:-podman compose}"
runner="${RUNNER:-${A7K_LOCAL_RUNNER:-}}"
status="$tmp/status/${ROOT:-local}/$ALPHASEEK_RUN" # one directory for each run of the workflow
mkdir -p "$status"

case "$step:$name" in
  eval:- | oppo:- | epsilon:- | exec:* | improve:* | apply:*) key="$step" ;;
  *) key="$step-$name" ;;
esac

container_step() { # STEP: the step in a container of its own
  cname="$1${A7K_VARIANT:+-$A7K_VARIANT}"
  # a home that is new has a workspace/ that the reports mount made, owned by root: give it to the container's user
  podman run --rm --user 0 --entrypoint sh -v "a7k_home_$cname:/opt/data" "docker.io/xflops/a7k-hermes:${IMAGE_TAG:-latest}" \
    -c 'mkdir -p /opt/data/workspace && chown 10000:10000 /opt/data/workspace' || return $?
  A7K_REPORTS="${A7K_STEP_REPORTS:-$reports_base}" A7K_HOME_VOLUME="a7k_home_$cname" ALPHASEEK_FLAME_ID="a7k-local-$cname" \
    STEP="$1" \
    $compose -f "$root/compose.yaml" --profile run run --rm -T --no-deps \
    -e "ALPHASEEK_RUN=$ALPHASEEK_RUN" -v "$intents:/opt/alphaseek/intents" run
}
[ -n "$runner" ] || runner=container_step

settings() { # the model of this step, when the config names one
  row="$("$here/plan.py" row "$step" "$name" "${CONFIG:-}")" || exit $?
  model="$(printf '%s' "$row" | cut -f1)"
  mode="$(printf '%s' "$row" | cut -f2)"
  url="$(printf '%s' "$row" | cut -f3)"
  [ "$model" = - ] || export ALPHASEEK_LLM_MODEL="$model"
  [ "$mode" = - ] || export ALPHASEEK_LLM_API_MODE="$mode"
  [ "$url" = - ] || export ALPHASEEK_LLM_BASE_URL="$url"
}

if [ "$step" = apply ]; then
  ok() { [ "$(cat "$status/$1" 2> /dev/null || echo 1)" = 0 ]; }
  evaluated=""
  for f in "$status"/eval "$status"/eval-*; do [ ! -e "$f" ] || ! ok "$(basename "$f")" || evaluated=1; done
  if [ -z "$evaluated" ]; then
    echo "workflow $intent: apply skipped (the evaluation did not complete)"
    exit 0
  elif ! ok improve; then
    echo "workflow $intent: apply skipped (improvement did not complete)"
    exit 0
  elif [ ! -d "$reports/$ALPHASEEK_RUN/proposals" ]; then
    echo "workflow $intent: apply skipped (the improve step left no proposals)"
    exit 0
  fi
fi

echo "workflow $intent: $key"
if [ "$key" = "$step" ]; then # one run of the step, on the shared reports
  (
    settings
    "$runner" "$step" "$intent"
  )
  code=$?
else
  # a private copy of the reports: the step writes where it likes, and what it wrote is put into the run afterwards
  scratch="$tmp/$ALPHASEEK_RUN/$key"
  rm -rf "$scratch"
  mkdir -p "$scratch/$intent"
  [ ! -d "$reports" ] || cp -R "$reports/." "$scratch/$intent/"
  chmod -R a+rwX "$scratch"
  stamp="$scratch.stamp"
  touch "$stamp"
  (
    settings
    export A7K_VARIANT="$name" A7K_STEP_REPORTS="$scratch"
    "$runner" "$step" "$intent"
  )
  code=$?
  if [ -d "$scratch/$intent/$ALPHASEEK_RUN" ]; then
    (cd "$scratch/$intent/$ALPHASEEK_RUN" && find . -type f -newer "$stamp") | while IFS= read -r f; do
      mkdir -p "$(dirname "$reports/$ALPHASEEK_RUN/$key/$f")"
      cp "$scratch/$intent/$ALPHASEEK_RUN/$f" "$reports/$ALPHASEEK_RUN/$key/$f"
    done
  fi
  rm -rf "$scratch" "$stamp" 2> /dev/null
  rmdir "$tmp/$ALPHASEEK_RUN" 2> /dev/null
fi
echo "$code" > "$status/$key"
[ "$code" -eq 0 ] || echo "workflow $intent: $key failed with status $code" >&2
exit "$code"

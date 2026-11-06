#!/bin/sh
# The workflow of an intent on one machine: a7k/local.sh INTENT [ROUNDS] runs, ROUNDS times (default 1), these stages:
#   exec with epsilon (side by side), then eval with oppo (side by side), then improve, then apply.
# The steps do not read each other's reports, and all of them work on the run this round names (ALPHASEEK_RUN).
#
# Run it on the host, not in a container. Each step is its own container, started with `podman compose` from compose.yaml
# (`compose run`, the a7k-hermes image), with
#   - a Hermes home of its own, the volume a7k_home_<step>: two Hermes processes cannot share one (the gateway lock), and
#   - a Flame sandbox id of its own, a7k-local-<step>, so the steps do not share a sandbox,
# while all of them share
#   - the reports, work/data/<intent>/<run>/ on the host (A7K_REPORTS; the bind mount of compose.yaml): the history of
#     the runs, which every step reads and adds to, and
#   - the intents, work/intents/ (A7K_INTENTS), mounted over the image's. An intent is copied there from the checkout
#     the first time it is run and then kept: the apply step, a container of its own, puts the proposals of the improve
#     step into work/intents/<intent>/ (scripts/apply.sh --partial: only the intent's own files in intents/ are changed,
#     what does not apply is left, nothing is committed or pushed), so every later round, and later invocation of this
#     script, runs on the improved intent. `rm -rf work/intents/<intent>` starts it over from the checkout, which this
#     script never changes (`diff -r intents work/intents` shows what the improvements changed).
#
# A step that fails does not stop the next one (a run that stopped early is still evaluated, and the evaluation is still
# improved from); the exit status is the first failure's. The apply step runs only when the eval and improve steps both
# succeeded: the proposals rest on the evaluation. A failed oppo or epsilon step does not block it, they only add reports.
#
# Environment: A7K_SEQUENTIAL=1 runs the steps of a stage one after another (a machine that cannot run two at once);
# A7K_REPORTS names the host directory of the reports (default work/data in the repository); A7K_COMPOSE the compose command
# (default `podman compose`); A7K_LOCAL_RUNNER a command that runs one step in place of a container: `RUNNER STEP INTENT`
# with STEP exec, epsilon, eval, oppo, improve or apply, and ALPHASEEK_RUN set (the tests use it).
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/.." && pwd)"
intent="${1:?usage: a7k/local.sh INTENT [ROUNDS]}"
rounds="${2:-1}"
case "$rounds" in '' | *[!0-9]* | 0) echo "usage: a7k/local.sh INTENT [ROUNDS]: ROUNDS is a number of 1 or more" >&2; exit 2 ;; esac
reports="${A7K_REPORTS:-$root/work/data}/$intent"
compose="${A7K_COMPOSE:-podman compose}"
intents="${A7K_INTENTS:-$root/work/intents}"
runner="${A7K_LOCAL_RUNNER:-}"
sequential="${A7K_SEQUENTIAL:-}"
status=0
state="$(mktemp -d)"
trap 'rm -rf "$state"' EXIT

failed() { # a step that failed: say so, and keep the first status
  echo "workflow $intent: $1 failed with status $2" >&2
  [ "$status" -ne 0 ] || status="$2"
}

container_step() { # STEP INTENT: one step in a container of its own
  step="$1"
  # a home that is new has a workspace/ that the reports mount made, owned by root: give it to the container's user
  podman run --rm --user 0 --entrypoint sh -v "a7k_home_$step:/opt/data" "docker.io/xflops/a7k-hermes:${IMAGE_TAG:-latest}" \
    -c 'mkdir -p /opt/data/workspace && chown 10000:10000 /opt/data/workspace' || return $?
  A7K_HOME_VOLUME="a7k_home_$step" ALPHASEEK_FLAME_ID="a7k-local-$step" STEP="$step" INTENT="$2" \
    $compose -f "$root/compose.yaml" --profile run run --rm -T --no-deps \
    -e "ALPHASEEK_RUN=$ALPHASEEK_RUN" -v "$intents:/opt/alphaseek/intents" run
}

if [ -z "$runner" ]; then
  runner=container_step
  # the intents: the checkout's, but an intent that is already there (improved by an earlier run) is kept
  mkdir -p "$intents" "$reports"
  cp -Rn "$root/intents/." "$intents/" 2> /dev/null || true
  chmod -R a+rwX "$intents" "$reports"
fi

run_step() { # STEP: run it, say what it prints with its name in front, and keep its status
  echo "workflow $intent: $1" >&2
  { "$runner" "$1" "$intent" 2>&1; echo $? > "$state/$1.status"; } | sed -u "s/^/[$1] /" >&2
}

stage() { # STEP...: the steps side by side (one after another with A7K_SEQUENTIAL), then their statuses in order
  for s in "$@"; do
    rm -f "$state/$s.status"
    if [ -n "$sequential" ]; then run_step "$s"; else run_step "$s" & fi
  done
  wait
  for s in "$@"; do
    code="$(cat "$state/$s.status" 2> /dev/null || echo 1)"
    [ "$code" -eq 0 ] || failed "$s" "$code"
    echo "$code" > "$state/$s.code"
  done
}

round=1
while [ "$round" -le "$rounds" ]; do
  [ "$rounds" -eq 1 ] || echo "workflow $intent: round $round of $rounds" >&2
  # the run of this round, named up front so that every step knows it: its directory is made by whichever step starts first
  who="$(printf '%s' "${HOSTNAME:-local}" | tr -c 'A-Za-z0-9._-' '-')"
  ALPHASEEK_RUN="$(date -u +%Y%m%d-%H%M%S)-$who-$round"
  export ALPHASEEK_RUN
  run="$reports/$ALPHASEEK_RUN"

  stage exec epsilon
  stage eval oppo
  stage improve
  eval_status="$(cat "$state/eval.code")"
  improve_status="$(cat "$state/improve.code")"

  if [ "$eval_status" -ne 0 ]; then
    echo "workflow $intent: apply skipped (the evaluation did not complete)" >&2
  elif [ "$improve_status" -ne 0 ]; then
    echo "workflow $intent: apply skipped (improvement did not complete)" >&2
  elif [ ! -d "$run/proposals" ]; then
    echo "workflow $intent: apply skipped (the improve step left no proposals)" >&2
  else
    stage apply
  fi
  round=$((round + 1))
done
exit "$status"

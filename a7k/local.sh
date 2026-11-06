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
# Models: with A7K_MODELS (a JSON file, e.g. a7k/models.json) eval, oppo and epsilon run once per model in it, side by side, each
# with that model's settings (model, api_mode, base_url), a Hermes home and a Flame sandbox of its own and a private copy of the
# reports; what a variant writes is put into the run as <run>/<step>-<name>/ when it ends, so the variants never overwrite one
# another and the improve step reads them all. Without A7K_MODELS every step runs once, on ALPHASEEK_LLM_MODEL. A7K_PARALLEL
# (default 4) is the most steps that run at once.
#
# A step that fails does not stop the next one (a run that stopped early is still evaluated, and the evaluation is still
# improved from); the exit status is the first failure's. The apply step runs only when the eval and improve steps both
# succeeded: the proposals rest on the evaluation. A failed oppo or epsilon step does not block it, they only add reports.
#
# Environment: A7K_SEQUENTIAL=1 runs the steps of a stage one after another (a machine that cannot run two at once);
# A7K_MODELS and A7K_PARALLEL as above;
# A7K_REPORTS names the host directory of the reports (default work/data in the repository); A7K_COMPOSE the compose command
# (default `podman compose`); A7K_LOCAL_RUNNER a command that runs one step in place of a container: `RUNNER STEP INTENT`
# with STEP exec, epsilon, eval, oppo, improve or apply, and ALPHASEEK_RUN set (the tests use it); a step that runs per model
# also gets ALPHASEEK_LLM_MODEL, ALPHASEEK_LLM_API_MODE, ALPHASEEK_LLM_BASE_URL, A7K_VARIANT (the model's name) and A7K_STEP_REPORTS
# (the directory to use as the reports).
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/.." && pwd)"
intent="${1:?usage: a7k/local.sh INTENT [ROUNDS]}"
rounds="${2:-1}"
case "$rounds" in '' | *[!0-9]* | 0) echo "usage: a7k/local.sh INTENT [ROUNDS]: ROUNDS is a number of 1 or more" >&2; exit 2 ;; esac
reports_base="${A7K_REPORTS:-$root/work/data}"
reports="$reports_base/$intent"
compose="${A7K_COMPOSE:-podman compose}"
intents="${A7K_INTENTS:-$root/work/intents}"
runner="${A7K_LOCAL_RUNNER:-}"
sequential="${A7K_SEQUENTIAL:-}"
parallel="${A7K_PARALLEL:-4}"
case "$parallel" in '' | *[!0-9]* | 0) echo "usage: A7K_PARALLEL is a number of 1 or more" >&2; exit 2 ;; esac
[ -z "$sequential" ] || parallel=1
tmp="${A7K_TMP:-$root/work/tmp}"
status=0
state="$(mktemp -d)"
trap 'rm -rf "$state"' EXIT
models_file=""
if [ -n "${A7K_MODELS:-}" ]; then
  models_file="$A7K_MODELS"
  [ -f "$models_file" ] || models_file="$root/$A7K_MODELS"
  [ -f "$models_file" ] || { echo "workflow $intent: A7K_MODELS=$A7K_MODELS is not a file" >&2; exit 2; }
  # one line per enabled model: NAME MODEL API_MODE BASE_URL (tab separated; a field left out is -)
  python3 -I - "$models_file" > "$state/models.tsv" << 'PY' || { echo "workflow $intent: $models_file is not valid" >&2; exit 2; }
import json, re, sys

rows = json.load(open(sys.argv[1]))
rows = rows["models"] if isinstance(rows, dict) else rows
seen = set()
for row in rows:
    if row.get("enabled", True) is False:
        continue
    model = row["model"]
    name = row.get("name") or re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")
    assert re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) and name not in seen, f"bad or repeated name: {name}"
    seen.add(name)
    mode = row.get("api_mode") or "-"
    assert mode in ("-", "chat_completions", "codex_responses", "anthropic_messages"), f"bad api_mode: {mode}"
    print("\t".join([name, model, mode, row.get("base_url") or "-"]))
PY
fi

failed() { # a step that failed: say so, and keep the first status
  echo "workflow $intent: $1 failed with status $2" >&2
  [ "$status" -ne 0 ] || status="$2"
}

container_step() { # STEP INTENT: one step in a container of its own
  step="$1"
  name="$step${A7K_VARIANT:+-$A7K_VARIANT}" # the step, and its model when it runs once per model
  # a home that is new has a workspace/ that the reports mount made, owned by root: give it to the container's user
  podman run --rm --user 0 --entrypoint sh -v "a7k_home_$name:/opt/data" "docker.io/xflops/a7k-hermes:${IMAGE_TAG:-latest}" \
    -c 'mkdir -p /opt/data/workspace && chown 10000:10000 /opt/data/workspace' || return $?
  A7K_REPORTS="${A7K_STEP_REPORTS:-$reports_base}" A7K_HOME_VOLUME="a7k_home_$name" ALPHASEEK_FLAME_ID="a7k-local-$name" \
    STEP="$step" INTENT="$2" \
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

jobs() { # STEP...: the steps of a stage, one "STEP NAME" per line (NAME is - for a step that runs once)
  for s in "$@"; do
    case "$s" in
      eval | oppo | epsilon)
        if [ -s "$state/models.tsv" ]; then
          cut -f1 "$state/models.tsv" | while read -r m; do echo "$s $m"; done
          continue
        fi
        ;;
    esac
    echo "$s -"
  done
}

key_of() { # STEP NAME
  if [ "$2" = - ]; then echo "$1"; else echo "$1-$2"; fi
}

run_job() { # STEP NAME KEY: run it, say what it prints with its name in front, and keep its status
  step="$1"
  key="$3"
  echo "workflow $intent: $key" >&2
  {
    if [ "$2" = - ]; then
      "$runner" "$step" "$intent" 2>&1
    else
      IFS="	" read -r _ model mode url < "$state/model.$2" # this model's row
      # a private copy of the reports: the step writes where it likes, and what it wrote is put into the run afterwards
      scratch="$tmp/$ALPHASEEK_RUN/$key"
      rm -rf "$scratch"
      mkdir -p "$scratch/$intent"
      [ ! -d "$reports" ] || cp -R "$reports/." "$scratch/$intent/"
      chmod -R a+rwX "$scratch"
      stamp="$scratch.stamp"
      touch "$stamp"
      (
        export ALPHASEEK_LLM_MODEL="$model" A7K_VARIANT="$2" A7K_STEP_REPORTS="$scratch"
        [ "$mode" = - ] || export ALPHASEEK_LLM_API_MODE="$mode"
        [ "$url" = - ] || export ALPHASEEK_LLM_BASE_URL="$url"
        "$runner" "$step" "$intent" 2>&1
      )
      code=$?
      if [ -d "$scratch/$intent/$ALPHASEEK_RUN" ]; then
        (cd "$scratch/$intent/$ALPHASEEK_RUN" && find . -type f -newer "$stamp") | while IFS= read -r f; do
          mkdir -p "$(dirname "$reports/$ALPHASEEK_RUN/$key/$f")"
          cp "$scratch/$intent/$ALPHASEEK_RUN/$f" "$reports/$ALPHASEEK_RUN/$key/$f"
        done
      fi
      rm -rf "$scratch" "$stamp" 2> /dev/null
      (exit "$code")
    fi
    echo $? > "$state/$key.status"
  } | sed -u "s/^/[$key] /" >&2
}

stage() { # STEP...: the steps side by side (A7K_PARALLEL at a time), then their statuses in order
  jobs "$@" > "$state/jobs"
  [ ! -s "$state/models.tsv" ] || while IFS="	" read -r name rest; do printf '%s\t%s\n' "$name" "$rest" > "$state/model.$name"; done < "$state/models.tsv"
  for s in "$@"; do rm -f "$state/$s.ok"; done
  n=0
  while read -r s m; do
    key="$(key_of "$s" "$m")"
    rm -f "$state/$key.status"
    if [ "$parallel" -eq 1 ]; then run_job "$s" "$m" "$key" < /dev/null; else run_job "$s" "$m" "$key" < /dev/null & fi
    n=$((n + 1))
    [ $((n % parallel)) -ne 0 ] || wait
  done < "$state/jobs"
  wait
  while read -r s m; do
    key="$(key_of "$s" "$m")"
    code="$(cat "$state/$key.status" 2> /dev/null || echo 1)"
    if [ "$code" -eq 0 ]; then touch "$state/$s.ok"; else failed "$key" "$code"; fi
  done < "$state/jobs"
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

  if [ ! -e "$state/eval.ok" ]; then
    echo "workflow $intent: apply skipped (the evaluation did not complete)" >&2
  elif [ ! -e "$state/improve.ok" ]; then
    echo "workflow $intent: apply skipped (improvement did not complete)" >&2
  elif [ ! -d "$run/proposals" ]; then
    echo "workflow $intent: apply skipped (the improve step left no proposals)" >&2
  else
    stage apply
  fi
  rmdir "$tmp/$ALPHASEEK_RUN" 2> /dev/null || true
  round=$((round + 1))
done
exit "$status"

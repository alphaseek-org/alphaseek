#!/bin/sh
# The workflow of an intent: a7k/workflow.sh INTENT [ROUNDS] runs, ROUNDS times (default 1), the steps in turn on the intent:
# exec, then eval, then improve, then apply. The apply step puts the proposals of the improve step into the intent
# (scripts/apply.sh --partial: only the intent's own files in intents/ are changed, what does not apply is left, nothing
# is committed or pushed) of the run that this round's exec step made, in the tree the steps read (ALPHASEEK_ROOT, by default the repository
# this script is in; ALPHASEEK_REPO names another). In a container that is the image's own copy, so the next round runs on the
# improved intent; on a laptop it is the checkout, whose files with uncommitted changes apply.sh leaves as they are.
#
# A step that fails does not stop the next one (a run that stopped early is still evaluated, and the evaluation is still
# improved from); the exit status is the first failure's.
here="$(cd "$(dirname "$0")" && pwd)"
intent="${1:?usage: a7k/workflow.sh INTENT [ROUNDS]}"
rounds="${2:-1}"
case "$rounds" in '' | *[!0-9]* | 0) echo "usage: a7k/workflow.sh INTENT [ROUNDS]: ROUNDS is a number of 1 or more" >&2; exit 2 ;; esac
# the steps read the intent from ALPHASEEK_ROOT and the apply step writes it there, so a round runs on what the last one improved
export ALPHASEEK_ROOT="${ALPHASEEK_ROOT:-$(cd "$here/.." && pwd)}"
export ALPHASEEK_REPO="${ALPHASEEK_REPO:-$ALPHASEEK_ROOT}"
reports="${HERMES_HOME:-/opt/data}/workspace/report/$intent"
status=0

failed() { # a step that failed: say so, and keep the first status
  echo "workflow $intent: $1 failed with status $2" >&2
  [ "$status" -ne 0 ] || status="$2"
}

list_runs() { ls -d "$reports"/*/ 2> /dev/null | sort; }

round=1
while [ "$round" -le "$rounds" ]; do
  [ "$rounds" -eq 1 ] || echo "workflow $intent: round $round of $rounds" >&2
  before="$(mktemp)"
  list_runs > "$before"
  run=""
  for step in exec eval improve; do
    echo "workflow $intent: $step" >&2
    "$here/$step/run.sh" "$intent" || failed "$step" "$?"
    # the run this round made, which the eval and the improve steps work on
    [ "$step" != exec ] || run="$(list_runs | comm -13 "$before" - | tail -n 1)"
  done
  rm -f "$before"

  if [ -z "$run" ] || [ ! -d "${run%/}/proposals" ]; then
    echo "workflow $intent: apply skipped (the improve step left no proposals)" >&2
  else
    echo "workflow $intent: apply" >&2
    "$here/scripts/apply.sh" --partial "${run%/}" || failed apply "$?"
  fi
  round=$((round + 1))
done
exit "$status"

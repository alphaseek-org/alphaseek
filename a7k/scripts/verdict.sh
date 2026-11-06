#!/bin/sh
# The end of the workflow: a7k/scripts/verdict.sh ROOT exits with the status of the first step that failed (0 when none did), so
# the workflow fails when a step did although the steps after it still ran. The statuses are in $A7K_TMP/status/ROOT/<run>/.
root="$(cd "$(dirname "$0")/../.." && pwd)"
dir="${A7K_TMP:-$root/work/tmp}/status/${1:?usage: a7k/scripts/verdict.sh ROOT}"
for f in $(ls -tr "$dir"/*/* 2> /dev/null); do
  code="$(cat "$f")"
  [ "$code" = 0 ] || { echo "workflow: $(basename "$f") failed with status $code" >&2; exit "$code"; }
done

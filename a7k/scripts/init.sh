#!/bin/sh
# The start of a round: names its run, makes the directories and seeds the intents. Usage: a7k/scripts/init.sh INTENT ROUND [RUNNER]
# Prints the name of the run (the one thing on stdout): every step of the round works on it.
# The intents of the workflow, work/intents (A7K_INTENTS), are copied from the checkout the first time an intent is run and then
# kept, so the improvements the apply step makes last across runs; `rm -rf work/intents/<intent>` starts over.
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../.." && pwd)"
intent="${1:?usage: a7k/scripts/init.sh INTENT ROUND}"
round="${2:-1}"
who="$(printf '%s' "${HOSTNAME:-local}" | tr -c 'A-Za-z0-9._-' '-')"
if [ -z "${3:-}" ]; then # not for a test, whose steps are not containers
  intents="${A7K_INTENTS:-$root/work/intents}"
  reports="${A7K_REPORTS:-$root/work/data}/$intent"
  mkdir -p "$intents" "$reports"
  cp -Rn "$root/intents/." "$intents/" 2> /dev/null || true
  chmod -R a+rwX "$intents" "$reports"
fi
date -u +"%Y%m%d-%H%M%S-$who-$round"

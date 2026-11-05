#!/bin/sh
# The eval step: a7k/eval/run.sh INTENT evaluates the latest run of that intent, from wherever this is called.
here="$(cd "$(dirname "$0")" && pwd)"
ALPHASEEK_INTENT="${1:?usage: a7k/eval/run.sh INTENT}"
export ALPHASEEK_INTENT
exec "$here/../scripts/run.sh" "$here"

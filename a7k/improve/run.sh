#!/bin/sh
# The improve step: a7k/improve/run.sh INTENT improves from the latest run of that intent, from wherever this is called.
here="$(cd "$(dirname "$0")" && pwd)"
ALPHASEEK_INTENT="${1:?usage: a7k/improve/run.sh INTENT}"
export ALPHASEEK_INTENT
exec "$here/../scripts/run.sh" "$here"

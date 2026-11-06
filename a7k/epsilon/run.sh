#!/bin/sh
# The epsilon step: a7k/epsilon/run.sh INTENT works on the latest run of that intent.
here="$(cd "$(dirname "$0")" && pwd)"
ALPHASEEK_INTENT="${1:?usage: a7k/epsilon/run.sh INTENT}"
export ALPHASEEK_INTENT
exec "$here/../scripts/run.sh" "$here"

#!/bin/sh
# The step that executes an intent from intents/: a7k/exec/run.sh INTENT, from wherever this is called.
here="$(cd "$(dirname "$0")" && pwd)"
exec "$here/../scripts/run.sh" "$here/../../intents/${1:?usage: a7k/exec/run.sh INTENT}"

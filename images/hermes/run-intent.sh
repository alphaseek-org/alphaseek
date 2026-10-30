#!/bin/sh
# Run one AlphaSeek intent non-interactively. Usage: run-intent INTENT
set -eu

intent="${1:?usage: run-intent INTENT}"
: "${ALPHASEEK_LLM_API_KEY:?ALPHASEEK_LLM_API_KEY is required}"
root="${ALPHASEEK_ROOT:-/opt/alphaseek}"
home="${HERMES_HOME:-/opt/data}"
[ -r "$root/intents/$intent/intent.md" ] || { echo "unknown intent: $intent" >&2; exit 2; }

# Non-secret config from the chart; the key stays in the environment.
cp /etc/alphaseek/hermes/config.yaml "$home/config.yaml"

# Install the Flame tools plugin (run, run_code, run_codes); the chart config enables it.
mkdir -p "$home/plugins"
dest="$home/plugins/alphaseek-flame"
rm -rf "$dest"
cp -r "$root/tools/flame" "$dest"
find "$dest" -name 'test_*.py' -delete

# Names this run's Flame sandbox and session.
export ALPHASEEK_RUN_ID="$intent-$(date -u +%Y%m%d-%H%M%S)"

prompt="Run the '$intent' intent. Read $root/intents/$intent/intent.md and the tool docs it links under $root/tools/, then carry it out with the a7k skill and the intent's default parameters. Follow the skill's persistence rules, cite every fact, and stay descriptive and non-advisory. Write in Simplified Chinese."

out="$home/reports/$intent/$(date -u +%Y-%m-%d)/run-$(date -u +%H%M%SZ)"
mkdir -p "$out"
hermes -z "$prompt" --skills a7k > "$out/report.md"
echo "wrote $out/report.md"

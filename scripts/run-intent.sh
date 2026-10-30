#!/bin/sh
# Run one AlphaSeek intent non-interactively. Usage: run-intent INTENT
set -eu

intent="${1:?usage: run-intent INTENT}"
: "${ALPHASEEK_LLM_API_KEY:?ALPHASEEK_LLM_API_KEY is required}"
root="${ALPHASEEK_ROOT:-/opt/alphaseek}"
home="${HERMES_HOME:-/opt/data}"
config="${ALPHASEEK_CONFIG:-/etc/alphaseek/hermes/config.yaml}"
intent_file="$root/intents/$intent/intent.md"
[ -r "$intent_file" ] || { echo "unknown intent: $intent" >&2; exit 2; }

# The skills the intent runs on: `skills: [a, b]` in its front matter, passed to Hermes comma-separated.
skills="$(awk 'NR == 1 && $0 != "---" { exit } NR > 1 && $0 == "---" { exit }
  /^skills:/ { sub(/^skills:[ \t]*\[/, ""); sub(/\][ \t]*(#.*)?$/, ""); gsub(/[ \t]*,[ \t]*/, ","); gsub(/^[ \t]+|[ \t]+$/, ""); print }' "$intent_file")"
# One or more lowercase names, comma-separated. The C locale keeps [a-z] from matching capitals.
if ! printf '%s' "$skills" | LC_ALL=C grep -Eq '^[a-z0-9-]+(,[a-z0-9-]+)*$'; then
  echo "intent $intent must declare skills: [name, ...] (lowercase letters, digits, hyphens) in its front matter" >&2
  exit 2
fi

# Non-secret config from the chart; the key stays in the environment.
cp "$config" "$home/config.yaml"

# Install the Flame tools plugin (run, run_code, run_codes); the chart config enables it.
mkdir -p "$home/plugins"
dest="$home/plugins/alphaseek-flame"
rm -rf "$dest"
cp -r "$root/tools/flame" "$dest"
find "$dest" -name 'test_*.py' -delete

prompt="Run the '$intent' intent. Read $root/intents/$intent/intent.md and the tool docs it links under $root/tools/, then carry it out with the skills it names ($skills) and the intent's default parameters. Follow the skills' persistence rules, cite every fact, and stay descriptive and non-advisory. Write in Simplified Chinese."

# One file per run, named with the UTC date, the time, and the pod, and never overwritten: runs of an intent
# share the data volume and can start in the same second. The date is also the directory, to browse by day.
dir="$home/reports/$intent/$(date -u +%Y-%m-%d)"
mkdir -p "$dir"
stamp="$(date -u +%Y%m%d-%H%M%SZ)"
who="$(printf '%s' "${HOSTNAME:-local}" | tr -c 'A-Za-z0-9._-' '-')"
report="$dir/report-$stamp-$who.md"
n=1
until (set -C; : > "$report") 2>/dev/null; do # exclusive create: fails if the file exists
  n=$((n + 1))
  report="$dir/report-$stamp-$who-$n.md"
done

status=0
hermes -z "$prompt" --skills "$skills" > "$report" || status=$?

echo "wrote $report"
exit "$status"

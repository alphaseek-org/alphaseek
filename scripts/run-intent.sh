#!/bin/sh
# Run one AlphaSeek intent non-interactively. Usage: run-intent INTENT
set -eu

intent="${1:?usage: run-intent INTENT}"
: "${ALPHASEEK_LLM_API_KEY:?ALPHASEEK_LLM_API_KEY is required}"
root="${ALPHASEEK_ROOT:-/opt/alphaseek}"
home="${HERMES_HOME:-/opt/data}"
config="${ALPHASEEK_CONFIG:-/etc/alphaseek/hermes/config.yaml}"
intent_file="$root/intents/$intent/intent.md"   # the target
practice_file="$root/intents/$intent/practice.md" # the suggested way: the skills and the steps
[ -r "$intent_file" ] || { echo "unknown intent: $intent" >&2; exit 2; }
[ -r "$practice_file" ] || { echo "intent $intent has no practice.md" >&2; exit 2; }

# The skills the practice runs on: `skills: [a, b]` in its front matter, passed to Hermes comma-separated.
skills="$(awk 'NR == 1 && $0 != "---" { exit } NR > 1 && $0 == "---" { exit }
  /^skills:/ { sub(/^skills:[ \t]*\[/, ""); sub(/\][ \t]*(#.*)?$/, ""); gsub(/[ \t]*,[ \t]*/, ","); gsub(/^[ \t]+|[ \t]+$/, ""); print }' "$practice_file")"
# One or more lowercase names, comma-separated. The C locale keeps [a-z] from matching capitals.
if ! printf '%s' "$skills" | LC_ALL=C grep -Eq '^[a-z0-9-]+(,[a-z0-9-]+)*$'; then
  echo "the practice of intent $intent must declare skills: [name, ...] (lowercase letters, digits, hyphens) in its front matter" >&2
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

prompt="Run the '$intent' intent. Read its target, $root/intents/$intent/intent.md, and its practice, $root/intents/$intent/practice.md, which suggests the steps, the skills ($skills) and the tools (the tool docs it links are under $root/tools/). The target is what the run must achieve and the practice is advice on how: take another way when every expectation of the target still holds; the report states the method a reader needs to judge the analysis, not how the run was carried out. Use the intent's default parameters, follow the intent's output rules and the skills' persistence rules, and cite every fact. Write in Simplified Chinese."

# The tools of this deployment, from the chart: the tool for each capability the intent and the skills ask for (search, read a page).
tools="$(dirname "$config")/tools.md"
if [ -r "$tools" ]; then
  cp "$tools" "$home/tools.md"
  prompt="$prompt The tools of this deployment are listed in $home/tools.md: it names the tool for each capability the intent and the skills ask for, such as search and reading a page."
fi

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

# Optional completion rules in the intent's front matter, so a run cannot stop before its work is done:
#   reports: [a.md, b.md]   files that must exist under reports/a7k/ when the run ends: the first written by this
#                           run, the others written by it or reused from an earlier run within 30 days
#                           A report whose handoff (<name>_handoff.md) has a `status: incomplete` or `status: failed` line
#                           also counts as missing
#   sections: [## A, ### B]  headings that must appear in the first of them
#   budget_minutes: 80       the time the intent allows; a resume is only started while 20 minutes remain
#   style: internal          the report is for the team (an evaluation, an improvement note): the voice rules of a published
#                            research report are not added to the prompt
front() {
  awk -v key="$1" 'NR == 1 && $0 != "---" { exit } NR > 1 && $0 == "---" { exit }
    $0 ~ "^" key ":" { list = index($0, "["); sub("^" key ":[ \t]*\\[?", ""); sub("\\][ \t]*(#.*)?$", ""); if (!list) sub("[ \t]+#.*$", ""); gsub(/[ \t]*,[ \t]*/, ","); gsub(/^[ \t]+|[ \t]+$/, ""); print }' "$intent_file"
}
required_files="$(front reports)"
required_sections="$(front sections)"
budget="$(front budget_minutes)"
budget="${budget:-80}"
resumes="${ALPHASEEK_MAX_RESUMES:-2}"

# How a research report reads, unless the intent says `style: internal` (an evaluation or an improvement note, which
# names files, skills and settings): a published report, not a log of the run.
[ "$(front style)" = internal ] || prompt="$prompt Write every report as a published research report. Voice: state findings, evidence and reasons, and do not describe how the work was done: no agents, sub-agents, intents, practices, skills, tools, files, paths, runs or time budgets in the text, and the terms of a research note (initial screen, sample, verification table) instead of internal labels (stage 1, universe, pick, finalist, list_size); a method note describes the analysis, not the process. Analysis, not advice: do not recommend buying, selling or holding any security and do not call one the best to buy; rank and score, say what would change the ranking, and keep the disclaimer. Links: write every source URL as a Markdown link or an autolink (<https://...>), never as a bare URL. Times: give times with the date in the reader's time zone (Asia/Shanghai), not as raw UTC stamps."

marker="$(mktemp)"
trap 'rm -f "$marker"' EXIT
started="$(date +%s)"

# What the run still owes: the required files and headings, one per word-separated entry.
missing() {
  gaps=""
  first=""
  seen=""
  for f in $(printf '%s' "$required_files" | tr ',' ' '); do
    if [ -z "$seen" ]; then fresh="-newer $marker"; else fresh="-mtime -30"; fi
    found="$(find "$home/reports/a7k" -name "$f" $fresh 2>/dev/null | head -n 1)"
    [ -n "$seen" ] || first="$found"
    seen=1
    if [ -z "$found" ]; then
      gaps="$gaps [$f]"
    elif grep -qiE '^[-* ]*status:[[:space:]]*(incomplete|failed)' "${found%.md}_handoff.md" 2>/dev/null; then
      gaps="$gaps [$f is not complete]" # the report's own handoff says it stopped early
    fi
  done
  if [ -n "$first" ]; then
    IFS=,
    for h in $required_sections; do
      grep -qF -- "$h" "$first" || gaps="$gaps [$h]"
    done
    unset IFS
  fi
  printf '%s' "$gaps"
}

status=0
hermes -z "$prompt" --skills "$skills" > "$report" || status=$?

# Resume the same Hermes session while something is missing and time remains.
attempt=0
while [ "$status" -eq 0 ] && [ -n "$required_files" ]; do
  gaps="$(missing)"
  [ -n "$gaps" ] || break
  elapsed=$(( ($(date +%s) - started) / 60 ))
  if [ "$attempt" -ge "$resumes" ] || [ "$elapsed" -ge $((budget - 20)) ]; then
    echo "incomplete after $elapsed minutes: missing$gaps" >&2
    break
  fi
  attempt=$((attempt + 1))
  echo "resuming ($attempt): missing$gaps, $elapsed of $budget minutes used" >&2
  hermes -z "You stopped before the '$intent' intent was complete. Still missing:$gaps. About $((budget - elapsed)) of $budget minutes remain. Continue from where you stopped without redoing finished work, finish the missing items as the intent and the skills require, then stop. If an item cannot be done, say why under the gaps section of the report." --skills "$skills" --continue >> "$report" || status=$?
done

echo "wrote $report"
exit "$status"

#!/bin/sh
# Run one AlphaSeek intent non-interactively, with the intent's own practice and skills: the script the steps (exec,
# eval, oppo, epsilon, improve) have in common. Usage: a7k/scripts/run.sh DIR, where DIR holds goal.md, the target,
# practice.md, the suggested way, and optionally skills/.
set -eu

here="$(cd "$(dirname "$0")" && pwd)" # the run changes its working directory, so what is needed later is found now
dir_of_intent="${1:?usage: a7k/scripts/run.sh DIR}"
intent="$(basename "$dir_of_intent")"
dir_of_intent="$(cd "$dir_of_intent" 2>/dev/null && pwd || printf '%s' "$dir_of_intent")"
: "${ALPHASEEK_LLM_API_KEY:?ALPHASEEK_LLM_API_KEY is required}"
: "${ALPHASEEK_LLM_MODEL:?ALPHASEEK_LLM_MODEL is required (the workflow sets it from a7k/config.json)}"
: "${ALPHASEEK_LLM_BASE_URL:?ALPHASEEK_LLM_BASE_URL is required (the workflow sets it from a7k/config.json)}"
root="${ALPHASEEK_ROOT:-/opt/alphaseek}"
home="${HERMES_HOME:-/opt/data}"
config="${ALPHASEEK_CONFIG:-/etc/alphaseek/hermes/config.yaml}"
intent_file="$dir_of_intent/goal.md"
practice_file="$dir_of_intent/practice.md"
[ -r "$intent_file" ] || { echo "unknown intent: $intent" >&2; exit 2; }

# Kubernetes emptyDir/fsGroup can give the home mode 2777. Hermes gateway
# control requires a private owner-writable directory before any CLI call.
# GNU chmod preserves setgid on directories unless an extra leading zero clears it.
chmod 00700 "$home"

# The skills the practice runs on: `skills: [a, b]` in its front matter, passed to Hermes comma-separated. An intent need not
# have a practice, and a practice need not run on skills (`skills: []` or no `skills`): no skills are then preloaded.
skills=""
if [ -r "$practice_file" ]; then
if ! skills="$(python3 "$here/declared_skills.py" "$practice_file")"; then
  echo "the skills of the practice of intent $intent must be an inline list of names (lowercase letters, digits, hyphens): skills: [name, ...]" >&2
  exit 2
fi
fi

# A reused step home can auto-start its previous gateway during the image's
# s6 bootstrap, before this run stages its config and plugin. Stop that owner
# first; the one-shot command below starts it again from the completed setup.
# Step homes are exclusive to one workflow step, never shared concurrently.
if [ -d /run/hermes-service/gateway-default ] || [ -S "$home/gateway.sock" ] || [ -f "$home/gateway.sock.path" ]; then
  hermes --profile default gateway stop >&2
fi

# Non-secret config from the chart; the key stays in the environment.
cp "$config" "$home/config.yaml"

# The intent's own skills become Hermes's external skill directory in the copy of the config. System steps keep
# their instructions, references and scripts with the step. A config with its own skills.external_dirs is left as it is.
skill_dirs=""
[ ! -d "$dir_of_intent/skills" ] || skill_dirs="$dir_of_intent/skills"
if [ -n "$skill_dirs" ] && ! grep -q 'external_dirs:' "$home/config.yaml"; then
  if grep -q '^skills:[[:space:]]*$' "$home/config.yaml"; then
    awk -v dirs="$skill_dirs" '{ print } /^skills:[ \t]*$/ { print "  external_dirs:"; n = split(dirs, a, " "); for (i = 1; i <= n; i++) print "    - " a[i] }' \
      "$home/config.yaml" > "$home/config.yaml.new" && mv "$home/config.yaml.new" "$home/config.yaml"
  else
    { printf 'skills:\n  external_dirs:\n'; for d in $skill_dirs; do printf '    - %s\n' "$d"; done; } >> "$home/config.yaml"
  fi
fi

# What the agent reads from its terminal: Hermes runs the agent's commands in its gateway process, not in this script's
# environment, so the config names the variables its client (this run) sends along for them. A terminal block of the config
# gets the line; a config that names its own client_env_passthrough is left as it is.
if ! grep -q 'client_env_passthrough:' "$home/config.yaml"; then
  if grep -q '^terminal:[[:space:]]*$' "$home/config.yaml"; then
    awk '{ print } /^terminal:[ \t]*$/ { print "  client_env_passthrough: [ALPHASEEK_RUN, ALPHASEEK_INTENT, ALPHASEEK_WORKSPACE_INTENT, A7K_VARIANT]" }' "$home/config.yaml" > "$home/config.yaml.new" &&
      mv "$home/config.yaml.new" "$home/config.yaml"
  else
    printf '\nterminal:\n  client_env_passthrough: [ALPHASEEK_RUN, ALPHASEEK_INTENT, ALPHASEEK_WORKSPACE_INTENT, A7K_VARIANT]\n' >> "$home/config.yaml"
  fi
fi

# Install the workspace adapter for the upstream Flame terminal backend; the chart enables it.
mkdir -p "$home/plugins"
dest="$home/plugins/alphaseek-flame"
rm -rf "$dest"
cp -r "$root/tools/flame" "$dest"
find "$dest" -name 'test_*.py' -delete

# No prompt is written here. The intent, the target and the definition of success, is the system prompt of the run, followed
# by the deployment's tool list from the chart as it is; the practice, the suggested way, is the prompt. The intent and the
# practice are their files without the front matter.
body() { awk 'NR == 1 && $0 == "---" { skip = 1; next } skip && $0 == "---" { skip = 0; next } !skip { print }' "$1"; }
system="$(body "$intent_file")"
tools="$(dirname "$config")/tools.md"
[ ! -r "$tools" ] || system="$(printf '%s\n\n%s' "$system" "$(cat "$tools")")"
HERMES_EPHEMERAL_SYSTEM_PROMPT="$system"
export HERMES_EPHEMERAL_SYSTEM_PROMPT
if [ -r "$practice_file" ]; then
  prompt="$(body "$practice_file")"
else
  prompt="$(sed -e "s|{{intent}}|$intent|g" "$here/start.md")"
fi

# The workspace of a run is its working directory, so every path the intent, the practice and the skills use is relative to
# it: intents/ and a7k/ point to the repository; reports are in report/<intent>/<run>/. A step is
# given the intent it works on (ALPHASEEK_INTENT: the evaluation, opposition, exploration and improvement of an intent's run) and works in the
# run directories of that intent, the one named in ALPHASEEK_RUN when the workflow set it, else the newest; an intent that is run itself gets
# a new run directory, named with the UTC date, the time and the pod, never reused (or the name the workflow gave it in
# ALPHASEEK_RUN), and the name of it is in ALPHASEEK_RUN.
ws="$home/workspace"
mkdir -p "$ws/report" "$home/log"
ln -sfn "$root/intents" "$ws/intents"
ln -sfn "$root/a7k" "$ws/a7k"
ln -sfn "$root/tools" "$ws/tools"
ALPHASEEK_WORKSPACE_INTENT="$intent"
export ALPHASEEK_WORKSPACE_INTENT
cd "$ws"
who="$(printf '%s' "${HOSTNAME:-local}" | tr -c 'A-Za-z0-9._-' '-')"
stamp="$(date -u +%Y%m%d-%H%M%S)"
if [ -n "${ALPHASEEK_INTENT:-}" ]; then
  report_root="report/$ALPHASEEK_INTENT"
  report="$home/log/$intent-$stamp-$who.md"
  # A workflow that runs steps side by side names the run for all of them (ALPHASEEK_RUN); a step that starts
  # before the run's own step has made the directory makes it, and works in it
  [ -z "${ALPHASEEK_RUN:-}" ] || mkdir -p "$report_root/$ALPHASEEK_RUN"
else
  report_root="report/$intent"
  mkdir -p "$report_root"
  if [ -n "${ALPHASEEK_RUN:-}" ]; then # the run is named by the workflow, which the other steps of it know
    run="$ALPHASEEK_RUN"
    mkdir -p "$report_root/$run"
  else
    run="$stamp-$who"
    n=1
    until mkdir "$report_root/$run" 2>/dev/null; do # fails if the directory exists: runs can start in the same second
      n=$((n + 1))
      run="$stamp-$who-$n"
    done
  fi
  ALPHASEEK_RUN="$run"
  export ALPHASEEK_RUN
  report="$report_root/$run/hermes.md"
fi

# Optional completion rules in the intent's front matter, so a run cannot stop before its work is done:
#   reports: [a.md, b.md]   files that must exist under report/<intent>/ when the run ends: the first written by this
#                           run, the others written by it or reused from an earlier run within 30 days. The practice's
#                           front matter may list more (the reports its steps produce); they are added after the intent's
#                           A report whose handoff (<name>_handoff.md) has a `status: incomplete` or `status: failed` line
#                           also counts as missing
#   sections: [## A, ### B]  headings that must appear in the first of them
#   budget_minutes: 80       the time the intent allows; a resume is only started while 20 minutes remain
front() { # the front matter value of $1 in the file $2 (the intent's by default)
  awk -v key="$1" 'NR == 1 && $0 != "---" { exit } NR > 1 && $0 == "---" { exit }
    $0 ~ "^" key ":" { list = index($0, "["); sub("^" key ":[ \t]*\\[?", ""); sub("\\][ \t]*(#.*)?$", ""); if (!list) sub("[ \t]+#.*$", ""); gsub(/[ \t]*,[ \t]*/, ","); gsub(/^[ \t]+|[ \t]+$/, ""); print }' "${2:-$intent_file}"
}
required_files="$(front reports)"
extra_files=""
completion_check=""
if [ -r "$practice_file" ]; then
  extra_files="$(front reports "$practice_file")"
  completion_check="$(front completion_check "$practice_file")"
fi
if [ -n "$completion_check" ] && [ ! -r "$dir_of_intent/$completion_check" ]; then
  echo "the completion_check of the practice of intent $intent is not a readable file: $dir_of_intent/$completion_check" >&2
  exit 2
fi
[ -z "$extra_files" ] || required_files="${required_files:+$required_files,}$extra_files"
required_files="$(printf '%s' "$required_files" | tr ',' '\n' | awk 'NF && !seen[$0]++' | paste -sd, -)" # each file once
required_sections="$(front sections)"
budget="$(front budget_minutes)"
budget="${budget:-80}"
resumes="${ALPHASEEK_MAX_RESUMES:-2}"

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
    found="$(find "$report_root" -name "$f" $fresh 2>/dev/null | head -n 1)"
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
    # A step may validate its generated artifacts beyond file presence. The checker owns its diagnostics;
    # the step's practice tells the agent how to inspect and repair them on resume.
    if [ -n "$completion_check" ] && ! python3 "$dir_of_intent/$completion_check" \
      --run "$(dirname "$first")" --intent-dir "$root/intents/${ALPHASEEK_INTENT:-$intent}" >&2; then
      gaps="$gaps [completion check failed]"
    fi
  fi
  printf '%s' "$gaps"
}

# The backend exports reports after each operation and before suspension. Hermes can
# log a transfer error without changing its exit status, so the runner checks it too.
run_hermes() {
  mkdir -p "$home/workspace-sync-state"
  rm -f "$home/workspace-sync-state/"*
  hermes "$@" || return $?
  for sync_state in "$home/workspace-sync-state/"*; do
    [ -f "$sync_state" ] || continue
    if [ "$(cat "$sync_state")" != ok ]; then
      echo "workspace export did not complete: $(cat "$sync_state")" >&2
      return 1
    fi
  done
}
status=0
run_hermes -z "$prompt" ${skills:+--skills "$skills"} > "$report" || status=$?

# Resume the same Hermes session while something is missing and time remains.
attempt=0
while [ "$status" -eq 0 ] && [ -n "$required_files" ]; do
  gaps="$(missing)"
  [ -n "$gaps" ] || break
  elapsed=$(( ($(date +%s) - started) / 60 ))
  if [ "$attempt" -ge "$resumes" ] || [ "$elapsed" -ge $((budget - 20)) ]; then
    echo "incomplete after $elapsed minutes: missing$gaps" >&2
    [ -z "$completion_check" ] || status=1
    break
  fi
  attempt=$((attempt + 1))
  echo "resuming ($attempt): missing$gaps, $elapsed of $budget minutes used" >&2
  resume="$(sed -e "s|{{intent}}|$intent|g" -e "s|{{gaps}}|$gaps|g" -e "s|{{remaining}}|$((budget - elapsed))|g" -e "s|{{budget}}|$budget|g" "$here/resume.md")"
  run_hermes -z "$resume" ${skills:+--skills "$skills"} --continue >> "$report" || status=$?
done

echo "wrote $report"
exit "$status"

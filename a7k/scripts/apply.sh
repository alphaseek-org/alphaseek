#!/bin/sh
# Apply the proposals of an improve run to the repository: a7k/scripts/apply.sh RUN_DIR [--dry-run] [--force] [--partial]
#
# RUN_DIR is the run's report directory (report/<intent>/<run>/, or ./work/data/<intent>/<run>/ on a laptop); its proposals/
# holds what the improvement step wrote, laid out as it would be in the repository. This script
#   - copies each file under proposals/intents/ to the same path in the repository, and
#   - applies each patch (proposals/**.patch) that only changes files under intents/ and that no copied file already covers,
#     with git apply.
# The improvement step changes an intent's own practice, references and skills and nothing else, so nothing outside
# intents/<intent>/ is applied, <intent> being the intent of the run (RUN_DIR is report/<intent>/<run>; ALPHASEEK_INTENT
# overrides it). A file or a patch for anything else, a deletion or a rename of such a file, or a path with .. in it is
# skipped and said so. In a directory that is not a git checkout (a
# container) there are no uncommitted changes to protect, so it just applies. It commits and pushes nothing: look at
# `git diff`, and commit and push what you keep. It stops without changing
# anything when a file it would overwrite has uncommitted changes of its own (--force overwrites them) or a patch does
# not apply. --partial instead applies what can be applied and says what it left (a loop of improvements should not lose a
# good file because one patch is bad or one file has changes of its own). --dry-run only says what it would do.
set -eu

repo="${ALPHASEEK_REPO:-$(cd "$(dirname "$0")/../.." && pwd)}"
run=""
dry=""
force=""
partial=""
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry=1 ;;
    --force) force=1 ;;
    --partial) partial=1 ;;
    -*) echo "unknown option: $arg" >&2; exit 2 ;;
    *) run="$arg" ;;
  esac
done
[ -n "$run" ] || { echo "usage: a7k/scripts/apply.sh RUN_DIR [--dry-run] [--force] [--partial]" >&2; exit 2; }
proposals="$run/proposals"
[ -d "$proposals" ] || { echo "no proposals in $run" >&2; exit 2; }
proposals="$(cd "$proposals" && pwd)"
intent="${ALPHASEEK_INTENT:-$(basename "$(dirname "$(cd "$run" && pwd)")")}"
scope="intents/$intent/"

in_scope() { # a path of the intent's own, with no .. in it
  case "$1" in *..*) return 1 ;; "$scope"*) return 0 ;; *) return 1 ;; esac
}

copy_list="$(mktemp)"
trap 'rm -f "$copy_list"' EXIT

# 1. the files: what would change, and what would be overwritten
conflicts=""
all_files="$(mktemp)"
trap 'rm -f "$copy_list" "$all_files"' EXIT
(cd "$proposals" && find intents -type f ! -path '*/__pycache__/*' 2>/dev/null | sort) > "$all_files" || true
while IFS= read -r path; do
  [ -n "$path" ] || continue
  target="$repo/$path"
  if ! in_scope "$path"; then
    echo "skipped   $path (not a file of intents/$intent/: that is not this run's to change)"
  elif [ -f "$target" ] && cmp -s "$proposals/$path" "$target"; then
    echo "unchanged $path"
    echo "$path" >> "$copy_list"
  elif [ -f "$target" ] && [ -z "$force" ] && [ -n "$(git -c safe.directory="*" --no-optional-locks -C "$repo" status --porcelain -- "$path" 2>/dev/null)" ]; then
    if [ -n "$partial" ]; then
      echo "left      $path (it has uncommitted changes that the proposal would overwrite)"
    else
      conflicts="$conflicts $path"
    fi
  elif [ -f "$target" ]; then
    echo "update    $path"
    echo "$path" >> "$copy_list"
  else
    echo "new       $path"
    echo "$path" >> "$copy_list"
  fi
done < "$all_files"
if [ -n "$conflicts" ]; then
  echo "not applied: these files have uncommitted changes that the proposal would overwrite (commit or discard them, or use --force):" >&2
  for c in $conflicts; do echo "  $c" >&2; done
  exit 1
fi

# 2. the patches no copied file covers
patches="$(cd "$proposals" && find . -name '*.patch' -type f | sort | sed 's|^\./||')"
todo=""
for patch in $patches; do
  # the paths of a patch are a/x and b/x (git diff) or plain x (diff -u without prefixes: -p0)
  strip=1
  grep -q '^--- a/' "$proposals/$patch" || strip=0
  # every path the patch names: the files it changes (--- and +++, without the a/ and b/ prefixes), and the ones it renames or copies
  targets="$( { grep -E '^(\+\+\+|---) ' "$proposals/$patch" | sed -e 's/^[-+]* //' -e 's/[[:space:]].*$//' \
      | { if [ "$strip" = 1 ]; then sed -e 's|^[ab]/||'; else cat; fi; }
    grep -E '^(rename|copy) (from|to) ' "$proposals/$patch" | sed -e 's/^[a-z]* [a-z]* //'
    grep -E '^diff --git ' "$proposals/$patch" | sed -e 's/^diff --git //' | tr ' ' '\n' | sed -e 's|^[ab]/||'
  } | grep -v '^/dev/null$' | sort -u || true)"
  covered=""
  [ -z "$targets" ] || covered=1
  outside=""
  for target in $targets; do
    grep -qxF "$target" "$copy_list" || covered=""
    in_scope "$target" || outside=1
  done
  if [ -n "$outside" ]; then
    echo "skipped   $patch (it changes files outside intents/$intent/: that is the development of AlphaSeek, not this intent's)"
  elif [ -n "$covered" ]; then
    echo "covered   $patch (its files are copied)"
  elif git -c safe.directory="*" -C "$repo" apply -p"$strip" --check "$proposals/$patch" 2> /dev/null; then
    echo "patch     $patch"
    todo="$todo $patch:$strip"
  elif [ -n "$partial" ]; then
    echo "left      $patch (it does not apply to the repository)"
  else
    echo "not applied: $patch does not apply to the repository" >&2
    exit 1
  fi
done

[ -z "$dry" ] || { echo "dry run: nothing changed"; exit 0; }

while IFS= read -r path; do
  [ -n "$path" ] || continue
  mkdir -p "$(dirname "$repo/$path")"
  cp "$proposals/$path" "$repo/$path"
done < "$copy_list"
for entry in $todo; do
  git -c safe.directory="*" -C "$repo" apply -p"${entry##*:}" "$proposals/${entry%:*}"
done
echo "applied: look at git diff; nothing is committed or pushed"

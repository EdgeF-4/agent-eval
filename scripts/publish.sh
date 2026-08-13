#!/usr/bin/env bash
# Local, owner-reviewed release preflight. It never pushes or mutates a remote.
set -uo pipefail

fail() {
  printf 'release preflight failed: %s\nNext: %s\n' "$1" "$2" >&2
  exit 1
}

cd "$(dirname "$0")/.." 2>/dev/null || fail \
  "the repository root could not be opened" \
  "run this script from a complete checkout and confirm its parent directory is readable"

case "${1:-}" in
  "") ;;
  --confirm)
    fail \
      "remote publication is deliberately disabled in this preflight" \
      "ask the owner to review and push only the approved non-default branch"
    ;;
  *)
    fail \
      "unknown argument '${1}'" \
      "run scripts/publish.sh with no arguments for the local preflight"
    ;;
esac

git_command="${PUBLISH_GIT:-git}"
python_command="${PUBLISH_PYTHON:-python3}"

if ! branch=$("$git_command" branch --show-current 2>/dev/null); then
  fail \
    "the current Git branch could not be read" \
    "install Git, run git status, repair that error, and rerun the preflight"
fi
case "$branch" in
  main|master|trunk|"")
    fail \
      "the checkout is a default branch or detached commit" \
      "switch to the reviewed non-default branch and rerun the preflight"
    ;;
esac

if ! status_output=$("$git_command" status --porcelain 2>/dev/null); then
  fail \
    "the working-tree status could not be read" \
    "run git status, repair the repository error, and rerun the preflight"
fi
if [ -n "$status_output" ]; then
  fail \
    "the working tree contains uncommitted changes" \
    "review and commit the intended files on this branch, then rerun the preflight"
fi

if ! "$git_command" diff --check >/dev/null 2>&1; then
  fail \
    "Git found whitespace errors in the candidate diff" \
    "run git diff --check, repair every reported line, and rerun the preflight"
fi

printf '%s\n' '==> Running the full offline test suite'
if ! test_output=$("$python_command" -m pytest -q 2>&1); then
  fail \
    "the full test suite failed" \
    "run python3 -m pytest -q directly, repair the reported failure, and rerun the preflight"
fi
printf '%s\n' "$test_output"

if ! identity_output=$("$git_command" log --format='%ae%n%ce' 2>/dev/null); then
  fail \
    "commit identities could not be inspected" \
    "run git log --format='%ae%n%ce', repair the checkout error, and rerun the preflight"
fi
offenders=$(printf '%s\n' "$identity_output" | sort -u | grep -vi 'noreply' || true)
if [ -n "$offenders" ]; then
  fail \
    "reachable history contains a non-noreply commit identity" \
    "keep the repository private unless the owner approves a history rewrite"
fi

printf 'release preflight passed on non-default branch: %s\n' "$branch"
printf '%s\n' 'no network or remote operation was performed'

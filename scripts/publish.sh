#!/usr/bin/env bash
#
# Publish agent-eval to GitHub. This script is intentionally a DRY RUN by
# default — it runs every pre-flight check and prints the exact push it would
# perform, but pushes nothing until you re-run it with --confirm.
#
#   ./scripts/publish.sh            # checks only, no network writes
#   ./scripts/publish.sh --confirm  # actually pushes
#
set -euo pipefail

REMOTE_URL="git@github.com:EdgeF-4/agent-eval.git"
BRANCH="main"

cd "$(dirname "$0")/.."
ROOT="$(pwd)"

say() { printf '\033[1m==> %s\033[0m\n' "$*"; }
fail() { printf '\033[31merror: %s\033[0m\n' "$*" >&2; exit 1; }

[ -d .git ] || fail "not a git repository: $ROOT"

say "Checking the working tree is clean"
[ -z "$(git status --porcelain)" ] || fail "working tree has uncommitted changes"

say "Running the test suite"
python3 -m pytest -q

say "Checking every commit identity is a GitHub noreply address"
offenders="$(git log --format='%ae%n%ce' | sort -u | grep -vE '@users\.noreply\.github\.com$' || true)"
if [ -n "$offenders" ]; then
  fail "commit history has non-noreply identities; scrub them before publishing: ${offenders}"
fi

say "Ensuring the 'origin' remote points at ${REMOTE_URL}"
if git remote get-url origin >/dev/null 2>&1; then
  current="$(git remote get-url origin)"
  if [ "$current" != "$REMOTE_URL" ]; then
    fail "origin is '$current', expected '$REMOTE_URL'"
  fi
else
  git remote add origin "$REMOTE_URL"
fi

say "Pre-flight passed."
echo "    Local branch : $(git rev-parse --abbrev-ref HEAD)"
echo "    Target       : $REMOTE_URL ($BRANCH)"
echo "    Head commit  : $(git rev-parse --short HEAD)"

if [ "${1:-}" = "--confirm" ]; then
  say "Pushing to ${REMOTE_URL} (${BRANCH})"
  git push -u origin "HEAD:${BRANCH}"
  say "Done."
else
  echo
  say "DRY RUN — nothing pushed. Re-run with --confirm to publish."
fi

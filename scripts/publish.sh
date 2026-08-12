#!/usr/bin/env bash
#
# Publish agent-eval to its configured remote. This script is a DRY RUN by
# default. It runs every pre-flight check and prints the exact push it would
# perform, but pushes nothing until you re-run it with --confirm.
#
#   ./scripts/publish.sh            # checks only, no network writes
#   ./scripts/publish.sh --confirm  # actually pushes
#
set -euo pipefail

BRANCH="main"

cd "$(dirname "$0")/.."
ROOT="$(pwd)"

say() { printf '\033[1m==> %s\033[0m\n' "$*"; }
fail() { printf '\033[31merror: %s\033[0m\n' "$*" >&2; exit 1; }

[ -d .git ] || fail "not a git repository: $ROOT"

REMOTE_URL="$(git remote get-url origin 2>/dev/null || true)"
[ -n "$REMOTE_URL" ] || fail "no origin remote is configured; add the reviewed remote and retry"

say "Checking the working tree is clean"
[ -z "$(git status --porcelain)" ] || fail "working tree has uncommitted changes"

say "Running the test suite"
python3 -m pytest -q

say "Checking every commit identity is a noreply address"
offenders="$(git log --format='%ae%n%ce' | sort -u | grep -vi 'noreply' || true)"
if [ -n "$offenders" ]; then
  fail "commit history has non-noreply identities; scrub them before publishing: ${offenders}"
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
  say "DRY RUN: nothing pushed. Re-run with --confirm to publish."
fi

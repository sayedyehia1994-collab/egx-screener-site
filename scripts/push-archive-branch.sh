#!/usr/bin/env bash
# push-archive-branch.sh - one step: publish the rebuilt archive branch.
#
# Needs a token with Contents: Read and write (and Actions: Read and write if
# you want the workflow dispatched from here). It is read from the environment
# and never printed, never written to a file, never passed as an argument.
#
#   GITHUB_TOKEN=... ./scripts/push-archive-branch.sh            # push the branch only
#   GITHUB_TOKEN=... ./scripts/push-archive-branch.sh --to-main  # push the branch, then fast-forward main
#   GITHUB_TOKEN=... ./scripts/push-archive-branch.sh --to-main --dispatch
#
set -euo pipefail

OWNER_REPO="sayedyehia1994-collab/egx-screener-site"
BRANCH="archive-rebuild"
WORKFLOW="refresh.yml"

: "${GITHUB_TOKEN:?set GITHUB_TOKEN to a token with contents:write on ${OWNER_REPO}}"
REMOTE="https://x-access-token:${GITHUB_TOKEN}@github.com/${OWNER_REPO}.git"

git push "$REMOTE" "${BRANCH}:${BRANCH}"
echo "pushed ${BRANCH}"

if [ "${1:-}" = "--to-main" ] || [ "${2:-}" = "--to-main" ]; then
  git fetch "$REMOTE" main
  git checkout -B main FETCH_HEAD
  git merge --ff-only "$BRANCH"
  git push "$REMOTE" main
  echo "main fast-forwarded to ${BRANCH}"
fi

if [ "${1:-}" = "--dispatch" ] || [ "${2:-}" = "--dispatch" ]; then
  gh workflow run "$WORKFLOW" --repo "$OWNER_REPO" --ref main
  echo "dispatched ${WORKFLOW} on main"
fi

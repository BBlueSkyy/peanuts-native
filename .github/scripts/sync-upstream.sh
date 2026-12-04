#!/usr/bin/env bash
set -euo pipefail

# Never run candidate code from this job; its token can write branches and PRs.
[[ "${GH_REPO:-}" == BBlueSkyy/peanuts-native ]] || exit 1
git fetch --no-tags origin refs/heads/main
base="$(git rev-parse FETCH_HEAD)"
git fetch --no-tags https://github.com/igawa6/peanuts-native.git refs/heads/main
upstream="$(git rev-parse FETCH_HEAD)"
note() { printf '%s\n' "$*" | tee -a "$GITHUB_STEP_SUMMARY"; }
note "Fork main: $base"
note "Upstream main: $upstream"

if git merge-base --is-ancestor "$upstream" "$base"; then
  note "Already integrated; no branch, PR or build needed."
  exit 0
fi

# One outstanding update at a time. Do not modify or reopen existing PRs.
open="$(gh pr list --repo "$GH_REPO" --base main --state open --limit 100 --json headRefName,number --jq '.[] | select(.headRefName | startswith("sync/upstream-")) | .number')"
if [[ -n "$open" && "${DRY_RUN:-false}" != true ]]; then
  note "Existing integration PR(s): $open. Review before starting another."
  exit 0
fi

branch="sync/upstream-${upstream:0:12}-${base:0:12}"
git switch --detach "$base"
git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
  -c core.hooksPath=/dev/null merge --no-ff --no-edit "$upstream" || {
    note "Merge requires manual resolution:"
    git diff --name-only --diff-filter=U | tee -a "$GITHUB_STEP_SUMMARY"
    git merge --abort
    exit 1
  }
candidate="$(git rev-parse HEAD)"
git merge-base --is-ancestor "$base" "$candidate"
git merge-base --is-ancestor "$upstream" "$candidate"

# Changes to CI and its scripts require manual review before any automation
# runs them. Keep the trusted workflows and signing mechanism intact.
if ! git diff --quiet "$base" "$candidate" -- .github; then
  note "Upstream changes CI configuration/scripts. Manual review required:"
  git diff --name-only "$base" "$candidate" -- .github | tee -a "$GITHUB_STEP_SUMMARY"
  exit 1
fi
# Do not run integration code with write credentials.
git diff --stat "$base" "$candidate" | tee -a "$GITHUB_STEP_SUMMARY"
if [[ "${DRY_RUN:-false}" == true ]]; then
  note "Dry run passed. No branch or PR published."
  exit 0
fi

# Abort if main advanced during preparation.
current="$(git ls-remote origin refs/heads/main | cut -f1)"
[[ "$current" == "$base" ]] || { note "Main moved; retry on the next run."; exit 1; }
# Never overwrite an existing integration branch, even with a normal push.
existing="$(git ls-remote origin "refs/heads/$branch")"
if [[ -n "$existing" ]]; then
  note "Integration branch already exists: $branch. Inspect it manually; no overwrite."
  exit 1
fi
git push origin "$candidate:refs/heads/$branch"
url="$(gh pr create --repo "$GH_REPO" --base main --head "$branch" --draft \
  --title "Integrate upstream ${upstream:0:12}" \
  --body "Upstream: $upstream. Fork base: $base. Review changes, regression results and signed APK before merging. Never merged automatically.")"
note "Draft PR: $url"
printf 'candidate=%s\npr=%s\n' "$candidate" "$url" >> "$GITHUB_OUTPUT"

# Upstream integration

After merging this configuration into main, enable Actions/scheduled runs if GitHub
has disabled them for this fork. In Settings > Actions > General, allow GitHub
Actions to create pull requests if permitted by repository policy.

The Upstream integration workflow checks igawa6/peanuts-native main every six
hours (17 minutes past the hour, UTC). Manual runs default to dry run. It does
nothing if already integrated, stops on conflicts or changes under .github,
and keeps at most one outstanding sync PR. It creates a uniquely named
integration branch and a draft PR; it never updates main, force-pushes, or merges.
Existing experimental branches are not touched.

Regression checks and the APK build use reusable workflows on the exact integration
commit. This is necessary because events created with GITHUB_TOKEN may not
trigger other workflows. The APK is signed in a fresh job that does not check
out or execute candidate code, and verifies the existing certificate digest.
The unsigned artifact is temporary; install only peanuts-android12-consolidated.

Review the PR diff and the workflow results, then test the signed APK on device.
A clean merge and passing tests cannot guarantee game compatibility.
When accepting an upstream integration, use a merge commit (not squash/rebase)
so Git retains the upstream ancestry. Close rejected PRs manually; an existing
integration branch is never overwritten. If PR creation fails after branch
publication, inspect the branch and create the PR manually. For a failed test
or build, use Re-run failed jobs or manually run the appropriate workflow on
the integration branch. If upstream changes .github or a merge conflicts,
resolve it manually in a separate branch. No automatic approval or merge exists.

The version label in the existing APK workflow is unchanged and must be updated
when adopting a new release.

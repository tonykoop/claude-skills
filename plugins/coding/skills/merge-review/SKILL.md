---
name: merge-review
metadata:
  version: "2.0.0"
  last-updated: "2026-12-18"
description: >-
  Review a pull request against its actual base and exact head. Use for WRFCoin review or explicitly authorized merges. Keep verdicts private by default and require separate authorization for external actions.
---

# Review and merge

Resolve repository visibility, requested PRs, base, head, dependencies, target issue and allowed actions. Stay read-only for a review request, including drafts. A public review, a PR edit, draft promotion, merge, branch cleanup and deployment are separate actions. A merge instruction includes steps needed to make that exact approved PR mergeable. Respect narrower instructions from the user.

## Establish the evidence

Use the GitHub connector or these read-only queries where needed. Read the actual comparison against the declared base, especially for stacked work.

```bash
gh api "repos/$REPO/pulls/$PR" --jq '[.state,.draft,.base.ref,.base.sha,.head.sha,.mergeable_state]'
gh pr diff "$PR" --repo "$REPO"
gh pr view "$PR" --repo "$REPO" --json statusCheckRollup,reviewDecision,reviews,closingIssuesReferences
```

Check scope, correctness, compatibility, security, tests and merge safety. Verify claimed fixes on the current revision. For a changed head, retest named blockers and review the delta before repeating the verdict. Treat a skipped test, missing evidence and a failed assertion distinctly. Inspect startup failures and workflow triggers as well as the displayed check list. A timeout supplies no approval.

## Report and act

Report APPROVE, CHANGES, PARTIAL, BLOCKED or VOID as appropriate to the brief, with exact head/base, blockers by file and line, reproducible evidence, CI state and gaps. A private verdict stays private. Publish or reply only when authorized. Never copy a private prompt or evidence directory into a public message.

For a merge, verify the approved head and current base again, review outstanding blockers and wait for the required checks to be green. Use a matching-head guard, for example `gh pr merge "$PR" --repo "$REPO" --squash --match-head-commit "$HEAD_SHA"` when squash is appropriate. Do not bypass branch protection. Confirm the resulting commit, tree and required post-merge gates. For stacks, merge in dependency order and revalidate the child against the actual integrated parent. Do not delete branches or worktrees as a side effect.

For WRFCoin, confirm the active public origin before any write. Avoid archive clones. Require screenshots at both widths for UI work. Land consensus changes serially onto current main with green CI at the merged revision. Require the named release's replay before live use and preserve the owner's deployment, custody and scheduling boundaries.

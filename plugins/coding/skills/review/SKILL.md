---
name: review
metadata:
  version: "1.1.0"
  last-updated: "2026-12-18"
description: >-
  Give a private, read-only verdict on one pull request at its current revision. Post only when explicitly requested. For authorized merge work use merge-review.
---

# Single PR verdict

Apply the evidence and reporting sections of [merge-review](../merge-review/SKILL.md) to one PR. Examine the declared base and head, linked scope, review history, unresolved threads, tests and checks. Verify prior findings at the current revision. Record any changed-head delta. For read-only review, leave the PR, draft state, issues, working tree and external systems unchanged.

Send a concise verdict with scope, confidence, blockers, path and line references, test coverage, CI state and limitations. Use the user's requested format. Publish only to an explicitly authorized destination after confirming the head still matches. Exclude private evidence, credentials and local details. Stop after delivery. A separate merge request belongs to merge-review.

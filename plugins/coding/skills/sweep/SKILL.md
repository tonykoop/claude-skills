---
name: sweep
metadata:
  version: "1.1.0"
  last-updated: "2026-12-18"
description: >-
  Triage or review a named set of open pull requests. Check each head and base, keep reports private by default and never merge during a sweep.
---

# Review a PR queue

Resolve only the requested repositories and filters. If the current scope is unambiguous, use it. Keep unrelated personal projects and private repositories out. List open PRs with number, draft, base, head, state, latest verdict and CI. Use pagination. Report unreadable sources as unknown.

Group dependencies, then review in order. Skip closed and merged items. A prior verdict applies only to the same revision and comparison base unless the user requests a fresh review. Check every changed head and eligible new PR. Use [review](../review/SKILL.md) for single-item evidence. Respect a restricted re-review scope. Avoid unnecessary fan-out or duplicate polling.

Report counts for approved, changes, blocked, partial, skipped and remaining work. Identify exactly which PRs are ready for the next decision. Keep the report private unless the user explicitly authorizes posting. Check head and destination again before any approved publication. Do not move drafts, merge or clean up branches.

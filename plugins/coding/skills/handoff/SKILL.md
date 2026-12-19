---
name: handoff
metadata:
  version: "2.0.0"
  last-updated: "2026-12-18"
description: >-
  Prepare a private task brief or revision handoff for an engineer or an existing agent. Use when the user asks for a handoff or an authorized message, including WRFCoin. Keep public summaries separate.
---

# Engineering handoff

Identify the audience, owner, deliverable, repository, exact base and target revision. Read the active assignment, record what is already verified and identify the stop point. Preserve an immutable brief. Use an isolated worktree off the active origin. Keep unrelated or unfinished work in place.

## Private brief template

- **Goal and scope** — expected outcome, owned files and exclusions
- **Starting point** — verified origin, worktree, branch, base and head, dependencies, relevant state
- **Authority** — actions already approved, external actions on hold, decisions reserved to the user
- **Evidence** — minimal reproducer, expected initial failure, tests run and exact results, remaining gaps
- **Delivery** — requested output, recipient and stop point

For a revision, keep the existing branch, map findings to tests and check for a changed head. Never clean a shared worktree, force-reset a branch or silently reassign another agent's work.

## Delivery

Write only the requested private artifact by default. A handoff request alone does not authorize sending, creating a PR or publishing comments. For an explicitly requested message to an existing agent, verify the session, window, pane, thread title and recent context. Prefer the thread interface. Leave any pending plan, permission prompt or typed input intact. Send a concise authorized message only to the confirmed thread and check for delivery. Never answer on behalf of the user.

For WRFCoin, use the current private plan or decision log and a worktree from the active repository. No persona grid. Heavy Core4 work belongs on CT102, assigned Desktop work on CT103. Keep producer changes behind the operator's kit. No private plan, local address, system identifier, raw log, token or held case belongs in a public PR. When authorized, write a new public summary using repository paths, the reproducible change and non-sensitive evidence.

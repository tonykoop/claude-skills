---
name: scaffold-hygiene
metadata:
  version: "1.0.0"
  last-updated: "2026-12-18"
description: >-
  Run a private read-only WRFCoin audit of build scripts, docs, environment assumptions, routes and CI scaffolding. Use to identify drift without automatically creating issues or dispatching agents.
---

# Scaffolding hygiene

Start from the named repos and current task. Verify the active repository and revision with Git. For WRFCoin check the public clones, or the explicitly assigned private worktree. Exclude archive clones, caches and old generated output. Use current owner rules and active briefs. Never select a historical sprint from a date glob.

1. Compare tracked scripts, working directories, flags and required tools against current docs and workflow steps. Check any hardcoded path by testing existence and origin. Inspect effects before execution.
2. Trace routes to callers. Compare methods, roles, payload fields, error cases and timeouts. Check whether tests reach the named endpoint and fail when the behavior is removed.
3. Check test isolation and nonzero counts. Flag hidden live database access, example credentials, destructive cleanup, unsupported deployment paths or stale owner assumptions. Never reproduce a side effect to document it.
4. Compare current CI policy and installed tool versions with the guide. Distinguish missing permission, a retired runner, a queued job and a real failure.

Write the report only to the requested location or return it privately. Group by severity with file and line, exact revision, evidence, owner and a small proposed repair. Search existing issues only within scope. External issue or label writes require separate authorization. Use sanitized public evidence for any authorized post.

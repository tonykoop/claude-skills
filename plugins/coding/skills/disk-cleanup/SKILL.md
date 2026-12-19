---
name: disk-cleanup
metadata:
  version: "1.3.0"
  last-updated: "2026-12-18"
description: >-
  Inspect disk pressure and estimate reclaimable space in development worktrees.
  Default to a dry run. Apply only authorized, scoped cleanup and verify the
  measured result. Never prune Docker on a chain host.
---

# Disk recovery

Measure free space on the affected volume before and after work. Identify the actual host role, release requirements, backup budget, alert threshold and build minimum separately. A successful build-space check does not clear a monitoring warning. Skip active builds. Preserve dirty trees, live volumes, private records, rollback material and unrelated caches. Avoid a global cleanup when only one cache was approved.

The helper inspects target/debug under the supplied WORKTREES_DIR. Use `--worktree NAME --skip-branches` for a single target. The script measures the target's allocated bytes, which can differ from filesystem free space. Zero reclaimed is a possible result. Cache cleanup is a separate manual action. Only remove explicitly approved, idle, regenerable caches and verify ownership and resolved paths first. Never stop WSL to shrink a disk that hosts a live service.

## Defaults

- `--dry-run` is the default. Nothing is deleted; the skill reports
  estimates only.
- `--apply` enables scoped Cargo cleanup and any separately authorized branch operations.
- **Never pass `--include-docker` on a host that runs a chain node** (WRFCoin: ws, Mango,
  CT101). If the node container is stopped (e.g. mid-release) its chain-data volume counts
  as unused and is deleted.
- `--include-docker` adds `docker system prune --volumes` to the apply
  list (requires `--apply`).
- `--prune-worktrees` enables the stale-worktree-removal step (clean + merged
  only; persona homes always protected). Dry-run unless combined with `--apply`.

## Usage

Run the bundled helper with the actual roots selected for this task. Inventory uses local Git references. Refresh them separately if needed. Stale references are insufficient to justify deletion.

```bash
WORKSPACE_DIR="$workspace" WORKTREES_DIR="$trees" bash scripts/disk-cleanup.sh --dry-run --skip-branches --worktree "$name"
```

Before an approved apply, check the exact target, active processes, owner instructions, dirty state, worktree users, branch ancestry and rollback needs. Avoid force. Branch and worktree pruning need their own scope. Never touch the primary checkout, unmerged work, live release artifacts or a branch used by another worktree. Keep Docker pruning disabled on producer hosts even when a node is temporarily stopped. The helper rejects known WRFCoin workspaces and containers but cannot infer every live host.

Report estimates separately from measured target deltas and free-space changes. Report a failed clean and preserve the remaining data. Never run a WSL shutdown or volume shrink as part of this skill.

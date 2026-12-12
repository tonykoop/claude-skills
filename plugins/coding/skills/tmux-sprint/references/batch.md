# Non-interactive batch mode

Use this opt-in mode instead of sending keys to an interactive persona grid when every worker can execute one assignment and exit. Keep existing interactive workflows unchanged. Never use this mode for WRFCoin. Python 3.10+, recent tmux, POSIX flock and a private local filesystem are required. Tested with tmux 3.6 on Linux.

## Before dispatch

A plan is executable input. Read every provider command, assignment, configuration and path first. Use a private owner-controlled directory outside the repository, separate worktrees underneath, and a unique plan name. Use the user's authorized providers, budgets and sandbox. Do not accept an untrusted checkout's plan or run repository-defined callbacks automatically. This is cooperative orchestration, not a security boundary. Each provider must enforce its own access limits. Never grant extra access just to make a handoff work.

Here is an example for one approved Codex CLI worker and a separate reviewer. Both worktrees must already exist. The reviewer brief identifies the author branch to inspect read-only. Each brief should require its final message to state commands, results, limitations and decision. The reviewer must start its final answer with exactly APPROVE, CHANGES or BLOCKED followed by whitespace.

```json
{
  "workers": 7,
  "stagger": 10,
  "providers": {
    "local": {
      "limit": 4,
      "starts": 2,
      "argv": ["codex", "exec", "--sandbox", "workspace-write",
               "--output-last-message", "{out}/VERDICT",
               "Read {brief} and execute only that assignment."]
    }
  },
  "jobs": [
    {"id":"build","cwd":"author","provider":"local","brief":"build.md","outputs":["VERDICT"]},
    {"id":"audit","cwd":"reviewer","provider":"local","brief":"audit.md","outputs":["VERDICT"],"review":true,"needs":["build"]}
  ]
}
```

From a separate manager terminal in the skill folder, with PLAN set to the absolute plan path:

```bash
python3 scripts/batch.py check "$PLAN"
python3 scripts/batch.py run "$PLAN"
# In another terminal, or after a manager interruption
python3 scripts/batch.py status "$PLAN"
python3 scripts/batch.py resume "$PLAN"
```

Keep run attached to a supervisor or a dedicated manager window. The worker session has a random batch name. Each worker receives a single window, independent of pane indices. A manager lock excludes other dispatchers for that plan. Never run overlapping plans against the same checkout. Relative paths may not escape the plan directory. Set optional job field head to an expected full Git SHA to enforce repository root and revision before execution. The scheduler also pins the plan, briefs, canonical working directories and filesystem identity. Concurrent writers to one directory are serialized. Use distinct non-overlapping worktrees.

## Contract

- Provider argv is an array passed without shell evaluation. Tokens {id}, {cwd}, {brief} and {out} expand once. Set provider limit for concurrency and starts for total launched attempts, including retries. These are per-plan admission limits, not token or dollar meters. No automatic provider switching. Use a dedicated adapter for other CLIs. Require noninteractive execution and prevent token or secret output.
- Each attempt gets a fresh private directory beneath PLAN.batch, containing log, started, inputs.json, receipt and required outputs. Use single-component output filenames. The wrapper writes stdout and stderr to log and mirrors to tmux. The manager verifies nonempty regular single-link outputs and digests. inputs.json contains dependency statuses and paths where artifacts exist. Give read access to reviewed dependencies only as the assignment permits.
- Declare jobs in dependency order. Use needs for successful delivery or affirmative review only. Use after to reconcile any terminal outcome, including failure. Use on_changes with an earlier review ID for a preauthorized, scoped repair. Do not also require success from that reviewer. Add a separate re-review needing the repair. A skipped repair does not count as a passed re-review. Never create open-ended loops. The original CHANGES remains in history even after a repair. Read the final independent verdict.
- For review jobs, a missing or invalid VERDICT fails closed. Ordinary jobs need only the required artifacts and zero exit. Delivery is not approval. A worker with a review decision of CHANGES or BLOCKED, or a failed launch, does not release success-dependent work. Failed attempts retain their windows for diagnosis. Successful workers close their own windows after log and receipt persistence. Never close arbitrary pane IDs.
- Only jobs explicitly marked retry75 (1–3) retry provider exit 75, with a 30-second multiple backoff. Enable only for idempotent tasks and adapters whose exit 75 means temporary failure. A fresh output directory does not undo edits. No retry for a lost pane, permission prompt, ambiguous outcome or exhausted start budget. Set stall in seconds (default 1800) for quiet workers. Adapters can write quota, permission or blocked into {out}/alert. Remove a resolved prompt marker before returning success. A quota marker stops new starts for that provider in this plan. No automatic approvals.
- Resume the same plan. The manager reuses the pinned tmux socket, even from a different terminal. An unreachable server with unreceipted workers stops dispatch and preserves their reservations. Reconcile lost servers manually. A reserved attempt is written before launch. Reattach by attempt token, consume existing receipts and revalidate artifacts. After a 30-second grace, a missing attempt on a reachable server without a receipt becomes interrupted. Investigate before explicitly planning a new attempt. No implicit relaunch of interrupted jobs. Resume refuses changed inputs. Keep state, logs and worktrees private. This recovers state after a restart, not a lost provider process.
- The manager exits nonzero for unresolved exceptions to delivery including a recorded CHANGES, even if a subsequent remediation succeeded. Inspect the individual verdicts and effect on releases. Neither a zero exit nor a closed window authorizes publication.

Workspace paths are literal. Git head pins are checked during preflight and immediately before launch. The manager rechecks completed output hashes each tick, so keep receipts small and store bulk media separately. Grace and stall intervals use the wall clock. Check for clock changes when investigating suspected stalls.

### Recovery after losing the server

If resume reports an unreachable socket, keep this plan and its reservations.
Check the original host and socket with `tmux -S SOCKET list-panes -a`. When it is
reachable, run resume on the same plan. For a permanent loss, inventory started
attempts and their receipts, check for surviving worker processes and uncommitted
work, and compare each affected branch and artifact with the last checkpoint.
Do not infer completion or retry a write from a missing pane. Have the owner
resolve uncertain effects. Once no worker is still writing, make a **new** plan
containing only authorized unfinished work, with fresh head pins, remaining
provider budget and references to the preserved evidence. Do not rewrite state
or delete lock files to force a restart.

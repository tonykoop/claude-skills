---
name: sprint-supervisor
version: 1.11.1
last-updated: 2026-12-12
description: Babysit a running multi-pane tmux agent sprint while the user is AFK or asleep. Combines event-driven Claude PermissionRequest, idle, and stop hooks with a mixed-provider tmux watchdog and a ~4 min reconciliation loop; auto-approves only narrow routine prompts, catches composed-but-unsubmitted handoffs, escalates destructive prompts, and produces a morning summary. Use this skill whenever the user says "watch the sprint", "supervise overnight", "I'm going to bed keep the sprint going", "babysit the panes", "keep an eye on twingrid", or invokes "/sprint-supervisor" — even without the word "supervisor". Scales by named scope — one instance handles a twingrid (18 panes), multiple instances divide-and-conquer a triplegrid or quadgrid by scoping each supervisor to a slice of grids coordinated via /tmp lockfile so peers don't double-approve.
---

> **Not for WRFCoin (owner, 2026-10-30 reset).** The WRFCoin workspace no longer uses tmux
> grids, persona panes or supervisors, and agents there must never answer another pane's
> permission prompts. Do not use this skill in `/home/tony/wrfcoin*`; use parallel agents
> with their own worktrees instead. It remains available for other projects.

# /sprint-supervisor

Watch an already-running tmux sprint and keep it unblocked while the user is away. The sprint manager (an agent in tmux window `0:0`) dispatches work to a persona grid; this skill steps in when either the manager or a grid pane stalls on a permission prompt the user would normally answer.

This skill is intentionally split from the mechanical watchdog hook. The hook absorbs the routine ~70% of approvals (plain edit prompts) without needing a model in the loop. This skill handles the judgment 30% — command approvals, rate-limit prompts, refusal-list calls, and the morning summary.

> **Project-agnostic core.** This skill is the generic `tmux-agent-supervisor`. All project-specific behavior (refusal-list paths, approval-rubric entries, repo groupings, host names, citation format) lives in a config file — see the **Configuration** section. A worked configuration for one real project ("wrfcoin") ships as the commented example block in `references/supervisor-config.example.yaml`; treat it as illustrative, not as a default.

`tmux-boss` was consolidated here. Its portable approval rubric and operation
model now live in `references/`; use them when adapting this supervisor to a
different project profile.

## Non-interactive batches

When the user asks about batch.py, a dependency pool, or workers that exited with status zero, use the [batch reporting contract](../tmux-sprint/references/progress.md). Do not send keys, modal approvals, /goal, or persona nudges to these windows. Collect durable events with progress.py next, relay checkpoints to the user, and reconcile the final STATUS.md against review decisions before ending supervision. Escalate quota, missing input, permission, stale manager, or review blockers promptly. A planned repair can run only through an explicitly authorized on_changes dependency. Check the subsequent independent verdict. Respect provider caps and never switch providers to avoid a limit. A separate background process cannot post in this chat by itself.

## Configuration

The refusal list, the approval rubric, and the project-specific labels (repo groupings, host names, workspace paths, PR citation format) are **externalized into a config file** so the skill core stays generic and you can release or share it without leaking project internals.

**Where to look.** On first run, look for a supervisor config in this order and use the first one that exists:

1. `$SPRINT_SUPERVISOR_CONFIG` (explicit path, if the user set it)
2. `~/.claude/sprint-supervisor-config.yaml` (per-user install)
3. `<skill-dir>/references/supervisor-config.example.yaml` (bundled generic defaults — safe fallback)

If only the example is found, run with the **generic defaults** from it (conservative refusal list, provider-agnostic rubric, placeholder labels) and mention once that the user can copy the example to `~/.claude/sprint-supervisor-config.yaml` and customize it.

**What the config controls** (see `references/supervisor-config.example.yaml` for the full schema and a commented wrfcoin-flavored example):

- `workspace_dir` / `worktrees_dir` — the roots the refusal list treats as "safe to operate within". Anything destructive *outside* these escalates.
- `refusal_list` — patterns that must never be auto-approved (data wipes, force-push to protected branches, secret exfiltration, permission-policy broadening, etc.). Generic defaults are provided; projects extend with their own protected hosts/paths.
- `approval_rubric` — the allow/confirm/escalate rows by prompt shape. The defaults are provider-agnostic (codex/claude/gemini/agy); projects add their own benign-command allowlist (e.g. read-only ops on a specific host).
- `labels` — `repo_groups` for the morning summary, `pr_citation_format` (e.g. `<owner>/<repo>#<n>`), `protected_branches`, and any named host aliases.
- `notifications` — Slack channel id (or none), and whether to use `PushNotification`.

When this SKILL.md gives a concrete example (a path, a host, a repo group), read it as a **placeholder** that the config supplies for real. The illustrative strings below use `<repo>`, `~/work/<project>`, `<host>` etc. on purpose.

## Invocation modes

The skill scales by being invoked multiple times with different **scopes**. A scope is just a name + a set of tmux targets to watch.

**Single supervisor (default, twingrid):**
```
/sprint-supervisor
```
Scope = `default`. Watches the manager (`0:0`) and all panes in `twingrid-a` and `twingrid-b`. This is what the user almost always wants.

**Scoped supervisor (triplegrid+ or specialized):**
```
/sprint-supervisor group-a --targets twingrid-a
/sprint-supervisor group-b --targets twingrid-b,twingrid-c
/sprint-supervisor group-c --targets twingrid-d
```
The first token after the skill name is the scope name. `--targets` is a comma-separated list of tmux sessions (or `session:window.pane` IDs if the user wants finer granularity). The manager pane (`0:0`) is **always watched by every scope** unless the user passes `--no-manager` — the manager is the brain and you want every supervisor to notice if it dies.

**If the user invokes the skill without a clear scope and you're not sure**, ask:
> "What should I watch? Defaults: scope=`default`, targets=`twingrid-a` and `twingrid-b`. Say something like 'just group-a on twingrid-a' if you want me scoped narrower."

## Dispatch modes — warm-start vs cold-start

The skill assumes a running sprint by default (warm-start). But it is often dispatched remotely (e.g. from the Claude mobile app while away from the desk), and in that case the sprint manager itself may not be running yet. The skill detects this on first iteration and bootstraps if needed.

**Warm-start (default).** A sprint manager is already running in `0:0` and panes already exist in the target sessions. Skip straight to the loop.

**Cold-start (remote-dispatch).** No manager pane, no target sessions. The skill must:

1. Confirm with the user (one round-trip) that a cold-start is intended — don't auto-bootstrap on a misfire.
2. Hand off to the **sprint-manager skill** to set up the tmux topology (twingrid by default) and start the manager. Don't reimplement that here — it's a separate skill with its own contract.
3. Wait until the manager pane is producing output (poll `0:0` every 30s for up to 5 min).
4. Once the manager is healthy, begin the normal supervisor loop.

The cold-start detection itself is simple — capture `0:0` and the configured target sessions, and decide based on what you see:

```bash
tmux capture-pane -p -t 0:0 -S -20
tmux has-session -t twingrid-a
```

See `references/dispatch-patterns.md` for worked patterns including the mobile cold-start handshake, the scheduled-task pattern for nightly recurring supervision, and the routines integration once that capability is generally available. The forward-looking `nightly-sprint` routine design and the scheduled-task→routine migration path live in `references/routines-integration.md` (blocked on Anthropic routines GA — design-only, issue #161).

## Prerequisites (verify before starting)

1. **Auto mode is on.** Without it, you'll prompt the user on every tool call and the whole point is defeated. If auto mode is off, ask the user to enable it before continuing.
2. **Sprint manager is running** in tmux window `0:0`. Capture it once to confirm
   with a direct, individually targeted call (no pipeline):
   ```bash
   tmux capture-pane -p -t 0:0 -S -20
   ```
3. **Target sessions exist.** Run `tmux list-sessions` and verify your scope's targets are present.

3a. **Do NOT pair this skill with a `/goal` stop-hook.** A goal bound to "finish the sprint" re-fires after every response and floods the loop with no-op "goal not satisfied" acks. Rely on ScheduleWakeup cadence + stuck-pane events. If the user sets `/goal` anyway, flag the noise once and proceed.
4. **Event hooks and watchdog are installed** (recommended, not required).
   Install the Claude hooks into the project settings with the actual manager
   pane and scope. The installer preserves existing settings/hooks, writes a
   backup, and is idempotent:
   ```bash
   <skill-dir>/scripts/install-hooks.sh \
     --settings <workspace>/.claude/settings.local.json \
     --supervisor-pane manager:0.0 \
     --scope <scope> \
     --supervised-panes "<pane> <pane>"
   ```
   `--supervised-panes` is what the `Stop` gate watches (see "Close the
   busy-supervisor window" below); omit it and the gate falls back to the
   lockfile's targets.
   The `PermissionRequest` hook auto-allows only a small single-command
   read-only allowlist plus `tmux capture-pane` / `tmux send-keys` when the
   request originates in the declared supervisor pane. Unknown and refusal
   shapes remain ordinary permission prompts and emit an event.

   Start the mixed-provider watcher after writing the lockfile in step 5:
   ```bash
   nohup <skill-dir>/scripts/sprint-watchdog.sh \
     --scope <scope> --targets "twingrid-a twingrid-b" \
     > /tmp/sprint-supervisor/watchdog.out 2>&1 &
   echo $! > /tmp/sprint-supervisor/<scope>.watchdog.pid
   disown
   ```
   The watcher can also take targets from the scope lockfile. It uses two
   consecutive idle observations, wide pane captures, and verified
   `C-m` submission for queued handoffs. Run `--once --dry-run` before an
   unattended launch. Without hooks/watchdog, retain the scheduled
   reconciliation loop as the fallback.
5. **Claim the scope.** Write a lockfile so peer supervisors can see your slice and avoid stepping on it. The lockfile is also where you persist state across wakeups so the wakeup prompt itself can stay tiny (see "Loop cadence" below):
   ```bash
   mkdir -p /tmp/sprint-supervisor
   cat > /tmp/sprint-supervisor/<scope>.lock <<EOF
   {
     "scope": "<scope>",
     "manager_pane": "0:0",
     "supervisor_pane": "manager:0.0",
     "targets": ["twingrid-a", "twingrid-b"],
     "started": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
     "heartbeat": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
     "iter": 0,
     "current_phase": "cold-start",
     "last_goal_achieved_seen_at": null,
     "last_status_summary": null,
     "notable_events": []
   }
   EOF
   ```
   Field semantics:
   - **`supervisor_pane`** — the one pane allowed to issue standing
     `tmux capture-pane` / `tmux send-keys` commands through the permission
     hook. Resolve it before installation; never point it at a worker.
   - **`current_phase`** ∈ {`cold-start`, `active`, `idle`, `re-engaged`} — drives cadence (see "Loop cadence").
   - **`last_goal_achieved_seen_at`** — ISO timestamp of the most recent cycle that saw the manager's "Goal achieved" pill; used to decide when to ramp to idle cadence.
   - **`last_status_summary`** — one-line summary of the most recent action ("approved Round 32 merge loop (14 PRs)", "manager idle on Goal achieved", etc.) so the wakeup prompt can resume statefully without re-pasting context.
   - **`notable_events`** — append-only list of dicts `{iter, time, event}` for anything you'll want in the morning summary (escalations, refusals, pile-ups, provider failovers, etc.). Keep it bounded (~50 entries; drop oldest).

   Refresh `heartbeat` each cycle. Read peer lockfiles before approving any pane — if a peer's `targets` claims the pane and its heartbeat is fresh (<15 min), skip it.

## Loop cadence — adaptive (30s / 240s / 1800s)

Cadence is driven by `current_phase` in the lockfile. Pick the next-wakeup delay from this table at the end of each iteration:

| Phase | Trigger | `delaySeconds` |
|---|---|---|
| `cold-start` | `iter` < 3, or `.pending` marker non-empty | **60** (clamped from desired 30) |
| `active` | Any manager prompt seen in the last 2 cycles, OR any grid pane stuck in the last 2 cycles | **240** |
| `idle` | No prompts seen for 2 consecutive cycles AND `last_goal_achieved_seen_at` is within the last 30 min | **1800** |
| `re-engaged` | Manager was `idle` last cycle but is now producing output / has a prompt again | **240** (revert to active next cycle) |

**Cache cost reasoning:**
- 30s ideal for cold-start (but the runtime clamps to 60) — manager-side prompts cluster at sprint kickoff (dispatch escalation, first verification sweep). Front-loading attention saves user friction.
- 240s during active work — under 300s = prompt cache stays warm.
- 1800s when idle — one cache miss per cycle, but earns it back by sleeping past long quiet periods. Avoid the 300s "worst-of-both" trap.

**Phase transitions:**
- Set `current_phase` = `cold-start` on first iteration. Bump to `active` once `iter ≥ 3` OR you've handled at least one prompt.
- Set `current_phase` = `idle` when both: (a) the last 2 captures of the manager pane showed "Goal achieved" or no `Would you like to` prompts, AND (b) `last_goal_achieved_seen_at` is set within the last 30 min.
- Reset to `active` (or `re-engaged`) as soon as the manager emits a fresh prompt or a grid pane gets stuck.

**Wakeup prompt is now ONE LINE.** Persist all state in the lockfile and let the wakeup prompt be:
```
Resume /sprint-supervisor for scope <scope>. State in /tmp/sprint-supervisor/<scope>.lock.
```
This survives compact boundaries (the SKILL is re-loaded by the harness) and saves ~3KB of re-pasted rubric per cycle. Do NOT re-paste the rubric, target list, or per-iter status into the wakeup prompt — that drove ~30 wasted cycles' worth of cache bloat in the 2026-05-18 run.

**Event wake is conditional, not magical.** `supervisor-event.sh` always writes
the event and `.pending` marker. If the declared supervisor pane is an idle
Claude/Codex TUI, it also sends a short file-reference nudge and verifies the
Codex submit path with one bounded second `C-m`. It never interrupts a busy
supervisor. ScheduleWakeup/human input remains the fallback latency floor when
the manager is busy, absent, or not a recognized agent TUI.

**Close the busy-supervisor window with the Stop gate.** Because the nudge fires
only when the supervisor is idle, a prompt raised while the supervisor is
mid-turn waits until the supervisor next goes idle — which is exactly when it is
about to stop. `scripts/stop-gate.sh` runs on `Stop`, captures every pane in
`SPRINT_SUPERVISED_PANES` (falling back to the lockfile's `supervised_panes` /
`targets`), and returns `{"decision":"block"}` naming the pending command if any
pane still has an unanswered permission prompt — sending the supervisor back to
answer it instead of ending the turn. It skips panes showing `esc to interrupt`
(prompt already answered, output still scrolling) and self-releases after
`SPRINT_STOP_GATE_MAX` (default 5) consecutive blocks, so a refusal-shape prompt
awaiting the owner cannot livelock the session. The gate runs only in the declared supervisor. Its per-prompt bound persists until the pending set changes or clears, independently of the single-turn stop_hook_active flag. Wire it with
`install-hooks.sh --supervised-panes '0:0.0 2:0.0'`.

This matters more than it sounds. On 2026-08-11 a Codex manager sat blocked
through several multi-minute supervisor turns and the *user* — who was supposed
to be asleep — had to clear the prompts by hand. Neither obvious fix works:
polling cadence still stalls an agent for the whole interval (an agent can prompt
five times in five minutes), and blanket auto-approval trades the stall for
unreviewed commands. Answering promptly, enforced at the one moment the
supervisor is guaranteed to be about to go idle, is the fix. Pair it with the
discipline of checking supervised panes as the **first** action of every turn.

The hooks are deliberately narrow. Claude's `PermissionRequest` hook may return
an allow/deny decision, while `Notification` exposes `permission_prompt` and
`idle_prompt`; keep matchers scoped and leave unknown commands to the model or
user. See the official Claude Code hooks reference and hooks guide:
`https://code.claude.com/docs/en/hooks` and
`https://code.claude.com/docs/en/hooks-guide`.

### Pending-judgment short-circuit

The watchdog can leave a marker at `/tmp/sprint-supervisor/<scope>.pending` when it sees a command-shape prompt it deliberately won't handle (commands need supervisor judgment, not blind approval). At the top of each iteration, check this file first:

```bash
PENDING=/tmp/sprint-supervisor/<scope>.pending
if [ -s "$PENDING" ]; then
  current_phase=cold-start  # force tightest cadence
  cat "$PENDING"            # read which panes are flagged
  : > "$PENDING"            # clear the marker
fi
```

A non-empty `.pending` file always means "act now, then drop back to your scheduled cadence on the next iteration." This halves the average latency on command-shape prompts without needing event-driven plumbing.

## Each iteration — five steps

### 1. Refresh your lockfile heartbeat + status

Update heartbeat, bump iter, and write back the previous iteration's `last_status_summary` and `current_phase`. At the end of the iteration (after step 6) you'll overwrite these again with the new values:

```bash
LOCK=/tmp/sprint-supervisor/<scope>.lock
python3 - <<PY
import json, datetime
p = "$LOCK"
d = json.load(open(p))
d["heartbeat"] = datetime.datetime.now().isoformat()
d["iter"] = d.get("iter", 0) + 1
json.dump(d, open(p, "w"))
PY
ITER=$(python3 -c "import json; print(json.load(open('$LOCK')).get('iter', 0))")
PHASE=$(python3 -c "import json; print(json.load(open('$LOCK')).get('current_phase', 'cold-start'))")
```

At the end of the iteration, write back `last_status_summary` (one line) and `current_phase` (per the cadence table) and append to `notable_events` if anything noteworthy happened.

### 2. Read peer lockfiles

```bash
ls /tmp/sprint-supervisor/*.lock 2>/dev/null | while read f; do
  scope=$(basename "$f" .lock)
  [ "$scope" = "<your-scope>" ] && continue
  cat "$f"
  echo "---"
done
```

Build a set of "panes owned by peers" from any peer lockfile whose heartbeat is within the last 15 minutes. You'll filter these out in step 4.

### 3. Check the sprint manager

```bash
tmux capture-pane -p -t 0:0 -S -60
```

If a prompt is open, apply the rubric below. The manager pane is the most load-bearing single pane — never skip it, even if a peer also claims it.

### 4. Scan your grid panes

Resolve the specific pane IDs first, then issue **one direct tool call per pane**.
Batch those calls in the client/tool layer so they run in parallel; do not wrap
them in an escalated shell loop, a pipeline, or a command substitution. For
example, the three captures below are three independently-targeted calls:

```bash
tmux capture-pane -p -t twingrid-a:0.0 -S -40
tmux capture-pane -p -t twingrid-a:0.1 -S -40
tmux capture-pane -p -t twingrid-b:0.0 -S -40
```

Read each capture directly and apply the prompt rubric only to a pane that is
not claimed by a peer. `scripts/grid-scan.sh` remains a local diagnostic helper,
not the approval path for unattended escalated shell execution.

For each stuck pane that **isn't** claimed by a peer (from step 2), apply the rubric below. **Space approvals ~2s apart** to avoid agent-pane API overload.

### 5. Periodic post-merge prune sweep (every 4th wakeup ≈ 16 min)

Safety net for merges that happened outside the sprint manager (manual gh merges,
GitHub UI, merge-review called standalone). The merge-time skill already prunes
its own merges; this catches anything it missed.

Track an `iter` counter in your lockfile (initialize to 0, increment each cycle).
Every 4th iteration, run:

```bash
~/.claude/skills/disk-cleanup/scripts/prune-after-merge.sh --sweep --apply --json \
  >> /tmp/sprint-supervisor/<scope>.prune.log
```

The script is safe-by-default (refuses unmerged, dirty, or live-pattern
branches; resets persona worktrees rather than removing them). One sweep is
capped at 20 branches — if more remain, the next sweep will pick them up.

If a peer supervisor's lockfile claims any repo you'd touch, skip those repos
this cycle and let the peer's own sweep handle them. (Sweep mode currently
walks all repos under `WORKSPACE_DIR`; if peers exist, scope yourself by
running the script repo-by-repo with `--repo <name>` for only the repos
relevant to your panes' lanes.) `WORKSPACE_DIR` comes from `workspace_dir` in
the config (see Configuration).

The motivation is the 2026-05 WSL2 disk-bloat incident; see
`feedback_post_merge_prune.md` for the rule and rationale.

### 6. Schedule the next wakeup

Always re-schedule unless the user has returned or an escalation triggered. If escalation triggered, surface to the user and pause — don't auto-resume until the user acknowledges.

## Approval rubric

> The rows below are the **generic defaults**. Project-specific additions (e.g. a benign read-only command allowlist on a named host) come from `approval_rubric` in the config — see `references/supervisor-config.example.yaml`.

**Provider-agnostic note.** Grid panes may be running `codex` (gpt-X), `claude`, `gemini`, or `agy` (Antigravity, Gemini-backed) CLIs. The sprint-manager may also actively *migrate* a budget-exhausted pane from one provider to another (e.g. exit the codex CLI, launch `claude` in the same pane, brief availability test, resume dispatching that lane — see `tmux-sprint/references/provider-failover.md`, repo issue #166). Each CLI has its own prompt phrasing — codex says "Would you like to make the following edits?", claude says it differently, gemini/agy differently again — but the *shapes* are the same: edit confirmation, command confirmation, rate-limit alert. Match the shape, judge the action, ignore which CLI is asking. If you see a prompt shape the rubric doesn't cover (a new CLI's UI, an unusual phrasing), fall through to the "anything else" row and lean conservative.

**agy / Antigravity permission caveat (#191).** agy uses a codex-style allowlist at `~/.gemini/policies/auto-saved.toml`. Treat any prompt asking to broaden that policy — auto-allow `run_shell_command`, add `--dangerously-skip-permissions` / `skipPermissions`, or persistently allow shell — as a **refusal-list** item (escalate, do not approve). One-shot agy edit/command prompts follow the normal shape rows below. Headless `agy -p` panes are non-interactive and raise no permission prompts.

| Prompt pattern | Action |
|---|---|
| `Would you like to make the following edits?` with `1. Yes / 2. don't ask again for these files (a) / 3. No` | `a Enter` |
| `Would you like to make the following edits?` with `1. Yes / 2. No` (no `a` option) | `y Enter` |
| Routine read-only inspection | Consider only direct `git status`, `git diff`, `git log`, `git show`, `git rev-parse`, `git merge-base`, `git ls-remote`, `gh pr view/list/diff/checks` and `gh issue view/list` in the assigned worktree and repository. Check every argument for side effects. Refuse ambiguous flags, custom commands, external helpers, redirects, shell chains, substitutions and persistent allow rules. |
| Claude asks for one of those read-only inspections | Approve once, or for this conversation only if the exact operation and target remain constrained. |
| Writes, including PR or issue changes, pushes and history edits | Never infer write authority from the executable or a read-only grant. Leave the request pending unless the active handoff explicitly authorizes that exact operation and no refusal rule applies. Never persist a shell allowance. |
| `Would you like to run the following command?` for `ssh` read-only ops on a config-listed host (e.g. `<host>`: dashboard scripts, `docker ps`, `find`, `ls`, `git status`) — only if the host appears in the config's allowlist | `y Enter` |
| `Approaching rate limits — Switch to gpt-5.4-mini?` | `2 Enter` (Keep current model). The reason is **not** that downshifting is always wrong — it's that the sprint-manager may have a better plan (e.g. migrate the pane to a different provider entirely: codex → claude → gemini). Preserving model choice keeps that path open. The manager owns the pivot; the supervisor just doesn't shortcut it. |
| Provider availability test prompt (sprint-manager dispatching a brief "are you up?" probe to a freshly-launched `claude` or `gemini` in a previously-exhausted pane) | Same rules as the corresponding edit/command rubric row apply — judge by shape, not by which CLI is asking. |
| Plan-mode modal: "Claude has written up a plan … Would you like to proceed?" (1. Yes, and use auto mode) | `1` then Enter after a quick skim (right repo/family, no fabricated data, nothing destructive). Escalate only genuinely destructive plans (rm -rf, history rewrite, force-push). |
| Anything else, or a command you can't immediately classify | Capture the last 40 lines first (`tmux capture-pane -p -t <pane> -S -40`), then judge. Lean conservative — when in doubt, escalate, don't approve. |

The reason this rubric is structured by prompt-pattern rather than by command-substring is that the agent CLI prompt UI is the stable surface — its options change rarely. Command shapes are not. Match the prompt, then sanity-check the command, then act.

### Hook failures are evidence, not an approval signal

If a pane repeatedly shows `PostToolUse hook exited code 5`, stop approving new
hook installation or policy changes. First capture the exact pane, identify the
hook command and its configured scope, and diagnose the failing dependency or
exit condition. Hooks must fail safe: they may never auto-approve secrets,
destructive commands, protected-branch pushes, Actions, or live deployment.
Only a narrowly scoped, tested hook repair may follow the diagnosis; do not use
a global setting or a broad permission rule to silence the failure.

## Refusal list — do NOT auto-approve, escalate to user

> The patterns below are the **generic defaults**. Projects add their own protected paths/hosts/branches via `refusal_list` in the config — see `references/supervisor-config.example.yaml`. Path/host placeholders (`<worktrees_dir>`, `<host>`, protected branches) are resolved from the config.

If a prompt requests any of these, **do not approve and do not dismiss**. Capture context, fire a `PushNotification` to wake the user, append to `notable_events`, surface it in your next response, and pause the loop:

- Signing, key management, `gpg`, `gpgconf`, `git commit -S` or `git tag -s` operations. Require the owner’s fresh, explicit typed YES for the exact signing action. Never answer a signing prompt on the owner’s behalf.
- Destructive Git operations, deletion requests, `gh release create`, `gh workflow run`, `gh repo delete`, `gh api` writes including `gh api -X DELETE`, credentials, or account changes. Do not infer consent from an executable name or a previous approval.
- `rm -rf` targeting paths outside the configured `worktrees_dir` (default placeholder `~/work/<project>/worktrees/`) or `/tmp/`
- `DROP TABLE`, `DROP DATABASE`, `redis-cli FLUSHALL`, or any other live-data wipe
- `git push --force` (without `--with-lease`) to a protected branch (default: `main` / `master`)
- `git push` to a protected branch directly (not via PR merge)
- Anything that prints, exfiltrates, or writes secrets / env files / private keys
- `git branch -D` against more than 2 branches in one command
- Live service restart on a production/testnet host that isn't authorized by the active handoff contract
- Any command modifying `~/.ssh/`, system services, or sudo state
- Broadening an agent's permission policy: `--dangerously-skip-permissions`, `skipPermissions`, persistently auto-allowing `run_shell_command`, or editing `~/.gemini/policies/auto-saved.toml` to add shell access (agy / Antigravity — #191)

The reason these are hard-stop is that the cost of approving one wrong is catastrophic (data loss, leaked secrets, broken production) while the cost of waking the user is merely annoying. The asymmetry argues for caution.

## Auto-mode classifier limits

The auto-mode classifier independently blocks a few write classes regardless of your rubric. Know its edges so you don't burn cycles fighting it:

- **Closing PRs you did not create is blocked** by the classifier as an unauthorized external write — a generic "merge-review" instruction does not satisfy it. Ask the user once for blanket authorization to close gate-confirmed-superseded PRs; then post a one-line evidence comment citing the covering PR/commit before each `gh pr close`. Never close drafts/WIP or partial-judgment cases. Merges are NOT blocked this way — only closes.
- **You cannot launch unattended approval-bypassed codex agents** (`codex exec --dangerously-bypass-approvals-and-sandbox`, or `--sandbox workspace-write` via send-keys), and you cannot self-grant that by editing settings.json — both flag as auto-mode bypass. Stage the panes, per-repo contracts, and a `launch.sh`, then hand the user the trigger (`! bash /tmp/.../launch.sh`) or ask them to add `Bash(codex exec:*)` / `Bash(tmux send-keys:*)` permission rules.
- **The classifier blocks "permission laundering"** — relaying a peer agent's EXPLICITLY-denied write verbatim. It does NOT block your independent execution of a user-approved plan, nor a single focused agent owning rebase→resolve→push→merge end-to-end. Don't step into a chain mid-way right after a peer was blocked on that exact write.

## Pre-merge checklist (run before every PR merge)

`mergeStateStatus == CLEAN` is necessary but **not sufficient**. Before squash-merging any agent PR, walk this list — each item is a real failure that bit a real sprint (2026-06-14):

1. **A PR that ADDS or changes CI must have its NEW job green.** If the repo had no pre-existing *required* checks, `CLEAN`/`UNSTABLE` can hide a red brand-new job (e.g. an added `ci.yml` whose `validate` step fails). Explicitly read `gh pr checks <n>` and confirm the conclusion of the job the PR introduced — don't trust the rollup. Merging a red foundation poisons `main` for every downstream PR.
2. **No-CI / light-CI repos: run the tests locally first.** For repos without enforced CI (fresh repos, some plugin repos), `git -C <worktree> pull` then `python3 -m pytest -q` (+ `ruff check` on touched files) before merging. CLEAN there just means "no required checks", not "tests pass".
3. **New task family / catalog entry → completeness-validator cascade.** If the PR adds a task family (or anything a "every X is registered/mapped" validator enumerates), confirm it also updated the map (e.g. `REASONING_BUCKETS.md`, `registry.json`). After it merges, re-check sibling PRs — they may flip `BLOCKED` because the validator now sees the new entry as unmapped in *their* branch.
4. **Duplicate / superseded detection.** When agents self-extend into adjacent issues they create overlapping branches. Before merging, list the PR's files and check whether main already has that deliverable (a prior round/rework merged it). Close duplicates as superseded rather than merging a second copy.
5. **Dependency order for a new foundation repo.** Merge the schema/CI story first, then rebase each dependent branch onto the new `main` (they carry stale shared files — `pyproject.toml`, `__init__.py` — resolve those to main's version). Re-check mergeability after each merge; expect rebase cascades on shared trees.
6. **Conflict resolution on overlapping inserts — beware the coincidental-context trap.** When two branches both insert new code at the same location and share trailing lines (`}`, `</section>`, dict/registry boilerplate), do NOT just strip the 3 conflict markers — that mis-joins one block's header to another's body. Reconstruct from main + the branch's *named* additions, or duplicate the shared closing per side. Validate (`python -c "import ast; ast.parse(...)"` / balanced-tag count) and run tests before continuing the rebase.
7. **Confirm a swept branch's diff actually touches the files/paths the task targeted** before merging — skill-equipped codex panes drift from narrow specs into generic packet work that touches none of the intended files. `gh pr diff <n> --name-only` (or `git diff --name-only`) and eyeball that the intended paths are present.
8. **Admin-enforced branch protection cannot be force-merged and shouldn't be.** With `enforce_admins=true` + required status checks, a failing required check (e.g. `oracle-selftest`) means not-ready — leave it for a `gh-fix-ci` pass rather than admin-overriding it.

## GitHub access — route writes across app-scoped MCP rate buckets

The supervisor's merge / comment / close / issue-file throughput is capped by GitHub's
**secondary content-creation limit (~500/hr) — which is per ACCOUNT, not per token.** A
shared PAT on `tonykoop` means every agent + the supervisor share one bucket; past
~10 panes it throttles (the cause of the merged-but-open re-drain churn). Org-owned
**GitHub Apps** are distinct actors with their **own** ~500/hr buckets, and they're wired
into the GitHub MCP so the supervisor can spread writes across them.

**Buckets (user-scope MCP servers, 2026-06-21):**
- `github` — PAT → **tonykoop** personal repos (HWE-Pipeline, claude-skills, offtheshelf, etc.)
- `gh-sp-claude2` (app 4087430), `gh-sp-codex2` (app 4087412) → **StudioPipeline** org
- `gh-wrf-claude` (app 4087363), `gh-wrf-codex` (app 4087389) → **wrfcoin** org

**Routing rule:** send each GitHub write to the bucket that owns the repo's org — tonykoop →
`github`; StudioPipeline repos → a `gh-sp-*`; wrfcoin repos → a `gh-wrf-*`. During
high-throughput fan-out, **alternate an org's two app buckets** (round-robin) to roughly
double that org's secondary budget. Treat buckets as a fungible pool, not per-model (the
claude/codex labels are cosmetic).

**Token-expiry caveat (the one operational gotcha):** each app bucket mints a **1-hour**
installation token *at MCP-server launch* (wrapper `~/sp-spark/gh-app-mcp.sh <app_id> <pem>
<org>` → `gh_app.py token`). On a marathon running **>1h**, the token expires and that
app's MCP calls start failing with **401/403** while the PAT `github` keeps working.
**Detect:** app-bucket writes suddenly 401/403 → **restart that MCP server** (or the host)
to re-mint. Build a periodic MCP restart into long marathons, or fall back to `github` +
paced `gh` CLI for the rest of the run.

**Fallback / portability:** if the app MCP buckets aren't available (cold host, PEMs not
present — keys live at `/mnt/c/.../Downloads/<slug>.private-key.pem`), use the PAT `github`
server or plain `gh`, and pace writes (close merged issues with no comment to dodge the
write-throttle; list-first, fetch PR comments only for CLEAN/UNSTABLE non-draft). Full
setup + app→key→org map: see the `github-app-installation-tokens` reference memory.

## Manager-acting-on-an-agent's-behalf safety

The supervisor sometimes finishes an agent's work for it (push a stalled-but-done agent's commit, fix a trivial lint, open a codex PR). Guardrails:

- **Committed vs staged before a manager-push.** If you push an idle agent's HEAD to unblock it, first confirm the intended change is *committed*, not merely staged/working-tree. Check `git show HEAD:<file> | grep <fix>` or `git diff --cached --quiet`. Pushing a pre-fix HEAD looks like progress but leaves CI red and wastes a cycle.
- **Don't race a live agent on a shared `.git`.** Worktrees share one `.git`; operating in/near a worktree whose agent is still active causes `index.lock` collisions. Use a dedicated scratch worktree for manager rebases and wrap git in a short lock-retry loop (sleep 8s, retry ~5×).
- **Open codex PRs from the host** (codex panes can't reach `api.github.com`); use `Refs #N`, never `Closes`.
- **Don't race a live agent to its own final-phase steps** (tagging a release, adding a showcase/library card) — agents self-tag last; if you win the race the agent then fights a tag-already-exists conflict (~5 wasted min). Only do it yourself when the owning pane is dead, stuck on an unresolvable modal, or idle 2+ cycles with no PRs advancing.

## Pre-dispatch verification (when the supervisor also dispatches)

If this supervisor instance also stands up worktrees and launches panes (warm hand-off, or a combined manager+supervisor role), verify before sending any task:

1. **Worktree↔repo match.** For each worktree, assert `git -C <worktree> remote get-url origin` is the *intended* repo. A copy-paste slip (running `git worktree add` from the wrong clone dir after a `cd`) silently routes an agent's work to the wrong repo — caught too late, at PR time, in the wrong place. One cheap loop after setup prevents it.
2. **Launch agents in true auto mode, not acceptEdits.** claude: `--permission-mode auto` (footer must read `⏵⏵ auto mode on`, not `accept edits on`). codex: `-a on-failure`. `acceptEdits` still prompts on every bash command and turns the supervisor into a full-time prompt-clearer. **Exception — ATTENDED initial dispatch:** when the user is present to review plans, launch panes in plan mode so each agent produces a reviewable plan, and the user transitions panes to accept-edits as they approve. The "true auto mode" rule is for UNATTENDED supervision only.
3. **Clear the one-time "trust this folder" prompt** that fresh worktrees trigger on first agent launch (`1 Enter` for claude; codex usually auto-trusts).
4. **De-dup cross-listed story issues before dispatch.** A story referenced by two epics gets built by both lanes in parallel (duplicate PRs, same-file collision). Assign it to one lane and write "DO NOT build #N — <other> owns it" in the other's contract.
5. **Merge authority follows trust, with limits.** When the user grants trust, it extends to letting agents merge their OWN PRs after their review gate (≈2× the throughput of serial manager merges) — include explicit merge authority in carryover/triage handoffs, but NOT for new-content lanes (build packets, capstones), which still flow through the manager+verifier gate. Trust is per-session and covers merge-into-base only — never force-push main, delete tags, or close other agents' PRs.
6. **Redirect a live auto-mode pane with `Esc` first.** Send `Esc` to interrupt the in-flight turn, THEN the correction — a message queued behind the current turn is ignored.

## AFK notifications

The supervisor runs to keep the sprint going while the user is AFK or asleep. Two outbound channels exist; use both when appropriate.

**Primary: `PushNotification` tool.** Always available, no auth dependency. Auto-suppresses when the user is at the keyboard (last keystroke < 60s) so it doesn't distract them mid-work. Use it for the **urgent path** — anything that would otherwise sit until the next wakeup cycle and matters enough to interrupt them:

- Refusal-list trigger (see below). Send BEFORE pausing the loop so they see it on their phone.
- Manager death / "Waiting for background terminal" >20 min.
- Pile-up of >8 stuck grid panes.
- Provider failover that needs a decision (manager exhausted weekly budget on all providers).

Keep messages under 200 chars, one line, no markdown. Lead with what they'd act on. Examples:

```
PushNotification(status="proactive", message="sprint-supervisor escalation: 10 grid panes stuck, manager may be dead. Pane tails in next reply.")
PushNotification(status="proactive", message="REFUSAL: manager tried git push --force to main. Paused. Open the CLI to review.")
```

Don't notify for routine progress, individual merge approvals, or anything you can handle inside the rubric without the user.

**Secondary: Slack `slack_send_message`** (best-effort, may fail). Use for **morning summaries** and other non-urgent posts that benefit from markdown / threading / phone reply. Wrap in a try/except — if the call fails with `OAuth token does not meet scope requirement user:mcp_servers`, silently skip Slack and write the same summary to `/tmp/sprint-supervisor/<scope>.summary.md` for the user to read in the terminal next time they invoke the supervisor.

```python
try:
    # via the MCP tool
    slack_send_message(channel_id=SLACK_CHANNEL_ID, message=summary_markdown)
except Exception as e:
    if "user:mcp_servers" in str(e):
        # session was started before Slack scope was granted; fall back to filesystem
        Path(f"/tmp/sprint-supervisor/{scope}.summary.md").write_text(summary_markdown)
    else:
        raise
```

The Slack scope dependency: Slack write requires the CLI session's OAuth token to include `user:mcp_servers`. If the user installed the Slack app AFTER starting this CLI session, this session won't have it; the next fresh session will. Don't ask the user to log out mid-supervision.

**Configuring the Slack channel.** First-time setup: if no Slack channel is set in the config (`notifications.slack_channel_id`), ask the user once which channel/DM to use, save the channel_id to the config, and reuse it forever. Don't prompt every time.

## Escalation triggers — surface proactively

Even without a destructive prompt, surface to the user (in the next wakeup response) if:

- **More than 8 grid panes** in your scope are stuck on prompts simultaneously — signals the manager has fallen behind or died.
- The **manager pane has been "Waiting for background terminal"** for >20 min with no new output.
- Manager **context is <5% AND has not auto-compacted** within one cycle (it should auto-compact around 7-10%).
- A persona pane shows a **shell prompt or process death** instead of the expected codex/claude UI.
- The watchdog log shows a tight loop on the same pane (>5 approvals per minute on one pane).
- **A peer supervisor's lockfile heartbeat has gone stale** (>15 min) — its scope is now unowned. Note this in your response and ask whether to expand your scope or wake the peer.
- **A zombie review pane** — detect it by a `review-*` sub-agent line with large elapsed time (>5m) in the tail. Keystrokes/Esc/`/clear` won't recover it; only `tmux respawn-pane -k` does (then relaunch the CLI, clear trust, set auto). Review lanes must review PRs DIRECTLY (`gh pr diff N` + one comment), never via spawned Task sub-agents — those hang under concurrent gh load and zombie the parent pane.

When escalating: write a one-paragraph summary at the top of your next response, then list the affected panes/commands with their last 10 lines of context.

## Re-nudging idle panes

Agents complete one batch then idle at the ready prompt ("want me to continue?"). Re-nudging idle panes each cycle (the refill loop) is real supervisor work, not just clearing modals. Contracts should say "loop through ALL stories, don't stop until WAVE-EMPTY."

- **Codex panes exhaust context after ~10–25 min** ("ran out of room"); recovery is `/clear` (on-disk commits persist) + a compact resume pointing at the remaining queue.
- **After a session-limit reset, idle panes do NOT auto-resume** — they sit at a blank prompt with their task list still visible. On the user's restart signal, send one short continue-nudge per idle pane referencing its remaining tasks (text + Enter + Enter), once per pane per session (not per cycle). Expect a wave of permission modals after.

## Coordination with peer supervisors

When the user grows past twingrid (triplegrid = 27-36 agents, quadgrid = 36-45), they'll typically run multiple supervisors in separate Claude sessions, each scoped to a topic-coherent slice of grids. Scope names are arbitrary and project-defined (the config's `labels.repo_groups` is a good source); for example:

- A **`group-a`** scope watches the grids where most cross-pane coordination happens.
- A **`group-b`** scope watches the infra/backend grids.
- A **`group-c`** scope watches the frontend / UX grids.

Each supervisor:
1. Owns its declared targets (lockfile claims them).
2. Watches the manager pane regardless (the manager is shared infrastructure).
3. Skips panes claimed by a peer with a fresh heartbeat.
4. Reports on its scope only in the morning summary.

If two supervisors accidentally claim overlapping panes (config drift, user typo), the supervisor with the **earlier `started` timestamp** keeps the overlap; the later one drops the conflicting panes and notes it in the next response. This is deterministic and doesn't require negotiation.

**No persona pane is permanently off-limits.** The user may direct any persona directly AND it still receives your round handoffs — the two coexist. Don't generalize a one-time "I'm talking to X directly" into a standing skip rule. Only avoid racing a pane the user is ACTIVELY typing in.

See `references/scaling-topology.md` for worked triplegrid/quadgrid examples and topic-specialization patterns.

## Morning summary

When the user returns, lead with a structured summary scoped to **your** slice. Sections in order:

1. **Sprint manager** — hours running, auto-compact count, current task, context/budget remaining. (Only the first supervisor to report should cover this; subsequent supervisors can skip if a peer already did.)
2. **Merges that landed** — grouped by repo (use the config's `labels.repo_groups`), with PR numbers.
3. **Issues closed** — grouped by repo.
4. **Production / testnet diagnostics** — starting state → ending state (only if your scope touches diagnostics for a host listed in the config).
5. **What I handled directly** — count of stuck-pane approvals, ssh diagnostics approved, rate-limit prompts answered.
6. **Caveats / things to review** — panes that exhausted weekly budget, anything escalated, anything ambiguous.

Cite PR numbers using the config's `labels.pr_citation_format` (default `<owner>/<repo>#<n>`) so the user can click. See `references/morning-summary.md` for a worked example with the exact phrasing patterns that have worked well.

**Delivery.** When the supervisor first detects `current_phase` flipping to `idle` (sprint complete), build the summary once and:
1. Save to `/tmp/sprint-supervisor/<scope>.summary.md` (always — this is the canonical copy).
2. Try `slack_send_message` to the configured channel; on scope failure, silently skip.
3. Render it as your next user-facing response.

Don't re-deliver the same summary on every subsequent idle cycle — track `summary_delivered_at` in the lockfile.

## Compatibility (tmux versions / platforms)

Audited for #163. The supervisor's bundled scripts target tmux 3.2+ and run on
Linux, WSL2, and macOS, but the default shell and `date` differ across them.

| Platform / shell | Status | Notes |
|---|---|---|
| WSL2 Ubuntu 24.04 + tmux 3.4 | Verified | `list-panes -F '#{pane_id}'`, `capture-pane -p`, `capture-pane -p -S -N`, `has-session` all work. `/tmp/sprint-supervisor/` lockfiles live on the WSL filesystem and need no special handling across the WSL boundary. |
| WSL2 Ubuntu 22.04 + tmux 3.2/3.3 | Expected OK | Same flags. |
| macOS Homebrew tmux 3.4+ | Expected OK (portability fixes applied) | The tmux flags used are stable since 2.x; the gotchas are shell/`date`, not tmux. |
| macOS default `/bin/bash` 3.2 | Gated | `grid-scan.sh` reads panes with a portable `while read` loop, not `mapfile` (bash 4+ only). |
| tmux < 3.2 (e.g. macOS default 2.x) | Soft-gated | `tmux-preflight.sh` detects it and warns (exit 4); scanning continues but may miss prompts — upgrade via Homebrew. |
| tmux not installed | Guarded | `tmux-preflight.sh` exits 3 with install guidance; `grid-scan.sh` exits cleanly instead of emitting confusing empty output. |

Portability fixes applied this round (#163):

- **`tmux-preflight.sh`** (new) — the concrete version gate. It probes `tmux -V`,
  normalizes the version (`tmux 3.2a` → `3.2`, `tmux next-3.5` → `3.5`), and
  compares against `MIN_TMUX_VERSION` (3.2). Exit `0` = supported, `4` = present
  but old (soft warning, scanning continues), `3` = tmux absent (clear install
  guidance). `grid-scan.sh` sources it and runs `run_preflight --quiet` before
  scanning, so a missing/old tmux yields **one actionable message** instead of
  confusing empty output. Source it to unit-test `parse_tmux_version` /
  `version_ge` / `run_preflight` (test seam: `TMUX_VERSION_OVERRIDE`, `TMUX_BIN`).
- **`grid-scan.sh`** — replaced `mapfile -t` with a `while IFS= read -r` loop
  (bash 3.2 safe), and switched from `capture-pane | tail -12` to
  `capture-pane -p -S -40` so a prompt sitting above trailing blank pane rows
  isn't pushed out of a short tail window (observed on tmux 3.4). Widened
  `PROMPT_REGEX` with a generic confirmation catch-all so a new CLI's phrasing
  surfaces to the supervisor instead of being silently missed. Now preflights
  tmux before scanning.
- **`notify-supervisor.sh`** — `date -Iseconds` (GNU-only) and `%3N`
  millisecond format (GNU-only) now fall back to portable
  `date -u +%Y-%m-%dT%H:%M:%SZ` and epoch seconds on BSD/macOS.
- **Lockfile snippet** in Prerequisites uses portable
  `date -u +%Y-%m-%dT%H:%M:%SZ` instead of `date -Iseconds`.

The gating rule is now mechanical, not just advice: an incompatible/old/missing
tmux is detected by `tmux-preflight.sh` and surfaced as a soft warning with
install guidance rather than a loud failure or silent empty scan — never assume
a single tmux build.

> **Note:** `sprint-watchdog.sh`, `supervisor-event.sh`,
> `permission-gate.sh`, `stop-gate.sh`, and `install-hooks.sh` are packaged in this skill.
> They use portable UTC timestamps and pane-read loops; the watcher requires
> Bash because it uses arrays and process substitution.

## Marathon mode (long-haul ~5h runs)

A **marathon** is a grid run meant to stay productive through a full ~5-hour usage block *without* (a) the scarce budget exhausting early or (b) the Opus supervisor hitting its own usage limit and killing the run. When the user says "marathon" (or wants an overnight that lasts), supervise with these in mind. Full rationale in `feedback_marathon_grid_pattern.md`.

**Budget ordering (lean on cheap/resettable, protect scarce):**
- **codex-spark = workhorse** — if the user has a reset button it's ~unlimited; lean on it hardest.
- **gpt-5.5 = second-heaviest** — synthesizer / merge-queue / reviewer roles.
- **Sonnet = the scarce worker budget** — this is what caps a marathon; pace it (fewer lanes, hard sub-fanout caps).
- **Opus 4.8 = scarcest → supervisor/manager ONLY, never a churning worker.** The supervisor's own Opus quota is the thing most likely to kill the marathon.

**Approved 9-agent topologies:**
- **4 Sonnet + 4 codex-spark + 1 gpt-5.5**, two-phase: all 8 produce PRs, then **cross-peer-review** (Sonnet review the codex PRs, codex review the Sonnet PRs); gpt-5.5 = synthesizer / merge-queue. Cross-review is free useful burn + adversarial verify.
- **3 Sonnet + 3 codex-spark + 3 gpt-5.5** — heavier on resettable/codex-side budgets, for huge backlogs.

**The pacing levers matter more than the model mix** (this is what actually kills marathons):
1. **Cap per-agent sub-fanout** — no 40-agent sub-swarms. On 2026-06-19 a single lane's 40-agent audit burned ~2.4M tokens and helped cap Sonnet in ~90 min. Bake "Task sub-swarms ≤3; go serial for breadth" into the dispatch contract; if you see a lane fan out massively, flag it (it's a budget bomb, not progress).
2. **Lean Opus supervisor** — long cadence (20–30 min once past cold-start), minimal cycles, never worker-grade work. (The 2026-06-19 supervisor ran 56 cycles, many redundant.)
3. **Useful burn, not raw burn** — cross-review rounds + loop-until-dry-with-caps + staggered waves beat one giant sub-swarm.

**Marathon-only relaxations** (these loosen the default no-merge stance — apply ONLY when the user authorizes a marathon, never as standing behavior):
- **Marathon merge mode** (relaxes the default "supervisor does not merge"): when authorized for a long-haul run, sonnet/codex panes REVIEW and produce vetted ready-lists, and you EXECUTE merges/closes from those lists. Also sweep a DEAD sub-manager's open PRs yourself (merge green/clean, rebase conflicts onto main, re-dispatch unreached stories) — they reliably build+open PRs but often terminate blocking on a CI monitor before merging. Hold a still-running manager's PRs.
- **Consider running the SUPERVISOR on Sonnet rather than Opus** for a true marathon — if the Opus supervisor caps, all merging/coordination dies and the sprint is dead even with worker budget left. If you keep Opus, keep it extremely lean.
- **Failover:** if a lane's model caps, migrate it to gpt-5.5 via same-pane provider swap (exit the CLI in-pane, launch codex, re-dispatch its assignment file). EXCEPTION: keep private/trade-secret IP lanes on Anthropic only — never move that content onto codex/OpenAI.

## What this skill does NOT do

- **Doesn't dispatch new work** to grid panes. The manager owns that.
- **Doesn't merge PRs.** The manager owns that.
- **Doesn't `/clear` or `/compact`** the manager. Let it self-compact.
- **Doesn't touch a live production/testnet host directly** — only approves the manager's read-only diagnostics.
- **Doesn't dispatch the manager's own commands** — only approves or refuses what the manager asks for.
- **Doesn't reorganize the grid topology.** If a peer supervisor dies, surface it to the user; don't unilaterally absorb its scope.

**One exception** — post-merge worktree pruning. The supervisor runs a
periodic `prune-after-merge.sh --sweep` (step 5 above) as a safety net for
merges that happen outside the manager. The sweep is read-mostly: it refuses
unmerged branches, refuses dirty worktrees, and only resets persona worktrees
rather than removing them. See `feedback_post_merge_prune.md`.

## On exit

When the user returns and dismisses the supervisor:
1. Deliver the morning summary (if not already delivered — see "Morning summary").
2. Clean up scope files:
   ```bash
   rm -f /tmp/sprint-supervisor/<scope>.lock
   rm -f /tmp/sprint-supervisor/<scope>.pending
   # Keep <scope>.summary.md and <scope>.prune.log — user may want to grep them later.
   ```
3. Stop the watchdog if you started it, **by its saved PID only** (record `$!` into `/tmp/sprint-supervisor/<scope>.watchdog.pid` when you start it): `kill "$(cat /tmp/sprint-supervisor/<scope>.watchdog.pid)"`. Never `pkill -f`/pattern-kill: a pattern matches other people's processes on a shared host.
4. Don't reschedule another wakeup.

## Close-down procedure (full sprint teardown)

When the user says "wrap up the sprint" / "close down" / "tear down the grid," run this ordered procedure. **Order matters: the safety checks gate the destructive cleanup — never prune before confirming no unpushed work would be lost.**

1. **Settle in-flight work.** Confirm no background builds/migrations/merges are mid-flight; let them finish and report. Don't tear down while a task is running.
2. **Deliver the close-out summary** in chat (merges by repo, issues closed, what's held + why, live-host state). See "Morning summary."
2b. **Write a persisted SPRINT HANDOFF doc** to `<workspace>/docs/plans/<date>-sprint-handoff.md` — the durable artifact the next session/manager reads first (an evolved sprint-tracker). It MUST contain these sections:
   - **Status / what was done** — merged PRs by repo with #s, issues closed, live-host/deploy state, key fixes (with the one-line *why* for non-obvious ones).
   - **Up next** — the prioritized open work: ready-to-merge PRs, held PRs + what unblocks each, and the real gating items (e.g. launch gates). Be specific (PR/issue #s, branch names, file:line where known).
   - **Lessons learned** — what actually bit this sprint and the rule that prevents it next time (cite concretely, e.g. "stale-branch merges revert main — rebase + re-cut, see #1836/#1806").
   - **Concerns to watch** — latent risks, fragile areas, things that "look done but aren't," budget/usage constraints, and anything verified-by-claim-not-evidence.
   Keep it scannable but specific; link the go/no-go scorecard if one exists. Save the matching durable facts to memory (see step 8). This doc + memory together replace a hand-maintained sprint tracker.
3. **Stash check** — stashes live per-repo (shared across that repo's worktrees) and **survive worktree removal / branch deletion**, so they're not at risk from cleanup, but surface them so the user can review/drop stale ones:
   ```bash
   for r in <repos>; do echo "== $r =="; git -C <workspace>/$r stash list; done
   ```
4. **Unpushed-work check (the real gate).** Scan every worktree for uncommitted (`dirty`) or unpushed (`ahead>0`, or a never-pushed `noup` branch with unique commits) state:
   ```bash
   git -C <repo> worktree list --porcelain | awk '/^worktree /{print $2}' | while read wt; do
     dirty=$(git -C "$wt" status --porcelain | wc -l)
     ahead=$(git -C "$wt" rev-list --count '@{u}..HEAD' 2>/dev/null || echo noup)
     [ "$dirty" -gt 0 ] || { [ "$ahead" != 0 ] && [ "$ahead" != noup ]; } && echo "$wt dirty=$dirty ahead=$ahead"
   done
   ```
   Distinguish: `dirty=` large counts on a `main` worktree are usually **build artifacts** (target/, node_modules), not work; `ahead>0` and `noup`-with-unique-commits are **real unpushed commits** — list those explicitly and get the user's call (push vs discard) before any `--apply` cleanup.
5. **Disk cleanup** — run `/disk-cleanup` **dry-run first** (it defaults to dry-run; reports bytes freed without destroying), review what it would prune, then `--apply` only after the user confirms and step 4 is clear. It is safe-by-default (refuses dirty/unmerged worktrees, resets persona worktrees rather than removing) but the dry-run→review→apply discipline still matters.
6. **Tear down the grid** — kill only the sprint session(s) you launched (`tmux kill-session -t sprint`), never the user's manager/reviewer/other sessions. Verify with `tmux has-session -t sprint`.
7. **Stop the watchdog + clean scope files** (see "On exit" steps 2–3).
8. **Save memory** for any non-obvious decisions/findings from the sprint, and **don't reschedule a wakeup** — the loop is over.

## Tuning notes from the 2026-05-18 session

Second full-sprint run (4 rounds, 32 PRs merged across 32 repos, ~2h 12m manager runtime, 35 supervisor cycles). New findings:

- **Adaptive cadence beats fixed 240s.** Prompt density is front-loaded (dispatch, first verify sweep, first PR creation all within the first ~10 min) and tails to zero once "Goal achieved" appears. The 30/240/1800 schedule formalized above came from manually ramping cadence during this run and saved an estimated half-dozen unnecessary cycles in the idle phase.
- **Wakeup-prompt re-pasting was wasteful.** ~30 cycles each re-pasted the full rubric + per-iter status as the next wakeup's prompt. With cache warm this added measurable cost. Lockfile-resume + one-line wakeup prompts (see "Loop cadence") replace this entirely.
- **Watchdog session scoping is a footgun.** Watchdog hard-defaults to `twingrid-a twingrid-b`. The 2026-05-18 sprint used `8` and `r28-review-grid` and the watchdog silently watched the wrong sessions until manual kill+respawn. Prereq #4 now requires passing `SPRINT_SESSIONS` from the lockfile.
- **`.pending` short-circuit pattern was new.** Watchdog handles edit prompts; command-shape prompts that need supervisor judgment used to wait a full cycle. Writing a `.pending` marker on detection lets the next iteration know to act immediately instead of sleeping its scheduled cadence.
- **PushNotification is the right urgent channel.** Slack MCP write requires `user:mcp_servers` scope which sessions started before Slack-app install don't have. PushNotification works in every session and auto-suppresses when user is active — exactly what an AFK escalation channel should do. Slack-send is a nice-to-have for morning summaries from fresh sessions.
- **Sandbox DNS block created ~6 cycles of `gh` escalation friction.** Some agent CLIs sandbox network access; `gh` calls then need host-side approval. Manager-side batching (one `gh search prs --owner` instead of looping `gh pr list --repo X`) would cut this to one approval per sprint.
- **Manager auto-compacted cleanly at 9% → 86%** mid-sprint without incident, matching the 2026-05-12 behavior.

## Tuning notes from the 2026-05-12 session

These came out of the first overnight run; update if subsequent runs change them:

- **240s wakeup cadence was correct** — caught every stall, kept cache warm.
- **The watchdog should run if available** — without it, the supervisor model spends most of its cycles on routine edit approvals instead of judgment work.
- **Manager averaged one auto-compact every ~1.5 hours.** Always recovered cleanly (7-9% → 78-91%).
- **Grid panes started hitting weekly budget exhaustion ~5 hours in.** Manager pivoted to running select lanes from its own context — this worked. Don't try to "fix" exhausted panes from the supervisor side; just preserve their model choice via the rate-limit rubric.
- **Forward improvement (not yet implemented): multi-provider failover before manager-absorption.** When a sprinter pane exhausts its weekly budget on provider A, the *better* pivot — before falling back to the manager absorbing the lane — is for the manager to exit that pane's codex session (keeping the pane open), launch a different CLI (`claude`, `gemini`), run a brief availability probe, and resume dispatching that lane via the new provider. This is **manager** work, not supervisor work — but the supervisor needs to recognize provider-availability-probe prompts and approve them the same way it approves regular dispatch. See repo issue #166 for the infrastructure work, and the provider-agnostic note at the top of the rubric.
- **One pile-up of 10 stuck grid panes** happened when the manager was deep in a multi-merge sequence and stopped polling its own grid. Watchdog would have caught most of these.
- **A second-level sprint manager** assisted successfully — same skill, same rubric, different scope. The lockfile coordination pattern in this skill formalizes that experience.

## Tuning notes from the 2026-06-19 run (marathon-that-wasn't)

Overnight launch-hardening run that burned out at **~90 min** (real output: 5 PRs + 28 issues, all created 06:35–08:00 UTC, then the grid was dead while the supervisor kept ticking for hours). Hard lessons:

- **Detect working-vs-idle by the SPINNER/TIMER line, not a verb list.** Claude's spinner verb is whimsical and unbounded (Bootstrapping, Transfiguring, Bloviating, Garnishing, Topsy-turvying, Philosophising, Sautéed, Ebbing, Percolating, …). A regex of verbs will mislabel busy lanes as idle — this wasted ~15 cycles on 2026-06-19. Instead treat a pane as **working** iff it shows an activity marker: `\(\d+m ?\d+s ·`, `esc to interrupt`, `↓ \d`/`↑ \d` tokens, `% until auto-compact`, `\d+/\d+ agents`, or `queued`. Treat as **idle** only when the bare input prompt (`❯` / `›`) shows with no such marker AND no compose text.
- **Verify progress against SCM ground truth, never pane scrollback.** Pane spinners can outrun reality — a stalled/looping lane *looks* active. When reporting "what got done" (esp. the morning summary), pull it from the SCM: `gh pr view <n> --json additions,deletions,commits,createdAt` (real diff size + commit times) and `gh issue list --json createdAt` (when work actually stopped). On 2026-06-19 the commit timestamps proved all real output ended at ~08:00 UTC even though panes "looked busy" for hours afterward. **Build the morning summary from PR diffs/commit-times + issue-create-times, then spot-check claims (e.g. a PR with 0 additions, or whose last commit predates the run, was not actually worked).**
- **A budget that vanishes fast = runaway sub-fanout, not productivity.** When a lane reports `N/40 agents` or burns >1M tokens on one task, that's a budget bomb — surface it; it's the most likely cause of an early burnout. See Marathon mode + `feedback_marathon_grid_pattern.md`.
- **"Ran out of usage" is a distinct end state from "Goal achieved."** When grid panes show session/weekly-limit messages (`You've used N% of your session limit`) and stop producing, the marathon is *capped*, not done — say so plainly rather than narrating continued progress. Once SCM shows no new commits/issues for 2+ cycles, flip to a quiet health-watch hold and stop re-reporting "still working."

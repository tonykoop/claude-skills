---
name: tmux-sprint
version: 2.13.1
last-updated: 2026-12-12
description: >-
  Transactional sprint-round dispatch, liveness probing, and codex-session
  revival for persona agents running in a tmux grid. Use whenever the user
  mentions tmux-sprint, round dispatch, preflight sprint panes, persona dispatch,
  restart a dead codex pane, frank pane is stuck at codex resume, dispatch a
  sprint round, TwinGrid blind A/B, Partner Peek reveal, send an assignment to
  alice/bob/cindy/dan/elsa/frank, or wants to reliably hand out per-persona
  assignment markdown files across a mixed claude+codex+agy tmux sprint session.
  Includes label-aware sprint batching and smart model-picker routing for
  GitHub issue queues.
  Replaces fragile `tmux send-keys` patterns with structured primitives that
  verify submission, rate-limit by pane type, and persist round state across
  `/compact`.
---

> **Not for WRFCoin (owner, 2026-10-30 reset).** The WRFCoin workspace no longer uses tmux
> grids, persona panes or supervisors, and agents there must never answer another pane's
> permission prompts. Do not use this skill in `/home/tony/wrfcoin*`; use parallel agents
> with their own worktrees instead. It remains available for other projects.

# tmux-sprint — Sprint Driver

This skill drives an active tmux persona grid. A separate launch step
(`scripts/launch-grid.sh`, shipped here) creates the grid; this skill
**dispatches work to it, probes pane state, and revives dead codex panes**.
Use these primitives instead of raw `tmux send-keys` whenever dispatching
persona work, especially when codex panes are involved or a previous
dispatch silently failed.

> **Provenance.** This SKILL.md was developed in the wrfcoin project as
> `tmux-v2` — the second-generation driver after an earlier `tmux-sprint`
> launch-side skill. The published name in this public repo collapses both
> back into a single skill called `tmux-sprint`, since outside the wrfcoin
> workspace the launch/drive split is an implementation detail.

## Non-interactive worker pool

For finite, dependency-ordered CLI assignments, follow [batch mode](references/batch.md) before dispatch. Use scripts/batch.py for workspace validation, provider limits, independent review and recovery. Keep the manager available for progress updates. The grid instructions below apply to interactive personas only.

### Reporting is part of dispatch

For batch runs, arrange [progress delivery](references/progress.md) before leaving the manager. Announce the actual worker count, mode and next checkpoint. Keep the conversation active while supervising to relay important events and 10–15 minute progress updates. Only leave a detached pool when the user requests background work or a monitored handoff is agreed. State who will collect progress and whether any notification channel has actually been tested. A dashboard is passive.

## Clean two-session topology (REQUIRED — set up before launching personas)

**The flicker problem:** if the manager terminal and the personas grid live in
the **same tmux session**, every connected client locks onto the same active
window. Click between two terminal windows and they fight for which window is
shown — both terminals jump to whatever the other selected. Two sessions
(not two windows) fix this cleanly.

### Recommended layout

```
session "manager"   — 1 window, 1 pane: the sprint manager (Claude or codex)
                      attach from terminal #1
session "sprint"    — 1 window, 6 panes: Alice/Bob/Cindy on top row,
                                          Dan/Elsa/Frank on bottom row
                      attach from terminal #2
```

Each terminal has its own session, so clicking between them never re-orders
the other's window state. `send-keys -t sprint:0.<N> "..."` from the manager
session reaches persona pane N regardless of which session is "active" in
either terminal.

### One-time setup (do this BEFORE invoking the launch script)

From outside any tmux:

```bash
# Kill only the stale sprint sessions YOU created earlier, by name. Never
# `tmux kill-server`: it kills every session on the socket, including the
# user's and other agents'.
tmux kill-session -t sprint 2>/dev/null || true

# Create the manager session (this is where Claude Code runs)
tmux new-session -d -s manager -n manager
tmux send-keys -t manager:manager "claude" C-m   # or just leave it bash

# Create the personas session (empty for now — launch script populates it)
tmux new-session -d -s sprint -n sprint

# Pin remain-on-exit so a crashed agent doesn't vanish silently
tmux set-option -t sprint:sprint remain-on-exit on
```

Then in **terminal #1**:
```bash
tmux attach -t manager
```

And in **terminal #2** (separate window):
```bash
tmux attach -t sprint
```

Each terminal owns its own session. Clicking between the two windows is now
visually independent — the manager window doesn't follow the personas window
(or vice versa).

On Windows, attach each session in its own top-level Windows Terminal WINDOW
(`wt.exe --window new`), not tabs — a resize/scrollback/disconnect glitch in
one window then can't disturb the other. If the grid viewport detaches, the
agents keep running; re-attach (`tmux attach -t sprint`) to restore the view
rather than killing/relaunching the session.

### Verifying the topology after launch

```bash
tmux list-sessions
# Expected:
#   manager: 1 windows (created ...)
#   sprint:  1 windows (created ...) [+ "sprint" window with 6 panes]

tmux list-clients
# Expected: each client attached to a DIFFERENT session
#   /dev/pts/0: manager  (terminal 1)
#   /dev/pts/2: sprint   (terminal 2)
```

If both clients show the same session, the flicker bug is back — kill one
and re-attach to the correct session.

### Cleanup at end of sprint

```bash
tmux kill-session -t sprint    # close personas
tmux kill-session -t manager   # close manager (or leave for next sprint)
```

Don't accumulate multiple `sprint`/`manager` sessions across days — stale
sessions show up in `tmux ls` output and cause confusion.

## Why this exists

A sprint manager dispatching to 6–8 personas in a tmux grid hits the same
failure modes repeatedly:

1. A codex pane exits to "resume session" — dispatched text lands in a dead
   buffer and the pane silently ignores it.
2. `tmux send-keys ... Enter` doesn't submit reliably on codex panes; `C-m`
   works but bash scripts often use the string `"Enter"`.
3. Rate-limiting is a convention ("20s between codex dispatches") that lives
   in human memory and gets violated under time pressure.
4. Persona A accidentally touches persona B's worktree because the dispatch
   didn't constrain scope.
5. A compacted manager pane loses in-flight round state and has to
   reconstruct "who did I dispatch what to" by eye.
6. Personas sometimes read the assignment file and then *edit* it instead of
   *executing* it — the file looks like a working doc, not a contract.

The three subcommands below are designed around these failures. Every one of
them writes structured state to disk so you can recover across `/compact`,
cross-session handoffs, and dual-manager setups.

## Subcommands

### Pane addressing

Prefer the stable `pane_id` (`%N`) over the positional `pane_index` (`:0.N`)
when a write must hit a specific persona: indices renumber when a pane dies or
the layout reflows, silently misrouting send-keys. The recommended two-session
topology with `remain-on-exit on` keeps panes from reflowing, so positional
addressing is safe there; re-fetch the map with `tmux list-panes -t <session>
-F '#{pane_id} idx=#{pane_index}'` after any topology change.

### `preflight` — structured pane probe

```
tmux-sprint preflight                 # probe all 6 panes
tmux-sprint preflight --pane 3        # probe one
tmux-sprint preflight --json          # JSON output for piping
```

Captures each pane and parses its output into a structured state record:

```
pane 0 alice claude-opus-4-6   IDLE     ctx=42%  worktree=core4-alice      [OK]
pane 1 bob   claude-haiku-4-5  WORKING  ctx=75%  worktree=backend-bob-651  [BUSY]
pane 2 cindy claude-sonnet-4-6 IDLE     ctx=63%  worktree=frontend-cindy   [OK]
pane 3 dan   codex-gpt-5.4     WORKING  5h=42%   weekly=24%                [BUSY]
pane 4 elsa  codex-gpt-5.4-m   IDLE     5h=21%   weekly=20%                [OK]
pane 5 frank codex-exited                                                   [DEAD]
```

Detection logic recognizes:

- **Claude live**: `Ctx:NN%`, model line (`[Opus 4.6 ...]`, `[Haiku 4.5]`,
  `[Sonnet 4.6]`), `❯` prompt, `✻`/`✢`/`●`/`·` tool indicators
- **Claude working**: `Cooked`/`Leavening`/`Galloping`/`thinking`/`Processing`
  sentinels plus elapsed time
- **Codex live**: `gpt-5.4` model line, `5h NN%`, `weekly NN%`; newer codex
  (`gpt-5.5+`) idles to a middot status footer (`· send · newline · transcript`)
  once the per-window `5h` meter drops off — both classify IDLE
- **Codex working**: `• Working` / `◦ Booting` / `Spawned <name> [worker]`
- **Codex exited**: `To continue this session, run codex resume`
- **Codex update prompt**: `Update now (runs 'npm install -g @openai/codex')`
- **agy (Antigravity / Gemini) live**: the prompt-box `? for shortcuts` footer
- **agy working**: `Generating…` spinner / `esc to cancel` hint
- **Dead bash**: no model line, just `<user>@<host>:~$` prompt
- **Blank**: compacted claude pane (empty tail with worktree footer still present)

Capture a generous scrollback window for liveness classification
(`capture-pane -p -S -40`, not a short `tail -N`): Claude's activity line
(`✻ Coalescing (17m · ↓ 39k tokens)`) sits 12–18 lines above the prompt and a
short window false-classifies a busy pane as IDLE. Detect any line ending
`(XmYs · ↓ Nk tokens)` as BUSY regardless of the verb-of-the-hour, rather than
matching a fixed verb list.

Any state other than `IDLE` returns a `BUSY` or `DEAD` verdict. `dispatch`
refuses to send to non-`OK` targets unless `--force`.

### `dispatch` — transactional fan-out, assignment-file-only

```
tmux-sprint dispatch --round 53 --manager claude-opus-4-6 \
  --to alice --assignment <workspace>/docs/plans/2026-04-11-alice-round53.md \
  --to bob   --assignment <workspace>/docs/plans/2026-04-11-bob-round53.md \
  --to cindy --assignment <workspace>/docs/plans/2026-04-11-cindy-round53.md
```

**Every dispatch requires `--assignment <md-path>`.** There is no `--items`
inline option. This is deliberate: it forces traceable decision history and
kills the "persona thought the task was to update the handoff file"
pathology. The assignment is the contract; the dispatch prompt only points
at it.

#### What dispatch does, step by step

1. **Preflight first.** Internally calls `preflight`. If any target is `BUSY`
   or `DEAD`, abort and print who and why. User can override with `--force`.
2. **Validate each assignment file.** Must exist, must be under
   `<workspace>/docs/plans/`, must contain the preamble block from
   `assets/assignment-preamble.txt`. A missing preamble blocks dispatch —
   fix the file, rerun. This prevents dispatching to a handoff file that
   doesn't declare itself a read-only contract.
3. **Cancel copy-mode** on each target pane. `send-keys -X cancel` is a
   no-op if the pane isn't in copy-mode, so it's cheap to run
   unconditionally.
4. **Build the one-liner** for each pane, e.g.
   `Round 53: read <path> and execute. This file is a contract — do not
   edit it.`
5. **Send text, then `C-m`** — separate send-keys calls. Never pass the
   literal string `"Enter"`.
6. **Rate-limit by pane type.** Claude panes fire 2s apart and can
   interleave in parallel (different processes); codex panes are strictly
   sequential with 10s spacing (shared backend — 5s occasionally hit
   `overloaded_error`; 10s observed stable 2026-04-17).
7. **Verify submission — three-tier retry.** 3s after send, recapture the
   pane. Echoed prompt text alone is `COMPOSED`, not success. Mark success only
   when activity or completed-response evidence appears *after the last round
   marker*. A queued-message footer is also not success. If the prompt remains
   composed or queued: (a) retry with fresh `C-m`; (b) still not landed → full
   re-send (cancel copy-mode, re-send text,
   `C-m`, wait 2×verify) — this catches the post-`/clear` race observed
   2026-04-17 where Elsa's pane silently absorbed the initial send. Only
   after all three tiers fail is the dispatch marked `SILENT_FAIL` and
   logged with a ⚠️ marker so the manager sees it immediately.
   For codex panes the `-l` paste can still be parsing when `C-m` fires; the
   three-tier verify recovers this, but avoid `sleep 2` spacing between paste
   and submit — 4s+ is more reliable, and a single extra `C-m` submits a pane
   left with prompt-in-input.
8. **Persist round state.** Append the complete record to
   `~/.claude/projects/<project-slug>/tmux-v2/rounds/round-<N>.json`.
   The record survives manager-pane `/compact` and is readable by a second
   sprint manager (codex or claude).

#### Assignment file preamble (enforced)

Every `.md` file passed to `--assignment` must contain this block verbatim:

```
> EXECUTE the assignment. Do NOT edit this file — it is a read-only contract
> from the sprint manager. Report results in your tmux output and PR
> descriptions. If the assignment looks wrong, post a comment in this pane and
> STOP; do not silently redefine the task.
```

`scripts/dispatch.sh` validates this with a literal substring match. The
block is in `assets/assignment-preamble.txt` — copy from there when writing
new assignment files.

#### Assignment CONSTRAINTS block (recommended, warned)

Put the block from `assets/assignment-constraints.md` right after the
preamble and fill in the owned worktree and files (no overlap with another
live lane). It states ownership, no public disclosure, no merge, no live
hosts, frozen artifacts, the pre-push self-review and the report line.
`dispatch.sh` warns, but does not block, when `## CONSTRAINTS` is missing, so
older assignment files still dispatch.

### `restart` — codex-aware session revival

```
tmux-sprint restart frank
tmux-sprint restart --pane 5
```

Walks the state machine:

1. **Cancel any stuck copy-mode** on the target pane.
2. **Detect current state** via `preflight`:
   - `CODEX_EXITED` (at `codex resume` prompt): send `C-c` twice, wait for
     bash prompt, run `codex`
   - `CODEX_UPDATE_PROMPT`: send `2` + `C-m` to skip
   - `DEAD` (at bash prompt): run `codex`
   - `IDLE` (already live): no-op, report
   - `WORKING`: refuse unless `--force`
3. **Wait for the `OpenAI Codex (vX.Y)` banner** up to 15s
4. **Report** the new state

No user interaction needed unless the codex binary itself prompts for auth.
`restart` is runtime-aware: an `agy` pane is considered revived once its
`? for shortcuts` prompt-box footer appears rather than the codex banner.

### Converting a pane between runtimes (codex ↔ claude)

To switch a pane's runtime mid-sprint, set `remain-on-exit off` first, then
`tmux respawn-pane -t <pane> -k -c <working-dir> '<new command>'` — bare
`respawn-pane -k` relaunches the pane's ORIGINAL command, and
`/quit`-then-launch freezes panes that have `remain-on-exit on`. Respawned
panes get fresh `pane_id` values, so re-fetch the mapping after.

### agy (Antigravity / Gemini) panes

`agy` is a first-class pane type alongside `claude` and `codex`. Set
`"runtime": "agy"` on a persona (with `"launch": "agy"` for interactive panes)
and the driver handles it everywhere:

- **Liveness:** IDLE on the `? for shortcuts` prompt footer; WORKING on the
  `Generating…` spinner / `esc to cancel` hint. (Before this, agy panes fell
  through to DEAD and `dispatch` refused them.)
- **Submission:** `send-keys -l <text>` then a separate `C-m` submits reliably
  — same as claude, no codex-style lone-Enter follow-up needed. The standard
  three-tier dispatch verify still applies.
- **Permissions:** agy uses a codex-style allowlist at
  `~/.gemini/policies/auto-saved.toml`. The supervisor auto-mode classifier
  **blocks** `--dangerously-skip-permissions`, `skipPermissions`, and
  auto-allowing `run_shell_command` — so do **not** pre-authorize shell access
  for agy panes. Let the supervisor approve agy prompts by *shape* (edit /
  command / rate-limit), the same way it does codex and claude, and escalate
  anything that asks to broaden `run_shell_command` policy.
- **Print vs interactive:** `agy -p "<prompt>"` is non-interactive (print mode)
  and needs no skip-permissions flag — prefer it for headless fan-out slices
  (e.g. image-gen renders). Use interactive `agy` only when a lane needs a
  persistent steerable session. The proven headless recipe is in memory
  `reference_image_gen_pipeline_agy`.
- **Quota awareness:** on the individual plan a *wide* concurrent interactive
  agy grid drains Gemini quota for little output. `launch-grid.sh` warns when
  more than `TMUX_SPRINT_AGY_MAX` (default 3) interactive agy panes are
  launched; prefer headless `agy -p` for fan-out, or lower the count.

## Pane modal / overlay handling (claude + codex)

Some pane states are NOT cleared by the dispatch verify's blind `C-m` retry —
sending another `C-m` is actively wrong. Detect the modal string in the
capture and send the correct key instead.

- **Claude "allow all edits" modal:** for a pane showing `Yes, allow all edits
  during this session`, send the numeric key `2` (session-scoped allow), NEVER
  Enter — Enter selects once-only option 1 and re-triggers the modal on every
  later edit, appearing as an endless approval tail. Bulk-clear: for each pane
  whose capture contains that string, `send-keys '2'`. (Largely obviated when
  panes run "auto mode on" — see the permission-mode note under Phase 0.)
- **Codex "Create a plan?" overlay:** codex shows `Create a plan? shift+tab use
  Plan mode · esc dismiss` on fresh user turns; plain Enter ENTERS plan mode
  instead of submitting. When a codex capture contains `Create a plan?`, send
  `Escape`, confirm it cleared, then send `Enter`. `approval_policy =
  on-request` does not suppress this — it's a UX decision point, not a
  permission check.
- Both states defeat the dispatch verify's blind `C-m` retry — detect the
  modal string in the capture and send the correct key instead of another
  `C-m`.

### Provider failover - budget-exhausted pane recovery

When a live pane is blocked by a provider-specific budget or rate-limit
condition, the manager should prefer a same-pane provider migration before
absorbing the lane into the manager context. The first implementation contract
lives in `references/provider-failover.md` and defines:

- the default fallback order: `codex -> claude -> gemini -> manager-absorb`
- the per-pane provider state fields that round records should persist
- the same-pane swap flow: interrupt, exit to shell, launch, probe, resume
- the prompt families that count as retryable exhaustion signals
- the morning-summary fields for migrated panes

The failover path deliberately reuses the existing `preflight`, `dispatch`,
and `restart` boundaries. Provider migration is a manager-owned recovery
operation; sprint-supervisor should only approve safe prompts by prompt shape
and escalate anything outside its rubric.

The detection/state slice is implemented in
[`scripts/provider_failover.py`](scripts/provider_failover.py) (no keystrokes):
classify a pane capture into a `failure_reason`, build the round-state failover
record with the next provider to try, and render the morning-summary table.

```bash
python3 scripts/provider_failover.py detect \
  --capture pane.txt --pane sprint:0.3 --persona dan --provider codex
# exit 1 = FAILOVER_CANDIDATE, exit 0 = healthy (transient noise is not failover)
```

The same-pane CLI swap (interrupt/exit/launch/probe/resume) lands as a follow-up
on top of this validated detection layer.

## Codex /goal lanes

`/goal` is an experimental Codex CLI feature that sets a durable objective
persisting across turns. Use it for Codex lanes that need to run autonomously
toward a verifiable stopping condition — especially when the manager will be
AFK or asleep. It is **Codex-only**; Claude and agy panes ignore it.

Enable per-session with `/experimental`, or globally in `~/.codex/config.toml`:

```toml
[features]
goals = true
```

### When to use /goal vs not

Use `/goal` when the lane has one well-scoped objective with a verifiable
stopping condition and will span multiple turns. Do NOT use it for single-turn
tasks, for Claude/agy panes, or for loose unrelated backlogs.
See `references/codex-goal-contract.md` for full shape guidelines and both
sprint-profile templates (WRFCoin dev vs personal GitHub project).

### Startup sequence for a Codex goal lane

```
1. /rename r<N>-<persona>-<slug>    (manual, pre-dispatch)
2. /goal Complete <objective> without stopping until <stopping condition>.
3. Round <N>: read <path> and execute. This file is a contract — do not edit it.
```

Steps 2 and 3 are automated by `dispatch.sh --goal <text>`. Pass the flag and
it injects `/goal <text>` before the assignment one-liner for each Codex pane;
Claude and agy panes receive only the assignment.

```bash
dispatch.sh --round 12 \
  --goal "Complete the WRF-20 burn mechanic without stopping until tests pass and a draft PR is open" \
  --to dan  --assignment ws/docs/plans/r12-dan.md \
  --to elsa --assignment ws/docs/plans/r12-elsa.md \
  --to alice --assignment ws/docs/plans/r12-alice.md   # claude — no goal injected
```

The goal text is recorded in the round JSON under `goal` (top level) and in
each codex dispatch entry. Claude entries carry `null`.

The assignment file must still include a **Plan-first gate** so the goal does
not bypass manager review before implementation begins. The usual sequence:
Codex reads the file → produces a plan → manager approves → Codex proceeds
toward the durable goal → pauses at the gate defined in the goal text.

### Inspection and recovery

```bash
# Check goal status in a codex pane (pane 3 = dan by default)
tmux send-keys -t sprint:sprint.3 -l "/goal" ; tmux send-keys -t sprint:sprint.3 C-m

# Pause if heading in the wrong direction
tmux send-keys -t sprint:sprint.3 -l "/goal pause" ; tmux send-keys -t sprint:sprint.3 C-m

# Resume after corrective notes
tmux send-keys -t sprint:sprint.3 -l "/goal resume" ; tmux send-keys -t sprint:sprint.3 C-m

# Clear before reassignment
tmux send-keys -t sprint:sprint.3 -l "/goal clear" ; tmux send-keys -t sprint:sprint.3 C-m
```

sprint-supervisor can detect goal status from the pane capture (the `/goal`
output line) and should include it in morning summaries for goal-enabled panes.

## Recursive fan-out — persona panes as sub-managers

A persona pane is itself an Opus agent on auto mode. So it can do exactly what
the top sprint manager does: decompose its lane into stories, spawn its own
background subagents (one per story), review their PRs, and merge in dependency
order. Six panes each running ~3 subagents multiplies throughput while the human
still watches only six panes.

This mode is **opt-in per assignment** — recursive fan-out burns quota fast, so
it is never the default. Gate it behind an explicit `Fan-out: enabled` line in
the assignment (see `references/recursive-fanout.md`).

### The model: Opus managers, Sonnet subagents

- **Persona panes = Opus** (the sub-managers). Judgment-heavy work: decomposition,
  PR review, conflict resolution, merge sequencing.
- **Their subagents = Sonnet** by default (`model: sonnet` on the Agent call).
  Story-level execution is well-scoped and cheaper on Sonnet; reserve Opus
  subagents only for a story the manager judges genuinely hard. This keeps a
  6×N fleet affordable.

### What the assignment must carry

A fan-out assignment is a normal contract (preamble + tasks) plus:

- `Fan-out: enabled` and a `Subagent budget:` cap (max concurrent subagents,
  default 3) — a hard ceiling, not advisory.
- A worktree convention so subagents never share a working tree:
  `git -C <repo> worktree add <dir> -b <branch> origin/main`, one per story.
- The no-loose-skills / Refs-not-Closes invariants, passed through to subagents.
- A **merge hand-back clause** (see below).

### Merge hand-back (the hard-won rule)

Observed repeatedly: a sub-manager reliably builds its stories and opens PRs, then
**terminates while blocking on a CI monitor before completing its own merges**
(budget/time ceiling). So the contract must not assume the manager finishes the
merges. Two supported shapes:

1. **Manager-merges** (preferred when CI is fast/absent): the persona merges its
   own green PRs and rebases conflicts, exactly like the top manager.
2. **Hand-back** (default when CI is slow): the persona builds + opens all PRs,
   posts a one-line merge plan (PR numbers in dependency order), and **stops**.
   The top manager / sprint-supervisor sweeps the final merges. `sprint-watchdog`
   and the supervisor rubric already do this for ordinary prompts; here they also
   sweep a dead sub-manager's open PRs.

Either way the assignment states which shape applies. When unsure, hand back —
an unmerged green PR is cheap to land; a half-rebased branch is not.

### Liveness: the `MANAGING` signature

A pane that is itself driving subagents looks different from one editing files.
`preflight` treats a persona as `MANAGING` (a busy sub-state, never `IDLE`) when
its tail shows subagent-spawn / "running in the background" / task-notification
activity. Do not redispatch or restart a `MANAGING` pane — it is alive and
waiting on its own children. Full signature list in `references/recursive-fanout.md`.

### Fallback when nesting is unavailable

If a runtime cannot spawn background subagents, the persona does its lane's
stories **sequentially in per-story worktrees** and still delivers merged (or
handed-back) PRs. The assignment always works; fan-out only changes throughput.

See `references/recursive-fanout.md` for the full sub-manager contract and a
copy-paste fan-out assignment template.

## TwinGrid mode - blind A/B plus Partner Peek

Use TwinGrid mode when the manager wants paired Claude/Codex lanes to solve
the same task independently, reveal partner outputs only after the blind pass,
and turn the combined result into a skill-improvement recommendation or PR.

TwinGrid is a manager-owned protocol layered on top of normal `preflight` and
`dispatch`; it can run content-generation rounds, skill-development rounds, or
mixed rounds. The manager owns metrics and orchestration. Agents must not
self-report elapsed time, context remaining, usage remaining, or pane status;
capture those from tmux/statusline telemetry instead.

### Phase 0: Plan-first dispatch

Use Plan-first dispatch for implementation rounds or any task that may create
repo changes. The assignment should say "Plan first" and the persona must
summarize intended files, tests, and PR scope before editing. The manager then
presses Enter or sends a short approval nudge. Only after that gate should the
persona create worktrees, edit files, commit, push, or open a PR.

For long instructions, write the full prompt to a file and dispatch a short
one-liner such as:

```text
Read /tmp/r9i-dan.md and execute. Plan first.
```

This avoids `tmux send-keys -l` hangs on large prompts while preserving a
readable contract file for recovery after `/compact`.

#### Permission mode: auto mode on, not acceptEdits

Start Claude panes in plan mode for the initial dispatch (operator reads each
plan), then transition to `⏵⏵ auto mode on` for execution — NOT `acceptEdits`,
which auto-approves edits but still prompts on every bash command (git push,
pytest, gh) and leaves panes idle waiting. Launch with `--permission-mode
auto`, or cycle each pane with `shift+tab` (tmux `BTab`) until the footer reads
"auto mode on" — verify it does not say "accept edits on".

Rename each pane/session before dispatch when the runtime supports it:

```text
/rename <agent>_r<round>_<topic>
```

Examples: `dan_r9_twingrid-contracts`, `elsa_r9_yaybahar-rig`. This makes
`/resume`, pane recovery, PR review, and archive inspection line up with the
assignment. For Claude panes with touchy login/API state, wait a few seconds
between `/rename`, `/new`, and the handoff send.

### Smart batching and model picker notes

Batch dispatch by runtime and risk:

- Send short file-based prompts to all Claude panes in small groups when the
  panes are idle and the work is artifact-only.
- Send Codex panes sequentially with the existing rate limit, especially when
  the task involves edits, tests, network tools, or repo state.
- Give implementation, merge, review-gate, and ambiguous architecture work to
  the stronger available model; use lighter models for bounded artifact
  generation, transcription, simple matrix reads, and no-code validation.
- Keep blind A/B independence by recording the actual runtime/model in the
  handoff and agent record rather than changing expectations mid-round.
- If a pane is blocked on approval, auth, missing tools, or a long-running
  command, skip it in the next batch and let the manager recover it explicitly.

Empirical staffing and process rules (2026-06):

- Codex gpt-5.5 is the default workhorse; claude is capable but quota-fragile —
  do NOT run 3 heavy claude lanes on one Claude subscription (they share one
  bucket and throttle collectively); keep GPT-OSS off bulk/mechanical
  multi-file work.
- On a mixed codex+claude grid, lean codex-heavy when speed matters (codex
  clears plan gates with a plain "Approved. Execute the plan." and moves fast
  on small slices); reserve the claude half for substantive multi-file packets.
  Set `approval_policy = "on-request"` in `~/.codex/config.toml` to cut codex's
  read-prompt overhead.
- Sprint in isolated per-persona worktrees — shared-checkout rounds devolve
  into intermingled edits the moment agents start implementing. Agents default
  `gh pr create` to `main`; force `--base <branch>` in the assignment (a wrong
  base off an integration branch explodes the diff).
- Treat a single dispatch `SILENT_FAIL` skeptically — the verify window is
  often too short for a cold-starting agent (false negative); confirm by
  capture before re-sending.

### GitHub throughput / rate limits

Codex CLI on WSL2 reaches api.github.com and runs `gh` directly — codex panes
self-commit, push, and open/close their own PRs; do NOT route their GitHub
writes through the manager. The binding limit is GitHub's ~500/hr secondary
content-creation cap, which is per ACCOUNT, not per token: panes authed as the
same user share one bucket, so genuine parallel-fan throughput needs a separate
GitHub account (a bot user with org write access), not a second PAT.

For GitHub-backed sprint queues, preserve issue labels as first-class routing
inputs. Read `references/label-aware-routing.md` before generating assignment
headers from issue labels, and use `scripts/plan-label-batches.sh` when you
have `gh issue list --json number,title,url,labels` output to convert labels
into batch groups, suggested models, and manager-review notes.

### Phase 1: blind dispatch

Use `references/twingrid-blind-handoff-template.md` to generate one assignment
per side/lane. The template requires:

- lane, side, runtime, task, and output folder
- named skill(s) to load
- isolated worktree/output-path guardrails
- no partner-output visibility
- a required agent record without self-reported runtime metrics

For content-generation rounds, the output folder can be under `/tmp`. For
skill-development rounds, each side must receive an assigned branch/worktree
and should open a draft PR only after concrete repo changes.

Before Partner Peek, each side must freeze the blind pass by writing
`ready_for_peek.json` in its own output folder. Use
`scripts/twingrid_contracts.py freeze` where possible:

```bash
python3 claude/skills/tmux-sprint/scripts/twingrid_contracts.py freeze \
  --round 9 \
  --lane elsa \
  --side A \
  --runtime gpt55-window-13 \
  --task "Yaybahar resonance test rig" \
  --output-folder /tmp/twingrid-r9-gpt55-elsa-yaybahar-test-rig
```

The freeze record state is `BLIND_FROZEN` and includes the output folder,
artifact summary/validation/skill findings paths when present, a blind
artifact manifest, and SHA256 receipts. Do not read partner output or modify
existing blind artifacts before writing it.

Canonical skill findings filename: `skill_findings.md`. Existing aliases
`skill-improvement-findings.md` and `skill-improvement-recommendation.md` are
accepted for backwards compatibility, but new handoffs should ask for
`skill_findings.md`.

### Phase 2: Partner Peek reveal

After both sides finish the blind pass, the manager writes a compact reveal
brief and uses `references/twingrid-partner-peek-template.md`. The reveal must
include the partner output path, a manager comparison, any newly available
tools, and the instruction to preserve the original blind artifact while adding
v2 supplements such as `partner-peek-improvements.md`, `v2-*`, validation logs,
`combine_recommendation.md`, and a Partner Peek record.

For structured Partner Peek records, use
`scripts/twingrid_contracts.py peek-record` as a starter and then fill in the
adopted ideas, validation, PR/issues, and manager notes:

```bash
python3 claude/skills/tmux-sprint/scripts/twingrid_contracts.py peek-record \
  --round 9 \
  --lane elsa \
  --side A \
  --runtime gpt55-window-13 \
  --task "Yaybahar resonance test rig" \
  --output-folder /tmp/twingrid-r9-gpt55-elsa-yaybahar-test-rig \
  --partner-folder /tmp/twingrid-r9-gpt54-elsa-yaybahar-test-rig
```

If a pane disappears or is restarted after producing artifacts, first inspect
its existing output folder. A valid `ready_for_peek.json` with `BLIND_FROZEN`
and matching SHA256 receipts is enough to recover from the folder rather than
rerunning the blind pass. Launch a fresh pane only for the missing Partner Peek
or implementation continuation, and point it at the frozen folder.

### Manager matrix

Use `scripts/twingrid_matrix.py` after the blind pass or Partner Peek pass to
scan output folders and optional pane captures:

```bash
python3 claude/skills/tmux-sprint/scripts/twingrid_matrix.py \
  --outputs-glob '/tmp/twingrid-r7-*' \
  --pane-captures-dir /tmp/twingrid-r7-pane-captures \
  --format markdown
```

The matrix reports lane, side, runtime, output folder, blind artifacts, v2
artifacts, validations run, PR/issue status, skill-improvement
recommendations, freeze state, canonical/alias skill findings filenames, and
pane-block findings. It detects common blockers in pane capture text,
including local command approval prompts, missing tool requests, and
command-not-found/install hints. See
`references/twingrid-manager-matrix.md` for the JSON shape and manager
workflow.

## Persona config

Persona metadata is read from
`~/.claude/projects/<project-slug>/tmux-v2/personas.json`. On first
invocation the skill copies `assets/personas.default.json` into place if
none exists. Edit it to change pane-to-persona mapping, worktree allowlists,
or add new personas (Gina, Henry, ...).

## Config + output locations

| Path | Purpose |
|------|---------|
| `~/.claude/projects/<project-slug>/tmux-v2/personas.json` | Persona definitions |
| `~/.claude/projects/<project-slug>/tmux-v2/rounds/round-<N>.json` | Per-round dispatch record |
| `~/.claude/projects/<project-slug>/tmux-v2/dispatches/<ts>.json` | Raw transaction log |
| `~/.claude/projects/<project-slug>/tmux-v2/logs/preflight.log` | Preflight raw captures |

All paths are created automatically on first run.

## How to invoke from Claude Code

The skill's scripts are meant to be called via Bash from within a Claude
Code session:

```bash
# 0. one-time: build the persona grid (see the two-session topology above).
#    Seeds personas.json from assets/personas.default.json on first run.
bash <workspace>/.claude/skills/tmux-sprint/scripts/launch-grid.sh --with-manager

bash <workspace>/.claude/skills/tmux-sprint/scripts/preflight.sh
bash <workspace>/.claude/skills/tmux-sprint/scripts/dispatch.sh \
  --round 53 --manager claude-opus-4-6 \
  --to alice --assignment <workspace>/docs/plans/2026-04-11-alice-round53.md \
  --to bob   --assignment <workspace>/docs/plans/2026-04-11-bob-round53.md
bash <workspace>/.claude/skills/tmux-sprint/scripts/restart.sh frank
```

Prefer these over raw `tmux send-keys` whenever you're dispatching a sprint
round. The extra ~10 seconds of validation + rate-limit + verification
eliminates the class of silent failures that bit us during early development.

## Trigger phrases

Invoke this skill when the user says any of:

- "tmux-sprint preflight" / "preflight the sprint panes" / "probe all panes"
- "dispatch round N" / "send round N to personas" / "dispatch the assignments"
- "restart frank" / "frank is at codex resume" / "revive the codex pane"
- "check which personas are idle" / "who is free for more work"
- "send alice this assignment" / "hand bob this md file"
- "label-aware sprint batching" / "smart model picker" / "plan label batches"

## Related skills

- **`handoff`** *(forthcoming in this repo)* — generates the per-persona
  assignment markdown files. The preamble required by `dispatch` is part of
  the handoff template.
- **`sprint-update`** *(forthcoming)* — updates the sprint doc after dispatches.
  The round state JSON this skill writes feeds that update.

## Compatibility (tmux versions / platforms)

The driver scripts target tmux 3.2+ and POSIX-ish shells across Linux, WSL2,
and macOS. The same matrix applies to `sprint-supervisor` (shared by #163).

| Platform / shell | Status | Notes |
|---|---|---|
| WSL2 Ubuntu 24.04 + tmux 3.4 | Verified | `list-sessions`, `list-panes -F '#{pane_id}'`, `capture-pane -p`, and `capture-pane -p -S -N` all work. Lockfiles under `/tmp/sprint-supervisor/` are local to the WSL filesystem and work cleanly. |
| WSL2 Ubuntu 22.04 + tmux 3.2/3.3 | Expected OK | Same flags; not separately re-verified this round. |
| macOS Homebrew tmux 3.4+ | Expected OK with caveats below | `capture-pane`, `list-panes -F`, `has-session` flags used here are stable since tmux 2.x. |
| macOS default `/bin/bash` 3.2 | Gated | These scripts avoid bash-4 features. `launch-grid.sh` reads panes with a portable `while read` loop (not `mapfile`/`readarray`), matching the bash-3.2 fix in `launch-grid` (commit a05b60c). |

Portability rules followed (so the scripts don't fail loud on BSD/macOS):

- **No `mapfile`/`readarray`** — bash 3.2 lacks them. Use
  `while IFS= read -r x; do arr+=("$x"); done < <(...)`.
- **No GNU-only `date -Iseconds`** — BSD `date` lacks `-I`. Use the portable
  `date -u +"%Y-%m-%dT%H:%M:%SZ"`. Where these scripts read epoch seconds they
  use `date +%s`, which is portable.
- **`capture-pane` tail windows** — when scanning for prompt text, capture with
  an explicit scrollback window (`-S -40`) rather than piping a raw capture
  through `tail -N`; trailing blank pane rows otherwise push the visible prompt
  out of a short `tail` window (observed on tmux 3.4). This is why `dispatch`
  recaptures with a scrollback bound during verification.

If a flag is incompatible on a given platform, gate it behind a `tmux -V`
version check rather than letting the script abort — do not assume a single
tmux build.

## Known limitations (interactive grid)

- Worktree fence is NOT enforced yet — `preflight` reports the allowlist
  but `dispatch` does not reject mismatched worktrees. Future work.
- No multi-manager coordination — if a codex manager and claude manager
  both dispatch to the same round, they will race on the round-state JSON.
  Future work adds `flock`-based shared-state locking.
- Preflight enumerates the configured personas, not all live tmux panes. Override with `--panes 0,1,2,3,4,5,6,7`.
- Assignment file preamble enforcement is a literal substring match, not a
  structural parse. A persona can still reinterpret the file if it's
  determined to, but the preamble block makes the contract explicit and
  sharply reduces the incidence.

## Implementation note (for this public repo)

As of v2.4.0 the core driver ships in this package (resolves issue #193):

- `scripts/launch-grid.sh` — builds the two-session persona grid and starts
  each runtime; supports `--with-manager`, `--no-start`, and `--kill`.
- `scripts/preflight.sh` — structured pane probe (`--pane`, `--panes`, `--json`).
- `scripts/dispatch.sh` — transactional, assignment-file-only fan-out with the
  preflight gate, preamble validation, three-tier verify, and round-state JSON.
- `scripts/restart.sh` — codex-aware revival state machine.
- `scripts/lib/common.sh` — shared config/persona/parsing helpers.
- `assets/assignment-preamble.txt` and `assets/personas.default.json` — the
  enforced contract block and the persona seed copied to `personas.json` on
  first run.

These were ported from the working wrfcoin `tmux-v2` driver and sanitized of
workspace-specific paths (the grid layout and personas are driven entirely by
`assets/personas.default.json`, which you edit per project). Tests live in
`tests/test_preflight.sh` and `tests/test_dispatch.sh` and run without a live
tmux server via a fake `tmux` on `PATH`.

The provider failover contract in `references/provider-failover.md` remains a
design packet — its reference scripts are not yet ported. Open an issue if you
want those implemented next.

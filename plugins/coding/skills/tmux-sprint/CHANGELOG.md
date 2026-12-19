# Changelog - tmux-sprint

## 2.13.3 — 2026-12-18

Keep WRFCoin outside automated grid dispatch.


## v2.13.2 — 2026-12-12

- Avoid blind Codex redispatch and clarify session-only permission handling.

## v2.13.1 — 2026-12-12

- Treat completed background-shell status as idle when the current prompt is free.

## v2.13.0 — 2026-12-12

- handoff 1.1.0 repeats all seven constraints in revision briefs. tmux-sprint 2.13.0 adds a nonblocking stderr warning and an assignment template.

## v2.12.0 — 2026-12-12

- Report durable progress events to a manager with optional local notifications.

## v2.11.0 — 2026-12-12

- Add an opt-in dependency-aware batch runner with pinned worktrees, provider caps, artifact checks, review gates, private attempt logs and restart reconciliation.

## v2.10.0 — 2026-07-30

- Fixed transactional dispatch verification so echoed prompt text is no longer
  treated as proof of submission. `ts_submission_state` now distinguishes
  `ACTIVE`, `COMPLETE`, `QUEUED`, `COMPOSED`, and `MISSING`.
- Dispatch retries a composed/queued handoff with a bounded `C-m`, then a full
  resend, and succeeds only when activity or completed-response evidence occurs
  after the last round marker.
- Expanded capture scrollback and added regression tests whose fake Codex pane
  remains composed until `C-m` is actually received.

## v2.9.0 — 2026-06-19

- Add first machine-runnable eval suite (`evals/evals.json`): 5 evals covering
  label-aware batch routing, TwinGrid blind A/B handoff, provider-failover
  exhaustion detection, Codex goal lane dispatch, and Partner Peek template.

## v2.8.0 - 2026-06-18

- Implemented the provider-failover detection/state slice (#166): new
  `scripts/provider_failover.py` (stdlib-only) parses the `provider_failover`
  config, classifies a pane capture into a `failure_reason`
  (weekly_budget_exhausted / rate_limit_prompt / provider_auth_blocked /
  provider_cli_missing), builds the round-state failover record with the next
  provider in the fallback order, and renders the `## Provider Failover`
  morning-summary table — all detection/state only, no pane keystrokes. The
  same-pane CLI swap remains the follow-up PR.
- Transient noise (approval prompts, local test failures, compaction) is
  explicitly excluded so it never triggers a spurious provider migration.
- Added `tests/test_provider_failover.py` (31 cases).
- `references/provider-failover.md`: marked the first slice implemented and
  added the Cost Economics analysis (per-provider weekly quota, not marginal $,
  is the dominant constraint; price is only an order tiebreaker).

## v2.7.0 - 2026-06-15

- Added recursive fan-out mode (resolves #223): a persona pane can act as a
  SUB-MANAGER — decompose its lane into stories, spawn its own background
  subagents (one per story, in isolated per-story worktrees), review their PRs,
  and merge or hand back. Multiplies a 6-pane grid into an effective 6×N fleet
  without adding panes for the human to watch.
- Opt-in per assignment via `Fan-out: enabled` with a hard `Subagent budget:`
  concurrency cap. Cost model: **Opus managers, Sonnet subagents** by default
  (override per-story only when justified) to keep the fleet affordable.
- Documented the **merge hand-back** rule: sub-managers reliably build + open
  PRs but tend to terminate on a CI-monitor wait before merging, so the default
  `Merge mode: hand-back` has the persona post a dependency-ordered merge plan
  and stop; the top manager / sprint-supervisor sweeps the merges.
- Added a `MANAGING` liveness sub-state so `preflight` never mistakes a pane
  driving subagents for an idle pane (no redispatch/restart while managing).
- Added `references/recursive-fanout.md`: full sub-manager contract, cost model,
  liveness signature, nesting fallback, and a copy-paste fan-out assignment
  template.

## v2.6.0 - 2026-06-15

- Added Codex `/goal` integration (resolves #117): `dispatch.sh` accepts an
  optional `--goal <text>` flag that injects `/goal <text>` before the
  assignment one-liner for each Codex pane; Claude and agy panes are
  unaffected. Goal text is recorded in the round JSON under `goal` at both
  the top level and per-codex dispatch entry (null for non-codex).
- Added `references/codex-goal-contract.md`: full design contract covering
  when to use `/goal`, startup sequence, goal shape guidelines, WRFCoin dev
  and personal-project sprint profile templates, Plan-first gate interaction,
  and manager inspection/pause/resume/clear patterns.
- Added `tests/test_goal_dispatch.sh`: four fake-tmux test cases verifying
  goal injection for codex panes, no injection for claude panes, mixed
  dispatch behavior, and no-goal baseline.
- Updated `SKILL.md` with a "Codex /goal lanes" section documenting the
  startup sequence, `--goal` flag usage, and pane inspection/recovery commands.

## v2.5.0 - 2026-06-15

- **agy / Antigravity (Gemini) as a first-class pane type (#191).**
  `ts_classify` now recognizes agy panes — IDLE on the `? for shortcuts`
  prompt footer, WORKING on the `Generating…` / `esc to cancel` spinner —
  instead of mis-classifying them as DEAD and blocking `dispatch`. Also added
  the newer-codex (`gpt-5.5+`) middot-footer idle branch.
- `restart.sh` is runtime-aware: an agy pane is revived once its prompt-box
  footer appears (not the codex banner).
- `launch-grid.sh` staggers agy cold-starts by the `agy` rate limit (8s
  default) and warns via `ts_agy_grid_warn` when more than `TMUX_SPRINT_AGY_MAX`
  (default 3) interactive agy panes are launched — Gemini quota drains fast on
  the individual plan; prefer headless `agy -p` for fan-out.
- SKILL.md: new "agy (Antigravity / Gemini) panes" section (submission,
  `~/.gemini/policies/auto-saved.toml` permission routing, `agy -p` print vs
  interactive, quota awareness) and a new **Compatibility** section covering
  tmux 3.2+ on Linux/WSL2/macOS + bash 3.2 / BSD `date` portability rules
  (#163).
- `tests/test_preflight.sh` covers the agy idle/working and codex-5.5 idle
  branches.

## v2.4.0 - 2026-06-09

- Shipped the core driver implementation, resolving #193 (the SKILL.md
  documented `preflight`/`dispatch`/`restart` plus a launch step, but the
  scripts and assets were missing from the publish).
- Added `scripts/launch-grid.sh` — builds the two-session persona grid from
  `personas.json` and starts each runtime (`--with-manager`, `--no-start`,
  `--kill`).
- Added `scripts/preflight.sh` — structured pane probe with `--pane`,
  `--panes`, and `--json`; classifies IDLE/WORKING/DEAD and codex
  exited/update states with ctx and usage meters.
- Added `scripts/dispatch.sh` — transactional, assignment-file-only fan-out:
  preflight gate, `docs/plans/` path + preamble validation, runtime-aware
  rate limiting, three-tier submission verify, and per-round state JSON.
- Added `scripts/restart.sh` — codex-aware revival state machine.
- Added `scripts/lib/common.sh` shared helpers, `assets/assignment-preamble.txt`,
  and `assets/personas.default.json` (the persona seed).
- Added `tests/test_preflight.sh` and `tests/test_dispatch.sh`, which run
  without a live tmux via a fake `tmux` on `PATH`.
- Fixed a stale `scripts/dispatch.py` reference in SKILL.md (the validator is
  `dispatch.sh`) and pointed the launch step at the shipped `launch-grid.sh`.

## v2.3.1 - 2026-05-17

- Added `references/provider-failover.md`, a manager-owned contract for
  migrating budget-exhausted panes across Codex, Claude, Gemini, and final
  manager absorption.
- Documented provider failover in `SKILL.md`, including fallback order,
  provider state fields, same-pane swap boundaries, and summary requirements.

## v2.3.0 - 2026-05-11

- Added label-aware sprint batching and smart model-picker routing guidance.
- Added `references/label-aware-routing.md` with source-label preservation,
  assignment header shape, model conflict handling, and sprint-update output
  expectations.
- Added `scripts/plan-label-batches.sh` plus a focused smoke test for turning
  GitHub issue JSON into Markdown/JSON batch plans.

## v2.2.0 - 2026-05-10

- Added `twingrid_contracts.py` helpers for `ready_for_peek.json` freeze
  records and Partner Peek record stubs.
- Documented Plan-first implementation dispatch, short file-based prompt
  dispatch, pane recovery from frozen artifacts, and canonical
  `skill_findings.md` naming.
- Documented pane `/rename`, smart batching, and model-picker notes for
  TwinGrid dispatch hygiene.
- Extended the manager matrix to read freeze state, SHA256 manifests,
  canonical/alias skill findings files, `partner-feedback.md`, and
  `combine_recommendation.md`.

## v2.1.0 - 2026-05-10

- Added TwinGrid blind A/B and Partner Peek workflow guidance.
- Added reusable blind-pass and Partner Peek handoff templates.
- Added a filesystem matrix script for lane artifacts, validations, skill
  recommendations, and pane-block findings.

## v2.0.0 - 2026-05-08

- Initial public tmux sprint driver contract.

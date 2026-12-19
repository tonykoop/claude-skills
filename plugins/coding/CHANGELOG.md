# coding plugin — Changelog

## 2.11.0 (Claude) / 1.10.0 (Codex) — 2026-12-18

- Add five WRFCoin workflows for testing, diagnostics, release support, Windows previews and cross-repository contracts.
- Replace automatic PR messages and legacy persona handoffs with private review and explicit delivery.
- Update mobile, CI and build-host guidance. Fix metadata detection and measured cleanup reporting.

## 2.10.2 — 2026-12-12

- Consolidate CI repair and retain the Codex planning workflow.

## 2.10.1 — 2026-12-12

- Avoid blind Codex redispatch and clarify session-only permission handling.

## 2.10.0 — 2026-12-12

- Scope the Stop gate to the supervisor, enumerate targets and bound repeated prompts.

## 2.9.1 — 2026-12-12

- Treat completed background-shell status as idle when the current prompt is free.

## 2.9.0 — 2026-12-12

- handoff 1.1.0 repeats all seven constraints in revision briefs. tmux-sprint 2.13.0 adds a nonblocking stderr warning and an assignment template.

## 2.8.0 — 2026-12-12

- sprint-supervisor 1.10.0: Monitor durable batch events and escalate exceptions without granting permissions.
- run-swarm 1.4.0: Plan role-separated batch waves with explicit review and bounded remediation.
- sprint-update 1.3.0: Produce reconciled batch progress, review counts, checkpoints and completion reports.
- tmux-sprint 2.12.0: Report durable progress events to a manager with optional local notifications.

## 2.7.0 — 2026-12-12

- tmux-sprint 2.11.0: Add an opt-in dependency-aware batch runner with pinned worktrees, provider caps, artifact checks, review gates, private attempt logs and restart reconciliation.

## 2.6.1 — 2026-11-17

Two WRFCoin skills rewritten from the current code.

- `wrfcoin-mobile-dev` 2.0.0: rewritten from the public `wrfcoin/mobile` repo. No more
  `blockchain-core` FFI; real module map (wallets and vault, collect key, advisory
  governance vote/propose signing, ladder view), `--dart-define` table for the chain 888
  testnet, the `flutter test` file-list workaround, profile APK builds (never on
  live-node hosts) and the wireless adb install recipe.
- `ci-triage` 0.3.0: public repos run on free hosted runners, so the billing-block logic
  is gone. Adds the CT102 runner count (must be 8), stuck queued/pending runs that hold
  concurrency groups, and the jobs API when `--log-failed` is empty. Reads the current
  public repo list; private repos dropped; old June schedule table removed.

## 2.6.0 — 2026-11-17

WRFCoin skills realigned with the WRFCoin 2026-10-30 workflow reset (public repos in
`wrfcoin-public`, merge on green CI, releases only via `release.sh`, no tmux grids/personas).

- Retired `wrfcoin-launch-personas`, `wrfcoin-agent-teams`, `wrfcoin-sprint-planner`
  (manifest `status: retired`; repo copies removed, history in git).
- `launch-audit`: security/consensus findings never go into public GitHub issues; reads the
  public mains, not the archive clones.
- `handoff`: fresh worktrees off the public clone with a `pwd`/origin check; no
  `checkout -B` / `clean -fdx`; lead merges on green CI.
- `merge-review`: green CI at HEAD is the merge gate (no billing waivers, no Codex-timeout
  merges); consensus PRs merge one at a time and ship via `release.sh`.
- `heal`, `wrfcoin-heal`: backend tests point Postgres/Redis at a closed port; explicit
  `flutter test` file lists; disk guard; no builds on live-node hosts.
- `sprint-supervisor`, `tmux-sprint`, `sprint-update`: marked not for WRFCoin (still
  usable elsewhere). Supervisor stops its watchdog by saved PID, not `pkill -f`;
  tmux-sprint kills only its named session, never `tmux kill-server`.
- `disk-cleanup`: warn never to use `--include-docker` on a host that runs a chain node.

## 2.4.0 — 2026-07-30

- `sprint-supervisor` v1.9.0: event-driven Claude hooks, scoped safe permission
  decisions, manager-pane nudges, mixed-grid watchdog, and queued-unsent
  recovery with activity-based verification.
- `tmux-sprint` v2.10.0: transactional dispatch no longer accepts echoed prompt
  text as submission evidence.

## 2.3.0 — 2026-06-21

`sprint-supervisor` (v1.4.0): add **GitHub access — app-scoped MCP rate buckets** section.
Route GitHub writes by org across per-app MCP buckets (`github` PAT for tonykoop;
`gh-sp-claude2`/`gh-sp-codex2` for StudioPipeline; `gh-wrf-claude`/`gh-wrf-codex` for
wrfcoin) to beat the ~500/hr per-account secondary limit; alternate an org's two apps
during fan-out. Documents the 1h app-token expiry (restart the MCP server to re-mint on
401/403) and the PAT/`gh` fallback. Wrapper: `~/sp-spark/gh-app-mcp.sh`.

## 2.2.0 — 2026-06-21

Add the `sweep` skill — the cross-repo verdict loop that fans `review`'s logic across a set
of repos: list open PRs (branch-filtered), **skip** ones already reviewed at their current
HEAD (re-review when HEAD moved past a CHANGES verdict — VERIFY-FIRST), check CI, post one
verdict comment each, and report the **queue count**. Never merges; reviews inline (no
sub-agent fan-out). Invoke with `/sweep [repos | branch-filter]`.

| Skill | Description |
|---|---|
| `sweep` | Cross-repo PR verdict sweep — list/filter open PRs, skip already-current, VERIFY-FIRST CI, post verdicts inline, report queue count, never merge (v1.0.0) |

## 2.1.0 — 2026-06-21

Add the `review` skill — a focused, VERIFY-FIRST single-PR verdict pass: gather current
PR/CI state on HEAD, re-check whether a prior CHANGES verdict is now resolved, post one
structured APPROVE/CHANGES comment, **never merge**. Complements `merge-review` (which
owns the broader review→merge queue). Invoke with `/review <PR#>`.

| Skill | Description |
|---|---|
| `review` | Single-PR verdict pass — VERIFY-FIRST gather (state/CI/HEAD), flip stale CHANGES→APPROVE when the fix landed, post one structured APPROVE/CHANGES comment, never merge (v1.0.0) |

## 2.0.0 — 2026-06-19

First-class v2.0.0 release. The coding skill set is mature and stable across 12 skills:

| Skill | Description |
|---|---|
| `tmux-sprint` | Multi-pane tmux sprint orchestration (v2.7.0): TwinGrid blind A/B, Partner Peek templates, label-aware sprint batching, model-picker routing, provider-failover contract, agy/Antigravity Gemini pane type, Codex /goal lane integration |
| `sprint-supervisor` | Overnight sprint babysitter for multi-pane tmux grids (v1.3.0): pairs with sprint-watchdog.sh, auto-approves routine permission prompts, escalates destructive prompts, morning summary, scales across twingrid/triplegrid/quadgrid via /tmp lockfile |
| `tmux-boss` | tmux session supervisor — manages boss/worker pane topology and inter-pane coordination |
| `merge-review` | Pull request review and merge readiness assessment |
| `sprint-update` | GitHub sprint Queue sync — label, model, and batch metadata, stale issue refresh, PR pressure clustering, archive follow-up checks (v1.1.1) |
| `run-swarm` | Swarm dispatch: duplicate-aware issue filing, related-issue handling, gated label creation, manager summary queues, Tony-decision queues, skill-owner routing, JSON/CSV artifacts (v1.2.1) |
| `skills-meta` | Drift auditor for installed skills vs. manifest.yaml — inventory, drift, fix, fix-duplicates, sync modes (v1.0.1) |
| `ci-triage` | CI failure triage and diagnosis routing |
| `gh-fix-ci` | Inspect failing GitHub Actions PR checks, pull run logs, extract failure snippet, scope external CI providers, draft fix plan (v1.0.0) |
| `scaffold-hygiene` | Project scaffold hygiene checks and cleanup |
| `source-citations` | Bibliography and techniques catalog for instrument repos; keyed registry from the Drive source library and a maker-demonstrations catalog with confirmed-vs-unconfirmed gates |
| `disk-cleanup` | Disk space cleanup routing with safe-delete gates |

**Maturity note:** All 12 skill directories have a `SKILL.md`. No scratch or incomplete skill directories found.

**No breaking changes.** This is a promotion milestone — all skills were stable in the 1.x line; v2.0.0 marks collective maturity.

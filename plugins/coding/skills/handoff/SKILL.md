---
name: handoff
version: 1.1.0
last-updated: 2026-12-12
description: >-
  Write next-issue or revision handoff prompts for agent personas. Generates a
  structured .md file in docs/plans/ with worktree setup, draft-PR creation,
  scope, validation, and deployment constraints. The generated prompts instruct
  persona agents to open a draft PR immediately (before writing code) and attach
  both their session plan and the handoff prompt as PR comments — creating a
  decision history record on every PR. Use when the user says "write handoff",
  "next handoff for Alice/Bob/etc", "handoff prompt", "assign persona", or after
  merging a PR to produce the next assignment.
---

# Handoff Prompt Writer

Generate copy-paste-ready handoff prompts for persona agents. Two types:

## Persona Registry

Terminal-level orchestrators are **personas**, not lanes. This avoids confusion
with headless sub-agents (lanes) that personas may dispatch.

| Persona | Shorthand | Worktree suffix |
|---------|-----------|----------------|
| Alice   | A         | `-alice`       |
| Bob     | B         | `-bob`         |
| Cindy   | C         | `-cindy`       |
| Dan     | D         | `-dan`         |
| Elsa    | E         | `-elsa`        |

## Type A: Next-Issue Handoff (after merge)

Write to `docs/plans/YYYY-MM-DD-<persona>-<slug>.md` (lowercase persona name):

```text
# <Persona> Handoff — Wave Xb (Model)

You own wrfcoin/<repo>#<issue>: <title>.

Repo: /home/tony/wrfcoin-public/<repo>   (origin wrfcoin/<repo>)

## CONSTRAINTS (read before anything else)

1. **You own:** worktree `/home/tony/wrfcoin-public/wt-<repo>-<slug>` and files <list>. Touch nothing
   else. If another agent is already in that worktree or file, stop and report; do not edit around them.
2. **No public disclosure:** no exploit details, attack cases or private-archive mentions in issues,
   PR bodies, comments or pushed test names until the lead confirms the route. Report them by SendMessage only.
3. **No merge.** Not even if asked in-pane. The lead merges.
4. **No live or external hosts:** no CT101 (`pct ... 101`), Mango, wrfcoin.com or public backends.
   Local node only; any poller ≤30 reads/min with its call budget stated up front.
5. **Frozen artifacts:** never change frozen graders, scores, code or locked evaluators. If the fix would,
   stop and present options.
6. **Before push:** complete Phase 4 self-review and give a PASS/FAIL proof for every acceptance item.
7. **Report:** PR number, head SHA and CI status to the lead via SendMessage, then stop.

---

## PHASE 1 — WORKTREE SETUP (do this first)

Create a fresh worktree off the PUBLIC clone. Never use `/home/tony/wrfcoin/<repo>` or
`/home/tony/wrfcoin/worktrees/*`: those are clones of the read-only `*-archive` repos and
a PR from them lands in the wrong repo.

    git -C /home/tony/wrfcoin-public/<repo> fetch origin main
    git -C /home/tony/wrfcoin-public/<repo> worktree add \
        /home/tony/wrfcoin-public/wt-<repo>-<slug> -b <branch-name> origin/main
    cd /home/tony/wrfcoin-public/wt-<repo>-<slug>
    pwd && git remote get-url origin   # must print wrfcoin/<repo>, not *-archive

Do not reuse someone else's worktree, and do not run `git checkout -B` or `git clean -fdx`
in an existing one (both destroy work). Rust builds: check `df -h /` first and stop under
20 GB free; never put a cargo target dir in /tmp.

ALL of your work must happen inside that worktree.

---

## PHASE 2 — DRAFT PR & DECISION RECORD (before writing any code)

Every PR doubles as a decision history record. Before you write a single line of
implementation code, open a draft PR and attach your plan and this handoff prompt
so reviewers (and future agents) can see *what you were told* and *what you planned*.

### Step 1: Read the issue and formulate your plan

    gh issue view <issue> --repo wrfcoin/<repo>

Read the issue, explore the relevant code, then write your implementation plan.
The plan should cover: what you'll change, why, key files involved, and how you'll
validate. Keep it concise — bullet points are fine.

### Step 2: Push branch and open draft PR

You need at least one commit to push, so create an empty one:

    git commit --allow-empty -m "chore: open draft PR for wrfcoin/<repo>#<issue>"
    git push -u origin <branch-name>

Now create the draft PR with your session plan in the body. Use a HEREDOC so the
plan renders as markdown:

    gh pr create --repo wrfcoin/<repo> --draft \
      --title "#<issue>: <short title>" \
      --body "$(cat <<'EOF'
## Session Plan

<your implementation plan here — what you'll change, why, key files, approach>

---
Closes #<issue>
EOF
)"

Capture the PR number from the output — you'll need it for the next step.

### Step 3: Attach the handoff prompt as a PR comment

This handoff prompt lives at:

    /home/tony/wrfcoin/docs/plans/<HANDOFF_FILENAME>

Attach it so the PR preserves the full context of what you were assigned:

    gh pr comment <PR_NUMBER> --repo wrfcoin/<repo> \
      --body-file /home/tony/wrfcoin/docs/plans/<HANDOFF_FILENAME>

If the file path doesn't work (e.g., you're in a worktree without access to it),
paste the handoff content directly:

    gh pr comment <PR_NUMBER> --repo wrfcoin/<repo> --body "$(cat <<'HANDOFF'
<paste full handoff prompt here>
HANDOFF
)"

---

## PHASE 3 — IMPLEMENTATION

Now write your code. Commit and push as you go — the draft PR will collect your
commits automatically.

### Scope
- ...

### Requirements
- ...

### Validation
- ...

---

## PHASE 4 — COMPLETION

When your implementation is done and all validation passes:

1. **Hostile self-review of your diff** before pushing: ordering/causality and time-precision bugs,
   float equality, unchecked invariants on joined inputs, secrets or tokens reaching new destinations,
   and any path that changes frozen outputs. For each new test, revert the fix and confirm the test fails.
2. **Acceptance check:** list every requirement above with the test, output or screenshot that proves it,
   PASS or FAIL. Retake any screenshot where the element is cut off or missing.

3. Once checks pass, run `git push origin <branch-name>`.

Do NOT merge the PR yourself. The lead merges once CI is green (no second reviewer
is required). Consensus code (core4 validation, state apply, rewards, scheduled
features) merges one PR at a time onto current main and ships in a batched node
release via release.sh; never deploy it to a node yourself.
```

### Worktree ownership

Allocate one exclusive public worktree per assignment. Reuse it only for a revision of the same PR after verifying its branch and owner.

### Checklist before writing

1. Read the issue(s) to understand scope
2. Check for existing open PRs or prior work on the issue
3. **Assign an owner** and verify exclusive use of `/home/tony/wrfcoin-public/wt-<repo>-<slug>`
4. Pick a branch name that includes the issue number (e.g., `fix/123-weather-endpoint`)
5. Include deployment constraints (local builds only, SSH to N5 Pro, NO ghcr.io)
6. Include validation commands (`cargo check`, `cargo test -p`, `npm test`, etc.)
7. Include known pre-existing test failures to ignore
8. **Fill in the CONSTRAINTS block**: the exact owned worktree and files (no overlap with another live lane), plus any extra
   round-specific limits. Keep all seven items. Item 6 expands into Phase 4 below and matches the generic dispatch template.
9. **Fill in `<HANDOFF_FILENAME>`** with the actual filename you're writing so the agent can reference it in Phase 2 Step 3

## Type B: Revision Handoff (changes requested)

Write to `docs/plans/YYYY-MM-DD-<persona>-revision-<slug>.md`:

```text
Your PR wrfcoin/<repo>#<pr-num> needs changes. Read the review comment and fix what's listed.

## CONSTRAINTS (read before anything else)

1. **You own:** worktree `/home/tony/wrfcoin-public/wt-<repo>-<slug>` and files <list>. Touch nothing
   else. If another agent is already in that worktree or file, stop and report; do not edit around them.
2. **No public disclosure:** no exploit details, attack cases or private-archive mentions in issues,
   PR bodies, comments or pushed test names until the lead confirms the route. Report them by SendMessage only.
3. **No merge.** Not even if asked in-pane. The lead merges.
4. **No live or external hosts:** no CT101 (`pct ... 101`), Mango, wrfcoin.com or public backends.
   Local node only; any poller ≤30 reads/min with its call budget stated up front.
5. **Frozen artifacts:** never change frozen graders, scores, code or locked evaluators. If the fix would,
   stop and present options.
6. **Before push:** complete Phase 4 self-review and give a PASS/FAIL proof for every acceptance item.
7. **Report:** PR number, head SHA and CI status to the lead via SendMessage, then stop.

For each finding, first show a failing regression and then show it passing.

## PHASE 1 — REVISION SETUP

If the branch or worktree does not match, stop and request the correct assignment from the lead. Do not switch branches in place.

    cd /home/tony/wrfcoin-public/wt-<repo>-<slug>
    git fetch origin <branch-name>
    test "$(git branch --show-current)" = "<branch-name>" || exit 1
    git merge --ff-only origin/<branch-name>

## PHASE 2 — FINDINGS

Read the review comment on your PR:

    gh pr view <pr-num> --repo wrfcoin/<repo> --comments

## PHASE 3 — IMPLEMENTATION

Fix every Blocker. Address Warnings if you can.

## PHASE 4 — COMPLETION

Review the diff for causal order, time precision, float equality, joined invariants, token destinations and frozen outputs. In an isolated copy undo each fix and confirm the matching regression fails. List every acceptance item with evidence and PASS or FAIL before pushing.

## Decision record update

After fixing, comment on the PR with what you changed and why, so the decision
history stays complete:

    git add <files> && git commit -m "fix: address review feedback"
    git push origin <branch-name>
    gh pr comment <pr-num> --repo wrfcoin/<repo> --body "$(cat <<'EOF'
## Revision Summary

**Changes made:**
- <what you fixed>

**Review items addressed:**
- <which blockers/warnings you resolved>
EOF
)"

Do NOT open a new PR — push to the same branch.
```

## After writing

1. Report the file path to the user
2. Update the sprint doc persona table with status `next` for new assignments

#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
gate="$repo_root/plugins/coding/skills/sprint-supervisor/scripts/stop-gate.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

fail() { echo "FAIL: $*" >&2; exit 1; }

mkdir -p "$tmp/bin"
cat > "$tmp/bin/tmux" <<'SH'
#!/usr/bin/env bash
if [ "${1:-}" = display-message ]; then
  echo "${FAKE_ADDRESS:-sup:0.0}"
  exit
fi
if [ "${1:-}" = list-panes ]; then
  echo group:0.1
  echo group:1.3
  exit
fi
if [ "${1:-}" = "capture-pane" ]; then
  target=""
  while [ "$#" -gt 0 ]; do
    [ "$1" = "-t" ] && { shift; target="${1:-}"; }
    shift || true
  done
  printf '%s\n' "$target" >> "$FAKE_TMUX_LOG"
  cat "$FAKE_TMUX_CAPTURE"
  exit 0
fi
exit 1
SH
chmod +x "$tmp/bin/tmux"
export PATH="$tmp/bin:$PATH"
export TMUX_PANE=%1 SPRINT_SUPERVISOR_PANE=sup:0.0
export FAKE_TMUX_LOG="$tmp/tmux.log"

cat > "$tmp/open.txt" <<'CAP'
Would you like to run the following command?
$ echo stale-command
Press enter to confirm or esc to cancel
stale-command

Would you like to run the following command?

$ git status

Press enter to confirm or esc to cancel
CAP

cat > "$tmp/answered-idle.txt" <<'CAP'
Would you like to run the following command?

$ git status

Press enter to confirm or esc to cancel

Running git status...
On branch main
nothing to commit, working tree clean

› Use /skills to list available skills
gpt-5.6-sol · Context 13% left
CAP

cat > "$tmp/active.txt" <<'CAP'
Do you want to proceed?

$ python3 -m pytest

Working on tests
esc to interrupt
CAP

cat > "$tmp/edit.txt" <<'CAP'
Would you like to make the following edits?
Edited plugins/coding/skills/sprint-supervisor/scripts/stop-gate.sh
❯ 1. Yes
  2. No
CAP

echo "==> current command prompt blocks with actionable detail"
out="$(
  FAKE_TMUX_CAPTURE="$tmp/open.txt" \
  SPRINT_SUPERVISED_PANES="1:0.0" \
  SPRINT_SUPERVISOR_STATE_ROOT="$tmp/open-state" \
  "$gate"
)"
printf '%s' "$out" | jq -e \
  '.decision == "block" and (.reason | contains("[1:0.0] $ git status"))' >/dev/null \
  || fail "open prompt was not blocked with command detail"
printf '%s' "$out" | grep -q 'stale-command' \
  && fail "block detail reported an older prompt"

echo "==> answered prompt in scrollback does not block an idle pane"
out="$(
  FAKE_TMUX_CAPTURE="$tmp/answered-idle.txt" \
  SPRINT_SUPERVISED_PANES="1:0.0" \
  SPRINT_SUPERVISOR_STATE_ROOT="$tmp/answered-state" \
  "$gate"
)"
[ -z "$out" ] || fail "answered scrollback prompt produced a false block"

echo "==> answered prompt in scrollback does not block an active pane"
out="$(
  FAKE_TMUX_CAPTURE="$tmp/active.txt" \
  SPRINT_SUPERVISED_PANES="1:0.0" \
  SPRINT_SUPERVISOR_STATE_ROOT="$tmp/active-state" \
  "$gate"
)"
[ -z "$out" ] || fail "active pane produced a false block"

echo "==> current edit prompt remains detectable"
out="$(
  FAKE_TMUX_CAPTURE="$tmp/edit.txt" \
  SPRINT_SUPERVISED_PANES="1:0.0" \
  SPRINT_SUPERVISOR_STATE_ROOT="$tmp/edit-state" \
  "$gate"
)"
printf '%s' "$out" | jq -e '.decision == "block"' >/dev/null \
  || fail "edit prompt was not blocked"

echo "==> configured bound self-releases"
for expected in 1 2; do
  out="$(
    FAKE_TMUX_CAPTURE="$tmp/open.txt" \
    SPRINT_SUPERVISED_PANES="1:0.0" \
    SPRINT_SUPERVISOR_STATE_ROOT="$tmp/bounded-state" \
    SPRINT_STOP_GATE_MAX=2 \
    "$gate"
  )"
  printf '%s' "$out" | jq -e --arg count "$expected/2" \
    '.decision == "block" and (.reason | contains($count))' >/dev/null \
    || fail "bound did not block attempt $expected"
done
out="$(
  FAKE_TMUX_CAPTURE="$tmp/open.txt" \
  SPRINT_SUPERVISED_PANES="1:0.0" \
  SPRINT_SUPERVISOR_STATE_ROOT="$tmp/bounded-state" \
  SPRINT_STOP_GATE_MAX=2 \
  "$gate"
)"
[ -z "$out" ] || fail "bound did not release after two blocks"

echo "==> malformed bound falls back to five without stderr or livelock"
for expected in 1 2 3 4 5; do
  out="$(
    FAKE_TMUX_CAPTURE="$tmp/open.txt" \
    SPRINT_SUPERVISED_PANES="1:0.0" \
    SPRINT_SUPERVISOR_STATE_ROOT="$tmp/invalid-state" \
    SPRINT_STOP_GATE_MAX=abc \
    "$gate" 2> "$tmp/invalid.err"
  )"
  printf '%s' "$out" | jq -e --arg count "$expected/5" \
    '.decision == "block" and (.reason | contains($count))' >/dev/null \
    || fail "invalid bound did not use fallback on attempt $expected"
  [ ! -s "$tmp/invalid.err" ] || fail "invalid bound emitted stderr"
done
out="$(
  FAKE_TMUX_CAPTURE="$tmp/open.txt" \
  SPRINT_SUPERVISED_PANES="1:0.0" \
  SPRINT_SUPERVISOR_STATE_ROOT="$tmp/invalid-state" \
  SPRINT_STOP_GATE_MAX=abc \
  "$gate" 2> "$tmp/invalid.err"
)"
[ -z "$out" ] || fail "invalid bound fallback did not release"
[ ! -s "$tmp/invalid.err" ] || fail "invalid bound release emitted stderr"

echo "==> empty explicit setting falls back to lockfile targets"
mkdir -p "$tmp/lock-state"
cat > "$tmp/lock-state/scope.lock" <<'JSON'
{"targets":["lock:0.7"]}
JSON
: > "$FAKE_TMUX_LOG"
out="$(
  FAKE_TMUX_CAPTURE="$tmp/open.txt" \
  SPRINT_SUPERVISED_PANES="" \
  SPRINT_SUPERVISOR_SCOPE="scope" \
  SPRINT_SUPERVISOR_STATE_ROOT="$tmp/lock-state" \
  "$gate"
)"
printf '%s' "$out" | jq -e '.decision == "block"' >/dev/null \
  || fail "lockfile fallback did not block"
grep -qx 'lock:0.7' "$FAKE_TMUX_LOG" \
  || fail "lockfile target was not captured"

echo "==> ignore other sessions and stale Claude dialogs"
probe() {
  FAKE_TMUX_CAPTURE="$1" SPRINT_SUPERVISED_PANES="1:0.0" \
    SPRINT_SUPERVISOR_STATE_ROOT="$tmp/role" "$gate"
}
[ -z "$(FAKE_ADDRESS=other:0.0 probe "$tmp/open.txt")" ] || fail "wrong supervisor"
[ -z "$(TMUX_PANE='' probe "$tmp/open.txt")" ] || fail "outside tmux"
printf 'Do you want to proceed?\n❯ 1. Yes\nEsc to cancel\n' > "$tmp/dialog"
[ -n "$(probe "$tmp/dialog")" ] || fail "live Claude prompt"
for line in '❯ Ask about this project' '│ > │' 'esc to interrupt'; do
  { cat "$tmp/dialog"; echo "$line"; seq 7; } > "$tmp/done"
  [ -z "$(probe "$tmp/done")" ] || fail "answered Claude prompt"
done
echo '{"targets":["group"],"manager_pane":"mgr:0.0"}' > "$tmp/lock-state/scope.lock"
: > "$FAKE_TMUX_LOG"
FAKE_TMUX_CAPTURE="$tmp/open.txt" SPRINT_SUPERVISOR_SCOPE=scope \
 SPRINT_SUPERVISOR_STATE_ROOT="$tmp/lock-state" "$gate" >/dev/null
for pane in group:0.1 group:1.3 mgr:0.0; do
  grep -qx "$pane" "$FAKE_TMUX_LOG" || fail "missed $pane"
done
[ -n "$(SPRINT_STOP_GATE_MAX=1 probe "$tmp/dialog")" ] || fail "failed to block"
[ -z "$(SPRINT_STOP_GATE_MAX=1 probe "$tmp/dialog")" ] || fail "release"
[ -z "$(SPRINT_STOP_GATE_MAX=1 probe "$tmp/dialog")" ] || fail "same prompt rearmed"
# Changing elapsed time or approval countdown must not rearm a released prompt.
printf 'gpt-5 high · 42%% left · 5m ago\n' >> "$tmp/dialog"
[ -z "$(SPRINT_STOP_GATE_MAX=1 probe "$tmp/dialog")" ] || fail "status footer change rearmed gate"
printf 'Bash command\n  git diff\nDo you want to proceed?\n❯ 1. Yes\nEsc to cancel\n' > "$tmp/different"
[ -n "$(SPRINT_STOP_GATE_MAX=1 probe "$tmp/different")" ] || fail "new command inherited previous release"
printf 'Do you want to make this edit to demo.md?\n❯ 1. Yes\n' > "$tmp/edit2"
[ -n "$(probe "$tmp/edit2")" ] || fail "missed edit question"
for t in 60 59 58; do
  printf 'Bash command\n  git status\nClaude Code will automatically block this request in %s\nDo you want to proceed?\n❯ 1. Yes\n' "$t" > "$tmp/timed"
  out="$(SPRINT_STOP_GATE_MAX=1 probe "$tmp/timed")"
  if [ "$t" = 60 ]; then
    [ -n "$out" ] || fail "new timed request missed"
  else
    [ -z "$out" ] || fail "countdown rearmed gate"
  fi
done
echo "stop-gate tests passed"

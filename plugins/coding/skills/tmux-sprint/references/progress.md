# Supervise a batch through reconciliation

The manager owns the conversation. The worker pool writes events to local state and refreshes a private STATUS.md. The existing interactive hooks and the six-persona dashboard are separate. Do not start a second dispatcher to obtain updates.

## Active manager

Run these commands from tmux-sprint, in a separate manager terminal from the worker session. Set PLAN to the trusted plan's absolute path. Start the dispatcher as described in [batch mode](batch.md).

```bash
python3 scripts/progress.py show "$PLAN"
python3 scripts/progress.py next "$PLAN" --consumer chat --timeout 60
```

Repeat next while managing the sprint. Exit 3 is an ordinary wait timeout, exit 2 signals stale manager state, and exit 0 with no event after completion means this cursor is caught up. Use show to reconcile. Do not rely on pane counts alone. With a stale manager, inspect the manager process and socket first. Resume the original plan only after confirming the old manager stopped. A machine restart can interrupt a job. Never assume its external actions did not happen.

- At launch, verify workers started and give a link or local report path. Specify how the next update will reach the user.
- The default heartbeat is ten minutes. Set interval in seconds in the trusted plan, typically 600–900. Report marked progress at 25%, 50%, 75% and completion, consolidating adjacent events. Terminal counts include failures, skipped and blocked assignments. Summarize actual decisions, next dependencies and risks. Avoid routine updates during periods with no meaningful change unless a heartbeat was requested.
- Handle permission, quota, blocked, stalled, failed, interrupted, budget and changes events immediately. Identify the affected role and required decision. No automated permission responses. Preserve an interrupted worker's attempt before considering any new brief. Stall is based on lack of output, not proof of a hung process.
- At completion reconcile per-job exit, required outputs, review verdicts, immutable revisions, unresolved dependencies, actual tests and release scope. Send the user a concise final report with links to approved local evidence. A completion event is not approval.

## Background and local notifications

For unattended runs use a separate watcher. If the client offers an approved reminder or event service, confirm it can read the report and reach the chosen destination before promising proactive messages. Without a tested channel be explicit that chat will not update on its own after the turn ends. Never inject keystrokes into an active user composer.

```bash
python3 scripts/progress.py follow "$PLAN" --consumer terminal
# Optional, only with a user-authorized local executable
python3 scripts/progress.py follow "$PLAN" --consumer desktop --notify "$APPROVED_LOCAL_HANDLER"
```

Approvals and change requests both trigger events. Delivery and skips appear in the summary. Each consumer has its own session-bound locked cursor under the private batch directory. A new session replays from the beginning, including when the previous cursor lacks a session ID. A notification handler gets one JSON event on stdin, no shell command string. It receives session, sequence, event, job ID, timestamp and current summary counts and attention IDs. Use non-sensitive IDs. No prompts, terminal captures or credentials belong in notifications. The snapshot is current at read time even when draining an older event. Acknowledge by exiting zero within ten seconds. On failure the watcher exits without advancing that event. Restart the same consumer to retry. Deduplicate by session and sequence in the receiver because a crash can occur after receipt and before cursor storage. An acknowledged handler invocation alone does not prove a human read the message.

To smoke-test a channel, run a disposable offline plan with a fake worker and a test receiver. Confirm at least one receipt, simulate receiver failure, retry, then inspect the final summary. External messaging, background startup registration, changing permissions and provider spending each require their own applicable authorization.

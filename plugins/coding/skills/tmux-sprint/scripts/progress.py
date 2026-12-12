#!/usr/bin/env python3
"""Read a batch manager's durable progress stream. Never inspect terminal text."""

import argparse
from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from batch_state import LIVE, atomic, name, read, require

ATTENTION = {
    "permission",
    "quota",
    "attention",
    "stalled",
    "interrupted",
    "failed",
    "budget",
    "changes",
    "blocked",
}
SIGNALS = ATTENTION | {
    "approved",
    "heartbeat",
    "25%",
    "50%",
    "75%",
    "100%",
    "complete",
    "retry",
}


def checkpoints(state, now, interval, event):
    lanes = state["jobs"].values()
    done = sum(row["status"] not in LIVE for row in lanes)
    last = state.setdefault("heartbeat", now)
    if now - last >= interval and not state["finished"]:
        event("heartbeat")
        state["heartbeat"] = now
    for mark in (25, 50, 75, 100):
        if done * 100 >= len(lanes) * mark and mark > state.get("milestone", 0):
            event(f"{mark}%")
            state["milestone"] = mark
    if state["finished"] and not state.get("reconciled"):
        event("complete")
        state["reconciled"] = True


def summary(state):
    rows = state["jobs"]
    counts = Counter(j["status"] for j in rows.values())
    return {
        "counts": dict(counts),
        "total": len(rows),
        "terminal": sum(n for s, n in counts.items() if s not in LIVE),
        "attention": [
            k
            for k, j in rows.items()
            if j["status"] in ATTENTION or (j["status"] == "running" and j.get("alert"))
        ],
    }


def report(state):
    s = summary(state)
    lines = [
        "# Batch progress",
        time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(state.get("updated", 0))),
        f"{s['terminal']}/{s['total']} terminal · "
        + " · ".join(f"{n} {k}" for k, n in sorted(s["counts"].items())),
        "Review required for " + (", ".join(s["attention"]) or "none flagged"),
        "A delivery or approval here applies only to its assignment. No release is implied.",
        "",
        "| Job | Provider | Attempt | Outcome | Attention |",
        "|---|---|---|---|---|",
    ]
    for k, j in state["jobs"].items():
        lines.append(
            f"| {k} | {j.get('provider', 'unknown')} | {j.get('attempt', 0)} | {j['status']} | {j.get('alert') or ''} |"
        )
    return "\n".join(lines) + "\n"


def render(base, state):
    temp = base / ".report.tmp"
    with temp.open("w") as f:
        f.write(report(state))
    os.replace(temp, base / "STATUS.md")


def drain(base, state, consumer, notify=None, once=False):
    require(name(consumer), "invalid consumer")
    path = base / ("cursor-" + consumer + ".json")
    cursor = read(path) if path.exists() else {}
    pos = cursor["seq"] if cursor.get("session") == state["session"] else 0
    require(0 <= pos <= len(state["events"]), "cursor outside event history")
    delivered = 0
    for ev in state["events"][pos:]:
        if ev["event"] not in SIGNALS:
            continue
        # Only plan IDs and fixed event metadata cross the optional local boundary.
        item = dict(ev, session=state["session"], snapshot=summary(state))
        payload = json.dumps(item, sort_keys=True)
        if notify:
            subprocess.run(
                [notify],
                input=payload + "\n",
                text=True,
                timeout=10,
                check=True,
                stdout=subprocess.DEVNULL,
            )
        else:
            print(payload, flush=True)
        atomic(path, {"session": state["session"], "seq": ev["seq"]})
        delivered += 1
        if once:
            break
    return delivered


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["show", "next", "follow"])
    parser.add_argument("plan", type=Path)
    parser.add_argument("--consumer", default="manager")
    parser.add_argument(
        "--notify",
        type=Path,
        help="explicit trusted local executable, receives one event on stdin",
    )
    parser.add_argument(
        "--timeout", type=int, default=60, help="seconds to wait in next mode"
    )
    args = parser.parse_args()
    plan = args.plan.resolve()
    base = plan.parent / (plan.name + ".batch")
    require(name(args.consumer) and args.timeout > 0, "invalid consumer or timeout")
    require(
        base.is_dir()
        and not base.is_symlink()
        and base.stat().st_uid == os.getuid()
        and not base.stat().st_mode & 0o077,
        "expected a private batch directory",
    )
    path = base / "state.json"
    if args.action == "show":
        print(report(read(path)), end="")
        return 0
    if args.notify:
        require(
            args.notify.is_absolute()
            and args.notify.is_file()
            and os.access(args.notify, os.X_OK),
            "supply an absolute executable path",
        )
    started = time.monotonic()
    with (base / ("cursor-" + args.consumer + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        while True:
            state = read(path)
            n = drain(base, state, args.consumer, args.notify, args.action == "next")
            if n and args.action == "next":
                return 0
            if state.get("finished"):
                return 0
            if time.time() - state.get("updated", path.stat().st_mtime) > 60:
                print(
                    "Manager status is stale. Check the session before resuming.",
                    file=sys.stderr,
                )
                return 2
            if args.action == "next" and time.monotonic() - started >= args.timeout:
                return 3
            time.sleep(1)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error) or type(error).__name__)

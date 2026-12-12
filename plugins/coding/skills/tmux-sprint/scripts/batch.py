#!/usr/bin/env python3
"""Local, non-interactive tmux worker pool. A plan is trusted executable input."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}")
GOOD = {"delivered", "approved"}
LIVE = {"queued", "running"}
VERDICTS = {"APPROVE": "approved", "CHANGES": "changes", "BLOCKED": "blocked"}


def require(value, why):
    if not value:
        raise ValueError(why)


def atomic(path, data):
    tmp = path.with_name("." + secrets.token_hex(12))
    with tmp.open("x") as out:
        json.dump(data, out, indent=2)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp, path)


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def positive(x):
    return type(x) is int and x > 0


def name(x):
    return isinstance(x, str) and ID.fullmatch(x)


def inside(root, raw):
    require(
        isinstance(raw, str) and raw and not Path(raw).is_absolute(),
        "relative path required",
    )
    path = (root / raw).resolve(strict=True)
    require(
        path.is_relative_to(root)
        and not any(x.lower().startswith("wrfcoin") for x in path.parts),
        "outside allowed workspace",
    )
    return path


def validate(plan, *, resume=False):
    cfg = read(plan)
    require(
        set(cfg) <= {"workers", "providers", "jobs", "stagger", "stall"},
        "unknown plan key",
    )
    require(positive(cfg["workers"]), "invalid worker cap")
    for key in ("stall",):
        require(positive(cfg.get(key, 1)), key)
    require(
        type(cfg.get("stagger", 10)) is int and cfg.get("stagger", 10) >= 0,
        "invalid stagger",
    )
    for key, p in cfg["providers"].items():
        require(
            name(key)
            and set(p) == {"limit", "starts", "argv"}
            and positive(p["limit"])
            and positive(p["starts"]),
            "invalid provider",
        )
        require(
            isinstance(p["argv"], list)
            and p["argv"]
            and all(isinstance(x, str) and x for x in p["argv"]),
            "argv must be a list of strings",
        )
    seen = set()
    pins = {}
    jobs = cfg["jobs"]
    require(isinstance(jobs, list) and jobs, "empty job list")
    for j in jobs:
        k = j["id"]
        require(
            set(j)
            <= {
                "id",
                "provider",
                "cwd",
                "brief",
                "outputs",
                "needs",
                "after",
                "on_changes",
                "review",
                "retry75",
                "head",
            },
            "unknown job field",
        )
        require(
            name(k) and k not in seen and j["provider"] in cfg["providers"],
            "bad job ID or provider",
        )
        for key in ("needs", "after"):
            require(
                isinstance(j.get(key, []), list) and set(j.get(key, [])) <= seen,
                "dependencies must precede job",
            )
        if "on_changes" in j:
            require(
                j["on_changes"] not in j.get("needs", []),
                "contradictory repair dependencies",
            )
            require(
                any(
                    x["id"] == j["on_changes"] and x["id"] in seen and x.get("review")
                    for x in jobs
                ),
                "repair needs an earlier reviewer",
            )
        require(
            type(j.get("review", False)) is bool
            and type(j.get("retry75", 0)) is int
            and 0 <= j.get("retry75", 0) <= 3,
            "invalid retry/review",
        )
        require(
            isinstance(j["outputs"], list)
            and j["outputs"]
            and all(
                name(x)
                and x
                not in {"receipt", "started", "log", "exit", "alert", "inputs.json"}
                for x in j["outputs"]
            ),
            "invalid outputs",
        )
        cwd = inside(plan.parent, j["cwd"])
        brief = inside(plan.parent, j["brief"])
        require(cwd.is_dir() and brief.is_file(), "invalid worktree or brief")
        if "head" in j:
            require(re.fullmatch("[0-9a-f]{40}", j["head"]), "pin a full SHA")
        if not resume:
            check_cwd(j, cwd)
        pins[k] = [
            str(cwd),
            cwd.stat().st_dev,
            cwd.stat().st_ino,
            str(brief),
            digest(brief),
        ]
        seen.add(k)
    return cfg, pins


def check_cwd(j, cwd):
    if "head" in j:

        def git(*args):
            return subprocess.check_output(["git", "-C", cwd, *args], text=True).strip()

        require(
            Path(git("rev-parse", "--show-toplevel")).resolve() == cwd
            and git("rev-parse", "HEAD") == j["head"],
            "worktree HEAD mismatch",
        )


def socket_path():
    # Use the caller's actual tmux server, including a custom -L or -S.
    inherited = os.environ.get("TMUX", "").rsplit(",", 2)
    if len(inherited) == 3 and inherited[0]:
        return str(Path(inherited[0]).absolute())
    directory = (
        Path(os.environ.get("TMUX_TMPDIR") or "/tmp").resolve() / f"tmux-{os.getuid()}"
    )
    directory.mkdir(mode=0o700, exist_ok=True)
    require(
        not directory.is_symlink()
        and directory.stat().st_uid == os.getuid()
        and not directory.stat().st_mode & 0o077,
        "unsafe tmux socket directory",
    )
    return str(directory / "default")


def tm(socket, *args):
    return subprocess.run(["tmux", "-S", socket, *args], capture_output=True, text=True)


def worker(base, key, token):
    # The launcher passes only opaque IDs and paths to tmux, never a shell prompt.
    state = read(base / "state.json")
    lane = state["jobs"][key]
    require(lane["token"] == token and lane["status"] == "running", "stale worker")
    run = base / token
    pane = os.environ["TMUX_PANE"]
    tm(
        state["socket"], "set-option", "-w", "-t", pane, "remain-on-exit", "on"
    ).check_returncode()
    tm(
        state["socket"], "set-option", "-p", "-t", pane, "@batch_id", token
    ).check_returncode()
    # Exclusive creation prevents a repeated launch from executing the same attempt.
    with (run / "started").open("x") as f:
        f.write(pane)
    result = {"token": token, "code": 1}
    try:
        plan = Path(state["plan"])
        require(digest(plan) == state["sha"], "plan changed")
        cfg = read(plan)
        j = next(j for j in cfg["jobs"] if j["id"] == key)
        cwd = inside(plan.parent, j["cwd"])
        brief = inside(plan.parent, j["brief"])
        os.chdir(cwd)
        require(
            [str(cwd), cwd.stat().st_dev, cwd.stat().st_ino, str(brief), digest(brief)]
            == state["pins"][key]
            and Path.cwd() == cwd,
            "workspace or brief changed",
        )
        check_cwd(j, cwd)
        parents = j.get("needs", []) + j.get("after", [])
        if j.get("on_changes"):
            parents.append(j["on_changes"])
        inputs = {}
        for parent in parents:
            parent_state = state["jobs"][parent]
            info = {"status": parent_state["status"]}
            if "outputs" in parent_state:
                previous = base / parent_state["token"]
                require(
                    artifacts(previous, parent_state["outputs"])
                    == parent_state["outputs"],
                    "upstream artifact changed",
                )
                info.update(path=str(previous), outputs=parent_state["outputs"])
            inputs[parent] = info
        atomic(run / "inputs.json", inputs)
        sub = {"brief": str(brief), "out": str(run), "id": key, "cwd": str(cwd)}
        argv = [
            re.sub(r"\{(brief|out|id|cwd)\}", lambda m: sub[m[1]], v)
            for v in cfg["providers"][j["provider"]]["argv"]
        ]
        with (run / "log").open("xb") as stream:
            proc = subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            for chunk in iter(lambda: proc.stdout.read1(16384), b""):
                stream.write(chunk)
                stream.flush()
                sys.stdout.buffer.write(chunk)
                sys.stdout.buffer.flush()
            result["code"] = proc.wait()
        if result["code"] == 0:
            files = j["outputs"] + (["VERDICT"] if j.get("review") else [])
            result["outputs"] = artifacts(run, files)
            result["decision"] = decision(run, j)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        result.update(code=1, error=type(exc).__name__)
    atomic(run / "receipt", result)
    ok = result.get("decision") in GOOD
    if ok:
        # No kill-pane, and only this worker's window. Keep failures for diagnosis.
        tm(state["socket"], "set-option", "-w", "-t", pane, "remain-on-exit", "off")
    return 0 if ok else 1


def artifacts(run, files):
    require(not run.is_symlink() and run.is_dir(), "missing attempt")
    manifest = {}
    for f in files:
        path = run / f
        require(
            path.is_file()
            and not path.is_symlink()
            and path.stat().st_size
            and path.stat().st_nlink == 1,
            "missing, linked or empty " + f,
        )
        manifest[f] = digest(path)
    return manifest


def decision(run, j):
    if not j.get("review"):
        return "delivered"
    match = re.match(r"(APPROVE|CHANGES|BLOCKED)\s", (run / "VERDICT").read_text())
    require(match, "invalid verdict")
    return VERDICTS[match[1]]


def eligible(j, lanes):
    deps = j.get("needs", []) + j.get("after", [])
    trigger = j.get("on_changes")
    if trigger:
        deps = deps + [trigger]
    if any(lanes[x]["status"] in LIVE for x in deps):
        return "wait"
    if trigger and lanes[trigger]["status"] != "changes":
        return "skipped"
    if any(lanes[x]["status"] not in GOOD for x in j.get("needs", [])):
        return "blocked"
    return "ready"


def tick(base, cfg, state, now):
    jobs = state["jobs"]

    def save():
        atomic(base / "state.json", state)

    def event(kind, k=None):
        state["events"].append(
            {"seq": len(state["events"]) + 1, "time": now, "event": kind, "job": k}
        )
        print(json.dumps(state["events"][-1]), flush=True)

    def finish(key, status):
        jobs[key]["status"] = status
        event(status, key)

    session = state["session"]
    active = tm(state["socket"], "list-panes", "-a", "-F", "#{@batch_id} #{pane_dead}")
    live = {
        x.split()[0]
        for x in active.stdout.splitlines()
        if x.endswith(" 0") and len(x.split()) == 2
    }
    for j in cfg["jobs"]:
        k = j["id"]
        lane = jobs[k]
        if "outputs" in lane and lane["status"] in GOOD | {"changes"}:
            try:
                require(
                    artifacts(base / lane["token"], lane["outputs"]) == lane["outputs"],
                    "artifact drift",
                )
            except (OSError, ValueError):
                finish(k, "failed")
        if lane["status"] != "running":
            continue
        run = base / lane["token"]
        alert = run / "alert"
        reason = None
        if alert.is_file() and not alert.is_symlink():
            reason = alert.read_text(errors="replace")[:32].strip()
            if reason not in ("quota", "permission", "blocked"):
                reason = "attention"
            if reason != lane.get("alert"):
                event(reason, k)
            lane["alert"] = reason
            if reason == "quota":
                state.setdefault("exhausted", {})[lane["provider"]] = True
        if (run / "receipt").is_symlink():
            finish(k, "failed")
            continue
        if (run / "receipt").is_file():
            try:
                rec = read(run / "receipt")
                require(
                    isinstance(rec, dict)
                    and type(rec.get("code")) is int
                    and "token" in rec,
                    "invalid receipt",
                )
            except (ValueError, OSError):
                finish(k, "failed")
                continue
            if rec["token"] != lane["token"]:
                finish(k, "failed")
            elif reason in ("quota", "permission", "blocked"):
                finish(k, "blocked")
            elif rec["code"] == 75 and lane["attempt"] <= j.get("retry75", 0):
                lane["retry_at"] = now + 30 * lane["attempt"]
                finish(k, "queued")
            elif rec["code"]:
                finish(k, "failed")
            else:
                try:
                    files = j["outputs"] + (["VERDICT"] if j.get("review") else [])
                    require(
                        rec["outputs"] == artifacts(run, files)
                        and rec["decision"] == decision(run, j),
                        "receipt mismatch",
                    )
                    lane["outputs"] = rec["outputs"]
                    finish(k, rec["decision"])
                except (OSError, KeyError, ValueError, IndexError):
                    finish(k, "failed")
        elif active.returncode:
            save()  # retain receipts already reconciled during this tick
            raise ValueError(
                "tmux server unreachable; running reservations remain held"
            )
        elif lane["token"] not in live and now - lane["start"] > 30:
            finish(k, "interrupted")
        else:
            age = now - max(
                lane["start"],
                (run / "log").stat().st_mtime if (run / "log").exists() else 0,
            )
            if not reason and age > cfg.get("stall", 1800):
                reason = "stalled"
            if reason and lane.get("alert") != reason:
                event(reason, k)
            lane["alert"] = reason
    for j in cfg["jobs"]:
        k = j["id"]
        lane = jobs[k]
        if lane["status"] != "queued" or now < lane.get("retry_at", 0):
            continue
        status = eligible(j, jobs)
        if status == "wait":
            continue
        if status != "ready":
            finish(k, status)
            continue
        provider = j["provider"]
        if state.get("exhausted", {}).get(provider):
            finish(k, "budget")
            continue
        running = [entry for entry in jobs.values() if entry["status"] == "running"]
        cap = cfg["providers"][provider]
        if (
            sum(
                entry["attempt"]
                for entry in jobs.values()
                if entry["provider"] == provider
            )
            >= cap["starts"]
        ):
            finish(k, "budget")
            continue
        if len(running) >= cfg["workers"] or now < state.get("next", 0):
            continue
        if sum(entry["provider"] == provider for entry in running) >= cap["limit"]:
            continue
        cwd = Path(state["pins"][k][0])
        if any(
            Path(state["pins"][x][0]) == cwd and y["status"] == "running"
            for x, y in jobs.items()
        ):
            continue
        try:
            check_cwd(j, cwd)
        except (OSError, ValueError, subprocess.SubprocessError):
            # A prerequisite may have advanced a shared worktree after
            # preflight. Preserve earlier receipts and the provider budget.
            lane["reason"] = "worktree_unavailable_or_changed"
            finish(k, "failed")
            continue
        token = f"{k}-{lane['attempt'] + 1}-{secrets.token_hex(6)}"
        (base / token).mkdir()
        lane.update(
            status="running",
            attempt=lane["attempt"] + 1,
            token=token,
            start=now,
            alert=None,
        )
        event("start", k)
        state["next"] = now + cfg.get("stagger", 10)
        save()  # write-ahead record before any process starts
        args = (
            ["new-window", "-d", "-t", session + ":"]
            if tm(state["socket"], "has-session", "-t", "=" + session).returncode == 0
            else ["new-session", "-d", "-s", session]
        )
        launch = tm(
            state["socket"],
            *args,
            "-n",
            k,
            "-c",
            "/",
            sys.executable,
            str(HERE),
            "_worker",
            str(base),
            k,
            token,
        )
        if launch.returncode:
            print(launch.stderr, file=sys.stderr)
            finish(k, "failed")
    state["updated"] = now
    state["finished"] = not any(entry["status"] in LIVE for entry in jobs.values())
    save()
    return state["finished"]


def main():
    os.umask(0o077)
    if sys.argv[1:2] == ["_worker"]:
        return worker(Path(sys.argv[2]), *sys.argv[3:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "run", "resume", "status"])
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    plan = args.plan.resolve(strict=True)
    base = plan.parent / (plan.name + ".batch")
    path = base / "state.json"
    if args.action == "status":
        print(json.dumps(read(path), indent=2))
        return 0
    cfg, pins = validate(plan, resume=args.action == "resume")
    if args.action == "check":
        print(f"Valid plan with {len(pins)} jobs and {cfg['workers']} slots")
        return 0
    base.mkdir(exist_ok=True, mode=0o700)
    require(
        not base.is_symlink()
        and base.stat().st_uid == os.getuid()
        and not base.stat().st_mode & 0o077,
        "use a private local state directory",
    )
    with (base / "manager.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "run":
            require(not path.exists(), "existing state: use resume")
            state = {
                "socket": socket_path(),
                "session": "batch-" + secrets.token_hex(6),
                "plan": str(plan),
                "sha": digest(plan),
                "pins": pins,
                "events": [],
                "jobs": {
                    j["id"]: {
                        "status": "queued",
                        "provider": j["provider"],
                        "attempt": 0,
                    }
                    for j in cfg["jobs"]
                },
            }
            atomic(path, state)
        else:
            state = read(path)
            require(state.get("socket"), "unbound legacy state; reconcile manually")
            require(
                state["plan"] == str(plan)
                and state["sha"] == digest(plan)
                and state["pins"] == pins,
                "plan, workspace or brief changed",
            )
        print("Worker session:", state["session"], flush=True)
        while not tick(base, cfg, state, time.time()):
            time.sleep(2)
        return int(
            any(
                entry["status"] not in GOOD | {"skipped"}
                for entry in state["jobs"].values()
            )
        )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
        sys.exit(str(e) or type(e).__name__)

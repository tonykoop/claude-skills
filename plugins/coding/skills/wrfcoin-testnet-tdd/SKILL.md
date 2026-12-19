---
name: wrfcoin-testnet-tdd
metadata:
  version: "1.0.0"
  last-updated: "2026-12-18"
description: >-
  Reproduce and fix WRFCoin testnet regressions in isolated active checkouts. Use for red-first tests, API or P2P behavior and release contract coverage. For current lag use wrfcoin-sync-diagnosis. For operator actions use wrfcoin-release-support.
---

# Test a WRFCoin regression

Identify the named contract, chain, owning repo, base and exact revision. Confirm the origin points to the active project. Older workspace clones ending in `-archive` are history. Read the scoped brief and preserve it. Keep test output private until the user asks for publication.

1. State the observed failure and write a test that fails on the original code for that reason. A setup error, missing fixture or empty filter does not reproduce a bug. Keep a baseline count and a negative control.
2. Trace both ends of the actual interface. Check the registered method, path, role, envelope, error status and caller. For a command, compare its flag parser with the caller. Use the launch-contract review for cross-repo work.
3. Use a fresh worktree and a disposable data directory. Use CT102 for heavy Core4 jobs in a unique build directory with a separate target, the pinned toolchain and the checked-in lockfile. Check disk on the build volume. Never point tests at producer ports, data, wallets or keys. Never run a legacy stack relaunch or port cleanup as a test prerequisite.
4. For backend tests set both `DATABASE_URL=postgres://127.0.0.1:1/x` and `REDIS_URL=redis://127.0.0.1:1` for the command. Use isolated fixtures if the test needs a real service. Keep CT103 for the explicitly assigned Desktop work.
5. Make the focused fix. Rerun the red test, adjacent failures and the affected suite. Confirm actual executed counts and check that shared files or live state were untouched.

## Core4 examples

From a verified Core4 checkout on the build host, select commands for the affected boundary.

```bash
cargo test --locked -p wrfcoin-p2p --lib
cargo test --locked -p wrfcoin-native-chain --bin launch_api --features full-mining,p2p,hsm -- status_page
```

For synchronization, cover zero peers with queued work, stale peer heights, a sleep gap, simultaneous timeouts, slow and partial batches, a seed returning, refusal deadlines and validation halts. Verify no skipped or duplicated heights. Check the common hash and state root after progress and after a clean restart. A synthetic clock models a pause. Mark hardware sleep testing outstanding until observed.

Report exact base/head, failing and passing evidence, count and scope, ignored or unrun checks, and the remaining decision. A successful compile, transaction submission, chain inclusion and live deployment answer different questions.

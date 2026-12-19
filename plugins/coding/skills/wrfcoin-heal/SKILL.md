---
name: wrfcoin-heal
metadata:
  version: "1.1.0"
  last-updated: "2026-12-18"
description: >-
  Repair a scoped WRFCoin build, test or runtime regression in Rust, TypeScript, Flutter or Solidity. Use for implementation and verification. Use sync diagnosis for read-only incidents.
---

# Repair a WRFCoin regression

Confirm the current issue, permitted files, active origin, base and head. Use a dedicated worktree from the active repository. Reject archived remotes. Preserve private plans, user changes and existing tests.

1. Reproduce the reported fault first. Capture the exact failing assertion, or the compiler diagnostic for a build failure. Check for baseline failures at the same toolchain and feature set.
2. Identify the smallest relevant layer. Check storage available on the actual target volume, role and project rules. Use a separate build path on CT102 for heavy Core4 builds. CT103 is for assigned Desktop work. Never build on a live producer. Never use a shared target or a temporary filesystem for heavy Rust builds. Distinguish the build floor, workstation warning and backup requirements.
3. Fix one logical problem. Check affected callers and negative cases. Rerun the original failing test followed by adjacent suites. Verify executed counts and include skipped or ignored cases. An empty filter, a mock-only pass or a successful compile is insufficient evidence of runtime behavior.
4. Record exact source, command, test scope and result. Report a pre-existing failure separately. Keep any public PR action, review verdict, live rollout, signing and device upgrade within the user's explicit scope.

## Examples

- Core4 on the assigned host uses its pinned Rust toolchain and lockfile. Use `cargo test --locked -p wrfcoin-p2p --lib` for P2P. For focused filters use the repository's nonvacuous wrapper if available. Confirm the expected test name ran.
- Backend unit tests require isolated fixtures or command-local overrides such as `DATABASE_URL=postgres://127.0.0.1:1/x REDIS_URL=redis://127.0.0.1:1 npx jest --no-coverage --runInBand <test-file>`. Unset values can reach live services.
- Use the project's package manager and pinned versions for type checks and targeted tests. For mobile verify the target, signer, application data and golden vectors through wrfcoin-mobile-dev.

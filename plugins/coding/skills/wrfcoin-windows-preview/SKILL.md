---
name: wrfcoin-windows-preview
metadata:
  version: "1.0.0"
  last-updated: "2026-12-18"
description: >-
  Prepare, verify or publish a WRFCoin Windows node preview. Covers launcher, attester, installer, merged-commit provenance and in-place updates. The separate Desktop app has its own release process.
---

# Windows node preview

Work from the active Core4 repository and the specific preview brief. Confirm the target chain and current release. Keep the Windows node package separate from Desktop, mobile and producer deployment.

1. Check VERSION, native-chain package version, lockfile, Windows config pins, operator guide and installer identity. Check launcher, node, CLI, attester and dashboard paths against the current Windows workflow. Run the Windows packaging tests with real PowerShell availability recorded, dashboard tests and targeted Rust tests. Capture synthetic phone and desktop screenshots for UI changes.
2. For a PR, verify exact head, base, signer job, installer smoke steps and hashes. Hold at the requested boundary. A PR artifact does not authorize a release.
3. For an authorized release use the exact merge commit's successful push or verified dispatch build. Compare the tree with the reviewed head, recheck CI including post-merge admission, version, architecture and run identity. If a run fails, inspect the failing step. Avoid parallel dispatches and blind retries.
4. Check the artifact digest, setup filename and embedded version, installer SHA-256 against SHA256SUMS and the build log, and the required malware scan. Hold on a detection or ambiguous scan for the owner's decision. Do not run an unsigned installer on the operator's machine to test it. Use the owner's release procedure and respect any interactive gates.
5. When authorized, publish the prerelease at that commit. Verify the tag and download the public assets again for hash comparison. Update a website manifest only within its authorized scope. Change just the Windows fields and checksum, preserve other source pins and confirm deployment separately.

## Laptop handoff

Use the same non-elevated Windows account and the existing install directory. Download a version-pinned installer to a unique local path, check the expected SHA-256 before stopping anything, use the installed launcher for graceful shutdown and verify exit. Preserve the existing data directory, peer identity, attester and server keys, configuration and auto-start preferences. Never uninstall, reset, rotate keys, upload backups or print key material. If a backup is needed, keep it offline on owner-controlled encrypted storage with restricted permissions.

Check version, chain ID, retained height, peer count and progress after relaunch. Verify the attester process and fresh inclusion separately. A CI install is not a physical-device upgrade. Sleep suspends desktop applications. Offer optional AC-only lid and display guidance without changing the user's power plan.

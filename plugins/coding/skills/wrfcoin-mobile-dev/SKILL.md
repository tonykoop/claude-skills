---
name: wrfcoin-mobile-dev
metadata:
  version: "2.1.0"
  last-updated: "2026-12-18"
description: >-
  Working guide for the WRFCoin phone app (Flutter/Dart, public repo
  wrfcoin/mobile, chain 888 testnet). Use when creating, changing, testing,
  building or installing the app: wallets and the multi-wallet vault, send and
  receive, phone-as-a-station collect key, advisory governance vote/propose
  signing, the node ladder screen, API and chain --dart-define flags, profile
  or release APK builds, the flutter test file-list workaround, and wireless
  adb installs on the owner's phone.
---

# WRFCoin mobile app

The app is a Flutter client for the chain 888 public testnet: wallets, sends, a
phone weather station, advisory governance and read-only network views. Keys
stay on the phone; the app signs and the backend relays. There is **no Rust FFI**
and nothing in it comes from the frozen `blockchain-core` repo. Signing is pure
Dart (`cryptography`, `pointycastle`), pinned byte-for-byte to core4 / backend
golden vectors.

## Where to work

- Code: a worktree off `/home/tony/wrfcoin-public/mobile` (origin `wrfcoin/mobile`),
  branched from `origin/main`. `/home/tony/wrfcoin/mobile` is the read-only archive
  clone: never branch or open PRs there.
- Before `gh pr create`: print `pwd` and `git remote get-url origin`; it must be
  `wrfcoin/mobile`.
- Read the version in pubspec.yaml, the signed channel manifest and the target's installed package. Verify package name, signing certificate, installed build, intended network and device before release or install. Require a higher build number for an upgrade.

- Old issue and PR numbers in comments (`mobile#…`, `backend#…`, `core4#…`) point
  at the private `*-archive` repos, not the public ones.

## Module map

Full list with file names: [references/architecture.md](references/architecture.md).

- `lib/services/crypto/`: all key handling and signing.
  - `key_manager.dart`, `wallet_secure_storage.dart`, `wallet_setup_service.dart`:
    the biometric-gated ed25519 wallet seed (Keystore/Keychain).
  - `wallet_vault.dart`: multi-wallet store, dark-launched behind
    `FeatureFlags.enableMultiWallet` (default off). The station wallet is bound to
    the station and cannot be removed (owner ruling 2026-10-28).
  - `collect_key_store.dart`: a second, unprompted ed25519 "collect key" that only
    signs commit authorizations for this phone's own station (background worker).
  - `station_signing.dart`: station registration and owner-action preimages.
  - `signed_transfer.dart`, `transfer_signing_domain.dart`,
    `transparent_transfer_authorization.dart`: sends.
  - `ed25519_wallet_login.dart`: checks the backend's login challenge (origin, chain,
    network, expiry) before signing it.
  - `advisory_action_signing.dart`: advisory governance (vote and propose) for chain
    888, byte-identical to core4 `advisory_action_message` and the website's
    `advisoryActionMessage`; vectors in
    `test/services/crypto/advisory_governance_vectors.json`. Proposals cost a 1 WRF
    deposit; the relay builds the transaction with fee 0.
  - `governance_vote_signing.dart`: the older v1 vote bytes
    (`governance-vote-v1|id|approve`), version via
    `WRFCOIN_GOVERNANCE_SIGNING_VERSION`.
  - `foreground_after_unlock.dart`: waits briefly after the device unlock for the
    app to be `resumed` again, so signing happens only on screen.
- `lib/features/wallet/`: create/import, recovery phrase, send/receive, address book,
  send allowlist, passkey wallet (a web page creates and signs for it), emergency
  wipe, balance card, rewards.
- `lib/features/governance/`: proposal list/detail, vote screen, advisory propose
  screen and vote panel, treasury card.
- `lib/features/network_nodes/`: the ladder view (`/wallet/nodes`), read-only from
  `GET /api/network/nodes`: producers, bonded nodes, attesters.
- `lib/features/collector/` + `lib/services/background/`: phone-as-a-station
  sensors, Workmanager sync and collection service.
- Other features: weather, explorer (`/wallet/chain`), faucet, onboarding/welcome,
  gamification, challenges, duels, competitions, forecast_check, sky_view,
  calibration, field_diagnostics, notifications, settings. Several are dark-launched
  in `lib/core/feature_flags/feature_flags.dart`.
- YubiKey: the phone app has no YubiKey code yet. YubiKey-required wallets are a
  ladder/web topic; don't claim phone support.
- State is Riverpod 3 (`flutter_riverpod`), routing is `go_router`
  (`lib/core/routing/app_router.dart`), HTTP is `dio` with CA-root TLS pinning in
  release builds.

## Build flags (`--dart-define`)

| Define | Public testnet value | Notes |
|---|---|---|
| `API_BASE_URL` | `https://wrfcoin.com/api` | Debug default is `http://localhost:4001/api`; release refuses placeholders and empty values. |
| `WRFCOIN_WALLET_AUTH_ORIGIN` | **leave unset** | The app derives `https://wrfcoin.com` from the API URL, which is what the live login challenge names. An old tailnet origin breaks every login. Re-check the live challenge's `URI:` line before each build. |
| `WRFCOIN_CHAIN_ID` | `888` | Required for profile and release builds (compile fails without it). |
| `WRFCOIN_NETWORK_ID` | `testnet` (default) | |
| `TLS_PIN_SET` | `cloudflare-universal-v1` | Release builds only. |
| `WRFCOIN_WALLET_SEND` | `on` / `off` | Profile tester builds hide Send unless `on`. |

## Test

Checks from CONTRIBUTING: `flutter analyze --no-pub`, tests, `flutter build apk --debug`.

Previously, two local socket tests hung. Check the current checkout and run each separately with a timeout and isolated dependencies. A timed-out test remains unverified. Confirm actual coverage on the same CI revision before crediting it.

```bash
timeout 180 flutter test --no-pub test/integration/testnet_smoke_probe_test.dart
timeout 180 flutter test --no-pub test/services/api/certificate_pinning_test.dart
```

Run the full suite when possible. If blocked, list exact excluded cases and run the remainder by explicit filename. Confirm nonzero test counts. Never direct a test at a live endpoint without approval.

## Build an APK

- Builds run in GitHub CI (`ci.yml` builds a debug APK; `mobile-release.yml` is the
  signed store pipeline), or on a designated build host such as CT102. **Never build on a host
  that runs a live chain node** (Mango, the N5/CT101 producer).
- Tester APK (debug-signed, profile mode):
  `WRFCOIN_CHAIN_ID=888 scripts/build_profile_apk.sh https://wrfcoin.com/api`.
  It refuses a different signer or a debuggable APK. Tester APKs never upgrade the
  public one.
- The public `/downloads` APK is a release build made with the owner's release
  script and release key. Don't build or publish that one without the lead.
- Run `flutter clean` before a build that changes defines.

## Upgrade an authorized device

Treat compilation, signing, an install, a live transaction and publication as separate steps. Obtain the applicable owner authorization and check that the intended device is selected. Pair interactively. Never put a pairing code, signing credential or recovery material in a command argument, chat or logs.

Compare the candidate package ID, version code, network, signature and certificate with the installation on that device. Stop on conflict. Never uninstall, clear storage or downgrade to force a match. Preserve all wallet data. Use a unique remote staging filename when needed, verify the transferred digest, install with `adb -s "$SERIAL" install -r "$APK"` for a compatible local APK, and remove only the temporary file created for this operation. Verify the package and launch again after the upgrade.

Record device acceptance, API receipt, transaction inclusion and public download separately. A successful upload alone does not prove on-chain inclusion.

## Rules

- Never log, print or screenshot a recovery phrase, seed, private key or full
  address; the code masks addresses and redacts telemetry
  (`services/observability/telemetry_redactor.dart`).
- Signing code changes need matching golden vectors from core4/backend/frontend;
  never "fix" a vector to make a test pass.
- UI changes include a screenshot at phone and desktop width in the PR.
- Merge only if requested, after rechecking CI at the authorized head.

---
name: wrfcoin-launch-contract-review
metadata:
  version: "1.0.0"
  last-updated: "2026-12-18"
description: >-
  Review WRFCoin interface drift across Core4, backend, clients and infrastructure. Trace an HTTP, WebSocket, launch or readiness contract from provider to consumer, read-only by default.
---

# Review a WRFCoin boundary

Pin the provider and consumer revisions, the deployed revision if known and the exact claim under review. Inspect the actual handler and caller. Include any proxy or serializer. For scripts read option parsing and effects before proposing execution.

| Contract | Evidence to compare |
|---|---|
| HTTP | Route registration, method, role, request shape, units, response wrapper, errors and stale fields |
| Events | Producer, topic, identity, order, reconnect, missed events and consumer state |
| Readiness | Startup dependency, role, timeouts, chain ID, local tip, peer lag, restart and clean shutdown |
| Release | Exact build, manifest pin, downloadable bytes, active service version and independent observation |

Use synthetic fixtures first, including malformed and unavailable dependencies. Keep backend databases isolated. Use approved read-only live evidence only when the question requires it. No service relaunch, transaction, credential export or public finding follows from a review request.

Record the first incompatible step with source paths and lines, expected and observed behavior, a reproducer, owner, and remaining evidence. Label fixture coverage, live behavior and end-to-end confirmation separately. If a repair is requested, hand off the narrow failing test to the implementation lane.

---
name: launch-audit
metadata:
  version: "2.0.0"
  last-updated: "2026-12-18"
description: >-
  Perform a private, read-only WRFCoin launch readiness audit. Compare requirements, source, CI, replay, runtime, custody and owner evidence. Use for an explicit launch audit, separate from shipping or filing public issues.
---

# WRFCoin launch audit

Pin the network, release candidate, selected brief, launch criteria and evidence cutoff. Record exact revisions and the current deployed versions separately. Use the active repositories and read the current private decisions. Keep findings private. Do not create labels, file issues, edit source, send messages, sign, schedule, or touch live services as a consequence of this audit.

## Evidence checklist

| Area | Evidence |
|---|---|
| Security and custody | Authorization boundaries, redaction, trust assumptions, owner and witness records. No key material. |
| Infrastructure | Deployment inputs, active images, overlay count, data mounts, backups, rollback safety, disk, alerts and failure domains |
| API and clients | Registered routes, role checks, real request and response shapes, stale information, upgraded clients and independent joins |
| Consensus | Exact source, compatible activation schedule, fresh common heights, block hashes, state roots and finality evidence |
| Operations | Producer participation, per-peer silence, attester inclusion, receiver checks, incident gaps and recovery |
| Tests | Actual run counts, relevant features and architectures, negatives, independent reproduction and untested cases |

Use [contract review](../wrfcoin-launch-contract-review/SKILL.md) for a boundary and [release support](../wrfcoin-release-support/SKILL.md) for interpreting kit receipts. Keep the audit read-only. Parallel work needs an applicable explicit instruction. Never assign unrequested work or use persona grids.

Report each criterion with evidence time, revision, source path or receipt, verdict, consequence, owner and smallest next check. Distinguish missing evidence from failure and implementation from deployment. Identify any changes that invalidate earlier results. Preserve dissent and unresolved owner decisions. A green testnet result alone cannot establish mainnet readiness. Keep remediation separate.

---
name: wrfcoin-sync-diagnosis
metadata:
  version: "1.0.0"
  last-updated: "2026-12-18"
description: >-
  Read-only diagnosis of WRFCoin node lag, idle downloads, zero peers, sleep recovery and missing attestations. Use for a running laptop, Desktop client or producer. Keep restarts and configuration changes separate.
---

# Diagnose WRFCoin synchronization

Begin with the network, expected chain, binary version, role and UTC window. Distinguish a Windows node, the separate Desktop app and a producer. Check existing logs and receipts first. Avoid extra probes during a supervised replay comparison. Never print raw logs, environment values, tokens, IPs, peer IDs or keys.

## Read the affected node

Use its configured local API port. On the Windows testnet node 8556 is the default. Loopback on another machine reaches that machine. When remote access is unavailable, ask for this allowlisted output from the affected computer.

```powershell
$base = 'http://127.0.0.1:8556'
Invoke-RestMethod "$base/network/info" -TimeoutSec 10 | Select-Object chain_id,node_version,node_build
1..2 | ForEach-Object {
  if ($_ -eq 2) { Start-Sleep -Seconds 90 }
  [DateTime]::UtcNow.ToString('o')
  Invoke-RestMethod "$base/node/sync/status" -TimeoutSec 10 | Select-Object chain_height,block_age_secs,sync_status,peer_count
  Invoke-RestMethod "$base/network/stats" -TimeoutSec 10 | Select-Object connected_peers,sync_state,sync_local_height,sync_target_height,sync_pending_ranges,sync_in_flight_ranges,sync_transport_failures,sync_responses_received,sync_connection_refresh_attempts,outgoing_dial_failures,bootstrap_retry_after_secs,sync_stale_advertisements
}
Get-Process launch_api,oracle_attester -ErrorAction SilentlyContinue | Select-Object ProcessName,StartTime
```

New fields may be absent on older builds. Report HTTP status or timeout without headers. Prefer several block intervals if the sample is inconclusive.

| Observation | Next check |
|---|---|
| Connected, then closed before block one | Correlate the seed's timestamp and identity privately. Distinguish TCP, genesis proof and explicit rejection. Do not infer capacity from a disconnect. |
| Zero peers and queued ranges | Compare dial and refresh counter changes with connection history. Dial failures include discovery. A refresh attempt does not prove reconnection. |
| Idle below target with peers | Compare fresh local applied height to the downloader and the current producer tip. Advertisements can go stale. A download target may represent one window. |
| Transfer timeouts | Separate transport loss from validation failure. Compare the same block hash. Keep working links intact. |
| Validation halt, divergent root or uncertain chain | Stop recovery actions, preserve evidence and escalate for operator review. |
| Attester running but absent | Verify sync, seating, poll age, eligible work and fresh OracleAttestation inclusion by payload.oracle_id on an independent producer. An archived service receipt is a separate signal. |

Check an authorized producer's reader-only peer surface in memory and report aggregate results. Its eligibility flag describes whether the producer can request from that peer. It does not establish the reverse direction. Compare hashes and roots at the same height and observe continued progress. Separate LAN connectivity from public reachability. Never reset data, recreate keys, change admission or restart a node during a diagnostic request.

# Distributed Systems and Cryptography (re-verification 2026-10-17)

The 2026-10-13 version is in `archive-2026-10-13/`. Everything below was observed on 2026-10-17 between 11:20 and
12:20 UTC unless marked "carried forward". All reads of the live clusters were read-only HTTP GETs on the WireGuard
overlay, plus one read-only `docker inspect`/`df` on the Miami host.

## 1. Topology (observed)

| Cluster | Replica | Host | View | Sequence | state_root (12) |
|---|---|---|---|---|---|
| cain-mr-01 | node-1 | vultr-atl-1 (also the gateway VPS) | 581 | 67073 | c086d464518d |
| cain-mr-01 | node-2 | vultr-lax-1 | 581 | 67073 | c086d464518d |
| cain-mr-01 | node-3 | vultr-lax-1 (same host as node-2) | 581 | 67073 | c086d464518d |
| cain-mr-01 | node-4 | vultr-mia-1 | 581 | 67073 | c086d464518d |
| cain-mr-02 | mr2-node-1 | vultr-atl-1 | 189 | 414676 | 409ff9eb4ea4 |
| cain-mr-02 | mr2-node-2 | vultr-lax-1 | 189 | 414676 | (refused connections on a second read) |
| cain-mr-02 | mr2-node-3 | vultr-mia-1 | 189 | 414676 | 409ff9eb4ea4 |
| cain-mr-02 | mr2-node-4 | vultr-sjc-1 | 189 | 414676 | 409ff9eb4ea4 |

- Both clusters are at **4 of 4** replicas (on 2026-10-13 cain-mr-01 was at 3 of 4). VERIFIED.
- Every replica that answered reports the same view, sequence, `state_root` and `application_state_hash`. VERIFIED.
- Failure domains: cain-mr-01 is **4 replicas on 3 hosts** (node-2 and node-3 share the lax host). Losing that one host
  takes two replicas and stops the cluster. cain-mr-02 is one replica per host in 4 regions. Everything runs on **one
  provider** (Vultr). The atl host also runs the production gateway.
- N = 4, f = 1, Q = 3: quorum intersection (2Q − N = 2 > f) holds for the configured membership. The protocol code
  checks quorum certificates against pinned Ed25519 member keys. Consensus suites: see section 5.

## 2. NEW DEFECT D-17-01 (HIGH): permanent holes in replicas' committed history

**Observation (live, reproducible):** `GET /api/v1/cluster/pbft/qc/{seq}?type=commit`

| Sequence | node-1 | node-2 | node-3 | node-4 |
|---|---|---|---|---|
| 52761 | 4c6e155d05 | 4c6e155d05 | 4c6e155d05 | 4c6e155d05 |
| 52762 | 7d0565ef3f | 7d0565ef3f | 7d0565ef3f | **404 no commit certificate** |
| 52763 | 80d33aef2c | 80d33aef2c | 80d33aef2c | **404** |
| 52764 | 2530f9292b | 2530f9292b | 2530f9292b | **404 "sequence 52763 is not committed"** |
| 67058 | a4bc7257b7 | a4bc7257b7 | a4bc7257b7 | **404 "committed history is not contiguous"** |

cain-mr-02: mr2-node-3 (also on the Miami host) has no certificates for 322360–322364 and beyond, and mr2-node-2 reports
"not contiguous" at 322365. mr2-node-1 and mr2-node-4 serve all of them.

**What this is and is not:**
- Not a safety violation. No replica returned a conflicting decision hash for any sequence, and application state agrees
  everywhere. The quorum as a whole still holds every certificate (3 of 4 replicas in mr-01; 2 of 4 in mr-02).
- It is a durability and evidence-integrity defect. The affected replica cannot serve any certificate above its hole,
  and it reports `HEALTHY` with `safe_for_consequential_authorization: true` while doing so. Consequences already seen:
  - soak checkpoints 0051 and 0052 were published INVALID;
  - the daily restore validation fails CHAIN/ANCHOR for exactly these replicas;
  - a verifier that happens to ask an affected replica gets an error.

**Root cause (reproduced in isolation, `tests/test_pbft_wal_write_failure.py`):**
1. `_execute_committed` and `apply_state_transfer_entries` apply the operation and set `commit_index = seq` in memory
   **before** writing the `COMMIT_CERT` and `COMMITTED_EXEC` WAL records.
2. When either write fails (sqlite "database or disk is full"), the exception escapes, but the in-memory index has
   already moved. The next sequence executes and is logged, which leaves a permanent hole.
3. On restart, `PBFTWriteAheadLog.recover()` advances to any later `COMMITTED_EXEC` without checking contiguity, so the
   replica comes back past the hole and `HEALTHY`.

**Attribution (likely, not proven from logs):**
- Sequence 52762 was committed at about 07:29Z on 2026-10-15.
- The soak driver logged the Miami host's disk as full from 08:34Z (`could not copy source hosts file ... write`, 1,529
  log lines).
- node-4's container was recreated at 13:22Z, so its logs from 07:29Z are gone.
- Both holed replicas are on that host. The host was at **99% (1.1 GB free) at about 11:40Z on 2026-10-17**; by
  12:25Z someone had freed space and it was at 68% (24 GB free).

**Underlying capacity cause:** the WAL is never compacted. There is no `DELETE` or `VACUUM` in the engine, because the
WAL is also the evidence archive that restore validation reads from genesis. Each mr-02 replica's `pbft_wal.db` is
8.9–9.4 GB (about 22 KB per sequence). Two clusters' WALs plus hourly backups share a 75 GB disk.

**Fix (in tree, not deployed):** `platform-gateway/cain_pbft_engine_33.py`
- `_persist_commit` writes both records. On failure it sets `wal_write_failure`, enters `SAFE_MODE` and re-raises.
- `_execute_ready` and `apply_state_transfer_entries` then refuse to execute until restart.
- `get_engine_status` exposes `wal_write_failure`.
- `recover()` replays only the contiguous `COMMITTED_EXEC` prefix after the checkpoint and reports `wal_hole_at`, so a
  restart re-fetches from the hole by state transfer.

Tests: 5 new; fail-before shown against HEAD (3 behavioural failures + 1 missing-field).

**Limits of the fix:** it prevents new holes. It does **not** heal holes that sit below the latest stable checkpoint,
which is the live case (checkpoint 67070, holes at 52762 and 322360). Healing needs a verified backfill of the missing
certificates from peers. That is an owner-approved operation on production replicas and is listed in REMAINING_GAPS.

## 3. Soak

`soak-multiregion-2026-10-14` (cain-mr-01, planned 72 h): 55 checkpoints published, ended at **54.1 h** (systemd unit
failed 2026-10-16 22:32Z). A new run, `soak-multiregion-2026-10-17`, started at 12:12:23Z on 2026-10-17 (planned
end about 2026-10-20 12:12Z). Its first start at 12:10Z was correctly refused by the new disk-headroom preflight (lax
host at 17 GB, under the 20 GB minimum). It is outside this report's verdict until it ends. The public verifier, run in a clean directory with `python3 -I` against
`https://clawx.click/evidence/soak-multiregion-2026-10-14/`, printed 53 VALID, 2 INVALID (0051, 0052), **VERDICT FAIL**
(`results/2026-10-17/verify_soak_public.txt`).

The INVALID checkpoints carry `{"detail": "committed history is not contiguous: expected sequence 52762, got 52764"}`
where the authorization certificate should be. That is node-4's hole from section 2, stored by a driver that read the
body without checking the status. Peer session 2e committed the driver fix (`f2886316`). The MCPGate gate itself
correctly answered `DENY / CERTIFICATE_INVALID` to the malformed certificate, so the gate failed closed.

Counters at 54.1 h: 21,820 requests, 138 injected replica kills and restarts, **0 divergences, 0 anomalies**, 1,199
state-comparison checks skipped on timeouts. No 72-hour soak has ever passed. Longest: 55.1 h (2026-10-09).

## 4. Cryptography

| Item | Method | Result |
|---|---|---|
| Decision-record signature | `/fabric/try` decision; key fetched from `/fabric/decision-signing-key` on 3 sites (same key_id `8fcdf85b4a675f0e`); message `cain.fabric.decision-record.v1` + 0x1F + digest; plain `cryptography` under `python3 -I` | VALID; 1-char digest change rejected. VERIFIED |
| Auditor kit 8.3.2 | page command, clean dir | exit 0; tamper exit 10; wrong anchor exit 30. VERIFIED |
| Kit trust anchor | `/.well-known/cain-verification.json` on 3 sites | present on all 3. The kit itself says that is one operator channel |
| Soak checkpoint chain | public verifier | hash chain and evidence-root signatures VALID on all 55 checkpoints; 2 fail on content (section 3) |
| RFC 8785 | carried forward | 2 of 8 vectors match. Canonicalizer unchanged. CONTRADICTED (owner decision) |

**What the signatures prove:** that the holder of the gateway key signed this stored digest. They do not prove that the
action happened, that a customer's system ran what was decided, or that the key holder did not forge the row.

## 5. Consensus test suites

See `results/2026-10-17/pt_consensus.txt` (memory-bounded, serial, `-x`). The counts are in PRODUCT_ACCEPTANCE_MATRIX
row S-BFT-01.

## 6. Not tested (unchanged from 2026-10-13)

- Network partitions, Byzantine replicas and view changes on the live clusters. These are covered only by in-process
  tests and published bundles. Fault injection on production replicas needs owner approval.
- Multi-provider independence: none exists.

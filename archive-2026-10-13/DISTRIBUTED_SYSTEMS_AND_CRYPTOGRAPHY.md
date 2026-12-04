# Distributed Systems and Cryptography

## Topology (from `deploy/multi-region/cain_mr_deploy_record.json` and the live status endpoint)

| Replica | Region | Host | Notes |
|---|---|---|---|
| cain-mr-node-1 | atl | 45.76.60.231 | **same VPS as both gateways, billing and all three websites** |
| cain-mr-node-2 | lax | 45.76.169.191 | shares a host with node-3 |
| cain-mr-node-3 | lax | 45.76.169.191 | shares a host with node-2 |
| cain-mr-node-4 | mia | 207.246.66.130 | **container deleted 2026-10-13 06:00:04Z; down at time of writing** |

- N=4, f=1, Q=3 is the configured and tested model. The quorum arithmetic is correct for PBFT.
- Failure domains: **3 hosts, 3 regions, 1 provider (Vultr), 1 operator.** Losing the lax host removes two replicas and halts consensus, so the deployment does not tolerate one arbitrary *host* failure even when healthy. It tolerates one replica failure.
- Today: 3 of 4 reachable, same height, state hash and view. Safety holds; **no further fault is tolerated.**
- A second cluster, `cain-mr-02`, is recorded as 4 hosts in 4 regions; only its backup log was checked here.
- The 4-cloud Terraform plan (AWS/GCP/Azure/Vultr) was never applied.

## Incident found by this campaign: replica destroyed by the operator's own hygiene job

| Time (UTC) | Event | Source |
|---|---|---|
| 06:00:00 | soak fault injector runs `docker kill cain-mr-node-4` (planned) | soak.log; mia sshd log |
| 06:00:04 | second SSH session from the gateway host: `cluster_disk_retention.py` (cron `0 */6 * * *`) runs `docker container prune -f --filter until=72h` | crontab; mia journal |
| 06:01:02 | `docker start cain-mr-node-4`: "No such container" (repeated 360 times) | soak.log |
| 06:45:22 | soak unit restarted by someone; the mixed-run guard refuses (exit 4) | journal; soak.out |

Root cause: `until=` filters on container **creation** time. Every replica was created more than 72 h ago, so any
replica stopped at the moment the job ran was deleted. The same job also runs from a randomized systemd timer, which
plausibly explains the 2026-10-12 disappearance of node-1 (not proven).
Data directory (536 MB) and identity key survived; the on-disk key derives the pinned member key
`QO/JXphJ…haZ0=` (checked read-only in a `--network none` container).
Fix: `scripts/ops/cluster_disk_retention.py` (never removes `cain-*`; uses stop time) with 3 tests that fail on the
old code. Restore: `scripts/cain42_bft/restore_mr01_replica.sh` (unexecuted; owner action).

## Protocol tests (isolated namespace, this campaign)

44 PBFT/BFT/Byzantine/consensus test files: **668 passed** (666 + 2 stale items corrected, see REMEDIATION_AND_REGRESSION.md),
12 minutes. These are in-process engines: they cover equivocation, forged certificates, reordering, duplicates,
view change, crash points, restart and rejoin **in a test harness, not on the live cluster**.
`GOV-BFT-01..10` (real engines): commit -> authorization; 2 of 4 down -> no authorization; tampered certificate
rejected; a replica lying "COMMITTED" rejected; snapshot fast path only with a verified quorum certificate.

Not done: partitions, Byzantine behavior or leader changes against the live cluster (no authorization to inject
faults in production beyond what the soak already does).

## Soak

`public-verifiers/verify_soak.py` on `soak-multiregion-2026-10-12`: 10 checkpoints valid, 48 certificates each,
4,580 requests, 0 divergences, 24 replica kills, 36 view changes seen, then **STOPPED EARLY at 9.024 of 72 h**.
No published bundle reaches 72 h (longest 55.1 h). The "72-hour soak PASSED" statement in AGENTS.md is contradicted.

## Cryptography

| Item | Finding | Status |
|---|---|---|
| Ed25519 record signatures | message = `cain.fabric.decision-record.v1` + 0x1F + record digest hex; verified with plain `cryptography`; tamper rejected | VERIFIED |
| What the signature proves | the stored digest was signed by the holder of the gateway key. It does **not** prove the action happened, that the digest covers what a customer ran, or that the gateway key holder did not forge the row | scope statement |
| Key distribution | decision key and node keys are served by the same server as the evidence. Fetching from another CAIN domain adds no independence (same IP) | limitation |
| Key storage | PEM on disk, refuses group/other-readable files; no HSM or KMS observed on this path | observation |
| Canonical JSON "RFC 8785" | `canonical_json_bytes` fails 6 of 8 RFC 8785 vectors: `1.0`, `1e-07`, `1e-06`, `-0.0`, non-ASCII strings are `\u`-escaped, keys sort by code point not UTF-16 unit. At least 10 separate canonicalizers exist in the tree | **CONTRADICTED** |
| Consequence | signatures are internally consistent, so nothing is forgeable because of this; a third party implementing RFC 8785 gets different bytes for floats and non-ASCII text | interop defect |
| Quorum certificates | the published PBFT QC bundle's frozen verifier still passes 29/29 on its bundle | VERIFIED |
| RFC 6962 Merkle | not independently tested in this campaign | NOT VERIFIED |
| Nonce / replay | capability nonce single-use (tests); TLA+ `SingleUse` | VERIFIED (tests + model) |

## Verdict
Byzantine behavior: VERIFIED in harness, PARTIALLY VERIFIED live (agreement observed; fault injection only via the
soak). Independence of failure domains: CONTRADICTED for "4 independent domains". Long-duration reliability: not demonstrated.

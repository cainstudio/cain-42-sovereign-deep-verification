# Remaining Gaps and Required Human Actions

## Owner actions (blocked for this session)

| # | Action | Why it needs you | Command |
|---|---|---|---|
| 1 | Restore `cain-mr-node-4` on the mia host | remote production write was refused by the permission classifier | `bash scripts/cain42_bft/restore_mr01_replica.sh cain-mr-node-4` (review first; it was written but never executed, not even syntax-checked by a run) |
| 2 | Rolling deploy of committed gateway fixes (`9229cfb4`, `d88b5909`, `59bfef00`, `bd842f5f`) | production deploy needs explicit owner authorization | `python3 scripts/ops/rolling_deploy.py --who <you> --why "link fixes, error help, 1 MiB body cap"` |
| 3 | Start a new 72 h soak under a new `--name` after (1) | 72 h production-host job; the 2026-10-12 run cannot be resumed | see `scripts/cain42_bft/multi_region_soak.py` |
| 4 | Decide the RFC 8785 question | changing canonical bytes invalidates stored signatures | reword the claim, or add a real JCS encoder behind a new schema version |
| 5 | Decide whether enforcing should be the code default (`OPA_ENFORCE`, `FUZZER_BLOCKLIST_ENFORCE`) | product decision that affects self-hosted users | |
| 6 | Correct AGENTS.md lines listed in CLAIMS_TO_EVIDENCE_REGISTRY.csv (C-01, C-03, C-09, C-18, C-24) | standing instruction: statuses are not changed without you | |

## Not verified in this campaign

- The 105 hosted services' operations (only anonymous health/auth gating was probed; no production account was created).
- 89 "live" catalog products beyond HTTP reachability; 72 "in development" products.
- 2,185 invention-atlas modules individually (1,914 have test references that were not re-run per entry; 261 have none). Novelty, patentability and ownership were not assessed.
- Hosted ALLOW-path latency through a PBFT round (needs a production account).
- Network partitions, Byzantine replicas and view changes on the **live** cluster (covered only by in-process tests and published bundles).
- The second cluster `cain-mr-02` beyond its backup log.
- MCPGate Kubernetes appliance, eBPF/seccomp, hardware attestation (no TEE hardware exists), SIEM connectors.
- ClawX control-plane integrations.
- Browser rendering, console errors, responsive layout and accessibility: a peer session was running a Playwright/axe crawl; this campaign did not reproduce it.
- **HUMAN USABILITY VALIDATION REQUIRED**: five automated actors are test instruments, not evidence about human senior engineers.
- No third-party security audit, penetration test or SOC 2 exists.

## Recovery objectives

`docs/PRODUCTION-OPERATIONS-RUNBOOK.md` defines **RTO 1 hour** and **RPO 24 hours**.

- RPO: hourly backups with verified off-host copies were observed (mr01 11:17Z, mr02 10:47Z), which is inside the 24 h objective. PARTIALLY VERIFIED (backup taken; restore not proven).
- RTO: NOT VERIFIED and currently contradicted by one data point: `cain-mr-node-4` has been down since 06:00:04Z, more than 5 hours when measured, with no automatic recovery (`cain-mr-autoheal.timer` runs every minute and did not restore it; the likely reason, not confirmed, is that there is no container left to restart).
- Restore validation has no PASS verdict (see S-DR-02).

## Residual risk in the fixes

- `restore_mr01_replica.sh` has never run.
- `cluster_disk_retention.py` now never removes `cain-*` containers; stale `*-was-*` rollback containers named `cain-…` will accumulate and need occasional manual cleanup.
- The restore-validation fix removes the crash only; the earlier FAIL verdicts (connection refused, timeouts) are a separate, unresolved problem.

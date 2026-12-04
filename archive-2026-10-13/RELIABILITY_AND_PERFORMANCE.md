# Reliability and Performance

## Performance sample (production, `results/perf_sample.json`)

| Setting | Value |
|---|---|
| Client | the gateway's own VPS, via public DNS and Traefik TLS: **a lab number, not customer-network latency** |
| Method | Python `urllib`, sequential (concurrency 1), 30 requests per page, 10 for cluster status, 8 demo decisions |
| Host | 6 vCPU, 15.5 GB RAM, load average about 11 during the run, swap 7.9/7.9 GB used |
| Time | 2026-10-13 about 11:44 UTC |

| Endpoint | p50 | p95 | max | Errors |
|---|---|---|---|---|
| cainstudio.online `/` | 24.7 ms | 28.2 ms | 34.5 ms | 0 |
| cainstudio.online `/health` | 16.6 ms | 18.3 ms | 29.9 ms | 0 |
| mcpgate.online `/` | 22.3 ms | 25.7 ms | 30.0 ms | 0 |
| clawx.click `/` | 19.1 ms | 23.9 ms | 24.9 ms | 0 |
| `/pricing` (JSON) | 33.8 ms | 56.8 ms | 65.0 ms | 0 |
| `/api/v1/live-cluster/status` | 177.6 ms | 183.5 ms | 201.5 ms | 0 |
| `POST /fabric/try` (held decision, consensus deferred) | 35.6 ms | 45.7 ms | 113.4 ms | 0 |

Staging (isolated, cluster unreachable): 20 decisions p50 33.9 ms, max 46.8 ms. Stage timing of one decision
(Server-Timing): enforcement 22.0 ms, record 14.5 ms, policy 10.4 ms, total 68.5 ms.
Gateway cold start in staging: ready in 16–17 s, RSS about 270–310 MB.

Not measured: throughput and concurrency (a peer session measured 93–296 rps on 2026-10-13; not reproduced),
the ALLOW path through a PBFT round, customer-network latency. No load or chaos test was run against production.

## Reliability findings

| # | Finding | Evidence | Severity |
|---|---|---|---|
| R1 | Live cluster at 3 of 4 replicas since 06:00:04Z; undetected and unrepaired for more than 5 hours | cluster status; journals | HIGH |
| R2 | The cause was the operator's own disk-hygiene job (fixed) | DISTRIBUTED_SYSTEMS_AND_CRYPTOGRAPHY.md | HIGH |
| R3 | No completed 72 h soak; current run stopped at 9.0 h | verify_soak.py | MEDIUM |
| R4 | Restore validation: 7 consecutive crashes, FAIL verdicts before that | /var/log/cain-restore-validate.log | HIGH |
| R5 | One VPS hosts both gateway instances, billing, three websites, one replica, about 100 containers and the soak harness; swap is 100% full | `free -m`, `docker ps` | HIGH (single point of failure) |
| R6 | Each gateway instance is one uvicorn process | peer measurement, memory notes | MEDIUM |
| R7 | No gateway build identifier is exposed | live probe | LOW |
| R8 | Replica health check on the lax host probes `localhost:8420` (a different service), not the replica's own port | `docker inspect cain-mr-node-3` | LOW |
| R9 | The gateway writes SQLite state inside the source tree (`platform-gateway/data/ratelimit.db`, `hosted_trifecta_flow.db`) | staging overlay listing | LOW |

Positive: hourly backups with verified off-host copies succeed for both clusters; the watchdog, autoheal and uptime
timers are active; the soak's mixed-run guard correctly refused to contaminate a bundle; the three remaining
replicas agree on height, state hash and view.

## Recovery objectives
Runbook: RTO 1 hour, RPO 24 hours. RPO is plausibly met (hourly off-host backups) but no restore has validated.
RTO was missed for the node-4 outage (more than 5 hours and continuing).

## Failure handling verified
Policy/risk engines unreachable with production flags -> `BLOCKED`. Cluster unreachable -> no ALLOW for an
unknown-trust principal, honest status. Billing unreachable at signup -> provisional key marked `registered: false`
(read in code, not exercised).

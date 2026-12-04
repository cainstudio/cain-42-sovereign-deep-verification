# CAIN-42 Sovereign Deep Verification: Executive Verdict

Campaign date: 2026-10-13 (UTC). Repository HEAD at start `03e63401`, branch `ironclad-prompt8-qualification`.
Grades are an internal 100-point scale, not a certification. Everything here was produced by one AI session working
in the vendor's own repository: it is **not** an independent third-party audit.

## Release decision: BLOCKED

No authorization bypass, unauthorized execution or cross-tenant data exposure was demonstrated. The decision is
BLOCKED, not PASS_WITH_LIMITATIONS, because material reliability requirements are unverified or currently unmet and
depend on owner-only actions:

1. The live consensus cluster `cain-mr-01` is running **3 of 4 replicas** since 2026-10-13 06:00:04Z (no fault budget left).
2. **No 72-hour soak has ever completed**; the current run stopped at 9.0 h.
3. **Restore validation has not produced a PASS** (7 crashed daily runs, FAIL verdicts before that).
4. Fixes made in this campaign were committed but not deployed by it (see the update at the end: the gateway fixes went live in a peer deploy).

## Grades

| Scope | Score | Label | Evidence coverage |
|---|---|---|---|
| CAIN Studio (hosted decision plane, site, catalog) | 76 | B | high on the decision/approval/key path; reachability only for 89 products and 105 services |
| MCPGate (MCP endpoint, enforcement boundary) | 78 | B | high on enforcement tests and the TLA+ model; K8s appliance not tested |
| ClawX (site, evidence hosting, Verification Center) | 74 | C | high on the auditor kit and evidence bundles; ClawX control-plane integrations not tested |
| CAIN-42 ecosystem | 75 | B | 7 of 2,622 inventory entries verified end to end |

Why not higher: reliability (cluster at 3/4, no completed soak, unvalidated restore, swap 100% full on the single
production VPS that also hosts one replica) and evidence coverage. Why not lower: every enforcement, isolation and
tamper test that was run held.

Point breakdown (functional 25 / security 20 / reliability 15 / verifiability 15 / usability 10 / docs+a11y 10 / performance 5):

| Scope | Func | Sec | Rel | Verif | Usab | Docs | Perf |
|---|---|---|---|---|---|---|---|
| CAIN Studio | 20 | 17 | 8 | 12 | 8 | 7 | 4 |
| MCPGate | 20 | 18 | 8 | 13 | 8 | 7 | 4 |
| ClawX | 19 | 15 | 8 | 13 | 8 | 7 | 4 |

## What was demonstrated (highlights)

- 46 five-actor checks in an isolated staging stack: 42 pass; 3 were blocked by staging's MCP host guard and passed on live; 1 real defect (no request-size cap, since fixed by a peer session in `59bfef00`, not deployed).
- Enforcement suites 574/574, consensus suites 668/668, formal suites 177/177 after four stale tests/harnesses were corrected (none was a product regression).
- TLC re-run by this campaign: 4,048,953 states, no violation; both mutants caught.
- Decision record signature verified with plain `cryptography`; tamper rejected.
- Auditor kit 8.3.2 reproduced in a clean directory: 56/56; tampered archive and wrong trust anchor rejected.
- Fail closed with production flags when the policy and risk engines are unreachable.

## Most important defects

| # | Severity | Defect | Status |
|---|---|---|---|
| D1 | HIGH | Disk-hygiene job deleted a stopped replica (`docker container prune --filter until=72h` filters on creation time) | Fixed in `scripts/ops/cluster_disk_retention.py` + 3 tests; effective at the next cron run |
| D2 | HIGH | `cain-mr-node-4` still missing: cluster at 3/4 | Restore script written; needs the owner to run it |
| D3 | HIGH | Restore validation crashed 7 days running | Crash fixed + test; no PASS verdict yet |
| D4 | MEDIUM | 72 h soak claim contradicted (max 55.1 h; current 9.0 h) | Open: needs a new run after D2 |
| D5 | MEDIUM | "RFC 8785" canonical JSON fails 6 of 8 RFC vectors | Open: owner decision (wording or versioned migration) |
| D6 | MEDIUM | Code defaults leave policy/risk outages advisory (`OPA_ENFORCE=false`) | Open: production sets them true |
| D7 | LOW | Five links handed out by the proof API and the signup 429 pointed at 404 pages | Fixed (`9229cfb4`, `d88b5909`) + test; not deployed |
| D8 | LOW | No request-size cap on `/fabric/decisions` | Fixed by peer session (`59bfef00`); not deployed |

See REMAINING_GAPS.md for the owner action list and RELEASE_READINESS.md for local-versus-production scope.

## Update 2026-10-13 about 11:58 UTC

While this report was being finalized, a peer session ran the rolling deploy (`rolling_deploy.py --who 2c`). After
it, both gateway instances were active and 10 of 10 requests to `https://cainstudio.online/api/v1/proof/manifest`
returned `/explore/api` (no `/docs/api`). D7 is therefore **fixed and live**. D8 (1 MiB cap) shipped in the same
deploy; it was not re-tested live by this campaign. The release decision is unchanged: items 1–3 of the BLOCKED
rationale still stand (cluster at 3/4 when last measured at 11:50Z, no completed soak, no restore PASS).
Peer session 2c reports (not observed by this campaign): deploy tag `deploy/20261013T115708Z`; `/explore/api` on
4/4 hits at each of cainstudio.online and mcpgate.online; a 1.1 MB decision body returns 413 on 8/8 hits.

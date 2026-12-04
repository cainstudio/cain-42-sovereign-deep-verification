# Release Readiness

## Decision: BLOCKED

| Option | Why (not) |
|---|---|
| PASS | no: mandatory reliability requirements are unmet |
| PASS_WITH_LIMITATIONS | no: the open items are not "non-critical" (a consensus cluster with no fault budget, unproven restore) |
| **BLOCKED** | **yes**: material requirements are unverified or depend on owner-only actions (replica restore, deploy, 72 h soak, restore validation, third-party review) |
| FAIL | no: no critical security, authorization or data-integrity failure was demonstrated. The replica loss is a serious operations failure, but quorum, safety and data survived, and its cause is fixed |

## Gates

| Gate | Result |
|---|---|
| No authorization bypass demonstrated | PASS (46 actor checks, 574 enforcement tests) |
| No cross-tenant exposure demonstrated | PASS (6 attempts refused) |
| Fail closed on dependency failure (production flags) | PASS |
| Evidence independently verifiable | PASS with limits (vendor-served keys; canonical JSON not RFC 8785) |
| Consensus cluster at full strength | **FAIL** (3/4) |
| 72 h soak completed | **FAIL** (9.0 h; best ever 55.1 h) |
| Restore validated | **FAIL** (no PASS verdict) |
| All fixes deployed and verified live | **BLOCKED** (owner deploy) |
| Independent third-party review | not present |
| Human usability validation | not present |
| Inventory fully verified | no: 7 of 2,622 entries end to end |

## Local versus production verification

| Evidence | Where it was obtained |
|---|---|
| Site availability, headers, MCP protocol, demo decision, signature check, auditor kit, cluster status, perf sample | **production** (read-only, anonymous) |
| Signup, keys, approvals, tenant isolation, error handling, fail-closed behaviour | **local staging** from the working tree (not proof the deployed build behaves identically) |
| Enforcement, consensus and formal suites; TLC | **local**, in-process |
| Soak, backups, restore validation, replica incident | **production hosts**, from logs and published bundles |

## To move to PASS_WITH_LIMITATIONS
1. Restore node-4; confirm 4/4 on the public status endpoint.
2. Deploy the committed gateway fixes; confirm the proof-API links on both instances.
3. Obtain one PASS from restore validation.
4. Complete one 72 h soak, or state publicly that none has completed.
5. Correct the contradicted statements (C-01, C-03, C-06, C-18, C-24 in the claims registry).

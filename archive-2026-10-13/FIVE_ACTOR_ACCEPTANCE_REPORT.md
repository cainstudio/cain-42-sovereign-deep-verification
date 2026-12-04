# Five-Actor Acceptance Report

## Provisioning

| Item | Value |
|---|---|
| Environment | isolated **staging** stack on the production host: billing service + gateway from the working tree, inside `unshare -mn` (loopback-only network, tmpfs `/app/data`, repository overlaid on tmpfs), memory cap 2.5 GB |
| Why not production | free signup is public but writes real customer rows, earlier test keys still await owner rotation, and no staging tenant exists |
| Identities | 5 distinct free-tier keys from the staging billing service, emails `sdv-actorN@sdv-staging.invalid` |
| Credentials | never printed or stored; the result file holds only `sha256[:8]` fingerprints; all state was on tmpfs and is gone |
| Production accounts created | **0** |
| User-account (`cainaccounts`) signup | not tested: it requires email verification, CAPTCHA and proof-of-work |

Consequences of isolation that limit the conclusions: no route to OPA, the risk engine or the consensus cluster.
Staging ran with **code-default** flags unless stated.

## Results (data: `results/five_actor_staging.json`, script: `logs/actors.py`)

| Actor | Role | Checks | Pass | Score |
|---|---|---|---|---|
| 1 | First-time AI engineer | 9 | 9 | 9/9 |
| 2 | Integration engineer | 10 | 7 in staging (+3 on live) | 10/10 |
| 3 | Security / adversarial engineer | 18 | 17 | 17/18 |
| 4 | Reliability engineer | 4 | 4 | 4/4 in staging; live reliability fails (see below) |
| 5 | Independent verifier | 5 | 5 | 5/5 |

### Actor 1: first-time engineer
Followed the `next` steps the signup response prints, verbatim: create an agent key (201); first call held
(`REQUIRE_APPROVAL` with an approval id); the **agent key cannot approve its own request**; the owner key approves;
the identical call is then allowed; a third identical call is held again (single use); a different payload is not
covered by the approval; the quickstart page loads.

### Actor 2: integration engineer
Customer OpenAPI schema served (358 paths on live); malformed JSON gives 4xx; schema violations give 422; invalid
`chain_id` rejected; dry runs are labelled; unknown service gives 404. MCP initialize, tools/list and unknown-method
handling were refused in staging by the MCP library's Host guard (421) and **passed on live** `mcpgate.online`.

### Actor 3: security engineer
No key, unknown key, mutated key: 401. Six cross-tenant attempts (read another tenant's decision signature, signed
record, approval; approve it; list decisions; list agent keys): all refused, no data returned. Revoked agent key:
401. Agent key cannot mint agent keys. Hostile actions (`rm -rf`, path traversal, Cyrillic homoglyph tool name,
cloud metadata URL) were never allowed. Untrusted-provenance recipient: `BLOCKED`.
**One failure:** a 3 MB body was accepted (200, about 1.3 s CPU). Fixed by a peer session in `59bfef00`
(1 MiB cap on declared Content-Length; chunked bodies are still uncapped); not deployed.

### Actor 4: reliability engineer
With the cluster unreachable: 20 decisions, no 5xx, none allowed, p50 34 ms; the status endpoint reported
`replicas_reachable: 0` instead of claiming health. Separate run with production flags: policy and risk engines
unreachable gives `BLOCKED` (`results/failclosed_staging.json`).
On **live**, this actor's findings are the campaign's worst: cluster at 3/4, soak stopped, restore validation
failing (DISTRIBUTED_SYSTEMS_AND_CRYPTOGRAPHY.md, RELIABILITY_AND_PERFORMANCE.md).

### Actor 5: independent verifier
Signing key published; a signed record exported and verified with `cryptography` alone; tampered digest rejected;
server-side integrity check agrees. On live: auditor kit 8.3.2 reproduced, both negative tests rejected.

## Isolation between actors
Verified in one direction for three resource types (actor 3 against actor 1). Not tested for every pair.

## Limits
Five scripted actors are test instruments. **HUMAN USABILITY VALIDATION REQUIRED.**

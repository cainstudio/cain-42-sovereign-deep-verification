# Remediation and Regression

Nothing in this file has been deployed to production by this campaign. Items marked "effective now" are scripts
that cron runs from the working tree.

## Product and operations defects fixed

| ID | Defect | Root cause | Fix | Regression test | Before -> after |
|---|---|---|---|---|---|
| F1 | Stopped replicas deleted by disk hygiene | `docker container prune --filter until=72h` filters on creation time | `scripts/ops/cluster_disk_retention.py`: remove only non-`cain-*` containers stopped more than 72 h | `tests/test_cluster_disk_retention_never_deletes_replicas.py` (runs the real shell block against a fake `docker`) | 3 failed on HEAD -> 3 passed. Effective at the next cron run |
| F2 | Restore validation crashed daily for 7 days | hard-coded work dir `/root/tlc-work` no longer exists | `scripts/cain42_bft/cain_mr_restore_validate.py`: create it on demand, overridable by env | `tests/test_restore_validate_workdir.py` | crash -> runs (no PASS verdict observed yet). Effective at the next cron run |
| F3 | Proof API handed out 5 links to 404 pages | stale paths | `platform-gateway/proof_api.py` (committed as `9229cfb4` by a peer session from this session's edit) | `tests/test_proof_api_links_resolve.py` | 2 failed on HEAD -> 3 passed. **Not deployed** |
| F4 | Signup 429 told users to write to "the address on /contact" (404) | page never existed | one line in `platform-gateway/main.py` (swept into peer commit `d88b5909`) | same test file | **Not deployed** |
| F5 | Missing replica | consequence of F1 | `scripts/cain42_bft/restore_mr01_replica.sh` | none (unexecuted) | **Owner action** |

Fixed by a peer session after this campaign reported it: 1 MiB cap on `/fabric/decisions` (`59bfef00`), not deployed.

## Stale tests and harnesses corrected (no product change)

| Test | Why it failed | Change | Assertion weakened? |
|---|---|---|---|
| `tests/test_cain_trust_kernel.py::test_mcpgate_transparent_interceptor_with_capability` | owner decision D-S46-11 (`eaf8d4fa`): a capability token no longer overrides the operator allowlist | allowlist the tool under test, as the sibling tests already do | no |
| `scripts/cain42_bft_ip/governance_coupling.py` (GOV-BFT-06/07/09) | since 2026-10-07 `publish()` refuses without a certificate verifier | pass the **production** verifier `governance_runtime.verify_certificate_offline` | no: stronger, the QC is now really verified |
| `tests/test_pbft_qc_public_bundle.py` | a deliberate site script added one banner paragraph to 183 evidence pages | compare with the source after removing exactly that paragraph; site-to-site equality unchanged | narrowly (one known paragraph) |
| `tests/test_cain42_phase3_cluster14_invariants.py` | pinned 0/200; 25 live validators exist since `715b3e28` | assert only LIVE validators may pass | no |

## Regression runs (isolated namespace)

| Suite | Result |
|---|---|
| Enforcement (35 files) | 574 passed |
| Consensus/BFT | 668 passed |
| Formal/invariants (16 files) | 177 passed |
| All files touched by this campaign + `test_cain42_bft_ip.py` | 71 passed (`logs/pt_regression_final.txt`) |

Not run: the whole 745-file test suite (host load; several suites need live services).

## Defects found and not fixed

| Defect | Why not |
|---|---|
| RFC 8785 non-conformance | changing canonical bytes invalidates stored signatures: owner decision |
| Shadow-mode code defaults | product decision |
| No gateway build identifier | touches the shared hot path in `main.py`; proposed, not done |
| Chunked request bodies uncapped | belongs at the proxy (Traefik); infrastructure write |
| Replica health check on the wrong port (lax) | remote container change |
| Contradicted statements in AGENTS.md | standing owner instruction: statuses are not changed without the owner |

## Update 2026-10-13 about 11:58 UTC
F3 is live: 10 of 10 hits on `/api/v1/proof/manifest` return `/explore/api` after a peer session's rolling deploy.
F4 and the 1 MiB cap shipped in the same deploy (F4 cannot be observed without triggering the signup rate limit;
the cap was not re-tested live). F1 and F2 take effect at their next scheduled runs. F5 remains an owner action.

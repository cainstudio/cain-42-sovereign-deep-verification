# Formal Verification Report

A model-checking result is evidence about the model under its assumptions. None of the results below proves that
the deployed Python code obeys the model.

## Re-run by this campaign

| Field | Value |
|---|---|
| Property set | `TypeOK`, `NoExecWithoutQuorum`, `ActionBinding`, `IdentityBinding`, `ContextBinding`, `NotExpired`, `SingleUse` |
| Model | `docs/formal-verification/CAINMCPGateAuthorization.tla` (models `ConsensusAuthorizationGate` in `platform-gateway/cain_pbft_enforcement.py`) |
| Assumptions | 4 nodes, at most 1 Byzantine (`n4`), quorum 3, 2 actions, 2 actors, 2 contexts, 2 certificate ids, time 0..2; hashing abstracted as record equality; one resource per action |
| Checker | TLC 2026.09.12 (rev 867aefb), `java -Xmx512m`, 2 workers |
| Command | `java -cp /root/tla2tools.jar tlc2.TLC -workers 2 -config good.cfg CAINMCPGateAuthorization.tla` (configs in `logs/tlc_*.cfg`) |
| Result | **No error.** 4,048,953 states generated, 553,996 distinct, depth 17, queue empty (complete for these bounds) |
| Mutant `SkipReplay=TRUE` | `SingleUse` violated at depth 7 (expected) |
| Mutant `Thresh=2` | `NoExecWithoutQuorum` violated at depth 4 (expected) |

The invariants are therefore not vacuous for these two weakenings. The other four mutants (`SkipExpiry`,
`SkipAction`, `SkipIdentity`, `SkipContext`) were not re-run here.

Safety properties covered by this model: unauthorized execution impossible without a quorum certificate; executed
action, identity and context equal the authorized ones; expired certificates unusable; a certificate executes at most once.
**Liveness: not checked** (the configuration lists invariants only).

## Other formal artifacts (present, not re-run here)

| Artifact | Tool | Status in this campaign |
|---|---|---|
| `CAINPBFTCommitSafety.tla`, `CAINDistributedSafety.tla`, `CAINDistributedTrust.tla`, `CAINTrustInvariants.tla`, `CAINWormIntegrity.tla` | TLC | CLAIMED (stored `results/*.tlc.json`; exercised indirectly by `tests/test_formal_tlc.py`, which passed) |
| `docs/formal/*.tla`, `formal/acp`, `formal/govfabric`, `formal/govworld` (each with a `_BROKEN` config) | TLC | CLAIMED |
| Z3 verify gate | z3 5.1.0 | exercised by `tests/test_cain42_phase3_z3_verifygate.py` (passed) |
| `FormalTrustKernelInvariantChecker` (26 runtime checks) | Python | exercised by tests (passed); AGENTS.md notes several checks are vacuous when optional inputs are omitted |
| Cluster-14 catalog of 200 invariants | Python | **25 of 200** have validators that attack production code; 175 do not. Live endpoint reports 25/200 honestly |

## Test suites
16 formal/invariant test files in the isolated namespace: **177 passed** (176 + 1 stale assertion corrected: it
pinned 0/200 live validators; the code has had 25 since commit `715b3e28`).

## Properties requested by the campaign brief

| Property | Evidence | Status |
|---|---|---|
| Unauthorized execution impossible in the verified model | S-FRM-01 | VERIFIED (model) |
| Conflicting committed states rejected | `CAINPBFTCommitSafety.tla` (not re-run); BFT tests | PARTIALLY VERIFIED |
| Invalid authorization does not become valid through an error path | S-ENF-02; derive_outcome tests | VERIFIED (tests, production flags) |
| Evidence cannot silently change after signing | A5-03, L-SIG-01 | VERIFIED (for the signed digest) |
| Revoked capability unusable after revocation | A3-10; midflight revocation tests | VERIFIED (tests) |
| Recovery does not erase committed evidence | no passing restore validation | NOT VERIFIED |
| Liveness | none | NOT VERIFIED |

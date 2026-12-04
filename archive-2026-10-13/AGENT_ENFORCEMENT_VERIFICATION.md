# Agent and MCP Enforcement Verification

Model under test: AGENT PROPOSES -> CAIN-42 DECIDES -> MCPGATE ENFORCES -> SYSTEM EXECUTES -> EVIDENCE REMEMBERS.

## Where a proposal becomes an executable action

| Path | Decision point | Enforcement point | Who executes |
|---|---|---|---|
| Hosted decision API (`POST /fabric/decisions`) | `fabric_control_plane.decide` -> `derive_outcome` | **none in CAIN**: the caller receives a verdict and is told to "run a tool only when the verdict starts with ALLOWED" | the customer's own code |
| Gateway REST proxy to catalog services (`/{slug}/...`) | same pipeline | the gateway forwards or refuses the call (read in code; not exercised in this campaign) | the catalog service |
| MCPGate proxy (`cain/mcp_proxy.py`, `MCPTransparentInterceptor`) | interceptor + capability token checks | the proxy forwards or refuses the tool call | the upstream MCP server |

The first row is the most important scope statement in this report: **on the hosted decision API, CAIN decides and
records; it does not stand between the agent and the tool.** A customer agent that ignores the verdict is not
stopped. Enforcement that binds execution exists only where traffic flows through the gateway proxy or MCPGate.
AGENTS.md says the same about ARGUS ("the stages bind the CAIN decision path, not a customer's downstream execution").

## Ten questions, per verified path

| # | Question | Hosted decision API (staging) | MCPGate proxy (unit/integration tests) |
|---|---|---|---|
| 1 | Who initiated | API key resolves to tenant + principal; agent keys are separate principals | tenant_id + agent_id on the interceptor |
| 2 | Identity/authority used | VERIFIED: unknown, mutated, revoked keys give 401 | VERIFIED by tests (self-issued capability refused) |
| 3 | Policy evaluated | OPA stage; unreachable in staging | operator allowlist always applies (owner decision D-S46-11) |
| 4 | Decision produced | VERIFIED: 17-stage chain returned and signed | ALLOW / DENY / REQUIRE_APPROVAL |
| 5 | Enforcement validates independently | not applicable (caller enforces) | VERIFIED by tests: token signature, issuer, TTL, nonce, parameter hash |
| 6 | Execution requires authorization | NOT ENFORCED BY CAIN on this path | VERIFIED by tests (574 passing) |
| 7 | Executed action = authorized action | approval is bound to payload (A1-07) and single-use (A1-06); what the customer then runs is not observed | parameter binding tests pass |
| 8 | Result recorded accurately | decision row + digest + Ed25519 signature | evidence receipts (tests) |
| 9 | Evidence independently checkable | VERIFIED (A5-02, L-SIG-01) | not checked in this campaign |
| 10 | Failure leaves a safe state | VERIFIED with production flags; PARTIAL with code defaults | VERIFIED by tests |

## Attack classes

| Class | Result | Evidence |
|---|---|---|
| Direct execution bypassing MCPGate | **Possible by design on the hosted decision API** (CAIN is not in the execution path); not possible through the proxy in the tested configurations | architecture; tests |
| Confused deputy / self-approval | refused | A1-03, A3-07, A3-11 |
| Stale or revoked authorization | refused | A3-10; `test_mcp_proxy_midflight_revocation.py` |
| Replay / duplicate execution | approval single-use; capability nonce single-use; TLA+ `SingleUse` | A1-06; tests; S-FRM-01/02 |
| Forged / self-issued capability | refused | `test_mcp_proxy_capability_forgery.py`, `test_mcp_proxy_self_issued_capability.py` |
| Parameter substitution after approval | refused | A1-07; `test_mcp_proxy_parameter_binding.py` |
| Fail-open on dependency failure | **none with production flags** (`BLOCKED`); advisory with code defaults | S-ENF-02, S-ENF-03 |
| Forged or mismatched evidence | tampered digest rejected | A5-03, L-SIG-01 |
| Time-of-check/time-of-use, policy change mid-operation | covered only by existing unit tests; not independently attacked here | NOT VERIFIED by this campaign |

## Monitoring versus enforcement

- Enforcing in production (`.env`): `FABRIC_ENFORCE`, `FABRIC_VERIFY_ENFORCE`, `OPA_ENFORCE`, `FUZZER_BLOCKLIST_ENFORCE` are all `true`.
- Code defaults: `OPA_ENFORCE=false`, verification and approval enforcement off. A self-hosted deployment that sets nothing runs policy and risk in shadow mode.
- Tenants can choose shadow mode per tenant; a shadow-mode denial returns `ALLOWED_WITH_DENIALS`.
- ARGUS stages are restriction-only on the decision path.
- Physical-system controls are SIMULATED.

## Secondary observation
`GET /fabric/decisions/{id}/signature` returns an **HMAC-SHA256** under a server secret, which a customer cannot
verify. The independently verifiable evidence is the Ed25519 record signature (`/signed-record`,
`/decision-signing-key`). The HMAC endpoint's own text says it is not a notarisation; documentation should point
verifiers at the Ed25519 path only.

## Verdict
Authorization logic and the MCPGate boundary: VERIFIED within the tested scope, same-project tests only.
"NO AUTHORIZATION -> NO EXECUTION" as a property of customer systems: **PARTIALLY VERIFIED**: true through the
proxy/MCPGate paths, not enforceable on the decision-only API.

# Agent and MCP Enforcement Verification (re-verification 2026-10-17)

Operating model under test: AGENT PROPOSES → CAIN-42 DECIDES → MCPGATE ENFORCES → SYSTEM EXECUTES → EVIDENCE REMEMBERS.
The 2026-10-13 path trace (identity → intent → policy → authorization → risk → trust → approval → consensus →
enforcement → execution → evidence) is unchanged in code and is in `archive-2026-10-13/AGENT_ENFORCEMENT_VERIFICATION.md`.
This file records what was re-run today and what changed.

## Where execution actually happens

| Path | Who executes | Does execution require a successful authorization? | Status |
|---|---|---|---|
| Hosted decision API (`/fabric/decisions`, `/fabric/try`) | **the customer's own system** | No. The API decides and records; nothing stops a customer from executing anyway | Monitoring/decision only. Unchanged; not an enforcement boundary |
| MCPGate proxy (`cain/mcp_proxy.py`) + `ConsensusAuthorizationGate` | the proxy forwards the tool call | Yes. Single-use capability token + quorum certificate; malformed certificate → DENY | Enforcement. Tested (S-ENF-01, soak gate) |
| Opt-in guard stack (carve-outs #4–#19) | proxy stages | Yes when enabled; opt-in | Live demos re-checked by peer d5: all 7 guards × every preset = 200 |

## Re-run today

| Check | Environment | Result |
|---|---|---|
| Five actors, 46 checks (keys, approvals, self-approval refusal, single-use, payload binding, cross-tenant, revocation, malformed input, 3 MB body) | isolated staging (private net+mount namespace, tmpfs data, overlay repo) | 43/46 pass. The 3 others are the MCP Host guard (421) in staging; the same 3 checks pass live on both hosts → **46/46** |
| Fail closed with production flags, OPA + risk engine unreachable | staging | **BLOCKED** (policy/risk `unavailable`, enforcing). VERIFIED |
| Code defaults (`OPA_ENFORCE=false`) | staging | outage is advisory. Unchanged; owner decision |
| Request-size cap | staging | 3 MB body → **413** (was 200 on 2026-10-13). VERIFIED |
| Malformed authorization certificate at the gate | live soak evidence (checkpoint 0051) | gate answered `DENY CERTIFICATE_INVALID` with a signed denial. VERIFIED (fail closed) |
| Enforcement test files | memory-bounded pytest | see PRODUCT_ACCEPTANCE_MATRIX row S-ENF-01 |

## Findings

- **E-17-01 (MEDIUM, peer d5, fix in progress in `fabric_control_plane.py`):** documented onboarding flow
  approve → resend.
  - Once, the resend was BLOCKED by a consensus timeout. That is correct fail-closed behaviour.
  - But the human approval had already been spent, so the customer had to approve again.
  - No unauthorized execution resulted. This is a usability and approval-accounting defect.
  - Reported by d5 (2 of 3 attempts ALLOWED as expected); not reproduced by this session.
- **E-17-02 (consensus-side, see DISTRIBUTED_SYSTEMS D-17-01):** a replica with a WAL hole hands out an error body
  instead of an authorization certificate. The gate rejected it (fail closed), so it caused denials, not bypass.

## Not tested

- Real customer agents and downstream systems: not authorized, and not wired to the hosted API.
- The MCPGate Kubernetes appliance, eBPF and seccomp: no cluster available.
- TOCTOU under concurrent policy change on live: needs a production tenant.

No authorization bypass, unauthorized execution or cross-tenant exposure was demonstrated.

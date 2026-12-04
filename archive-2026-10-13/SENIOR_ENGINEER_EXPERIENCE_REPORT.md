# Senior AI Engineer Experience Report

**HUMAN USABILITY VALIDATION REQUIRED.** No human participants took part. What follows is one automated agent
performing the tasks a senior engineer would, with task completion, errors and time recorded where measured.

| Task | Completed | Assistance needed | Time / errors | Notes |
|---|---|---|---|---|
| Understand what the three sites are | yes | reading AGENTS.md and deploy config | not timed | From outside it is not evident that all three domains are one server and one gateway |
| Find authoritative API documentation | yes | none | 1 dead end | `/docs/api` (advertised by the proof API) was a 404; the real reference is `/explore/api` and `/fabric/openapi.json`. Fixed, awaiting deploy |
| Sign up and get a key | yes (staging) | none | 1 call | The response prints exact next commands |
| First guarded call | yes (staging) | none | 5 calls, 0 errors | Hold -> approve with the owner key -> allowed. The "agent cannot approve itself" rule is explained in the signup response |
| Integrate over MCP | yes (live) | none | 4 calls, 0 errors | Standard JSON-RPC over SSE framing; 39 tools |
| Understand the enforcement boundary | partly | code reading required | | It takes reading the code to learn that the decision API does not sit in the execution path. This should be stated on the first page of the quickstart |
| Verify evidence independently | yes | none | 3 calls | Key endpoint is public and documents the signed message. Two signature mechanisms exist (HMAC and Ed25519), which is confusing |
| Reproduce a published verification | yes (live) | none | 2.3 s, 0 errors | Auditor kit: best experience of the campaign. One copy-paste command, honest verdict text, correct exit codes |
| Reproduce security and reliability tests | yes | sandboxing knowledge required | 574 + 668 + 177 tests | Running the suite safely needs care: tests can write `/app/data` and reach live services unless isolated. No documented "safe test" command exists |
| Diagnose a harmless failure | yes | none | | Staging MCP 421: cause identified (Host guard). The 401 and 422 messages were clear |
| Determine the deployed version | **no** | | | No build identifier is exposed |
| Stand up a local stack | yes | significant | 4 attempts | Not documented. Needed: private namespaces because about 127 gateway files reference `/app/data`, a writable source tree, and knowledge of the billing wiring. Gateway then starts in 16 s |
| Restore to known-good state | yes | none | | Staging state lived on tmpfs |
| Judge suitability for own deployment | partly | | | Limitations are published candidly (kit `KNOWN_LIMITATIONS.md`, "production_ready=False"), but AGENTS.md and some pages still carry contradicted statements (soak, RFC 8785, A+ grade) |

## Friction that would cost a senior engineer the most time
1. No documented local or staging environment; unsafe defaults for data paths.
2. Code-default enforcement flags differ from production (shadow versus enforce).
3. Canonical JSON is described as RFC 8785 but is not; an engineer writing a verifier in another language would lose time on floats and non-ASCII text.
4. No version identifier on responses.
5. Inventory noise: 2,185 "inventions", 8,324 "avenues", 100 "top products" against 175 catalog products and 105 services.

## What works well
Signup-to-first-decision guidance; error messages; the auditor kit; honest scope notes inside API responses
(`honest_note`, `scope_note`, `does_not_prove`); tenant isolation behaviour.

## Independent verification path that does not rely on vendor conclusions
1. `curl` the kit and verifier from the kit page; run with `python3 -I`; read `cain42_verify.py` first (single file).
2. Fetch `/fabric/decision-signing-key`; verify a record with any Ed25519 library: message = domain + 0x1F + digest hex.
3. Run `public-verifiers/verify_soak.py` on a published soak bundle.
4. Re-run TLC with `logs/tlc_good.cfg` and the two mutant configs.
Limit: every artifact and key in this path is served by the vendor. Independence requires an out-of-band trust
anchor or a third-party transparency log check (the kit offers a Rekor check, not run here).

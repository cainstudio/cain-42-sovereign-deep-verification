# Live Deployment Verification (production, read-only)

All observations: 2026-10-13 11:02–11:51 UTC, anonymous, GET/HEAD plus the public demo and MCP endpoints.
Script `logs/live_probe.py`, data `results/live_probe.json`.

## Deployment facts

| Fact | Observation |
|---|---|
| DNS | `cainstudio.online`, `mcpgate.online`, `clawx.click` all resolve to **45.76.60.231** (one Vultr VPS, atl) |
| Shared pipeline | one repository; cainstudio and mcpgate are the same FastAPI gateway (blue :8088, green :8098 behind Traefik); clawx static site on :8480 with API paths proxied to the gateway |
| Gateway version | no version endpoint or header is exposed; `/health` returns only `{"status":"healthy"}`. The deployed commit cannot be established from outside. Blue loads the working tree at start, so "deployed version" is whatever was on disk at the last restart |
| Cluster version | `/api/v1/live-cluster/status`: commit `6047ff1d`, image `sha256:3270c399…`, deployed 2026-09-26 |
| TLS/headers | HSTS `max-age=31536000; includeSubDomains`, per-response CSP nonce, `nosniff`, `X-Frame-Options: DENY` on every HTML 200 probed |

Finding: **no externally visible gateway build identifier.** A customer or auditor cannot tell which commit served a response.

## Route results (740 unique URLs)

| Kind | 200 | 401 | 404 | Other |
|---|---|---|---|---|
| Core routes (31 paths x 3 sites) | 74 | 0 | 19 | 0 |
| Product pages (175) | 175 | 0 | 0 | 0 |
| Product "open" links | 71 | 0 | 0 | 0 |
| Product docs / MCP / evidence links | 67 | 0 | 0 | 0 |
| Product API links | 4 | 15 | 0 | 0 |
| Service pages (105) | 105 | 0 | 0 | 0 |
| Service `/health` | 4 | 101 | 0 | 0 |
| Service `/openapi.json` | 0 | 101 | 4 | 0 |

- 0 connection errors, 0 5xx, slowest response 356 ms.
- 401s are correct: authenticated API and service routes refuse anonymous callers.
- 16 of the 19 core 404s are paths I guessed that nothing links to (for example `/contact`, `clawx.click/products`). 3 are the designed 404 test.
- Real defects: links **handed out by the product** that 404: `/docs/api`, `/docs/decision`, `/docs/enforcement`, `/proof/conformance` (from `/api/v1/proof/*`) and "the address on /contact" in the signup 429. Fixed in the repo, awaiting deploy.
- 4 gateway-served services answer `/health` publicly but have no `/openapi.json` (the response explains why). Minor inconsistency.

## Interactions exercised on production

| Interaction | Result |
|---|---|
| `POST /fabric/try` (public demo, throwaway tenant) | 200, `REQUIRE_APPROVAL`, 17-stage chain, signed record |
| `POST mcpgate.online/mcp` initialize, tools/list, tools/call `list_services`, unknown method | all correct; 39 tools |
| `/fabric/decision-signing-key` on 3 sites | identical key; signature verifies |
| Auditor kit 8.3.2 download + verify | 56/56 |
| 3 MB body to `/fabric/try` | 200 in 80 ms (the demo does not process the body) |

## Not exercised on production (by design)

Account creation, checkout, paid tiers, any keyed service operation, approvals, agent keys. These were run only in
the isolated staging stack (FIVE_ACTOR_ACCEPTANCE_REPORT.md). A passing staging test is not proof the live
deployment runs the same code: staging ran the working tree at about 11:15 UTC.

## Not verified

Browser rendering, console errors, responsive layout, accessibility, forms and menus. A peer session ran a
Playwright/axe crawl in parallel; its results are not reproduced here.

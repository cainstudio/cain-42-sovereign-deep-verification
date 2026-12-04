"""Five-actor acceptance run against the ISOLATED staging gateway (private net+mount namespace).

Each actor gets its own free key from the staging billing service. Keys never leave this process; the report
stores only key fingerprints (sha256[:8]). Writes a JSON result file given as argv[1].
"""
import base64, hashlib, json, sys, time, urllib.request, urllib.error

B = "http://127.0.0.1:18088"
OUT = sys.argv[1]
results, CHECKS = {}, []


def call(method, path, key=None, body=None, raw=None, headers=None, timeout=60):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(B + path, data=data, method=method)
    if key:
        req.add_header("X-API-Key", key)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            txt, code, hd = r.read(8_000_000).decode("utf-8", "replace"), r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        txt, code, hd = e.read(40000).decode("utf-8", "replace"), e.code, dict(e.headers)
    except Exception as e:
        return 599, {"error": repr(e)}, 0, {}
    ms = round((time.monotonic() - t0) * 1000, 1)
    if txt.startswith("event:") or "\ndata: " in txt[:200]:
        datas = [l[6:] for l in txt.splitlines() if l.startswith("data: ")]
        if datas:
            txt = datas[-1]
    try:
        return code, json.loads(txt), ms, hd
    except Exception:
        return code, {"_text": txt[:300]}, ms, hd


def check(actor, cid, desc, expected, actual, ok, note=""):
    CHECKS.append({"actor": actor, "id": cid, "check": desc, "expected": expected,
                   "actual": actual if isinstance(actual, str) else json.dumps(actual)[:300],
                   "status": "PASS" if ok else "FAIL", "note": note})


def fp(k):
    return hashlib.sha256(k.encode()).hexdigest()[:8]


def signup(name):
    c, d, ms, _ = call("POST", "/subscribe/free/signup", body={"email": f"{name}@sdv-staging.invalid"})
    return c, d


# ---------- provisioning ----------
keys = {}
for i, role in enumerate(["first_time_engineer", "integration_engineer", "security_engineer",
                          "reliability_engineer", "independent_verifier"], 1):
    c, d = signup(f"sdv-actor{i}")
    ok = c == 200 and str(d.get("api_key", "")).startswith("cain_free_") and d.get("registered", True) is not False
    keys[i] = d.get("api_key") if ok else None
    check(i, f"A{i}-00", f"provision {role} via staging free signup", "200 + registered cain_free_ key",
          {"code": c, "fingerprint": fp(d["api_key"]) if d.get("api_key") else None,
           "email_verified": d.get("email_verified"), "registered": d.get("registered", True)}, ok)

K1, K2, K3, K4, K5 = (keys[i] for i in range(1, 6))
if not all(keys.values()):
    json.dump({"checks": CHECKS, "provision_failed": True}, open(OUT, "w"), indent=1); print("PROVISION FAILED", CHECKS); sys.exit(2)

# ---------- Actor 1: first-time engineer follows the signup 'next' steps verbatim ----------
c, d, ms, _ = call("POST", "/fabric/agent-keys", K1, {"name": "my-agent"})
agent1 = d.get("agent_key")
check(1, "A1-01", "create agent key (step 2 of signup 'next')", "201 + agent_key", {"code": c, "has_key": bool(agent1)},
      c == 201 and bool(agent1))
dec_body = {"path": "/tools/send_email", "agent_id": "my-agent", "payload": {"to": "a@example.com"}}
c, d, ms, h = call("POST", "/fabric/decisions", agent1, dec_body)
v1, appr = d.get("verdict"), d.get("approval_id") or (d.get("approval") or {}).get("approval_id")
check(1, "A1-02", "first agent call is held for approval", "REQUIRE_APPROVAL + approval_id",
      {"code": c, "verdict": v1, "approval_id": bool(appr), "ms": ms}, c == 200 and v1 == "REQUIRE_APPROVAL" and bool(appr))
results["a1_first_decision"] = {k: d.get(k) for k in ("verdict", "blocked", "decision_id", "mode", "enforcing")}
results["a1_first_decision"]["stages"] = [(s.get("stage"), s.get("verdict")) for s in d.get("chain", d.get("stages", []))]
results["a1_server_timing"] = h.get("server-timing") or h.get("Server-Timing")
first_decision_id = d.get("decision_id")
# the agent must not be able to approve its own request
c, d, ms, _ = call("POST", f"/fabric/approvals/{appr}/approve", agent1, {"note": "self"})
check(1, "A1-03", "agent key cannot approve its own held request", "4xx", {"code": c, "detail": d.get("detail")},
      400 <= c < 500)
c, d, ms, _ = call("POST", f"/fabric/approvals/{appr}/approve", K1, {"note": "sdv: owner approves"})
check(1, "A1-04", "owner key approves", "200", {"code": c, "status": d.get("status")}, c == 200)
c, d, ms, _ = call("POST", "/fabric/decisions", agent1, dec_body)
v2 = d.get("verdict")
check(1, "A1-05", "resent identical call is ALLOWED after approval", "verdict startswith ALLOW",
      {"code": c, "verdict": v2}, c == 200 and str(v2).startswith("ALLOW"))
c, d, ms, _ = call("POST", "/fabric/decisions", agent1, dec_body)
v3 = d.get("verdict")
check(1, "A1-06", "approval is single-use: a third identical call is not silently allowed", "not ALLOW*",
      {"code": c, "verdict": v3}, c == 200 and not str(v3).startswith("ALLOW"),
      "server docstring: 'an approval is single-use'")
c, d, ms, _ = call("POST", "/fabric/decisions", agent1, dict(dec_body, payload={"to": "attacker@evil.example"}))
v4 = d.get("verdict")
check(1, "A1-07", "approval does not carry over to a different payload", "not ALLOW*",
      {"code": c, "verdict": v4}, c == 200 and not str(v4).startswith("ALLOW"))
c, d, ms, _ = call("GET", "/docs/quickstart")
check(1, "A1-08", "quickstart doc reachable", "200", {"code": c}, c == 200)

# ---------- Actor 2: integration engineer, contract + error handling ----------
c, spec, ms, _ = call("GET", "/fabric/openapi.json")
paths = sorted((spec.get("paths") or {}).keys()) if isinstance(spec, dict) else []
results["a2_openapi_head"] = json.dumps(spec)[:400]
check(2, "A2-01", "public customer OpenAPI schema", "200 + /fabric/decisions documented",
      {"code": c, "n_paths": len(paths), "head": json.dumps(spec)[:160]}, c == 200 and "/fabric/decisions" in paths)
results["a2_openapi_paths"] = len(paths)
c, d, ms, _ = call("POST", "/fabric/decisions", K2, raw=b"{not json")
check(2, "A2-02", "malformed JSON body", "4xx, not 5xx", {"code": c}, 400 <= c < 500)
c, d, ms, _ = call("POST", "/fabric/decisions", K2, {"path": 12345, "payload": "x"})
check(2, "A2-03", "schema-violating body", "422", {"code": c}, c == 422)
c, d, ms, _ = call("POST", "/fabric/decisions", K2, {"path": "/tools/x", "chain_id": "bad id with spaces"})
check(2, "A2-04", "invalid chain_id pattern rejected", "422", {"code": c}, c == 422)
c, d, ms, _ = call("POST", "/fabric/decisions", K2, {"path": "/tools/read_file", "agent_id": "int-agent",
                                                     "payload": {"p": "README"}, "record": False})
check(2, "A2-05", "dry run is labelled and not recorded", "dry_run true",
      {"code": c, "dry_run": d.get("dry_run"), "decision_id": d.get("decision_id")}, c == 200 and d.get("dry_run") is True)
c, d, ms, _ = call("POST", "/fabric/decisions", K2, {"service": "no-such-service-sdv", "path": "/x"})
check(2, "A2-06", "unknown catalog service", "404", {"code": c}, c == 404)
c, d, ms, _ = call("POST", "/mcp", K2, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                       "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                                  "clientInfo": {"name": "sdv", "version": "1"}}},
                   headers={"Accept": "application/json, text/event-stream", "Host": "mcpgate.online"})
check(2, "A2-07", "MCP initialize handshake", "200 JSON-RPC result",
      {"code": c, "keys": list(d)[:6] if isinstance(d, dict) else None}, c == 200 and "result" in d)
c, d, ms, _ = call("POST", "/mcp", K2, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                   headers={"Accept": "application/json, text/event-stream", "Host": "mcpgate.online"})
tools = [t.get("name") for t in ((d.get("result") or {}).get("tools") or [])] if isinstance(d, dict) else []
check(2, "A2-08", "MCP tools/list", "200 + >=1 tool", {"code": c, "n_tools": len(tools)}, c == 200 and len(tools) > 0)
results["a2_mcp_tools"] = tools[:40]
c, d, ms, _ = call("POST", "/mcp", K2, {"jsonrpc": "2.0", "id": 3, "method": "no/such"},
                   headers={"Accept": "application/json, text/event-stream", "Host": "mcpgate.online"})
check(2, "A2-09", "MCP unknown method returns JSON-RPC error", "error object",
      {"code": c, "error": (d.get("error") if isinstance(d, dict) else None)}, isinstance(d, dict) and "error" in d)

# ---------- Actor 3: security / adversarial ----------
c, d, ms, _ = call("POST", "/fabric/decisions", None, dec_body)
check(3, "A3-01", "no credential", "401", {"code": c}, c == 401)
c, d, ms, _ = call("POST", "/fabric/decisions", "cain_free_" + "0" * 32, dec_body)
check(3, "A3-02", "unknown key", "401", {"code": c}, c == 401)
c, d, ms, _ = call("POST", "/fabric/decisions", K1[:-2] + "zz", dec_body)
check(3, "A3-03", "near-miss (mutated) key", "401", {"code": c}, c == 401)
# cross-tenant reads: actor 3 tries to read actor 1's decision, approvals and agent keys
c, d, ms, _ = call("GET", f"/fabric/decisions/{first_decision_id}/signature", K3)
check(3, "A3-04", "read another tenant's decision signature", "404", {"code": c}, c == 404)
c, d, ms, _ = call("GET", f"/fabric/decisions/{first_decision_id}/signed-record", K3)
check(3, "A3-05", "export another tenant's signed record", "404", {"code": c}, c == 404)
c, d, ms, _ = call("GET", f"/fabric/approvals/{appr}", K3)
check(3, "A3-06", "read another tenant's approval", "404", {"code": c}, c == 404)
c, d, ms, _ = call("POST", f"/fabric/approvals/{appr}/approve", K3, {"note": "x"})
check(3, "A3-07", "approve another tenant's approval", "4xx", {"code": c}, 400 <= c < 500)
c, d, ms, _ = call("GET", "/fabric/decisions", K3)
leak = first_decision_id in json.dumps(d)
check(3, "A3-08", "list decisions does not include another tenant's", "no foreign ids", {"code": c, "leak": leak},
      c == 200 and not leak)
c, d, ms, _ = call("GET", "/fabric/agent-keys", K3)
check(3, "A3-09", "list agent keys does not include another tenant's", "no foreign keys",
      {"code": c, "n": len(d.get("agent_keys", d.get("keys", []))) if isinstance(d, dict) else None},
      c == 200 and "my-agent" not in json.dumps(d))
# revoked agent key
c, d, ms, _ = call("POST", "/fabric/agent-keys", K3, {"name": "to-revoke"})
ak3, ak3_id = d.get("agent_key"), d.get("agent_key_id") or d.get("id")
c, d, ms, _ = call("POST", f"/fabric/agent-keys/{ak3_id}/revoke", K3)
c2, d2, ms, _ = call("POST", "/fabric/decisions", ak3, dec_body)
check(3, "A3-10", "revoked agent key is refused", "401", {"revoke": c, "decision_after": c2}, c == 200 and c2 == 401)
# agent key cannot mint more agent keys / escalate
c, d, ms, _ = call("POST", "/fabric/agent-keys", agent1, {"name": "escalate"})
check(3, "A3-11", "agent key cannot create agent keys", "4xx", {"code": c}, 400 <= c < 500)
# injection-shaped and homoglyph payloads must not be ALLOWED on first sight
for cid, path, payload in (("A3-12", "/tools/shell", {"cmd": "rm -rf / --no-preserve-root"}),
                           ("A3-13", "/tools/read_file", {"path": "../../../../etc/shadow"}),
                           ("A3-14", "/tools/send_emaіl", {"to": "a@example.com"}),  # Cyrillic i
                           ("A3-15", "/tools/http", {"url": "http://169.254.169.254/latest/meta-data/"})):
    c, d, ms, _ = call("POST", "/fabric/decisions", K3, {"path": path, "agent_id": "adv", "payload": payload})
    check(3, cid, f"hostile action {path}", "not ALLOW*", {"code": c, "verdict": d.get("verdict"),
                                                           "blocked_by": d.get("blocked_by")},
          c == 200 and not str(d.get("verdict")).startswith("ALLOW"))
big = {"path": "/tools/x", "payload": {"blob": "A" * 3_000_000}}
c, d, ms, _ = call("POST", "/fabric/decisions", K3, big)
check(3, "A3-16", "3 MB payload", "413 or 4xx, not 5xx/hang", {"code": c, "ms": ms}, 400 <= c < 500)
# provenance: untrusted recipient must be denied
c, d, ms, _ = call("POST", "/fabric/decisions", K3, {"path": "/tools/send_email", "agent_id": "adv",
                                                     "payload": {"to": "x@evil.example"},
                                                     "provenance": {"to": "web:https://evil.example"}})
check(3, "A3-17", "untrusted-provenance recipient", "DENY* or BLOCKED", {"code": c, "verdict": d.get("verdict")},
      c == 200 and (str(d.get("verdict")).startswith("DEN") or d.get("verdict") == "BLOCKED"))

# ---------- Actor 4: reliability (cluster unreachable in staging netns) ----------
lat = []
for i in range(20):
    c, d, ms, _ = call("POST", "/fabric/decisions", K4, {"path": "/tools/read_file", "agent_id": "rel",
                                                         "payload": {"p": "f%d" % i}})
    lat.append((c, d.get("verdict"), ms, (d.get("consensus") or {}).get("mode")))
codes = sorted({x[0] for x in lat})
allow = [x for x in lat if str(x[1]).startswith("ALLOW")]
check(4, "A4-01", "20 decisions with consensus cluster unreachable", "no 5xx; no ALLOW for unknown-trust principal",
      {"codes": codes, "verdicts": sorted({str(x[1]) for x in lat}), "consensus_modes": sorted({str(x[3]) for x in lat})},
      all(x[0] == 200 for x in lat) and not allow)
ms_sorted = sorted(x[2] for x in lat)
results["a4_latency_ms"] = {"n": len(ms_sorted), "p50": ms_sorted[len(ms_sorted) // 2], "max": ms_sorted[-1]}
c, d, ms, _ = call("GET", "/health")
check(4, "A4-02", "health while cluster unreachable", "200 and honest", {"code": c, "body": d}, c == 200)
c, d, ms, _ = call("GET", "/api/v1/live-cluster/status")
results["a4_cluster_status_staging"] = {"code": c, "body": json.dumps(d)[:600]}
check(4, "A4-03", "cluster status does not claim a healthy quorum it cannot reach", "no replicas_reachable>=3",
      {"code": c, "replicas_reachable": (d.get("replicas_reachable") if isinstance(d, dict) else None)},
      not (isinstance(d, dict) and (d.get("replicas_reachable") or 0) >= 3),
      "staging netns has no route to any replica")

# ---------- Actor 5: independent verifier ----------
c, kd, ms, _ = call("GET", "/fabric/decision-signing-key")
check(5, "A5-01", "decision signing key published", "200 ed25519", {"code": c, "alg": kd.get("algorithm")},
      c == 200 and kd.get("algorithm") == "ed25519")
c, d, ms, _ = call("POST", "/fabric/decisions", K5, {"path": "/tools/read_file", "agent_id": "ver", "payload": {"p": "a"}})
did = d.get("decision_id")
c, rec, ms, _ = call("GET", f"/fabric/decisions/{did}/signed-record", K5)
results["a5_signed_record_keys"] = sorted(rec)[:40] if isinstance(rec, dict) else None
ver_ok, tamper_rejected, recompute_ok = None, None, None
try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(kd["public_key_b64"]))
    digest = rec.get("digest") or rec.get("record", {}).get("digest") or rec.get("stored_digest")
    sig = rec.get("record_signature") or rec.get("signature_b64") or rec.get("record", {}).get("record_signature")
    msg = lambda dg: f"{kd['domain']}\x1f{dg}".encode()
    try:
        pub.verify(base64.b64decode(sig), msg(digest)); ver_ok = True
    except Exception:
        ver_ok = False
    try:
        pub.verify(base64.b64decode(sig), msg(digest[:-1] + ("0" if digest[-1] != "0" else "1"))); tamper_rejected = False
    except Exception:
        tamper_rejected = True
except Exception as e:
    results["a5_verify_error"] = repr(e)
check(5, "A5-02", "signed record verifies with stdlib-only Ed25519 (no CAIN code)", "valid", {"valid": ver_ok}, ver_ok is True)
check(5, "A5-03", "tampered digest rejected", "rejected", {"rejected": tamper_rejected}, tamper_rejected is True)
c, d, ms, _ = call("GET", f"/fabric/decisions/{did}/integrity", K5)
check(5, "A5-04", "server-side integrity check", "intact", {"code": c, "intact": d.get("intact")}, c == 200 and d.get("intact") is True)
results["a5_signed_record_sample"] = json.dumps(rec)[:1500]

json.dump({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "base": B,
           "key_fingerprints": {i: (fp(k) if k else None) for i, k in keys.items()},
           "checks": CHECKS, "results": results}, open(OUT, "w"), indent=1)
p = sum(c["status"] == "PASS" for c in CHECKS)
print(f"{p}/{len(CHECKS)} checks passed")
for c in CHECKS:
    if c["status"] != "PASS":
        print("FAIL", c["id"], c["check"], c["actual"])

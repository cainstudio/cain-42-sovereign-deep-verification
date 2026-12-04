"""Production enforcement flags, policy (OPA) and risk engines UNREACHABLE: an approved action must not be allowed."""
import json, sys, urllib.request, urllib.error
B = "http://127.0.0.1:18088"
def call(m, p, k=None, b=None):
    r = urllib.request.Request(B + p, data=json.dumps(b).encode() if b is not None else None, method=m,
                               headers={"Content-Type": "application/json", **({"X-API-Key": k} if k else {})})
    try:
        with urllib.request.urlopen(r, timeout=60) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
c, d = call("POST", "/subscribe/free/signup", b={"email": "sdv-failclosed@sdv-staging.invalid"}); K = d["api_key"]
c, d = call("POST", "/fabric/agent-keys", K, {"name": "a"}); A = d["agent_key"]
body = {"path": "/tools/send_email", "agent_id": "a", "payload": {"to": "a@example.com"}}
out = {}
c, d = call("POST", "/fabric/decisions", A, body)
st = lambda d: {s["stage"]: [s["verdict"], s.get("enforcing")] for s in d.get("chain", d.get("stages", []))}
out["first"] = {"code": c, "verdict": d.get("verdict"), "blocked": d.get("blocked"), "policy": st(d).get("policy"), "risk": st(d).get("risk")}
appr = d.get("approval_id") or (d.get("approval") or {}).get("approval_id")
if appr:
    c2, d2 = call("POST", f"/fabric/approvals/{appr}/approve", K, {"note": "sdv"})
    c, d = call("POST", "/fabric/decisions", A, body)
    out["after_approval"] = {"approve_code": c2, "code": c, "verdict": d.get("verdict"), "blocked": d.get("blocked"),
                             "policy": st(d).get("policy"), "risk": st(d).get("risk"), "blocked_by": d.get("blocked_by")}
c, s = call("GET", "/fabric/status", K)
out["status_mode"] = {k: s.get(k) for k in ("mode", "enforcing", "enforce", "opa_enforce") if isinstance(s, dict)}
final = (out.get("after_approval") or out["first"])["verdict"]
out["fail_closed"] = not str(final).startswith("ALLOW")
json.dump(out, open(sys.argv[1], "w"), indent=1); print(json.dumps(out, indent=1))

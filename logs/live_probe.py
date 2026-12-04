"""Bounded, read-only live probe of the three CAIN-42 sites (GET/HEAD only, no credentials, 4 threads).

Writes results/live_probe.json. Records status, final URL, content-type, latency, size and key security headers.
Also probes every hosted service's /health and /openapi.json and every catalog product's 'open' link.
"""
import concurrent.futures as cf, json, sys, time, urllib.request, urllib.error, ssl, hashlib

OUT = sys.argv[1]
SITES = ["https://cainstudio.online", "https://mcpgate.online", "https://clawx.click"]
CORE = ["/", "/health", "/pricing", "/docs", "/docs/start", "/docs/quickstart", "/faq", "/start", "/products",
        "/proof", "/verification-center/", "/manifest.json", "/.well-known/cain-keys.json",
        "/.well-known/security.txt", "/robots.txt", "/sitemap.xml", "/openapi.json", "/docs/api", "/status",
        "/slo", "/changelog", "/security", "/contact", "/signup", "/console", "/sandbox", "/llms.txt",
        "/fabric/argus/status", "/fabric/invariants/verify-all", "/clawx-status.json", "/does-not-exist-sdv"]
HDRS = ["strict-transport-security", "content-security-policy", "x-content-type-options", "x-frame-options",
        "referrer-policy", "server", "x-cain-version", "x-cain-release", "server-timing"]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None

def fetch(url, accept="*/*", follow=True, maxbytes=400_000):
    t0 = time.monotonic()
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "cain-sdv-probe/1.0 (owner audit)"})
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    try:
        r = opener.open(req, timeout=25)
        body = r.read(maxbytes)
        code, final, h = r.status, r.geturl(), {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        body = e.read(20000)
        code, final, h = e.code, url, {k.lower(): v for k, v in e.headers.items()}
    except Exception as e:
        return {"url": url, "code": 0, "error": repr(e)[:200], "ms": int((time.monotonic() - t0) * 1000)}
    return {"url": url, "code": code, "final": final, "ms": int((time.monotonic() - t0) * 1000),
            "ctype": h.get("content-type", ""), "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
            "headers": {k: h[k][:200] for k in HDRS if k in h}, "location": h.get("location"),
            "head": body[:300].decode("utf-8", "replace")}

def main():
    jobs = []
    for s in SITES:
        for p in CORE:
            jobs.append(("core", s + p, "text/html,application/json;q=0.9,*/*;q=0.8"))
    eco = json.load(open("/root/cain-studio-platform/platform-gateway/frontend/cain-ecosystem.json"))
    for sv in eco["services"]:
        jobs.append(("svc_health", "https://cainstudio.online/%s/health" % sv["slug"], "application/json"))
        jobs.append(("svc_openapi", "https://cainstudio.online/%s/openapi.json" % sv["slug"], "application/json"))
        jobs.append(("svc_page", sv["page"], "text/html"))
    for p in eco["products"]:
        for kind, link in (p.get("links") or {}).items():
            if isinstance(link, str) and link.startswith("http"):
                jobs.append(("product_" + kind, link, "text/html,*/*"))
        if p.get("page"):
            jobs.append(("product_page", p["page"], "text/html"))
    seen, uniq = set(), []
    for j in jobs:
        if j[1] not in seen:
            seen.add(j[1]); uniq.append(j)
    res = []
    with cf.ThreadPoolExecutor(4) as ex:
        futs = {ex.submit(fetch, u, a): (k, u) for k, u, a in uniq}
        for f in cf.as_completed(futs):
            r = f.result(); r["kind"] = futs[f][0]; res.append(r)
    json.dump({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "n": len(res),
               "results": sorted(res, key=lambda r: (r["kind"], r["url"]))}, open(OUT, "w"), indent=1)
    print("probed", len(res))

main()

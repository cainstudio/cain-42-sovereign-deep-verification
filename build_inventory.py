#!/usr/bin/env python3
"""Builds MASTER_PRODUCT_INVENTORY.csv from the repository's own catalogs plus this campaign's probe results.

Sources (union): cain-ecosystem.json (175 products, 105 hosted services), TOP100_PRODUCT_REGISTRY.json,
product_registry.json, the live MCP tools/list, and artifacts/ip/CAIN42_INVENTION_ATLAS.json.
States are assigned mechanically from evidence gathered on the date in SDV_DATE (default 2026-10-13; re-run 2026-10-17); nothing is promoted without a test.
Re-run: python3 artifacts/sovereign-deep-verification/build_inventory.py
"""
import collections, csv, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent
import os
R = Path(os.environ.get("SDV_RESULTS", OUT / "results"))
DATE = os.environ.get("SDV_DATE", "2026-10-13")
eco = json.loads((ROOT / "platform-gateway/frontend/cain-ecosystem.json").read_text())
top = json.loads((ROOT / "platform-gateway/frontend/TOP100_PRODUCT_REGISTRY.json").read_text())
reg = json.loads((ROOT / "platform-gateway/product_registry.json").read_text())
atlas = json.loads((ROOT / "artifacts/ip/CAIN42_INVENTION_ATLAS.json").read_text())["entries"]
probe = {r["url"]: r for r in json.loads((R / "live_probe.json").read_text())["results"]}
mcp = json.loads((R / "mcp_live.json").read_text())

# surfaces this campaign exercised end to end (five-actor staging run, live MCP, kit reproduction, signature check)
DEEP = {"sandbox": "live /fabric/try decision + independent Ed25519 record-signature check",
        "approvals": "staging A1-02..A1-07: hold, self-approval refused, owner approve, single-use, payload binding",
        "decision-api": "staging A1/A2/A3/A5 decision API checks",
        "api-keys": "staging A1-01, A3-10, A3-11 (agent keys: create, revoke, no escalation)",
        "signing-key": "decision-signing key fetched from 3 sites; signature verified with plain cryptography; tamper rejected",
        "mcp-server": f"live initialize / tools/list ({mcp['n_tools']}) / unknown method / tools/call"}
rows = []


def add(**k):
    base = dict.fromkeys(["ID", "Name", "Category", "Product", "Claimed Capability", "Implementation Location",
                          "Dependencies", "Test Status", "Evidence", "Limitations", "Implementation State",
                          "Grade", "Cross-Reference"], "")
    base.update(k); rows.append(base)


def code_of(url):
    r = probe.get(url); return r["code"] if r else None


for p in eco["products"]:
    links = p.get("links") or {}
    codes = {k: code_of(v) for k, v in links.items() if isinstance(v, str)}
    page = code_of(p.get("page", ""))
    deep = DEEP.get(p["slug"])
    if p["status"] == "plan":
        state, grade = "Planned", "n/a (planned)"
    elif p["status"] == "dev":
        state, grade = "Partially implemented", "NOT VERIFIED"
    elif deep:
        state, grade = "Implemented and verified", "A++ (see acceptance matrix)"
    else:
        state, grade = "Implemented but incompletely tested", "NOT VERIFIED beyond reachability"
    add(ID="PRD-" + p["slug"], Name=p["name"], Category=p.get("category", ""), Product=p.get("group", ""),
        **{"Claimed Capability": p.get("plain", ""), "Implementation Location": "; ".join(p.get("sources") or []),
           "Test Status": deep or ("live GET of catalog page %s; links %s" % (page, codes)),
           "Evidence": "results/live_probe.json" + ("; results/five_actor_staging.json" if deep else ""),
           "Limitations": "catalog status=%s; HTTP 200/401 shows reachability and auth gating, not function" % p["status"],
           "Implementation State": state, "Grade": grade})

for s in eco["services"]:
    h = code_of("https://cainstudio.online/%s/health" % s["slug"])
    add(ID="SVC-" + s["slug"], Name=s["name"], Category="Hosted service / " + s.get("domain", ""),
        Product="Hosted catalog (%s tier)" % s.get("tier", ""),
        **{"Claimed Capability": s.get("plain", ""), "Implementation Location": "deploy/catalog (container), gateway route /%s/*" % s["slug"],
           "Dependencies": "API key; billing entitlement",
           "Test Status": "anonymous GET /%s/health -> %s; page -> %s" % (s["slug"], h, code_of(s["page"])),
           "Evidence": "results/live_probe.json",
           "Limitations": "operations were NOT called in this campaign (no production key was created); "
                          "a peer session's keyed smoke run (105/105 health, 554 operations, 2026-10-13) is prior evidence, not reproduced here",
           "Implementation State": "Implemented but incompletely tested",
           "Grade": "NOT VERIFIED beyond auth gating" if h == 401 else "NOT VERIFIED beyond health"})

by_src = collections.defaultdict(list)
for a in atlas:
    by_src[Path(a.get("source", "")).name].append(a["id"])
title_norm = collections.Counter(re.sub(r"[^a-z0-9]+", " ", a["title"].lower()).strip()[:60] for a in atlas)

for t in top["products"]:
    src = (t.get("underlying_implementation") or {}).get("source_file", "")
    xs = by_src.get(Path(src).name, [])
    add(ID="TOP-%03d" % t["rank"], Name=t["name"], Category="Top-100 commercial registry", Product=t.get("family", ""),
        **{"Claimed Capability": (t.get("grade_rationale") or "")[:200], "Implementation Location": src,
           "Test Status": "publisher's own readiness grade %s; not re-tested individually" % t.get("readiness_grade"),
           "Evidence": "platform-gateway/frontend/TOP100_PRODUCT_REGISTRY.json",
           "Limitations": "the registry's grade is self-assigned",
           "Implementation State": "Duplicate or overlapping entry" if xs else "Implemented but incompletely tested",
           "Grade": "publisher grade %s (not independently verified)" % t.get("readiness_grade"),
           "Cross-Reference": "same source file as " + ",".join(xs[:3]) if xs else ""})

for p in reg["products"]:
    add(ID="REG-" + p["slug"], Name=p["name"], Category="Gateway product registry", Product="platform-gateway/product_registry.json",
        **{"Claimed Capability": p.get("description", "")[:200], "Implementation Location": "platform-gateway",
           "Test Status": "not re-tested individually", "Evidence": "product_registry.json",
           "Implementation State": "Duplicate or overlapping entry",
           "Limitations": "overlaps the ecosystem catalog entries of the same name", "Grade": "see PRD-/SVC- rows",
           "Cross-Reference": "PRD-%s / SVC-%s" % (p["slug"], p["slug"])})

for name in mcp["tools"]:
    add(ID="MCP-" + name, Name=name, Category="MCP tool (mcpgate.online/mcp)", Product="MCPGate",
        **{"Claimed Capability": "listed by tools/list", "Implementation Location": "platform-gateway (MCP server)",
           "Test Status": f"listed live {DATE}" + ("; tools/call executed OK" if name == "list_services" else "; not called"),
           "Evidence": "results/mcp_live.json",
           "Implementation State": "Implemented and verified" if name == "list_services" else "Implemented but incompletely tested",
           "Grade": "A++" if name == "list_services" else "NOT VERIFIED beyond listing"})

# KEYSTONE family (homepage products, incl. #101-106 added 2026-10-16): not in any catalog file above.
ks_file = R / "keystone_family_live.json"
for prefix, row in (json.loads(ks_file.read_text()) if ks_file.is_file() else {}).items():
    served = row.get("verify", {}).get("valid") is True or row.get("ledger", {}).get("valid") is True
    add(ID="KS-" + prefix, Name=prefix, Category="KEYSTONE product (detect, act, prove, sign)", Product="CAIN Studio",
        **{"Claimed Capability": "deterministic detector + frontier-model fix + sandboxed independent test + signed record",
           "Implementation Location": "keystone/ + platform-gateway/routers/*keystone*",
           "Test Status": f"live GET samples/public-key/runs/latest {DATE}; server-side "
                          + ("verify of latest run" if "verify" in row else "ledger verify"),
           "Evidence": "results/keystone_family_live.json",
           "Limitations": "server-side verify is the vendor checking itself; no offline re-verification of a run "
                          "bundle and no new run (needs the model actor) in this campaign",
           "Implementation State": "Implemented but incompletely tested" if served else "Unknown",
           "Grade": "NOT VERIFIED end to end"})

import hashlib


def _h(src):
    f = ROOT / src
    return hashlib.sha256(f.read_bytes()).hexdigest() if src and f.is_file() else "missing:" + src


content = {a["id"]: _h(a.get("source", "")) for a in atlas}
seen_base = collections.Counter(content.values())   # identical file CONTENT, not merely the same file name
for a in atlas:
    base = Path(a.get("source", "")).name
    tn = re.sub(r"[^a-z0-9]+", " ", a["title"].lower()).strip()[:60]
    dup = (seen_base[content[a["id"]]] > 1 and not content[a["id"]].startswith("missing:")) or title_norm[tn] > 1
    missing = content[a["id"]].startswith("missing:")
    if missing:
        state = "Contradicted by observed behavior"
    elif dup:
        state = "Duplicate or overlapping entry"
    elif a.get("has_tests"):
        state = "Implemented but incompletely tested"
    else:
        state = "Unknown"
    add(ID=a["id"], Name=a["title"][:120], Category="Invention atlas / " + a.get("tier", ""), Product=a.get("domain", ""),
        **{"Claimed Capability": (a.get("summary") or "")[:200], "Implementation Location": a.get("source", ""),
           "Test Status": "%d test file(s) reference the module; not re-run per entry" % len(a.get("test_files") or []),
           "Evidence": "; ".join((a.get("test_files") or [])[:3]),
           "Limitations": "one atlas entry = one source module; novelty/patentability NOT assessed; "
                          "the title is the module docstring, not a claim reviewed against prior art",
           "Implementation State": state, "Grade": "NOT VERIFIED (mechanism not individually demonstrated)",
           "Cross-Reference": ("source file no longer exists at this path" if missing else ("byte-identical source or identical title shared with %d other entr(y/ies)" % (max(seen_base[content[a["id"]]], title_norm[tn]) - 1)) if dup else "")})

with open(OUT / "MASTER_PRODUCT_INVENTORY.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
cnt = collections.Counter((r["ID"].split("-")[0], r["Implementation State"]) for r in rows)
summary = {"total_rows": len(rows), "by_source_and_state": {"%s | %s" % k: v for k, v in sorted(cnt.items())},
           "by_state": dict(collections.Counter(r["Implementation State"] for r in rows)),
           "by_source": dict(collections.Counter(r["ID"].split("-")[0] for r in rows))}
(R / "inventory_summary.json").write_text(json.dumps(summary, indent=1))
print(json.dumps(summary, indent=1))

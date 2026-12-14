"""Compare a loopback HTTP service with the Phase 05 records and offline demo.

Run from the repository root with python -m scripts.check_service PORT.
This check uses no application models, web framework or client libraries.
"""
import argparse
import contextlib
import hashlib
import http.client
import io
import json
from pathlib import Path
import re
from urllib.parse import urlencode

from policy.verify import COMPLETED, verify

DOCS = Path(__file__).resolve().parents[1]/"docs"
ROUTE = "/api/v1/scenario"
POLICIES = ("U", "R", "random")


def estimate(record):
    return {"point": record["point"], "ci": record["ci"]}


def reference_grid():
    """Independently project the frozen output files without invoking the pricing code."""
    with contextlib.redirect_stdout(io.StringIO()):
        data, _, economics = verify(DOCS/"phase05")
    result = {}
    for pct in (5, 10, 20, 40):
        raw = data["raw"][str(pct)]
        for rate in (0, 0.25, 0.5, 1, 2):
            methods = {}
            for name in data["methods"]:
                if name in data["identical_clipped"]:
                    continue
                budget = data["methods"][name]["budgets"][str(pct)]
                prices = {}
                for p in POLICIES:
                    cases = economics[name][str(pct)][p]
                    item, = (case for case in cases if case["ratio"] == rate/100)
                    prices[p] = dict(
                        gain=budget[p]["gain"]["point"], spend=item["spend"], net=item["net"],
                        interval=item["ci"], break_even_ratio=item["break_even_ratio"],
                        cost_per_incremental=item["cost_per_incremental"])
                methods[name] = dict(
                    u_minus_r=estimate(budget["U_minus_R"]),
                    u_minus_random=estimate(budget["U"]["vs_random"]),
                    r_minus_random=estimate(budget["R"]["vs_random"]), policies=prices)
            result[f"{pct}/{rate}"] = dict(
                receipt=COMPLETED, unit="per_10000_eligible", hypothetical=True,
                n=data["n"], primary_capacity=20, primary=estimate(data["raw"]["20"]["D"]),
                inputs=dict(capacity=pct, value=1.0, cost=rate/100), methods=methods,
                current=dict(slots=raw["k"], common=raw["common"], swaps=raw["k"]-raw["common"],
                             per_swap=estimate(raw["per_swap"]), observed=estimate(raw["D"])))
    return result


def canonical(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def check_grid(expected, actual):
    if len(expected) != 20 or expected.keys() != actual.keys():
        raise ValueError("Scenario set differs")
    rows = contrasts = 0
    for key, ref in expected.items():
        if canonical(ref) != canonical(actual[key]):
            raise ValueError(f"Unexpected JSON values, fields or types for {key}")
        for method in actual[key]["methods"].values():
            rows += len(method["policies"])
            contrasts += len(method)-1
    if rows != 360 or contrasts != 360:
        raise ValueError("Incomplete policy or method coverage")
    return dict(cases=len(actual), policy_rows=rows, paired_contrasts=contrasts,
                canonical_sha256=hashlib.sha256(canonical(actual)).hexdigest())


def offline_grid():
    page = (DOCS/"phase06/VoucherLab.html").read_text(encoding="utf8")
    match = re.search('<script id="cases" type="application/json">(.+?)</script>', page)
    if not match:
        raise ValueError("Offline scenarios missing")
    return json.loads(match.group(1))


def check_schema(schema):
    paths = schema["paths"]
    if set(paths) != {"/healthz", ROUTE} or any(set(p) != {"get"} for p in paths.values()):
        raise ValueError("Unexpected API routes or methods")
    parameters = paths[ROUTE]["get"]["parameters"]
    required = {p["name"] for p in parameters if p["in"] == "query" and p["required"]}
    if len(parameters) != 3 or required != {"capacity", "value", "cost"}:
        raise ValueError("Unexpected scenario parameters")
    for route, status, name in (("/healthz", "200", "Health"), (ROUTE, "200", "Scenario"),
                                (ROUTE, "422", "Failure"), (ROUTE, "500", "Failure")):
        response = paths[route]["get"]["responses"][status]
        if response["content"]["application/json"]["schema"]["$ref"] != "#/components/schemas/"+name:
            raise ValueError("Unexpected response schema")


def fetch(port, path, status=200, method="GET"):
    # Direct HTTP to this host only. No environment proxies or redirect following.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request(method, path)
        response = conn.getresponse()
        if response.status != status or response.headers.get_content_type() != "application/json":
            raise ValueError(f"Expected JSON HTTP {status}, got {response.status}")
        return json.loads(response.read())
    finally:
        conn.close()


def audit(port):
    expected = reference_grid()
    offline = check_grid(expected, offline_grid())
    before = fetch(port, "/healthz")
    schema = fetch(port, "/openapi.json")
    check_schema(schema)
    live = {key: fetch(port, ROUTE+"?"+urlencode(case["inputs"])) for key, case in expected.items()}
    report = check_grid(expected, live)
    if report != offline:
        raise ValueError("Offline projection mismatch")
    tiny = fetch(port, ROUTE+"?capacity=5&value=1e9&cost=1e-320")
    for method in tiny["methods"].values():
        for policy in method["policies"].values():
            if policy["spend"] <= 0 or policy["interval"] is not None:
                raise ValueError("Positive price misidentified as a free assignment")
    errors = {}
    base = ROUTE+"?capacity=20&value=1&cost=0.005"
    checks = [
        ("missing", ROUTE, 422), ("duplicate", base+"&cost=2", 422),
        ("unknown", base+"&unknown=private-marker", 422),
        ("negative", ROUTE+"?capacity=20&value=1&cost=-0.1", 422),
        ("negative_underflow", ROUTE+"?capacity=20&value=1&cost=-1e-500", 422),
        ("positive_underflow", ROUTE+"?capacity=20&value=1&cost=1e-500", 422),
        ("nonfinite", ROUTE+"?capacity=20&value=NaN&cost=0", 422),
        ("no_records", "/docs/phase05/summary.json", 404),
        ("no_batch", "/batch", 404), ("no_upload", ROUTE, 405)]
    for key, path, status in checks:
        body = fetch(port, path, status, "POST" if status == 405 else "GET")
        if not body.get("error", {}).get("code") or "private-marker" in str(body):
            raise ValueError("Incorrect or unredacted error response")
        errors[key] = status
    health = fetch(port, "/healthz")
    if health["receipt"] != COMPLETED or health["mode"] != "aggregates_only":
        raise ValueError("Unexpected evidence after negative cases")
    if health["version"] != schema["info"]["version"] or health["errors"]-before["errors"] != len(errors):
        raise ValueError("Unexpected version or error counter on isolated service")
    return dict(**report, offline_match=True, phase05_match=True, rejected=errors,
                openapi="PASS", ratio_underflow="PASS",
                initial_errors=before["errors"], final_errors=health["errors"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Invalid local port")
    print(json.dumps(audit(args.port), allow_nan=False))

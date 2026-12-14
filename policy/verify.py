"""Verify the single run from aggregates only. No dataset or model reader."""
import argparse
import hashlib
import json
import math
from pathlib import Path

FREEZE = "30e7a7a6e25cae50fb4db811d3096f59e7ebeab66d2ae97579e08e3b3310e3ee"
COMPLETED = "2615a2f1bb54bfc83bdf732625bb0eba41133921d18550ec3e5b072016c25648"
LISTS = ("U", "R", "baseline", "linear", "linear_R", "random")


def require_close(actual, expected):
    if actual is None and expected is None:
        return
    if (actual is None or expected is None or not math.isfinite(actual)
            or not math.isfinite(expected)
            or not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-8)):
        raise ValueError(f"Expected {expected}, got {actual}")


def area(q, y):
    if len(q) != len(y):
        raise ValueError("Curve and capacity grid lengths differ")
    return math.fsum((b-a)*(h+l)/2 for a, b, l, h in zip(q, q[1:], y, y[1:]))


def check_raw(row, n, pct):
    k = n*pct//100
    require_close(row["k"], k)
    swap = k-row["common"]
    require_close(row["swaps"]["point"], swap)
    gaps = []
    for name, cells in row["cells"].items():
        require_close(sum(c["n"] for c in cells), swap)
        for c in cells:
            if not 0 <= c["positives"] <= c["n"]:
                raise ValueError("Impossible cell counts")
            require_close(c["rate"], c["positives"]/c["n"] if c["n"] else None)
        gap = cells[1]["rate"]-cells[0]["rate"] if all(c["n"] for c in cells) else None
        require_close(row["g"+name]["point"], gap)
        gaps.append(gap)
    per = 10000*(gaps[0]-gaps[1]) if None not in gaps else None
    require_close(row["per_swap"]["point"], per)
    total = 0 if swap == 0 else (per*swap/n if per is not None else None)
    require_close(row["D"]["point"], total)


def check_method(m, curves, costs, grid, ratios):
    anchor, total = m["none"]["point"], m["ATE"]["point"]
    require_close(m["all"]["point"], anchor+total)
    for name in LISTS:
        g = curves[name]["gain"]["point"]
        qini = curves[name]["qini"]["point"]
        require_close(g[0], 0)
        require_close(g[-1], total)
        for q, value, centered in zip(grid, g, qini, strict=True):
            require_close(centered, value-q*total)
            if name == "random":
                require_close(value, q*total)
        require_close(area(grid, g), m["areas"][name]["auuc"]["point"])
        require_close(area(grid, qini), m["areas"][name]["qini_area"]["point"])
        for key, rows in m["budgets"].items():
            j, entry = int(key), rows[name]
            q = grid[j]
            require_close(entry["gain"]["point"], g[j])
            require_close(entry["value"]["point"], anchor+g[j])
            require_close(entry["vs_random"]["point"], qini[j])
            require_close(entry["per_slot"]["point"], g[j]/q)
            for ratio, case in zip(ratios, costs[key][name], strict=True):
                require_close(case["ratio"], ratio)
                require_close(case["spend"], q*10000*ratio)
                require_close(case["net"], g[j]-q*10000*ratio)
                require_close(case["break_even_ratio"], g[j]/(q*10000) if g[j] > 0 else None)
                require_close(case["cost_per_incremental"], case["spend"]/g[j] if g[j] > 0 else None)
    diff = curves["U_minus_R"]["point"]
    require_close(area(grid, diff), m["area_U_minus_R"]["point"])
    for key, rows in m["budgets"].items():
        gain_gap = rows["U"]["gain"]["point"]-rows["R"]["gain"]["point"]
        require_close(diff[int(key)], gain_gap)
        require_close(rows["U_minus_R"]["point"], gain_gap)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(folder):
    def load(name):
        return json.loads((folder/(name+".json")).read_text(encoding="utf8"))

    freeze, opened, end = [load(k) for k in ("freeze", "opened", "completed")]
    if not (digest(folder/"completed.json") == COMPLETED
            and digest(folder/"freeze.json") == FREEZE == opened["freeze_sha256"] == end["freeze_sha256"]
            and digest(folder/"opened.json") == end["opened_sha256"]
            and freeze["utc"] <= opened["utc"] <= end["utc"]
            and not (folder/"failure.json").exists()):
        raise ValueError("Incorrect opening or completion receipt")
    if set(end["outputs"]) != {"summary.json", "curves.json", "economics.json"}:
        raise ValueError("Missing output")
    for name, expected in end["outputs"].items():
        if digest(folder/name) != expected:
            raise ValueError(f"Changed output {name}")
    d, curves, costs = [load(k) for k in ("summary", "curves", "economics")]
    if (d["freeze_sha256"] != FREEZE or d["draws"] != freeze["draws"] or d["seed"] != freeze["seed"]
            or d["n"] != freeze["n"] or d["grid"] != [i*d["n"]//100/d["n"] for i in range(101)]):
        raise ValueError("Incorrect grid, seed or batch")
    for key, item in d["raw"].items():
        check_raw(item, d["n"], int(key) if key.isdigit() else 20)
    for name, method in d["methods"].items():
        check_method(method, curves[name], costs[name], d["grid"], freeze["ratios"])
    print("Receipts, output hashes, raw counts, gains, areas and economics reconciled",
          len(d["methods"]), "estimator configurations")
    return d, curves, costs


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    verify(parser.parse_args().folder)

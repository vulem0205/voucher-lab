"""Independent V ranking, profile resampling and post hoc error decomposition."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from eda.prepare import checksum
from eda.statistics import load_verified


def verify_reports(first, second):
    def stable(value):
        if isinstance(value, dict):
            return {k: stable(v) for k, v in value.items() if k not in {"seconds", "score_seconds"}}
        if isinstance(value, list):
            return [stable(v) for v in value]
        return value
    if stable(first) != stable(second):
        raise ValueError("Results differ beyond run time")


def copies_in_top(order, counts, k):
    # Allocate from each ordered row's remaining capacity, without expanding copies.
    available = counts[order]
    before = available.cumsum()-available
    output = np.zeros_like(counts)
    output[order] = np.clip(k-before, 0, available)
    return output


def decompose_swap(delta, n, p0, p1, z, y):
    """Compare predicted gap and observed gap on the swapped fraction of this batch."""
    active = delta != 0
    sign = delta[active]
    weights = np.abs(sign)
    a = sign > 0
    if not a.any() or sign.sum() != 0:
        raise ValueError("Need two equally sized groups")
    t, response = z[active], y[active]
    active_scores = (p0[active], p1[active])
    # Difference of predicted rates averaged over every row in A and B.
    predicted = (sign @ (active_scores[1]-active_scores[0]))*10000/n
    scale = weights[a].sum()*10000/n
    residuals = [0., 0.]
    observed = factual = 0.
    for membership, orientation in ((a, 1), (~a, -1)):
        for arm in (0, 1):
            cell = membership & (t == arm)
            if not cell.any():
                raise ValueError("Missing swap cell")
            w = weights[cell]
            factor = scale*orientation*(2*arm-1)
            estimate = np.average(active_scores[arm][cell], weights=w)
            rate = np.average(response[cell], weights=w)
            observed += factor*rate
            factual += factor*estimate
            residuals[arm] += factor*(estimate-rate)
    mix = predicted-factual
    if abs(predicted-observed-mix-sum(residuals)) > 1e-9:
        raise ArithmeticError("Components must reconcile")
    return dict(predicted=predicted, observed=observed, discrepancy=predicted-observed,
                residual_z0=residuals[0], residual_z1=residuals[1], mix=mix)


def compare_run(first, second):
    for name in ("fit", "validation", "profile", "row"):
        f1, f2 = [folder/(name+".json") for folder in (first, second)]
        if name == "fit":
            verify_reports(json.loads(f1.read_text()), json.loads(f2.read_text()))
        elif checksum(f1) != checksum(f2):
            raise ValueError(f"{name} differs")


def run(folder, models, results, out, repeat):
    if repeat:
        compare_run(results, repeat)
        print("Repeat matched, excluding timing", flush=True)
    v = load_verified(folder, "V")
    fit = json.loads((results/"fit.json").read_text())
    report = json.loads((results/"validation.json").read_text())
    scores = models/"primary.npy"
    if checksum(scores) != fit["fits"]["primary"]["score_sha256"]:
        raise ValueError("Changed scores")
    p0, p1 = np.load(scores, allow_pickle=False)
    n, z, y = len(v), v.is_treat.to_numpy(), v.label.to_numpy()
    ids = v.data_id.tolist()
    ties = [hashlib.sha256(("tie|20261216|"+uid).encode()).digest() for uid in ids]
    orders = [np.array(sorted(range(n), key=lambda j: (-s[j], ties[j], ids[j])))
              for s in (p1-p0, p1)]
    for pct in (5, 10, 20, 40):
        k = n*pct//100
        u, r = [set(order[:k]) for order in orders]
        ref = report["ranking"]["budgets"][str(pct)]
        if len(u & r) != ref["common"] or len(u-r) != ref["swaps"]:
            raise ValueError("Unexpected list membership")
        gaps = []
        for key, mask in (("A", u-r), ("B", r-u)):
            rates = []
            for arm in (0, 1):
                labels = [int(y[i]) for i in mask if z[i] == arm]
                if pct == 20:
                    published = report["groups"][key]["arms"][arm]
                    if (len(labels), sum(labels)) != (published["n"], published["positives"]):
                        raise ValueError("Swap count mismatch")
                rates.append(sum(labels)/len(labels))
            gaps.append(rates[1]-rates[0])
        np.testing.assert_allclose(1e4*len(u-r)*(gaps[0]-gaps[1])/n, ref["D"], atol=1e-10)
    k = n//5
    u, r = [np.isin(np.arange(n), order[:k]).astype(int) for order in orders]
    delta = u-r
    checks = decompose_swap(delta, n, p0, p1, z, y)
    checks["max_p0_A"] = p0[delta == 1].max()
    checks["min_p0_B"] = p0[delta == -1].min()
    if checks["max_p0_A"] > checks["min_p0_B"]+1e-12:
        raise AssertionError("Shared-branch inequality violated")
    # Exact raw feature tuples in first-occurrence order, independent of profile hashing.
    groups = {}
    with (folder/"V.csv").open("rb") as f:
        next(f)
        labels = np.array([groups.setdefault(tuple(row.rstrip().split(b",")[3:]), len(groups))
                           for row in f])
    intervals = {}
    for kind, index, seed in (("profile", labels, 20261218), ("row", np.arange(n), 20261219)):
        ref = json.loads((results/(kind+".json")).read_text())
        rng, size = np.random.default_rng(seed), int(index.max()+1)
        samples = []
        for _ in range(2000):
            counts = np.bincount(rng.choice(size, size=size), minlength=size)[index]
            length = int(counts.sum())
            a, b = [copies_in_top(order, counts, length//5) for order in orders]
            samples.append(decompose_swap(a-b, length, p0, p1, z, y))
        intervals[kind] = {key: np.percentile([s[key] for s in samples], [2.5, 97.5]).tolist()
                           for key in samples[0]}
        ci = ref["intervals"]["20"]["raw"]["D"]
        if ci["missing"] or ref["draws"] != 2000 or ref["seed"] != seed:
            raise ValueError("Unexpected resampling")
        np.testing.assert_allclose(intervals[kind]["observed"], ci["ci"], rtol=0, atol=1e-10)
        print(kind, "D20 independently reconciled", flush=True)
    payload = dict(scope="Exploratory validation diagnostics only", n=n, profiles=len(groups),
                   code_sha256=checksum(Path(__file__)), point=checks, intervals=intervals)
    with out.open("x", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps(checks, indent=2), checksum(out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("folder", "models", "results", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--repeat", type=Path)
    args = parser.parse_args()
    run(args.folder, args.models, args.results, args.out, args.repeat)

"""Exact budget ranking and paired re-ranking at fixed fitted scores."""
import hashlib

import numpy as np

CAPACITIES = (5, 10, 20, 40)
AUXILIARY = (("baseline", "R"), ("linear", "linear_R"), ("linear", "U"),
             ("drop_pair", "drop_pair_R"), ("restored", "restored_R"))


def order_by_score(scores, ids, seed=20261216):
    ids = np.asarray(ids, dtype=str)
    scores = np.asarray(scores, dtype=float)
    if scores.shape != ids.shape or not np.isfinite(scores).all() or len(np.unique(ids)) != len(ids):
        raise ValueError("Invalid scores or nonunique row IDs")
    ties = [hashlib.sha256(f"tie|{seed}|{s}".encode("utf-8")).hexdigest() for s in ids]
    return np.lexsort((ids, ties, -scores))


def allocate(order, counts, k):
    """Keep exactly k copies, allowing the final row to contribute partially."""
    expanded = np.repeat(order, counts[order])
    if k < 0 or k > len(expanded):
        raise ValueError("Invalid capacity")
    return np.bincount(expanded[:k], minlength=len(order))


def cell_gap(counts):
    control, treated = counts[0]+counts[1], counts[2]+counts[3]
    if control == 0 or treated == 0:
        return None
    return counts[3]/treated - counts[1]/control


def swap_statistics(delta, code, n):
    # Cell codes 0..3 correspond to (Z,Y) = (0,0), (0,1), (1,0), (1,1).
    left = np.bincount(code, weights=np.maximum(delta, 0), minlength=4)
    right = np.bincount(code, weights=np.maximum(-delta, 0), minlength=4)
    swaps = int(left.sum())
    if swaps != right.sum() or n <= 0:
        raise ValueError("Mismatched budgets or empty batch")
    a, b = cell_gap(left), cell_gap(right)
    unit = None if a is None or b is None else 10000*(a-b)
    total = 0. if swaps == 0 else (unit*swaps/n if unit is not None else None)
    return dict(swaps=swaps, gA=a, gB=b, D=total, per_swap=unit)


def contrast(u, r, z, y):
    if not (np.isin(u, [0, 1]).all() and np.isin(r, [0, 1]).all()):
        raise ValueError("Expected binary lists")
    u, r = u.astype(int), r.astype(int)
    result = swap_statistics(u-r, 2*z+y, len(z))
    return dict(n=len(z), k=int(u.sum()), common=int((u*r).sum()), **result)


def resample_counts(group, size, rng):
    return np.bincount(rng.integers(size, size=size), minlength=size)[group]


def interval(series):
    a = np.asarray(series, dtype=float)
    missing = int((~np.isfinite(a)).sum())
    return dict(ci=None if missing else np.quantile(a, [.025, .975]).tolist(), missing=missing)


def paired_draw(weights, ranks, code, gamma, capacities=CAPACITIES):
    """Rebuild each top-k including ties, then evaluate on the same resampled batch.

    All gamma contrasts use 10,000 eligible rows. The raw per_swap uses swapped slots.
    """
    n = int(weights.sum())
    scale = 10000/n
    every = (gamma @ weights)*scale
    result = {}
    # Sorting is unchanged by resampling. Each original ID has identical copies.
    copies = {key: np.repeat(order, weights[order]) for key, order in ranks.items()}
    for pct in capacities:
        k = n*pct//100
        keys = ranks.keys() if pct == 20 else ("U", "R")
        selected = {key: np.bincount(copies[key][:k], minlength=len(code)) for key in keys}
        raw = swap_statistics(selected["U"]-selected["R"], code, n)
        scores = {key: (gamma @ mask)*scale for key, mask in selected.items()}
        random = (k/n)*every
        result[str(pct)] = dict(raw=raw, **scores, all=every, random=random,
                                difference=scores["U"]-scores["R"],
                                U_minus_random=scores["U"]-random,
                                R_minus_random=scores["R"]-random)
        if pct == 20:
            for a, b in AUXILIARY:
                if a in selected and b in selected:
                    result["20"][a+"_vs_"+b] = swap_statistics(selected[a]-selected[b], code, n)
                    result["20"][a+"_minus_"+b] = scores[a]-scores[b]
    return result


def summarize(draws, methods):
    output = {}
    for pct, metrics in draws[0].items():
        output[pct] = {}
        for name, item in metrics.items():
            values = [draw[pct][name] for draw in draws]
            if isinstance(item, dict):
                result = {key: interval([v[key] for v in values]) for key in item}
            else:
                result = {key: interval(v) for key, v in zip(methods, np.asarray(values).T, strict=True)}
            output[pct][name] = result
    return output


def bootstrap(group, ranks, code, gamma, methods, seed, draws=2000):
    rng = np.random.default_rng(seed)
    size = int(group.max())+1
    if not np.array_equal(np.unique(group), np.arange(size)):
        raise ValueError("Expected consecutive group codes")
    samples = []
    for i in range(draws):
        counts = resample_counts(group, size, rng)
        samples.append(paired_draw(counts, ranks, code, gamma))
        if (i+1) % 500 == 0:
            print("Paired bootstrap", seed, i+1, flush=True)
    return dict(draws=draws, seed=seed, intervals=summarize(samples, methods))

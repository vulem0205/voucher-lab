"""Analysis primitives. Only the two verified development tables are accepted."""
import hashlib
import warnings

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HASHES = {
    "train": "d916d2b482bad976e3f82c0703ec4f9eb58ff837fd9ac26cea267f03e9c90646",
    "V": "615a2d893fd3e0ac1999aff597c221bb65305de009cbd01b7599e620935eedfe",
}
FEATURES = [f"f{i}" for i in range(83) if i != 70]


def load_verified(folder, name):
    if name not in HASHES:
        raise ValueError("Development data only")
    with (folder / (name + ".csv")).open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != HASHES[name]:
            raise ValueError("Unexpected development extract")
        f.seek(0)
        frame = pd.read_csv(f, float_precision="round_trip")
    if frame.isna().any().any() or not frame.data_id.is_unique:
        raise ValueError("Missing values or invalid ID")
    return frame


def profile_ids(keys):
    groups, folds, seen = [], [], {}
    for key in keys:
        digest = hashlib.sha256(b"fold|20261217|" + key).digest()
        groups.append(seen.setdefault(digest, len(seen)))
        folds.append(int.from_bytes(digest, "big") % 5)
    return np.asarray(groups), np.asarray(folds)


def profiles(path):
    with path.open("rb") as f:
        next(f)
        return profile_ids(line.rstrip(b"\r\n").split(b",", 3)[3] for line in f)


def rank_groups(scores, ids, seed=20261216):
    ties = [hashlib.sha256(f"tie|{seed}|{s}".encode()).hexdigest() for s in ids]
    order = np.lexsort((ids, ties, scores))
    ranks = np.empty(len(scores), dtype=int)
    ranks[order] = 1 + np.arange(len(order)) * 5 // len(order)
    return ranks


def prediction(x, y, target):
    model = make_pipeline(StandardScaler(),
                          LogisticRegression(C=1.0, solver="newton-cholesky", max_iter=100, tol=1e-8))
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        model.fit(x, y)
    return model.predict_proba(target)[:, 1]


def crossfit(x, z, y, pair, fold):
    if set(fold) != set(range(5)):
        raise ValueError("Expected five folds")
    e = {key: np.zeros(len(z)) for key in ["overall", "pair", "logit"]}
    m = np.zeros((2, len(z)))
    for k in range(5):
        fit, out = fold != k, fold == k
        e["overall"][out] = z[fit].mean()
        e["logit"][out] = prediction(x[fit], z[fit], x[out])
        for value in np.unique(pair[out]):
            idx = fit & (pair == value)
            if len(np.unique(z[idx])) < 2:
                raise ValueError("No common support for pair")
            e["pair"][out & (pair == value)] = z[idx].mean()
        for arm in (0, 1):
            idx = fit & (z == arm)
            m[arm, out] = prediction(x[idx], y[idx], x[out])
    return e, m[0], m[1]


def estimates(z, y, e, m0, m1):
    if not np.all((e > 0) & (e < 1)):
        raise ValueError("Invalid propensity")
    ipw = z*y/e - (1-z)*y/(1-e)
    dr = m1 - m0 + z*(y-m1)/e - (1-z)*(y-m0)/(1-e)
    return ipw, dr


def diagnostics(z, e):
    if not np.all((e > 0) & (e < 1)):
        raise ValueError("Invalid propensity")
    by_arm = [e[z == a] for a in (0, 1)]
    hist = [np.histogram(p, bins=100, range=(0, 1))[0] / len(p) for p in by_arm]
    low, high = max(p.min() for p in by_arm), min(p.max() for p in by_arm)
    arms = []
    for a, p in enumerate(by_arm):
        weights = 1/(p if a else 1-p)
        arms.append(dict(n=len(p), quantiles=np.quantile(p, [0,.01,.5,.99,1]).tolist(),
                         ess=weights.sum()**2 / (weights @ weights),
                         max_weight=weights.max(), hist=hist[a].tolist()))
    return dict(auc=roc_auc_score(z, e), overlap=np.minimum(*hist).sum(),
                brier=np.mean((e-z)**2), extreme=np.mean((e < .05) | (e > .95)),
                outside=int(((e < low) | (e > high)).sum()), common_range=[low, high],
                arms=arms)


def arm_counts(z, y):
    if len(np.unique(z)) < 2:
        raise ValueError("Missing arm")
    groups = [y[z == arm] for arm in (0, 1)]
    return dict(n=len(y), treated_share=z.mean(), rate=y.mean(),
                arms=[dict(n=len(g), positives=int(g.sum()), rate=g.mean()) for g in groups],
                gap=groups[1].mean() - groups[0].mean())


def decomposition(z, y, group):
    cells = {}
    composition = within = 0.
    for level in np.unique(group):
        selected = group == level
        item = arm_counts(z[selected], y[selected])
        w0, w1 = [np.mean(selected[z == a]) for a in (0, 1)]
        r0, r1 = [arm["rate"] for arm in item["arms"]]
        item.update(composition=(w1-w0)*(r1+r0)/2, within=(w1+w0)*(r1-r0)/2,
                    weights=[w0, w1])
        composition += item["composition"]
        within += item["within"]
        cells[str(level)] = item
    gap = arm_counts(z, y)["gap"]
    if not np.isclose(within + composition, gap, atol=1e-12):
        raise ArithmeticError("Decomposition mismatch")
    return dict(composition=composition, within=within, cells=cells, raw=gap)


def bootstrap(z, y, group, scores, strata, seed, draws=2000):
    """Resample whole profiles. Fixed cross-fitted scores, same draws for each contrast."""
    values = [np.ones(len(z)), z, y, z*y, *scores.values()]
    strata_index = {}
    for name, mask in strata.items():
        strata_index[name] = len(values)
        values.extend([v*mask for v in values[:4]])
    mat = np.column_stack([np.bincount(group, weights=v) for v in values])
    size = len(mat)
    rng = np.random.default_rng(seed)
    batches = []
    for start in range(0, draws, 32):
        times = min(32, draws - start)
        weights = np.array([np.bincount(rng.integers(size, size=size), minlength=size)
                            for _ in range(times)], dtype=float)
        batches.append(weights @ mat)
    totals = np.vstack(batches).T

    def gap(idx):
        n, t, pos, both = totals[idx:idx+4]
        with np.errstate(divide="ignore", invalid="ignore"):
            return both/t - (pos-both)/(n-t)

    samples = {"raw": gap(0)}
    for i, name in enumerate(scores):
        samples[name] = totals[4+i] / totals[0]
    for name, idx in strata_index.items():
        samples[name] = gap(idx)
    pairs = [idx for name, idx in strata_index.items() if name.startswith("cell_")]
    if pairs:
        total_z, total_c = totals[1], totals[0] - totals[1]
        within = np.zeros(draws)
        for idx in pairs:
            n, t = totals[idx:idx+2]
            within += .5*(t/total_z + (n-t)/total_c)*gap(idx)
        samples["within"] = within
        samples["composition"] = samples["raw"] - within
    if "Q1" in samples and "Q5" in samples:
        samples["Q5_minus_Q1"] = samples["Q5"] - samples["Q1"]
    results = {}
    for name, series in samples.items():
        invalid = int((~np.isfinite(series)).sum())
        ci = None if invalid else np.quantile(series, [.025, .975]).tolist()
        results[name] = dict(ci=ci, missing=invalid)
    return results

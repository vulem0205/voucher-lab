"""Reproduce Phase 03 from two pinned development extracts only."""
import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
from scipy.stats import ks_2samp
from sklearn.metrics import roc_auc_score

from .statistics import (FEATURES, HASHES, arm_counts, bootstrap, crossfit, decomposition,
                         diagnostics, estimates, load_verified, prediction, profiles, rank_groups)


def compare(a, b):
    scale = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    return dict(first=a.mean(), second=b.mean(),
                smd=(a.mean()-b.mean())/scale if scale else None,
                ks=ks_2samp(a, b, method="asymp").statistic)


def weighted_balance(x, z, e):
    w = np.where(z == 1, 1/e, 1/(1-e))
    difference = np.average(x[z == 1], axis=0, weights=w[z == 1]) - np.average(
        x[z == 0], axis=0, weights=w[z == 0])
    scale = np.sqrt((x[z == 0].var(0, ddof=1) + x[z == 1].var(0, ddof=1))/2)
    values = np.abs(difference[scale > 0] / scale[scale > 0])
    return dict(max_abs_smd=values.max(), mean_abs_smd=values.mean())


def describe(a):
    val, n = np.unique(a, return_counts=True)
    return dict(unique=len(val), mode_share=n.max()/len(a), zero_share=np.mean(a == 0),
                percentiles=np.quantile(a, [0, .01, .25, .5, .75, .99, 1]).tolist(),
                sd=a.std(ddof=1), mean=a.mean())


def comparisons(train, v):
    a, b = train.is_treat.values, v.is_treat.values
    result = {}
    for i in range(83):
        f = f"f{i}"
        x, y = train[f].values, v[f].values
        result[f] = dict(train=describe(x), validation=describe(y),
                         train_balance=compare(x[a == 1], x[a == 0]),
                         v_balance=compare(y[b == 1], y[b == 0]), shift=compare(y, x),
                         outside_train=np.mean((y < x.min()) | (y > x.max())))
    summary = {}
    for contrast in ["train_balance", "v_balance", "shift"]:
        smd = {k: abs(v[contrast]["smd"]) for k, v in result.items() if v[contrast]["smd"] is not None}
        top = sorted(smd, key=smd.get, reverse=True)[:5]
        summary[contrast] = dict(evaluable=len(smd), count_ge_01=sum(int(v >= .1) for v in smd.values()),
                                 top={k: smd[k] for k in top},
                                 max_ks=max((row[contrast]["ks"], k) for k, row in result.items()))
    return result, summary


def historical(train, v, z, fold):
    """Score V from retained train only. The train check uses a disjoint profile fold."""
    tz = train.is_treat.values
    tx = np.ascontiguousarray(train[FEATURES].values)
    vx = np.ascontiguousarray(v[FEATURES].values)
    print("Fitting historical selection diagnostic", flush=True)
    # A held-out diagnostic fit is separate from the full historical score used on V.
    check = fold == 0
    probe = prediction(tx[~check], tz[~check], tx[check])
    check_diag = diagnostics(tz[check], probe)
    historic = prediction(tx, tz, vx)
    labels = rank_groups(historic, v.data_id.values)
    reranked = rank_groups(historic, v.data_id.values, 20261220)
    edges = [historic[labels == i].max() for i in range(1, 5)]
    train_groups = 1 + np.searchsorted(edges, probe)
    detail = {
        "train_diagnostic": check_diag, "train_check": arm_counts(tz[check], train.label.values[check]),
        "validation": decomposition(z, v.label.values, labels),
        "train_by_v_cut": decomposition(tz[check], train.label.values[check], train_groups),
        "v_thresholds": edges, "v_auc_for_assignment": roc_auc_score(z, historic),
        "v_quintile_changes_other_tie_seed": int(np.sum(labels != reranked)),
        "v_extreme_history_share": np.mean((historic < .05) | (historic > .95)),
        "v_hist": (np.histogram(historic, bins=100, range=(0, 1))[0]/len(v)).tolist(),
    }
    for i in range(1, 6):
        detail["validation"]["cells"][str(i)]["mean_history"] = historic[labels == i].mean()
    return labels, detail


def domain_check(train, v, train_fold, v_fold):
    # Same number of observations from each source. No labels or assignments.
    subset = np.random.default_rng(20261221).choice(len(train), len(v), replace=False)
    x = np.vstack([train.iloc[subset][FEATURES].values, v[FEATURES].values])
    sample = np.repeat([0, 1], len(v))
    fold = np.r_[train_fold[subset], v_fold]
    p = np.empty(len(x))
    for k in range(5):
        p[fold == k] = prediction(x[fold != k], sample[fold != k], x[fold == k])
    return dict(n_per_source=len(v), auc=roc_auc_score(sample, p))


def analyze_v(v, groups, fold, ranks):
    x = np.ascontiguousarray(v[FEATURES].values)
    z, y = v.is_treat.values, v.label.values
    pair = (10 * v.f43.values + v.f44.values).astype(int)
    prop, m0, m1 = crossfit(x, z, y, pair, fold)
    scores, diag = {}, {}
    for name, e in prop.items():
        for suffix, prob in [("", e), ("_clip", np.clip(e, .05, .95))]:
            key = name + suffix
            diag[key] = diagnostics(z, prob)
            diag[key]["weighted_balance"] = weighted_balance(x, z, prob)
            ipw, dr = estimates(z, y, prob, m0, m1)
            scores[key + "_ipw"] = ipw
            scores[key + "_dr"] = dr
    strata = {f"cell_{j}": pair == j for j in np.unique(pair)}
    strata.update({f"Q{j}": ranks == j for j in range(1, 6)})
    score_means = {key: value.mean() for key, value in scores.items()}
    result = dict(folds=np.bincount(fold).tolist(), f43_f44=decomposition(z, y, pair),
                  propensity=diag, estimates=score_means)
    for name, idx, seed in [("profile", groups, 20261218), ("row", np.arange(len(v)), 20261219)]:
        print("Bootstrap", name, flush=True)
        result[name] = bootstrap(z, y, idx, scores, strata, seed)
    # Fixed score sensitivity to concentration in repeated X and individual folds.
    size = np.bincount(groups)[groups]
    result["sensitivity"] = {}
    masks = {f"drop_fold_{i}": fold != i for i in range(5)}
    masks.update(singletons=size == 1, omit_largest=size < size.max())
    for k, mask in masks.items():
        result["sensitivity"][k] = arm_counts(z[mask], y[mask])
    result["fold_counts"] = [arm_counts(z[fold == k], y[fold == k]) for k in range(5)]
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    if args.out.exists():
        raise FileExistsError("Choose a fresh output folder")
    print("Verifying development tables", flush=True)
    v, train = (load_verified(args.folder, name) for name in ["V", "train"])
    summary = dict(hashes=HASHES, versions=dict(python=platform.python_version(), numpy=np.__version__,
                   pandas=pd.__version__, scipy=scipy.__version__, sklearn=sklearn.__version__),
                   seeds=dict(split=20261214, ties=20261216, folds=20261217, profile=20261218,
                              row=20261219, alternate_ties=20261220, domain=20261221),
                   draws=2000)
    group, fold = profiles(args.folder/"V.csv")
    train_group, train_fold = profiles(args.folder/"train.csv")
    for table, name, idx in [(v, "V", group), (train, "train", train_group)]:
        size = np.bincount(idx)
        summary[name] = dict(**arm_counts(table.is_treat.values, table.label.values),
                             n_profiles=len(size), largest=int(size.max()),
                             repeated_rows=int(size[size > 1].sum()), missing=int(table.isna().sum().sum()))
    print("Comparing distributions", flush=True)
    features, summary["balance"] = comparisons(train, v)
    print(summary["balance"], flush=True)
    ranks, summary["historical"] = historical(train, v, v.is_treat.values, train_fold)
    print("Measuring source shift", flush=True)
    summary["source"] = domain_check(train, v, train_fold, fold)
    del train
    summary["validation"] = analyze_v(v, group, fold, ranks)
    args.out.mkdir(parents=True)
    for name, data in (("features", features), ("results", summary)):
        output = args.out / (name + ".json")
        output.write_text(json.dumps(data, allow_nan=False, indent=2) + "\n", encoding="utf-8")
        print(output.name, hashlib.sha256(output.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    main()

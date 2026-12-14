"""Post hoc audit of descriptive evidence. No additional policy or subgroup selection."""
import argparse
import json
from pathlib import Path

import numpy as np

from .statistics import FEATURES, arm_counts, bootstrap, load_verified, profiles


def stable_strength(a, b):
    return np.where(a*b > 0, np.minimum(abs(a), abs(b)), 0.)


def components(r, names, threshold):
    unseen = set(range(len(names)))
    groups = []
    while unseen:
        start = min(unseen)
        unseen.remove(start)
        todo, members = [start], []
        while todo:
            i = todo.pop()
            members.append(i)
            linked = {j for j in unseen if abs(r[i,j]) >= threshold}
            unseen -= linked
            todo.extend(linked)
        groups.append([names[j] for j in sorted(members)])
    return groups


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("outputs", type=Path)
    p.add_argument("dest", type=Path)
    args = p.parse_args()
    report = json.loads((args.outputs/"results.json").read_text())
    features = json.loads((args.outputs/"features.json").read_text())
    train = load_verified(args.folder, "train")
    t = np.corrcoef(train[FEATURES].values.T)
    del train
    v = load_verified(args.folder, "V")
    r = np.corrcoef(v[FEATURES].values.T)
    strength = stable_strength(t, r)
    result = {"correlation": {}}
    for cutoff in (.95, .99, .999):
        sets = components(strength, FEATURES, cutoff)
        result["correlation"][str(cutoff)] = {
            "groups":len(sets), "nontrivial":[s for s in sets if len(s)>1],
            "with_shift":sum(any(abs(features[k]["shift"]["smd"]) >= .1 for k in s) for s in sets),
            "with_train_imbalance":sum(any(abs(features[k]["train_balance"]["smd"]) >= .1
                                          for k in s) for s in sets)}
    g, _ = profiles(args.folder/"V.csv")
    mult = np.bincount(g)[g]
    z, y = v.is_treat.values, v.label.values
    repeated = mult > 1
    masks = {"repeated": repeated, "singletons": ~repeated,
             "f78_0": v.f78.values == 0, "f78_1": v.f78.values == 1}
    result["intervals"] = bootstrap(z, y, g, {}, masks, 20261218)
    result["repeat_row_intervals"] = bootstrap(z, y, np.arange(len(v)), {}, masks, 20261219)
    result["repeats"] = dict(arm_counts(z[repeated], y[repeated]),
                             response_share=float(y[repeated].sum()/y.sum()),
                             row_share=repeated.mean(), unique=int(np.unique(g[repeated]).size))
    # f78 was the strongest absolute train correlation with Y in the Phase 01 audit.
    result["f78"] = {}
    for value in (0,1):
        mask = v.f78.values == value
        result["f78"][value] = dict(arm_counts(z[mask], y[mask]),
                                    response_share=y[mask].sum()/y.sum(),
                                    repeated_rows=int((mask & repeated).sum()))
    h = report["historical"]
    q = h["validation"]["cells"]
    result["history"] = dict(
        train_probe_composition_share=h["train_by_v_cut"]["composition"]/h["train_by_v_cut"]["raw"],
        v_composition_share=h["validation"]["composition"]/h["validation"]["raw"],
        q5_share_of_controls_responding=q["5"]["arms"][0]["positives"]/int(y[z==0].sum()),
        q5_vs_q1_control_rate_ratio=q["5"]["arms"][0]["rate"]/q["1"]["arms"][0]["rate"],
        q5_minus_q1_gap=q["5"]["gap"]-q["1"]["gap"])
    result["pair_composition_share"]=report["validation"]["f43_f44"]["composition"]/report["V"]["gap"]
    result["quarantine_comparison"] = {
        "retained_rate":report["train"]["rate"],
        "retained_gap":report["train"]["gap"],
        "v_to_train_f78_prevalence_ratio":v.f78.mean()/features["f78"]["train"]["mean"]}
    result["outside_range"] = {k:round(row["outside_train"]*len(v)) for k,row in features.items()
                               if row["outside_train"] > 0}
    with args.dest.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()

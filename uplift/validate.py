"""V-only checks of fixed rankings. No reader for archives or final records."""
import argparse
import json
import time
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

from eda.prepare import checksum
from eda.statistics import (FEATURES, HASHES, arm_counts, bootstrap as fixed_bootstrap,
                            crossfit, decomposition, estimates, load_verified, profiles,
                            rank_groups)
from .fit import ROOT, VARIANTS, columns, environment
from .ranking import (AUXILIARY, CAPACITIES, allocate, bootstrap, contrast, order_by_score,
                      paired_draw)


def load_scores(folder, name, digest, shape):
    path = folder / (name+".npy")
    if checksum(path) != digest:
        raise ValueError("Score file changed")
    x = np.load(path, allow_pickle=False)
    if x.shape != shape or not np.isfinite(x).all() or np.any((x < 0) | (x > 1)):
        raise ValueError("Invalid arm or historical prediction")
    return x


def read_fit(folder, n):
    fit = json.loads((folder/"fit.json").read_text(encoding="utf-8"))
    if fit["inputs"] != HASHES or fit["environment"] != environment():
        raise ValueError("Changed development inputs or training environment")
    pairs = {}
    for name in VARIANTS:
        info = fit["fits"][name]
        if (columns(name) != info["features"] or not info["reload_equal"] or
                checksum(folder/(name+".joblib")) != info["model_sha256"]):
            raise ValueError("Unexpected fit or feature order")
        pairs[name] = load_scores(folder, name, info["score_sha256"], (2, n))
    history = load_scores(folder, "history", fit["history"]["score_sha256"], (n,))
    return fit, pairs, history


def build_scores(pairs):
    p0, p1 = pairs["primary"]
    scores = {"U": p1-p0, "R": p1, "baseline": p0}
    for variant, name in (("logistic", "linear"), ("drop_pair", "drop_pair"),
                          ("restored", "restored")):
        a, b = pairs[variant]
        scores[name], scores[name+"_R"] = b-a, b
    return scores


def working_scores(z, y, prop, m0, m1):
    scores, scenarios = {}, {}
    for key, p in prop.items():
        # Evaluate the untrimmed probability first. Clipping cannot fix a missing arm.
        for suffix, e in (("", p), ("_clip", np.clip(p, .05, .95))):
            name = key+suffix
            ipw, dr = estimates(z, y, e, m0, m1)
            scores[name+"_ipw"], scores[name+"_dr"] = ipw, dr
            scenarios[name] = e
    return scores, scenarios


def overlap(z, e):
    arms = []
    for arm in (0, 1):
        p = e[z == arm]
        if not len(p) or not np.all((p > 0) & (p < 1)):
            return dict(supported=False)
        w = 1/(p if arm else 1-p)
        arms.append(dict(n=len(p), quantiles=np.quantile(p, [0, .01, .5, .99, 1]).tolist(),
                         extreme=np.mean((p < .05) | (p > .95)), max_weight=w.max(),
                         ess=w.sum()**2/(w @ w)))
    return dict(supported=True, arms=arms,
                extreme=np.mean((e < .05) | (e > .95)),
                quantiles=np.quantile(e, [0, .01, .5, .99, 1]).tolist())


def split_groups(u, r):
    return {"A": (u == 1) & (r == 0), "B": (u == 0) & (r == 1),
            "both": (u == 1) & (r == 1), "neither": (u == 0) & (r == 0)}


def group_stats(mask, z, y, scores, history):
    if len(np.unique(z[mask])) < 2:
        return dict(n=int(mask.sum()), gap=None)
    detail = arm_counts(z[mask], y[mask])
    for arm, key in enumerate(("baseline", "R")):
        idx = mask & (z == arm)
        detail["arms"][arm]["predicted_on_observed"] = scores[key][idx].mean()
    h = history[mask]
    return dict(**detail, p0=scores["baseline"][mask].mean(), p1=scores["R"][mask].mean(),
                predicted_gap=scores["U"][mask].mean(), history=h.mean(),
                low_history=np.mean(h < .05), high_history=np.mean(h > .95))


def lists(ranks, k):
    weights = np.ones(len(ranks["U"]), dtype=int)
    return {key: allocate(order, weights, k) for key, order in ranks.items()}


def group_checks(v, history, scores, chosen, masks, group, pair, scenarios):
    z, y, ids = v.is_treat.values, v.label.values, v.data_id.values
    output, strata = {}, {}
    for name, mask in masks.items():
        item = group_stats(mask, z, y, scores, history)
        strata[name] = mask
        if name in ("A", "B"):
            item["overlap"] = {key: overlap(z[mask], e[mask]) for key, e in scenarios.items()}
            try:
                item["mix"] = decomposition(z[mask], y[mask], pair[mask])
            except ValueError:
                item["mix"] = None
        output[name] = item
    output["quintiles"] = {}
    for name, score in (("history", history), ("baseline", scores["baseline"]),
                        ("uplift", scores["U"])):
        labels = rank_groups(score, ids)
        alternate = rank_groups(score, ids, 20261220)
        cells = []
        for j in range(1, 6):
            idx = labels == j
            cell = group_stats(idx, z, y, scores, history)
            cell["allocated"] = {k: int(chosen[k][idx].sum()) for k in ("U", "R")}
            cell["changes"] = {k: int(masks[k][idx].sum()) for k in ("A", "B")}
            cell["score_range"] = [score[idx].min(), score[idx].max()]
            strata[name+str(j)] = idx
            cells.append(cell)
        output["quintiles"][name] = dict(cells=cells, n_changed_ties=int(sum(labels != alternate)),
                                          unique=len(np.unique(score)))
    # Fixed original descriptive groups only. D and swap CIs are from paired_draw.
    output["fixed_groups"] = fixed_bootstrap(z, y, group, {}, strata, 20261218)
    return output


def ranking_checks(scores, ranks, chosen, v, group, fold):
    ids, z, y = v.data_id.values, v.is_treat.values, v.label.values
    n = len(z)
    other = {k: order_by_score(scores[k], ids, 20261220) for k in ("U", "R")}
    result = {"budgets": {}, "variants": {}, "perturbations": {}}
    for pct in CAPACITIES:
        k = pct*n//100
        base = lists({key: ranks[key] for key in other}, k)
        alt = lists(other, k)
        detail = contrast(base["U"], base["R"], z, y)
        detail["alternate"] = contrast(alt["U"], alt["R"], z, y)
        for name in ("U", "R"):
            s = scores[name]
            threshold = s[ranks[name][k-1]]
            detail[name] = dict(threshold=threshold, tied=int((s == threshold).sum()),
                                selected_tied=int(base[name][s == threshold].sum()),
                                n_replaced_other_seed=int(sum((alt[name]-base[name]) > 0)),
                                negative_selected=int(base[name][s < 0].sum()))
        result["budgets"][str(pct)] = detail
    for name, s in scores.items():
        ref = "R" if name.endswith("_R") or name == "R" else "U"
        result["variants"][name] = dict(
            reference=ref, mean=s.mean(), negative=int((s < 0).sum()),
            quantiles=np.quantile(s, [0, .01, .1, .5, .9, .99, 1]).tolist(),
            spearman_U=spearmanr(s, scores["U"]).statistic,
            spearman_R=spearmanr(s, scores["R"]).statistic,
            replaces=int(((chosen[name]-chosen[ref]) > 0).sum()),
            mean_abs_change=np.mean(np.abs(s-scores[ref])))
    for a, b in AUXILIARY:
        stats = contrast(chosen[a], chosen[b], z, y)
        for key, mask in split_groups(chosen[a], chosen[b]).items():
            if key in ("A", "B") and len(np.unique(z[mask])) == 2:
                stats[key] = arm_counts(z[mask], y[mask])
        result[a+"_vs_"+b] = stats
    size = np.bincount(group)[group]
    keepers = {f"omit_{j}": fold != j for j in range(5)}
    keepers.update(singletons=size == 1, omit_largest=size < size.max())
    for name, keep in keepers.items():
        subset = {key: order_by_score(scores[key][keep], ids[keep]) for key in ("U", "R")}
        sel = lists(subset, int(keep.sum())//5)
        result["perturbations"][name] = contrast(sel["U"], sel["R"], z[keep], y[keep])
    return result


def run(folder, models, out):
    start = time.perf_counter()
    if out.exists():
        raise FileExistsError("Choose a fresh aggregate output directory")
    v = load_verified(folder, "V")
    n = len(v)
    fit, pairs, history = read_fit(models, n)
    scores = build_scores(pairs)
    ranks = {key: order_by_score(p, v.data_id.values) for key, p in scores.items()}
    chosen = lists(ranks, n//5)
    masks = split_groups(chosen["U"], chosen["R"])
    group, fold = profiles(folder/"V.csv")
    z, y = v.is_treat.values, v.label.values
    pair = (10*v.f43.values + v.f44.values).astype(int)
    prop, m0, m1 = crossfit(np.ascontiguousarray(v[FEATURES].values), z, y, pair, fold)
    gamma, scenarios = working_scores(z, y, prop, m0, m1)
    old = json.loads((ROOT/"docs/phase03/results.json").read_text(encoding="utf-8"))
    for key, values in gamma.items():
        np.testing.assert_allclose(values.mean(), old["validation"]["estimates"][key], rtol=1e-10)
    summary = dict(n=n, input_hash=HASHES["V"], code={p: checksum(ROOT/p) for p in (
        "uplift/ranking.py", "uplift/validate.py", "docs/phase03/results.json")})
    summary["ranking"] = ranking_checks(scores, ranks, chosen, v, group, fold)
    print("Primary V diagnostic", summary["ranking"]["budgets"]["20"], flush=True)
    summary["groups"] = group_checks(v, history, scores, chosen, masks, group, pair, scenarios)
    for i, item in enumerate(summary["groups"]["quintiles"]["history"]["cells"], 1):
        ref = old["historical"]["validation"]["cells"][str(i)]
        if any(arm["positives"] != ref["arms"][j]["positives"] or arm["n"] != ref["arms"][j]["n"]
               for j, arm in enumerate(item["arms"])):
            raise ValueError("History diagnostic changed")
    methods = list(gamma)
    matrix = np.stack(list(gamma.values()))
    points = paired_draw(np.ones(n, int), ranks, 2*z+y, matrix)
    summary["values"] = {}
    for pct, metrics in points.items():
        summary["values"][pct] = {
            name: dict(zip(methods, values.tolist(), strict=True))
            for name, values in metrics.items() if not isinstance(values, dict)}
    summary["clip_sign_change"] = {
        key: bool(np.sign(val) != np.sign(summary["values"]["20"]["difference"][
            key.replace("_", "_clip_", 1)]))
        for key, val in summary["values"]["20"]["difference"].items() if "_clip" not in key}
    out.mkdir(parents=True)
    for key, data in (("fit", fit), ("validation", summary)):
        write_result(out, key, data)
    for key, groups, seed in (("profile", group, 20261218), ("row", np.arange(n), 20261219)):
        results = bootstrap(groups, ranks, 2*z+y, matrix, methods, seed)
        write_result(out, key, results)
    print("Analysis seconds", round(time.perf_counter()-start, 2))


def write_result(out, name, data):
    path = out/(name+".json")
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write("\n")
    print(path.name, checksum(path), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("folder", "models", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.folder, args.models, args.out)

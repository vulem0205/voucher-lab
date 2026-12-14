"""Paired, profile-level policy evaluation with fixed, out-of-sample scores."""
import numpy as np

from eda.statistics import estimates
from uplift.ranking import CAPACITIES, interval, resample_counts, swap_statistics
from uplift.validate import overlap
from .decision import economy

POLICIES = ("U", "R", "baseline", "linear", "linear_R")
EXTRA = {"baseline_vs_R": ("baseline", "R"), "linear_vs_U": ("linear", "U"),
         "linear_vs_linear_R": ("linear", "linear_R")}
RATIOS = (0., .0025, .005, .01, .02)
GRID = np.arange(101)
SEED = 20261218
DRAWS = 2000


def verify_order(order, n):
    if order.dtype.kind not in "iu" or not np.array_equal(np.sort(order), np.arange(n)):
        raise ValueError("Expected a full permutation")


def components(z, y, prop, m0, m1):
    """Return (no-assignment policy score, increment score) for each working model."""
    results, excluded = {}, {}
    for name, p in prop.items():
        if p.shape != z.shape or not np.all((p > 0) & (p < 1)):
            excluded[name] = "missing support or invalid propensity"
            continue
        for suffix, e in (("", p), ("_clip", np.clip(p, .05, .95))):
            anchor = (1-z)*y/(1-e)
            residual = m0 + (1-z)*(y-m0)/(1-e)
            ipw, dr = estimates(z, y, e, m0, m1)
            results[name+suffix+"_ipw"] = anchor, ipw
            if np.isfinite([m0, m1]).all():
                results[name+suffix+"_dr"] = residual, dr
            else:
                excluded[name+"_dr"] = "unavailable outcome fit"
    return results, excluded


def intervals(values):
    """Index zero is the actual sample, never a bootstrap replicate."""
    point = values[0]
    return dict(point=None if point is None or not np.isfinite(point) else float(point),
                **interval(values[1:]))


def curve(gamma, indices, cuts):
    """Use cumulative sums of blocks delimited by exact integer top-k cutoffs."""
    n = len(indices)
    out = np.zeros((len(gamma), len(cuts)))
    if n < 100:
        total = np.cumsum(gamma[:, indices], axis=1)
        out[:, cuts > 0] = total[:, cuts[cuts > 0]-1]
    else:
        bins = np.add.reduceat(gamma[:, indices], cuts[:-1], axis=1)
        out[:, 1:] = np.cumsum(bins, axis=1)
    return out*(10000/n)


def summarize_curve(gains, q, total):
    qini = gains - q*total[:, None]
    return dict(auuc=np.trapezoid(gains, q, axis=1),
                qini_area=np.trapezoid(qini, q, axis=1), qini=qini)


def band(samples):
    lo, hi = np.percentile(samples[1:], [2.5, 97.5], axis=0)
    return dict(point=samples[0].tolist(), lower=lo.tolist(), upper=hi.tolist())


def raw_comparisons(sorted_ids, code, cuts):
    """All comparisons in the same resampled population. Recompute k even for small draws."""
    output = {}
    for pct in CAPACITIES:
        names = POLICIES if pct == 20 else ("U", "R")
        selected = {k: np.bincount(sorted_ids[k][:cuts[pct]], minlength=len(code)) for k in names}
        pairs = {str(pct): ("U", "R")}
        if pct == 20:
            pairs.update(EXTRA)
        for key, (a, b) in pairs.items():
            delta = selected[a]-selected[b]
            output[key] = swap_statistics(delta, code, int(cuts[-1]))
    return output


def cells_and_checks(orders, z, y, prop, raw):
    """Recount disagreements with boolean masks, independently of the bootstrap code."""
    support, n = {}, len(z)
    for key, item in raw.items():
        pct = int(key) if key.isdigit() else 20
        k = n*pct//100
        left, right = EXTRA.get(key, ("U", "R"))
        a, b = [np.isin(np.arange(n), orders[policy][:k]) for policy in (left, right)]
        shared = int((a & b).sum())
        item.update(k=k, common=shared, share=k/n, cells={})
        if shared + item["swaps"]["point"] != k:
            raise ArithmeticError("Budget mismatch")
        gaps = []
        for label, mask in (("A", a & ~b), ("B", b & ~a)):
            groups = [y[mask & (z == arm)] for arm in (0, 1)]
            item["cells"][label] = [dict(n=len(r), positives=int(r.sum()),
                                         rate=float(r.mean()) if len(r) else None) for r in groups]
            if all(len(r) for r in groups):
                gaps.append(groups[1].mean()-groups[0].mean())
            if key == "20":
                support[label] = {}
                for name, p in prop.items():
                    if np.all((p > 0) & (p < 1)):
                        support[label][name] = overlap(z[mask], p[mask])
                        support[label][name+"_clip"] = overlap(z[mask], np.clip(p[mask], .05, .95))
        if len(gaps) == 2:
            np.testing.assert_allclose(item["D"]["point"], 10000*(k-shared)/n*(gaps[0]-gaps[1]),
                                       rtol=0, atol=1e-9)
    return support


def paired_samples(z, y, groups, orders, base, gamma, draws):
    """Shape of gains is draw x method x list x nominal percentage."""
    n, size = len(z), int(groups.max())+1
    code = 2*z+y
    if not np.array_equal(np.unique(groups), np.arange(size)):
        raise ValueError("Profiles must have consecutive group codes")
    rng = np.random.default_rng(SEED)
    gains = np.empty((draws+1, len(gamma), len(POLICIES), len(GRID)))
    q = np.empty((draws+1, len(GRID)))
    control = np.empty((draws+1, len(gamma)))
    raw = []
    for j in range(draws+1):
        w = resample_counts(groups, size, rng) if j else np.ones(n, dtype=int)
        length = int(w.sum())
        cuts = GRID*length//100
        q[j] = cuts/length
        expanded = {k: np.repeat(order, w[order]) for k, order in orders.items()}
        raw.append(raw_comparisons(expanded, code, cuts))
        control[j] = (base @ w)*(10000/length)
        for i, policy in enumerate(POLICIES):
            gains[j, :, i] = curve(gamma, expanded[policy], cuts)
        # All and none must be independent of the ranking. Set identical endpoints
        # only after verifying the independently calculated sums.
        total = (gamma @ w)*(10000/length)
        if np.max(abs(gains[j, :, :, -1]-total[:, None]), initial=0.) > 1e-7:
            raise ArithmeticError("Inconsistent endpoint")
        gains[j, :, :, -1] = total[:, None]
        if j and j % 500 == 0:
            print("Whole-profile bootstrap", j, flush=True)
    raw_summary = {key: {field: intervals([d[key][field] for d in raw]) for field in stats}
                   for key, stats in raw[0].items()}
    return q, control, gains, raw_summary


def economic_grid(gain, q):
    deltas = []
    for ratio in RATIOS:
        row = economy(gain[0], q[0], 1., ratio)
        net = intervals(gain-10000*q*ratio)
        deltas.append(dict(ratio=ratio, **row, ci=net["ci"], missing=net["missing"]))
    return deltas


def method_report(q, control, gains):
    total = gains[:, 0, -1]
    data = dict(none=intervals(control), all=intervals(control+total),
                ATE=intervals(total), areas={}, budgets={})
    curves, costs = {}, {}
    series = {name: gains[:, i] for i, name in enumerate(POLICIES)}
    series["random"] = q*total[:, None]
    areas = {}
    for key, gain in series.items():
        stats = summarize_curve(gain, q, total)
        areas[key] = stats["auuc"]
        np.testing.assert_allclose(stats["qini_area"], stats["auuc"]-total/2, atol=1e-8)
        data["areas"][key] = {name: intervals(stats[name]) for name in ("auuc", "qini_area")}
        curves[key] = dict(gain=band(gain), qini=band(stats["qini"]))
    data["area_U_minus_R"] = intervals(areas["U"]-areas["R"])
    curves["U_minus_R"] = band(series["U"]-series["R"])
    for pct in CAPACITIES:
        key = str(pct)
        share = q[:, pct]
        budget, economics = {}, {}
        for name, matrix in series.items():
            gain = matrix[:, pct]
            unit = np.divide(gain, share, out=np.full_like(gain, np.nan), where=share > 0)
            budget[name] = dict(gain=intervals(gain), value=intervals(control+gain),
                                per_slot=intervals(unit),
                                vs_random=intervals(gain-series["random"][:, pct]))
            economics[name] = economic_grid(gain, share)
        budget["U_minus_R"] = intervals(series["U"][:, pct]-series["R"][:, pct])
        if pct == 20:
            for comp, (a, b) in EXTRA.items():
                budget[comp] = intervals(series[a][:, pct]-series[b][:, pct])
        data["budgets"][key], costs[key] = budget, economics
    return data, curves, costs


def evaluate(z, y, groups, orders, prop, m0, m1, *, draws=DRAWS):
    n = len(z)
    if (not n or draws <= 0 or set(orders) != set(POLICIES)
            or any(a.shape != (n,) for a in (z, y, groups, m0, m1))
            or not np.isin(z, [0, 1]).all() or not np.isin(y, [0, 1]).all()):
        raise ValueError("Invalid evaluation inputs")
    for order in orders.values():
        verify_order(order, n)
    methods, excluded = components(z, y, prop, m0, m1)
    # Clipping often changes no row. Alias identical configurations to save work.
    unique, aliases = [], {}
    for key in methods:
        source = key.replace("_clip_", "_")
        if source != key and all(np.array_equal(a, b) for a, b in zip(methods[key], methods[source])):
            aliases[key] = source
        else:
            unique.append(key)
    base, gamma = (np.stack([methods[key][i] for key in unique]) if unique else np.empty((0, n))
                   for i in (0, 1))
    q, ctrl, gains, raw = paired_samples(z, y, groups, orders, base, gamma, draws)
    support = cells_and_checks(orders, z, y, prop, raw)
    results = dict(n=n, profiles=int(groups.max())+1, grid=q[0].tolist(), draws=draws, seed=SEED,
                   raw=raw, support=support, excluded=excluded, methods={}, curves={}, economics={},
                   identical_clipped=aliases, clipping_sign_change={})
    for i, key in enumerate(unique):
        report, curves, economics = method_report(q, ctrl[:, i], gains[:, i])
        results["methods"][key] = report
        results["curves"][key] = curves
        results["economics"][key] = economics
        # Direct HT/DR sums cross-check the segmented curves at every operational budget.
        for j, name in enumerate(POLICIES):
            for pct in CAPACITIES:
                expected = gamma[i, orders[name][:n*pct//100]].sum()*10000/n
                np.testing.assert_allclose(gains[0, i, j, pct], expected, rtol=1e-10, atol=1e-9)
    for name, source in aliases.items():
        for section in ("methods", "curves", "economics"):
            results[section][name] = results[section][source]
    for key in methods:
        if "_clip_" in key:
            orig = key.replace("_clip_", "_")
            results["clipping_sign_change"][orig] = {
                str(p): bool(np.sign(results["methods"][key]["budgets"][str(p)]["U_minus_R"]["point"])
                             != np.sign(results["methods"][orig]["budgets"][str(p)]["U_minus_R"]["point"]))
                for p in CAPACITIES}
    return results

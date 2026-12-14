"""Equal unit costs, additive expected responses and a deterministic top-k rule."""
import numpy as np

from uplift.ranking import order_by_score


def allocate(ids, uplift, capacity, *, priority=None, threshold=None):
    """Optimize the supplied score under a slot cap. Threshold is an optional eligibility floor."""
    u = np.asarray(uplift, dtype=float)
    ids = np.asarray(ids, dtype=str)
    if (ids.ndim != 1 or not len(ids) or np.any(ids == "") or u.shape != ids.shape
            or not np.isfinite(u).all() or np.any(abs(u) > 1)):
        raise ValueError("Expected one valid ID and response difference per eligible row")
    if (isinstance(capacity, bool) or not isinstance(capacity, (int, np.integer))
            or not 0 <= capacity <= len(ids)):
        raise ValueError("Invalid slot budget")
    priority = u if priority is None else np.asarray(priority, dtype=float)
    order = order_by_score(priority, ids)
    if threshold is not None:
        if not np.isfinite(threshold):
            raise ValueError("Invalid threshold")
        order = order[priority[order] >= threshold]
    chosen = order[:capacity]
    return dict(indices=chosen, k=len(chosen), q=len(chosen)/len(ids),
                cutoff=float(priority[chosen[-1]]) if len(chosen) else None,
                predicted_gain=float(u[chosen].sum()))


def compare(ids, uplift, priorities, capacity):
    """Use one common per-row uplift vector to price the different rankings ex ante."""
    return {name: allocate(ids, uplift, capacity, priority=score)
            for name, score in priorities.items()}


def economy(gain, share, value, cost):
    """Gain on 10,000 eligible rows. All money inputs use the same hypothetical unit."""
    if (not np.isfinite([gain, share, value, cost]).all() or not 0 <= share <= 1
            or (share == 0 and gain != 0) or value <= 0 or cost < 0):
        raise ValueError("Invalid value, unit cost, gain or allocated share")
    spend = 10000*share*cost
    return dict(net=float(value*gain-spend), spend=float(spend),
                break_even_ratio=float(gain/(10000*share)) if gain > 0 else None,
                cost_per_incremental=float(spend/gain) if gain > 0 else None)

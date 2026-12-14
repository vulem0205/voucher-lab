"""Price a hypothetical fixed-capacity allocation from verified aggregates only."""
import argparse
from decimal import Decimal, InvalidOperation
import math
from pathlib import Path

from .decision import economy
from .verify import LISTS, verify


def parse_cost(text):
    """Reject nonzero decimal costs lost in the conversion to binary floating point."""
    cost = float(text)
    if not math.isfinite(cost) or cost < 0:
        raise ValueError("Expected a finite nonnegative cost")
    if cost == 0:
        try:
            if not Decimal(text).is_zero():
                raise ValueError("Cost is too small to represent")
        except InvalidOperation as exc:
            raise ValueError("Invalid decimal cost") from exc
    return cost


def priced_case(gain, share, value, cost, cases):
    result = economy(gain, share, value, cost)
    result["interval"] = None
    for case in cases:
        # A positive representable cost divided by a large value can still round to zero.
        if cost > 0 and case["ratio"] == 0:
            continue
        if math.isclose(cost/value, case["ratio"], rel_tol=1e-12) and case["ci"] is not None:
            # These are percentiles of paired net draws, including the realized q in each draw.
            result["interval"] = [v*value for v in case["ci"]]
            break
    return result


def rows(summary, economics, capacity, value, cost):
    if capacity not in (5, 10, 20, 40):
        raise ValueError("Use one of the four registered capacities")
    pct = str(capacity)
    q = summary["raw"][pct]["share"]
    output = []
    for key, method in summary["methods"].items():
        if key in summary["identical_clipped"]:
            continue
        for policy in LISTS:
            gain = method["budgets"][pct][policy]["gain"]["point"]
            result = priced_case(gain, q, value, cost, economics[key][pct][policy])
            output.append(dict(method=key, policy=policy, gain=gain, **result))
    return output


def display(value):
    return "NA" if value is None else f"{value:.4f}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capacity", type=int, choices=(5, 10, 20, 40), default=20)
    parser.add_argument("--value", type=float, required=True, help="Hypothetical value per incremental response")
    parser.add_argument("--cost", type=parse_cost, required=True, help="Hypothetical cost per assignment")
    args = parser.parse_args()
    summary, _, economics = verify(Path(__file__).resolve().parents[1]/"docs/phase05")
    data = rows(summary, economics, args.capacity, args.value, args.cost)
    print("Hypothetical only. Gain and net versus none per 10,000 eligible rows.")
    print("Intervals only for the five registered ratios. Identical clipped results shown once.")
    print("method,policy,gain,spend,net,net_lo,net_hi,break_even_cost_over_value,cost_per_increment")
    for row in data:
        vals = [row["gain"], row["spend"], row["net"], *(row["interval"] or [None, None]),
                row["break_even_ratio"], row["cost_per_incremental"]]
        print(",".join([row["method"], row["policy"], *map(display, vals)]))

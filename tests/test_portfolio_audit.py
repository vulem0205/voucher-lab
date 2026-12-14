"""Tiny counts are arithmetic fixtures, never empirical evidence."""
import copy
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def example():
    # k = floor(53 * .20) = 10. Only six slots move.
    return {"n": 53, "raw": {"20": {
        "common": 4,
        "cells": {
            "A": [{"n": 2, "positives": 1}, {"n": 4, "positives": 3}],
            "B": [{"n": 3, "positives": 2}, {"n": 3, "positives": 1}],
        },
    }}}


class PortfolioAuditTests(unittest.TestCase):
    def test_unequal_arms_and_denominators(self):
        from scripts.portfolio_audit import calculate
        row, = calculate(example())
        self.assertEqual((row["pct"], row["k"], row["swaps"]), (20, 10, 6))
        self.assertAlmostEqual(row["per_swap"], 10000 * 7 / 12)
        self.assertAlmostEqual(row["per_eligible"], 10000 * 7 / 12 * 6 / 53)

    def test_exchanging_the_exclusive_groups_reverses_sign(self):
        from scripts.portfolio_audit import calculate
        data = example()
        cells = data["raw"]["20"]["cells"]
        cells["A"], cells["B"] = cells["B"], cells["A"]
        self.assertAlmostEqual(calculate(data)[0]["per_eligible"], -35000 / 53)

    def test_no_swaps_has_zero_total_and_undefined_rate(self):
        from scripts.portfolio_audit import calculate
        data = example()
        data["raw"]["20"]["common"] = 10
        for pair in data["raw"]["20"]["cells"].values():
            for cell in pair:
                cell.update(n=0, positives=0)
        row, = calculate(data)
        self.assertIsNone(row["per_swap"])
        self.assertEqual(row["per_eligible"], 0)

    def test_missing_support_is_not_zero(self):
        from scripts.portfolio_audit import calculate
        data = example()
        cells = data["raw"]["20"]["cells"]["A"]
        cells[0].update(n=0, positives=0)
        cells[1].update(n=6)
        row, = calculate(data)
        self.assertIsNone(row["per_swap"])
        self.assertIsNone(row["per_eligible"])

    def test_reject_impossible_missing_or_inconsistent_counts(self):
        from scripts.portfolio_audit import calculate
        for change in ({"n": 3}, {"positives": -1}, {"positives": 3},
                       {"positives": None}, {"positives": 0.5}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                data = example()
                data["raw"]["20"]["cells"]["A"][0].update(change)
                calculate(data)
        data = example()
        data["raw"]["20"]["cells"]["B"].pop()
        with self.assertRaises(ValueError):
            calculate(data)

    def test_all_four_saved_budgets_and_drift(self):
        from scripts.portfolio_audit import reconcile
        data = json.loads((ROOT/"docs/phase05/summary.json").read_bytes())
        rows = reconcile(data)
        self.assertEqual([r["pct"] for r in rows], [5, 10, 20, 40])
        self.assertEqual(rows[2]["swaps"], 8852)
        self.assertAlmostEqual(rows[2]["per_eligible"], 4.75452960784916)
        altered = copy.deepcopy(data)
        altered["raw"]["10"]["D"]["point"] += 1
        with self.assertRaises(ValueError):
            reconcile(altered)
        del data["raw"]["5"]
        with self.assertRaises(ValueError):
            reconcile(data)

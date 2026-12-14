import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from policy.verify import area, check_raw, require_close, verify

EVIDENCE = Path(__file__).resolve().parents[1]/"docs/phase05"


class AggregateTests(unittest.TestCase):
    def test_hand_computed_contrast_and_corruption(self):
        row = dict(k=4, common=2, swaps={"point": 2}, gA={"point": 1.}, gB={"point": -1.},
                   D={"point": 2000.}, per_swap={"point": 20000.},
                   cells={"A": [dict(n=1, positives=0, rate=0), dict(n=1, positives=1, rate=1)],
                          "B": [dict(n=1, positives=1, rate=1), dict(n=1, positives=0, rate=0)]})
        check_raw(row, 20, 20)
        row["common"] = 3
        with self.assertRaises(ValueError):
            check_raw(row, 20, 20)

    def test_actual_q_and_nonfinite_rejection(self):
        self.assertAlmostEqual(area([0., .25, 1.], [0., 1., 4.]), 2.)
        with self.assertRaises(ValueError):
            require_close(float("inf"), float("inf"))
        with self.assertRaises(ValueError):
            require_close(0., None)

    def test_completion_cannot_be_replaced_together_with_its_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for name in ("freeze", "opened", "curves", "economics"):
                (folder/(name+".json")).write_bytes((EVIDENCE/(name+".json")).read_bytes())
            changed = (EVIDENCE/"summary.json").read_bytes() + b"\n"
            (folder/"summary.json").write_bytes(changed)
            record = json.loads((EVIDENCE/"completed.json").read_bytes())
            record["outputs"]["summary.json"] = hashlib.sha256(changed).hexdigest()
            (folder/"completed.json").write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "receipt"):
                verify(folder)

    def test_paired_intervals_agree_across_final_tables(self):
        with contextlib.redirect_stdout(io.StringIO()):
            summary, curves, costs = verify(EVIDENCE)
        for method, data in summary["methods"].items():
            for pct, entry in data["budgets"].items():
                i = int(pct)
                gap = curves[method]["U_minus_R"]
                for side, field in enumerate(("lower", "upper")):
                    require_close(entry["U_minus_R"]["ci"][side], gap[field][i])
                    for policy, cases in costs[method][pct].items():
                        self.assertEqual(cases[0]["ratio"], 0.)
                        gain = entry[policy]["gain"]["ci"][side]
                        require_close(gain, cases[0]["ci"][side])
                        require_close(gain, curves[method][policy]["gain"][field][i])
                        require_close(entry[policy]["vs_random"]["ci"][side],
                                      curves[method][policy]["qini"][field][i])

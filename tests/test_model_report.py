import json
import unittest
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from eda.prepare import checksum
from uplift.figures import panels


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/"docs"/"phase04"


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in DATA.glob("*.json")}

    def test_stored_artifacts_agree_with_locked_inputs_and_code(self):
        d = self.results
        for path, digest in {**d["fit"]["environment"]["sha256"],
                             **d["validation"]["code"]}.items():
            self.assertEqual(checksum(ROOT/path), digest, path)
        self.assertEqual(d["check"]["code_sha256"], checksum(ROOT/"uplift/check.py"))
        for fit in d["fit"]["fits"].values():
            self.assertTrue(fit["reload_equal"])
            for arm in fit["arms"]:
                self.assertEqual(sum(cell["n"] for cell in arm["reliability"]), arm["validation"]["n"])

    def test_profile_interval_and_estimators_reconcile(self):
        d = self.results["validation"]
        for key in ("profile", "row"):
            stats = self.results[key]["intervals"]["20"]["raw"]["D"]
            self.assertEqual(stats["missing"], 0)
            np.testing.assert_allclose(self.results["check"]["intervals"][key]["observed"], stats["ci"])
        for pct, values in d["values"].items():
            k = d["ranking"]["budgets"][pct]["k"]
            for method, difference in values["difference"].items():
                self.assertAlmostEqual(values["U"][method]-values["R"][method], difference)
                self.assertAlmostEqual(values["random"][method], k*values["all"][method]/d["n"])

    def test_four_aggregate_panels_render(self):
        pictures = panels(self.results)
        self.assertEqual(set(pictures), {"calibration", "swaps", "allocation", "sensitivity"})
        for fig in pictures.values():
            fig.canvas.draw()
            self.assertTrue(fig.axes)
            plt.close(fig)

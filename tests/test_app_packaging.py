import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from policy.verify import COMPLETED
from voucher.export import build_page

ROOT = Path(__file__).resolve().parents[1]


class PackagingTests(unittest.TestCase):
    def test_html_is_self_contained_with_exactly_twenty_cases(self):
        html = build_page()
        self.assertNotIn('src="/', html)
        self.assertNotIn('href="/', html)
        self.assertIn("default-src 'none'", html)
        payload = re.search('<script id="cases" type="application/json">(.+?)</script>', html)
        cases = json.loads(payload.group(1))
        self.assertEqual(len(cases), 20)
        for case in cases.values():
            self.assertEqual(case["receipt"], COMPLETED)
            self.assertEqual(len(case["methods"]), 6)
            self.assertTrue(all(len(item["policies"]) == 3 for item in case["methods"].values()))
            self.assertNotIn("data_id", json.dumps(case))
        self.assertAlmostEqual(cases["20/0.5"]["methods"]["overall_dr"]["policies"]["U"]["net"],
                               12.5184207198)
        actual = json.loads((ROOT/"docs/phase05/economics.json").read_bytes())
        for key, case in cases.items():
            pct, ratio = key.split("/")
            for method, table in case["methods"].items():
                for policy, price in table["policies"].items():
                    expected = next(x for x in actual[method][pct][policy]
                                    if x["ratio"] == float(ratio)/100)
                    self.assertEqual(price["net"], expected["net"])
                    self.assertEqual(price["interval"], expected["ci"])
                    self.assertEqual(price["break_even_ratio"], expected["break_even_ratio"])

    def test_docker_context_is_explicitly_limited_to_aggregate_service(self):
        scoped = [line for line in (ROOT/".dockerignore").read_text().splitlines()
                  if line and not line.startswith("#")]
        self.assertEqual(scoped[0], "**")
        self.assertTrue(all(line.startswith("!") for line in scoped[1:]))
        names = {line[1:] for line in scoped[1:]}
        expected = {"requirements-web.txt", "policy/scenario.py", "policy/decision.py",
                    "policy/verify.py", "uplift/ranking.py"}
        expected.update("voucher/"+n+".py" for n in ("__init__", "web", "operations", "scenarios"))
        expected.update("voucher/static/"+n for n in ("app.js", "index.html", "style.css", "mark.svg"))
        expected.update("docs/phase05/"+n+".json" for n in (
            "completed", "opened", "freeze", "summary", "economics", "curves"))
        self.assertEqual(names, expected)
        self.assertTrue(all((ROOT/name).is_file() for name in names))
        recipe = (ROOT/"Dockerfile").read_text()
        includes = {name for line in recipe.splitlines() if line.startswith("COPY ")
                    for name in line.split()[1:-1]}
        self.assertEqual(includes, expected)
        self.assertIn("USER 10001:10001", recipe)
        self.assertRegex(recipe, r"FROM python:.*@sha256:[0-9a-f]{64}")
        self.assertIn("policy.verify docs/phase05", recipe)

    def test_demo_is_current(self):
        self.assertEqual((ROOT/"docs/phase06/VoucherLab.html").read_text(encoding="utf8"), build_page())

    def test_isolated_web_source_tree_runs_without_research_files(self):
        # Exercise the Python source closure. This does not simulate the Linux engine.
        with tempfile.TemporaryDirectory() as tmp:
            for line in (ROOT/".dockerignore").read_text().splitlines():
                if line.startswith("!"):
                    target = Path(tmp)/line[1:]
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ROOT/line[1:], target)
            check = """
import sys
sys.path.insert(0, ".")
from voucher.web import create_app
from voucher.scenarios import Inputs, Snapshot
create_app()
case = Snapshot().scenario(Inputs(capacity=20, value=1, cost=0.005))
assert case.current.slots == 25435
assert not ({"voucher.batch", "policy.locked", "joblib", "sklearn", "eda.statistics"} & set(sys.modules))
"""
            run = subprocess.run([sys.executable, "-I", "-c", check], cwd=tmp,
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)

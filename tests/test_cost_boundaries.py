"""Cost parsing, scale and uncertainty at the public API and CLI boundaries."""
import contextlib
import io
import subprocess
import sys
import unittest

from httpx import ASGITransport, AsyncClient

from voucher.web import create_app

URL = "/api/v1/scenario"


class CostTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        app = create_app()
        await self.enterAsyncContext(app.router.lifespan_context(app))
        self.client = await self.enterAsyncContext(AsyncClient(
            transport=ASGITransport(app=app), base_url="http://127.0.0.1"))

    async def test_unrepresentable_cost_is_not_a_free_voucher(self):
        for cost in ("-1e-500", "1e-500", "1e-99999999999999999999"):
            with self.subTest(cost=cost):
                result = await self.client.get(URL, params=dict(capacity=20, value=1, cost=cost))
                self.assertEqual(result.status_code, 422)
                self.assertEqual(result.json()["error"]["code"], "invalid_scenario")
                self.assertNotIn(cost, result.text)
        result = await self.client.get(URL, params=dict(capacity=20, value=1, cost="0.00"))
        self.assertEqual(result.status_code, 200)
        self.assertIsNotNone(result.json()["methods"]["overall_dr"]["policies"]["U"]["interval"])

    async def test_ratio_underflow_does_not_borrow_the_zero_price_interval(self):
        result = await self.client.get(URL, params=dict(capacity=5, value="1e9", cost="1e-320"))
        self.assertEqual(result.status_code, 200)
        for method in result.json()["methods"].values():
            for row in method["policies"].values():
                self.assertGreater(row["spend"], 0.)
                self.assertIsNone(row["interval"])

    async def test_concurrent_prices_preserve_units_and_primary_contrast(self):
        import asyncio
        responses = await asyncio.gather(*(self.client.get(URL, params=dict(
            capacity=10, value=v, cost=c)) for v, c in [(1, .005), (10, .05), (1, .005001), (1, .005)]))
        self.assertTrue(all(r.status_code == 200 for r in responses))
        first, scaled, other, repeat = (r.json() for r in responses)
        self.assertEqual(first, repeat)
        for case in (scaled, other):
            self.assertEqual(first["primary"], case["primary"])
            self.assertEqual(first["current"], case["current"])
        for name, method in first["methods"].items():
            for key, item in method["policies"].items():
                target = scaled["methods"][name]["policies"][key]
                self.assertEqual(item["gain"], target["gain"])
                self.assertEqual(item["break_even_ratio"], target["break_even_ratio"])
                for field in ("net", "spend", "cost_per_incremental"):
                    if item[field] is None:
                        self.assertIsNone(target[field])
                    else:
                        self.assertAlmostEqual(target[field], 10*item[field])
                for i in (0, 1):
                    self.assertAlmostEqual(target["interval"][i], 10*item["interval"][i])
                self.assertIsNone(other["methods"][name]["policies"][key]["interval"])


class CommandTests(unittest.TestCase):
    def test_cli_rejects_nonzero_cost_rounded_to_zero(self):
        run = subprocess.run([sys.executable, "-m", "policy.scenario", "--value=1", "--cost=1e-500"],
                             capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 2)
        self.assertNotIn(b"Hypothetical", run.stdout)

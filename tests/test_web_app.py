import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from httpx import ASGITransport, AsyncClient

from policy.verify import COMPLETED
from voucher.web import create_app


URL = "/api/v1/scenario"
DEFAULT = {"capacity": 20, "value": 1, "cost": 0.005}


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        log = io.StringIO()
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.events = stack.enter_context(contextlib.redirect_stderr(log))
        app = create_app()
        await self.enterAsyncContext(app.router.lifespan_context(app))
        self.client = await self.enterAsyncContext(AsyncClient(
            transport=ASGITransport(app=app), base_url="http://127.0.0.1"))

    async def test_health_get_and_typed_contract(self):
        response = await self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["receipt"], COMPLETED)
        self.assertEqual(response.json()["mode"], "aggregates_only")
        schema = (await self.client.get("/openapi.json")).json()
        self.assertIn("Scenario", schema["components"]["schemas"])
        self.assertFalse(any(p for p in schema["paths"] if "upload" in p or "rank" in p))

    async def test_default_evidence_denominators_and_comparators(self):
        data = (await self.client.get(URL, params=DEFAULT)).json()
        self.assertEqual(data["n"], 127177)
        self.assertEqual(data["current"]["slots"], 25435)
        self.assertEqual(data["current"]["swaps"], 8852)
        self.assertAlmostEqual(data["primary"]["point"], 4.7545296078)
        self.assertAlmostEqual(data["current"]["per_swap"]["point"], 68.3084966)
        self.assertEqual(len(data["methods"]), 6)
        for method in data["methods"].values():
            self.assertLess(method["u_minus_r"]["ci"][0], 0)
            self.assertGreater(method["u_minus_random"]["ci"][0], 0)
            self.assertEqual(set(method["policies"]), {"U", "R", "random"})
        u = data["methods"]["overall_dr"]["policies"]["U"]
        self.assertAlmostEqual(u["net"], 12.5184207198)
        self.assertAlmostEqual(u["interval"][0], -1.1339387469)

    async def test_parameters_never_change_primary_or_invent_uncertainty(self):
        for capacity in [5, 10, 20, 40]:
            params = dict(capacity=capacity, value=2, cost=.013)
            result = (await self.client.get(URL, params=params)).json()
            self.assertEqual(result["current"]["slots"], result["n"]*capacity//100)
            self.assertAlmostEqual(result["primary"]["point"], 4.7545296078)
            for method in result["methods"].values():
                for row in method["policies"].values():
                    self.assertIsNone(row["interval"])
                    self.assertAlmostEqual(row["net"], 2*row["gain"]-row["spend"])

    async def test_no_case_echo_in_logs_or_errors(self):
        for change in ({"capacity": 0}, {"capacity": 30}, {"value": 0}, {"cost": -1},
                       {"cost": "NaN"}, {"value": "1e999"}, {"value": "1e-999"},
                       {"value": "9e300"}, {"data_id": "do-not-log-me"}, {"path": "do-not-log-me"}):
            r = await self.client.get(URL, params={**DEFAULT, **change})
            self.assertEqual(r.status_code, 422, change)
            self.assertEqual(r.json()["error"]["code"], "invalid_scenario")
            self.assertNotIn("do-not-log-me", r.text)
        self.assertNotIn("do-not-log-me", self.events.getvalue())
        self.assertGreaterEqual((await self.client.get("/healthz")).json()["errors"], 10)

    async def test_read_only_rejects_duplicate_params_and_missing_assumptions(self):
        for route in (URL, URL+"?capacity=20&cost=1&value=1&cost=0"):
            self.assertEqual((await self.client.get(route)).status_code, 422)
        for method, path, status in (("GET", "/docs", 404), ("GET", "/docs/phase05/summary.json", 404),
                                     ("POST", URL, 405), ("GET", "/batch", 404)):
            r = await self.client.request(method, path)
            self.assertEqual(r.status_code, status)
            self.assertIn("error", r.json())
        self.assertEqual((await self.client.get(URL, headers={"Host":"example.org"})).status_code, 400)

    async def test_missing_evidence_prevents_startup(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(RuntimeError):
            app = create_app(Path(d))
            async with app.router.lifespan_context(app):
                self.fail("missing data must prevent a ready service")

    async def test_browser_assets_are_local(self):
        page = await self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn('lang="vi"', page.text)
        self.assertNotIn("https://", page.text)
        self.assertIn("default-src 'self'", page.headers["content-security-policy"])
        for path in ["/app.js", "/style.css"]:
            self.assertEqual((await self.client.get(path)).status_code, 200)

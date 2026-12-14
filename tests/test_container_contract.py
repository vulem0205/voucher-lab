import copy
import unittest

from scripts.check_service import check_grid, check_schema, offline_grid, reference_grid
from voucher.web import create_app


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expected = reference_grid()

    def test_complete_aggregate_projection(self):
        report = check_grid(self.expected, offline_grid())
        self.assertEqual(report["cases"], 20)
        self.assertEqual(report["policy_rows"], 360)
        self.assertEqual(report["paired_contrasts"], 360)

    def test_detects_wrong_interval_even_when_point_matches(self):
        changed = copy.deepcopy(self.expected)
        changed["40/2"]["methods"]["pair_dr"]["policies"]["R"]["interval"][0] += .01
        with self.assertRaisesRegex(ValueError, "40/2"):
            check_grid(self.expected, changed)

    def test_rejects_missing_case_or_additional_data(self):
        changed = dict(self.expected)
        changed.pop("5/0")
        with self.assertRaises(ValueError):
            check_grid(self.expected, changed)
        changed = copy.deepcopy(self.expected)
        changed["10/1"]["rows"] = []
        with self.assertRaises(ValueError):
            check_grid(self.expected, changed)

    def test_live_schema_requires_read_only_routes_and_explicit_pricing(self):
        schema = create_app().openapi()
        check_schema(schema)
        route = schema["paths"]["/api/v1/scenario"]
        route["post"] = {}
        with self.assertRaises(ValueError):
            check_schema(schema)
        del route["post"]
        route["get"]["parameters"][-1]["required"] = False
        with self.assertRaises(ValueError):
            check_schema(schema)

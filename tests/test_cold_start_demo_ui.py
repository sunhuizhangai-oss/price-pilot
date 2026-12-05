"""Cold-start demo UI must display engine outputs, not a second calculator."""
import json
import subprocess
import sys
import threading
import unittest
from urllib.request import Request, urlopen

from backend.cold_start_case import optimize_for_demo, simulated_case
from backend.pricing_engine import CostStructure, DemandScenario, optimize_prices


def _engine_case(costs=None):
    case = simulated_case()
    cost = costs or CostStructure(
        unit_cogs=case["costs"]["unit_cogs"],
        other_variable_cost_per_unit=case["costs"]["other_variable_cost_per_unit"],
        percentage_fee_rate=case["costs"]["fee_rate_pct"] / 100,
        fixed_period_cost=case["costs"]["fixed_period_cost"],
        unsold_unit_loss=case["costs"]["unsold_unit_loss"],
    )
    scenarios = [
        DemandScenario(
            item["name"], item["reference_price"], item["reference_units"],
            item["elasticity"], evidence_label=item["evidence_label"],
            notes=item.get("notes", ""),
        )
        for item in case["scenarios"]
    ]
    return cost, scenarios, case["price_candidates"]


class ColdStartDemoApiTests(unittest.TestCase):
    def test_simulated_dataset_matches_cold_start_example_rules(self):
        base = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "base_case",
            "objective": "contribution_profit",
        })
        robust = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "maximin",
            "objective": "contribution_profit",
        })
        self.assertTrue(base["ok"])
        self.assertTrue(robust["ok"])
        self.assertEqual(base["recommended_price"], 29)
        self.assertEqual(robust["recommended_price"], 19)
        self.assertEqual(base["engine_recommendations"]["base_case"], 29)
        self.assertEqual(base["engine_recommendations"]["maximin"], 19)
        self.assertTrue(base["human_approval_required"])
        self.assertFalse(base["auto_execute"])

    def test_candidate_table_copies_engine_sales_revenue_and_profit(self):
        result = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "base_case",
            "objective": "contribution_profit",
        })
        costs, scenarios, prices = _engine_case()
        engine = optimize_prices(
            costs, scenarios, prices, selection_rule="base_case",
            base_scenario="base", objective="contribution_profit",
        )
        self.assertEqual(
            [row["price"] for row in result["candidates"]],
            [row["price"] for row in engine["candidate_results"]],
        )
        for row, engine_row in zip(result["candidates"], engine["candidate_results"]):
            focus = next(item for item in engine_row["scenario_results"] if item["scenario"] == "base")
            self.assertEqual(row["expected_sales"], focus["expected_sales"])
            self.assertEqual(row["revenue"], focus["gross_revenue"])
            self.assertEqual(row["expected_profit"], focus["expected_contribution_profit"])
            self.assertEqual(row["evidence_label"], "simulation")
            self.assertEqual(row["evidence_label_zh"], "模拟假设")
            self.assertEqual(len(row["scenarios"]), 3)
            for shown, raw in zip(row["scenarios"], engine_row["scenario_results"]):
                self.assertEqual(shown["expected_sales"], raw["expected_sales"])
                self.assertEqual(shown["revenue"], raw["gross_revenue"])
                self.assertEqual(shown["expected_profit"], raw["expected_contribution_profit"])
                self.assertEqual(shown["evidence_label"], "simulation")
        recommended = next(row for row in result["candidates"] if row["recommended"])
        self.assertEqual(recommended["price"], 29)
        self.assertIn("模拟假设", result["explanation"])
        self.assertIn("29", result["explanation"])
        self.assertIn("19", result["explanation"])
        self.assertNotIn("因果", result["explanation"])

    def test_maximin_focus_is_the_worst_engine_scenario(self):
        result = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "maximin",
            "objective": "contribution_profit",
        })
        costs, scenarios, prices = _engine_case()
        engine = optimize_prices(costs, scenarios, prices, selection_rule="maximin")
        recommended = next(row for row in result["candidates"] if row["recommended"])
        self.assertEqual(recommended["price"], 19)
        engine_row = next(row for row in engine["candidate_results"] if row["price"] == 19)
        worst = min(engine_row["scenario_results"], key=lambda item: item["expected_contribution_profit"])
        self.assertEqual(recommended["focus_scenario"], worst["scenario"])
        self.assertEqual(recommended["expected_sales"], worst["expected_sales"])
        self.assertEqual(recommended["revenue"], worst["gross_revenue"])
        self.assertEqual(recommended["expected_profit"], worst["expected_contribution_profit"])
        self.assertIn("19", result["explanation"])
        self.assertIn("保守", result["explanation"])

    def test_cost_change_is_recompared_by_the_engine(self):
        original = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "base_case",
            "objective": "contribution_profit",
        })
        changed = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "maximin",
            "objective": "contribution_profit",
            "costs": {
                "unit_cogs": {"value": 8, "source": "user_input"},
            },
        })
        self.assertTrue(changed["ok"])
        self.assertEqual(changed["recommended_price"], 24)
        self.assertEqual(changed["input_provenance"]["unit_cogs"]["source"], "user_input")
        self.assertEqual(changed["input_provenance"]["fixed_period_cost"]["source"], "simulation")
        costs, scenarios, prices = _engine_case(CostStructure(8, 1, 0.05, 80))
        engine = optimize_prices(costs, scenarios, prices, selection_rule="maximin")
        self.assertEqual(changed["recommended_price"], engine["recommended_price_under_assumptions"])
        original_29 = next(row for row in original["candidates"] if row["price"] == 29)
        changed_base = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "base_case",
            "costs": {"unit_cogs": {"value": 8, "source": "user_input"}},
        })
        changed_29 = next(row for row in changed_base["candidates"] if row["price"] == 29)
        self.assertEqual(changed_29["expected_sales"], original_29["expected_sales"])
        self.assertEqual(changed_29["revenue"], original_29["revenue"])
        self.assertNotEqual(changed_29["expected_profit"], original_29["expected_profit"])
        self.assertIn("24", changed["explanation"])

    def test_fixed_cost_changes_profit_without_changing_volume(self):
        baseline = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "base_case",
        })
        updated = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "base_case",
            "costs": {"fixed_period_cost": {"value": 0, "source": "user_input"}},
        })
        before = next(row for row in baseline["candidates"] if row["price"] == 29)
        after = next(row for row in updated["candidates"] if row["price"] == 29)
        self.assertEqual(after["expected_sales"], before["expected_sales"])
        self.assertEqual(after["revenue"], before["revenue"])
        self.assertAlmostEqual(after["expected_profit"] - before["expected_profit"], 80, places=4)
        self.assertEqual(updated["recommended_price"], 29)

    def test_blank_cost_asks_instead_of_inventing_a_price(self):
        result = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "base_case",
            "costs": {"unit_cogs": {"value": "", "source": "user_input"}},
        })
        self.assertFalse(result["ok"])
        self.assertIsNone(result["recommended_price"])
        self.assertEqual(result["candidates"], [])
        self.assertTrue(any("单位商品成本" in item["question"] for item in result["missing_inputs"]))

    def test_unnamed_request_does_not_load_the_simulation_silently(self):
        result = optimize_for_demo({})
        self.assertFalse(result["ok"])
        self.assertIsNone(result["recommended_price"])
        self.assertTrue(result["missing_inputs"])

    def test_expected_value_without_probabilities_is_rejected(self):
        result = optimize_for_demo({
            "use_simulated_dataset": True,
            "selection_rule": "expected_value",
        })
        self.assertFalse(result["ok"])
        self.assertIsNone(result["recommended_price"])
        self.assertTrue(any("概率" in item["question"] for item in result["missing_inputs"]))

    def test_cli_demo_still_prints_engine_recommendations(self):
        output = subprocess.check_output(
            [sys.executable, "-m", "examples.cold_start_demo"], text=True,
        )
        self.assertIn("base_case 29.0", output)
        self.assertIn("maximin 19.0", output)


class ColdStartDemoHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from backend.agent_app import Handler
        from http.server import ThreadingHTTPServer
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def _get(self, path):
        with urlopen(f"http://127.0.0.1:{self.port}{path}") as response:
            body = response.read()
            return response.status, response.headers.get("Content-Type", ""), body

    def _post(self, path, payload):
        raw = json.dumps(payload).encode()
        request = Request(
            f"http://127.0.0.1:{self.port}{path}", data=raw,
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request) as response:
            return response.status, json.loads(response.read().decode())

    def test_page_exposes_required_labels_and_engine_endpoint(self):
        status, content_type, body = self._get("/cold-start")
        html = body.decode()
        self.assertEqual(status, 200)
        self.assertIn("text/html", content_type)
        self.assertIn("预计销量", html)
        self.assertIn("销售额", html)
        self.assertIn("预计利润", html)
        self.assertIn("模拟假设", html)
        self.assertIn("决策方法", html)
        self.assertIn("最差情景（保护利润）", html)
        self.assertIn("/api/cold-start/optimize", html)
        self.assertNotIn("expected_sales*", html)
        self.assertNotIn("unit_contribution", html)

    def test_http_round_trip_reproduces_29_and_19(self):
        status, case = self._post("/api/cold-start/optimize", {
            "use_simulated_dataset": True,
            "selection_rule": "base_case",
            "objective": "contribution_profit",
        })
        self.assertEqual(status, 200)
        self.assertEqual(case["recommended_price"], 29)
        status, robust = self._post("/api/cold-start/optimize", {
            "use_simulated_dataset": True,
            "selection_rule": "maximin",
            "objective": "contribution_profit",
        })
        self.assertEqual(robust["recommended_price"], 19)
        self.assertEqual(len(case["candidates"]), 6)


if __name__ == "__main__":
    unittest.main()

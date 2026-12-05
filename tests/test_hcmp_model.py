import unittest

from backend.hcmp import (
    ConsumerSegment, ProductAlternative, choice_probabilities,
    evaluate_portfolio, pareto_frontier, enumerate_price_portfolios,
    generate_synthetic_choice_tasks,
)


class HCMPModelTests(unittest.TestCase):
    def setUp(self):
        self.segments = [
            ConsumerSegment("price_sensitive", 100, 0.018,
                            {"warmth": 0.3, "service": 0.1}),
            ConsumerSegment("quality_oriented", 70, 0.009,
                            {"warmth": 1.2, "service": 0.2}),
            ConsumerSegment("experience_oriented", 50, 0.012,
                            {"warmth": 0.3, "service": 1.1}),
        ]
        self.own = [
            ProductAlternative("basic", 599, {"warmth": 1, "service": 0},
                               True, 320, 0.0, 20),
            ProductAlternative("premium", 799, {"warmth": 2, "service": 1},
                               True, 410, 0.0, 15),
        ]
        self.competitors = [
            ProductAlternative("competitor_low", 499,
                               {"warmth": 0.7, "service": 0}, False,
                               evidence_label="simulated"),
            ProductAlternative("competitor_high", 899,
                               {"warmth": 2.2, "service": 0.5}, False,
                               evidence_label="simulated"),
        ]

    def test_probabilities_sum_to_one_with_outside_option(self):
        result = choice_probabilities(self.segments[0], self.own + self.competitors)
        self.assertAlmostEqual(result["probability_sum"], 1.0, places=12)
        self.assertGreater(result["outside_option_probability"], 0)

    def test_higher_own_price_reduces_own_choice_probability(self):
        a = self.own[0]
        low = ProductAlternative(a.product_id, 599, a.attributes, True, 320, 0, 20)
        high = ProductAlternative(a.product_id, 699, a.attributes, True, 320, 0, 20)
        p_low = choice_probabilities(self.segments[0], [low] + self.competitors)
        p_high = choice_probabilities(self.segments[0], [high] + self.competitors)
        q_low = p_low["alternatives"][0]["choice_probability"]
        q_high = p_high["alternatives"][0]["choice_probability"]
        self.assertGreater(q_low, q_high)

    def test_attribute_preference_changes_choice_share(self):
        price_only = ConsumerSegment("price", 100, .01, {"warmth": 0})
        warmth_pref = ConsumerSegment("warmth", 100, .01, {"warmth": 2})
        alternatives = [
            ProductAlternative("warm", 600, {"warmth": 2}, True, 300, 0, 20),
            ProductAlternative("plain", 600, {"warmth": 0}, True, 300, 0, 20),
        ]
        p0 = choice_probabilities(price_only, alternatives)["alternatives"]
        p1 = choice_probabilities(warmth_pref, alternatives)["alternatives"]
        self.assertAlmostEqual(p0[0]["choice_probability"], p0[1]["choice_probability"])
        self.assertGreater(p1[0]["choice_probability"], p1[1]["choice_probability"])

    def test_competitor_enters_choice_set_and_changes_own_share(self):
        own_only = choice_probabilities(self.segments[0], self.own)["alternatives"][0]["choice_probability"]
        with_competitor = choice_probabilities(
            self.segments[0], [self.own[0], self.competitors[0]]
        )["alternatives"][0]["choice_probability"]
        self.assertLess(with_competitor, own_only)

    def test_inventory_cap_and_portfolio_objectives(self):
        result = evaluate_portfolio(self.segments, self.own + self.competitors, 100)
        own_rows = [r for r in result["products"] if r["is_own"]]
        self.assertTrue(all(r["expected_sales_independent_cap"] <= r["inventory"] for r in own_rows))
        self.assertIn("contribution_profit", result["objectives"])
        self.assertIn("expected_units_sold", result["objectives"])
        self.assertIn("sell_through_rate", result["objectives"])

    def test_pareto_frontier(self):
        rows = [
            {"objectives": {"contribution_profit": 100, "expected_units_sold": 10, "negative_ending_inventory": -10}},
            {"objectives": {"contribution_profit": 90, "expected_units_sold": 12, "negative_ending_inventory": -5}},
            {"objectives": {"contribution_profit": 80, "expected_units_sold": 8, "negative_ending_inventory": -15}},
        ]
        frontier = pareto_frontier(rows)
        self.assertEqual(len(frontier), 2)
        self.assertNotIn(rows[2], frontier)

    def test_price_portfolio_enumeration_returns_frontier(self):
        result = enumerate_price_portfolios(
            self.segments, self.own, self.competitors,
            {"basic": [499, 599, 699], "premium": [699, 799, 899]},
            fixed_period_cost=100,
        )
        self.assertEqual(result["n_price_vectors"], 9)
        self.assertGreaterEqual(len(result["pareto_portfolios"]), 1)

    def test_synthetic_data_is_reproducible_and_labeled(self):
        a = generate_synthetic_choice_tasks(self.segments, self.own, 5, seed=123)
        b = generate_synthetic_choice_tasks(self.segments, self.own, 5, seed=123)
        self.assertEqual(a["tasks"], b["tasks"])
        self.assertTrue(all(x["is_simulated"] for x in a["tasks"]))

    def test_invalid_price_sensitivity_rejected(self):
        with self.assertRaises(ValueError):
            ConsumerSegment("bad", 10, 0, {})


if __name__ == "__main__":
    unittest.main()

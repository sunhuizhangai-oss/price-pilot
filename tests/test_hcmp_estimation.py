import unittest
from backend.hcmp import (
    fit_segmented_mnl, estimate_wtp, generate_randomized_design_tasks
)


class HCMPMnlEstimationTests(unittest.TestCase):
    def setUp(self):
        self.truth = {
            "price_sensitive": {"coefficients": {
                "intercept": 0.0, "price": -0.012,
                "warmth": 0.7, "service": 0.1}},
            "quality_oriented": {"coefficients": {
                "intercept": 0.0, "price": -0.006,
                "warmth": 1.2, "service": 0.2}},
        }
        self.design = generate_randomized_design_tasks(
            self.truth, [399, 499, 599, 699, 799, 899],
            [{"warmth": 0, "service": 0}, {"warmth": 1, "service": 0},
             {"warmth": 0, "service": 1}, {"warmth": 1, "service": 1}],
            tasks_per_segment=1800, seed=20261206,
        )

    def test_simulated_design_is_labeled_and_varied(self):
        self.assertTrue(self.design["is_simulated"])
        self.assertTrue(all(t["is_simulated"] for t in self.design["tasks"]))
        prices={a["price"] for t in self.design["tasks"] for a in t["alternatives"]}
        self.assertGreater(len(prices), 3)

    def test_mle_estimates_separate_segment_price_sensitivity(self):
        fit=fit_segmented_mnl(self.design["tasks"], ["warmth","service"])
        a=fit["segments"]["price_sensitive"]
        b=fit["segments"]["quality_oriented"]
        self.assertGreater(a["price_sensitivity_lambda"], 0)
        self.assertGreater(b["price_sensitivity_lambda"], 0)
        self.assertGreater(a["price_sensitivity_lambda"], b["price_sensitivity_lambda"])
        self.assertEqual(fit["n_tasks"], 3600)

    def test_wtp_is_point_estimate_and_explicitly_limited(self):
        fit=fit_segmented_mnl(self.design["tasks"], ["warmth","service"])
        wtp=estimate_wtp(fit)
        self.assertIn("warmth",wtp["segments"]["quality_oriented"]["wtp"])
        self.assertIn("no_confidence_interval",wtp["segments"]["quality_oriented"]["status"])

    def test_unknown_segment_label_is_rejected(self):
        with self.assertRaises(ValueError):
            fit_segmented_mnl([{"alternatives":[{"product_id":"a","price":10}],"chosen_alternative_id":"a"}],[])


if __name__=="__main__":
    unittest.main()

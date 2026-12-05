import unittest
from backend.hcmp import fit_segmented_mnl, estimate_wtp, generate_randomized_design_tasks

class HCMPMnlEstimationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        truth={
          "price_sensitive":{"coefficients":{"intercept":0.0,"price":-1.2,"warmth":0.7,"service":0.1}},
          "quality_oriented":{"coefficients":{"intercept":0.0,"price":-0.6,"warmth":1.2,"service":0.2}},
        }
        cls.design=generate_randomized_design_tasks(
          truth,[399,499,599,699,799,899],
          [{"warmth":0,"service":0},{"warmth":1,"service":0},
           {"warmth":0,"service":1},{"warmth":1,"service":1}],
          tasks_per_segment=500,seed=20261206)
        cls.fit=fit_segmented_mnl(cls.design["tasks"],["warmth","service"],
          max_iter=1200,learning_rate=0.05,tolerance=1e-5)
    def test_simulated_design_is_labeled_and_varied(self):
        self.assertTrue(self.design["is_simulated"])
        self.assertTrue(all(t["is_simulated"] for t in self.design["tasks"]))
        prices={a["price"] for t in self.design["tasks"] for a in t["alternatives"]}
        self.assertGreater(len(prices),3)
    def test_mle_estimates_separate_segment_price_sensitivity(self):
        a=self.fit["segments"]["price_sensitive"]
        b=self.fit["segments"]["quality_oriented"]
        self.assertGreater(a["price_sensitivity_lambda"],0)
        self.assertGreater(b["price_sensitivity_lambda"],0)
        self.assertGreater(a["price_sensitivity_lambda"],b["price_sensitivity_lambda"])
        self.assertEqual(self.fit["n_tasks"],1000)
    def test_wtp_is_point_estimate_and_explicitly_limited(self):
        wtp=estimate_wtp(self.fit)
        self.assertIn("warmth",wtp["segments"]["quality_oriented"]["wtp"])
        self.assertIn("no_confidence_interval",wtp["segments"]["quality_oriented"]["status"])
    def test_unknown_segment_label_is_rejected(self):
        with self.assertRaises(ValueError):
            fit_segmented_mnl([{"alternatives":[{"product_id":"a","price":10}],"chosen_alternative_id":"a"}],[])
if __name__=="__main__":unittest.main()

import unittest
from backend.model_evaluation import evaluate_demand_models

class DemandModelEvaluationTests(unittest.TestCase):
    def test_compares_models_on_same_holdout_and_ranks_wape(self):
        rows=[{"actual_units":10},{"actual_units":20},{"actual_units":30}]
        out=evaluate_demand_models(rows,{
          "elasticity":[9,18,35],
          "hcmp":[10,21,29]})
        self.assertEqual(out["ranking_by_wape_then_mae"][0],"hcmp")
        self.assertEqual(out["n_observations"],3)
    def test_reports_interval_coverage(self):
        out=evaluate_demand_models([{"actual_units":10},{"actual_units":20}],{
          "model":[{"prediction":11,"lower":8,"upper":13},{"prediction":18,"lower":15,"upper":21}]})
        self.assertEqual(out["metrics"]["model"]["interval_coverage_95"],1)
    def test_rejects_different_prediction_lengths(self):
        with self.assertRaises(ValueError):
            evaluate_demand_models([{"actual_units":1},{"actual_units":2}],{"bad":[1]})
if __name__=="__main__":unittest.main()

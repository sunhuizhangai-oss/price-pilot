import unittest
from backend.merchant_demand_learning import estimate_trial_learning_elasticity, forecast_trial_price_scenarios

class MerchantTrialElasticityTests(unittest.TestCase):
    def study(self, include_two_periods=True):
        prices=[10000,11000,12000]
        return {"money_unit":"fen","groups":[{"store":"甲店","label":"工作日晚间","sku":"sku-1","levels":[
          {"price":p,"n":3 if include_two_periods else 1,"meanUnits":100*(p/10000)**-1.5,
           "from":"2026-11-01","to":"2026-11-03"} for p in prices]}]}
    def test_recovers_descriptive_log_log_elasticity(self):
        out=estimate_trial_learning_elasticity(self.study())
        self.assertEqual(out["status"],"estimated")
        self.assertAlmostEqual(out["groups"][0]["elasticity"],-1.5,places=8)
        self.assertEqual(out["groups"][0]["evidence_label"],"observed_trial_period_association")
        self.assertEqual(out["groups"][0]["uncertainty_status"],"not_estimated_from_aggregated_export")
    def test_does_not_pool_different_store_period_groups(self):
        study={"groups":[
          {"store":"甲店","label":"工作日晚间","levels":[{"price":10000,"n":2,"meanUnits":10},{"price":12000,"n":2,"meanUnits":8}]},
          {"store":"乙店","label":"周末","levels":[{"price":10000,"n":2,"meanUnits":20},{"price":12000,"n":2,"meanUnits":12}]}]}
        out=estimate_trial_learning_elasticity(study)
        self.assertEqual(out["n_estimable_groups"],2)
        self.assertEqual(len(out["groups"]),2)
    def test_requires_two_periods_per_price_and_two_prices(self):
        out=estimate_trial_learning_elasticity(self.study(False))
        self.assertEqual(out["status"],"insufficient_data")
        self.assertIsNone(out["groups"][0]["elasticity"])
    def test_zero_sales_are_not_logged_or_hidden(self):
        out=estimate_trial_learning_elasticity({"groups":[{"levels":[
          {"price":10000,"n":2,"meanUnits":10},{"price":12000,"n":2,"meanUnits":0}]}]})
        self.assertEqual(out["groups"][0]["excluded"]["zero_mean_sales"],1)
        self.assertEqual(out["status"],"insufficient_data")
    def test_forecasts_and_recommends_only_inside_observed_price_range(self):
        out=forecast_trial_price_scenarios(self.study(),50,0,[90,100,110,120,130])
        g=out["groups"][0]
        self.assertAlmostEqual(g["elasticity"],-1.5,places=8)
        self.assertEqual(g["recommended_price"],120)
        self.assertTrue(next(x for x in g["candidate_scenarios"] if x["price"]==90)["extrapolation"])
        self.assertFalse(next(x for x in g["candidate_scenarios"] if x["price"]==110)["extrapolation"])
if __name__=="__main__":unittest.main()

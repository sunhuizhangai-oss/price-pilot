import unittest
from backend.merchant_demand_learning import estimate_trial_learning_elasticity

class MerchantTrialElasticityTests(unittest.TestCase):
    def test_recovers_descriptive_log_log_elasticity_from_comparable_periods(self):
        prices=[10000,11000,12000]
        study={"groups":[{"store":"甲店","label":"工作日晚间","sku":"sku-1","levels":[
          {"price":p,"n":3,"meanUnits":100*(p/10000)**-1.5,
           "from":"2026-11-01","to":"2026-11-03"} for p in prices]}]}
        out=estimate_trial_learning_elasticity(study)
        self.assertEqual(out["status"],"estimated")
        self.assertAlmostEqual(out["groups"][0]["elasticity"],-1.5,places=8)
        self.assertEqual(out["groups"][0]["evidence_label"],"observed_trial_period_association")
        self.assertIsNone(out["groups"][0].get("standard_error"))
    def test_does_not_pool_different_store_period_groups(self):
        study={"groups":[
          {"store":"甲店","label":"工作日晚间","levels":[
            {"price":10000,"n":2,"meanUnits":10},{"price":12000,"n":2,"meanUnits":8}]},
          {"store":"乙店","label":"周末","levels":[
            {"price":10000,"n":2,"meanUnits":20},{"price":12000,"n":2,"meanUnits":12}]}]}
        out=estimate_trial_learning_elasticity(study)
        self.assertEqual(out["n_estimable_groups"],2)
        self.assertEqual(len(out["groups"]),2)
    def test_requires_two_periods_per_price_and_two_prices(self):
        out=estimate_trial_learning_elasticity({"groups":[{"levels":[
          {"price":10000,"n":1,"meanUnits":10},{"price":12000,"n":2,"meanUnits":8}]}]})
        self.assertEqual(out["status"],"insufficient_data")
        self.assertIsNone(out["groups"][0]["elasticity"])
    def test_zero_sales_are_not_logged_or_hidden(self):
        out=estimate_trial_learning_elasticity({"groups":[{"levels":[
          {"price":10000,"n":2,"meanUnits":10},{"price":12000,"n":2,"meanUnits":0}]}]})
        self.assertEqual(out["groups"][0]["excluded"]["zero_mean_sales"],1)
        self.assertEqual(out["status"],"insufficient_data")
if __name__=="__main__":unittest.main()

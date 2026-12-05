import unittest
from backend.demand_router import assess_demand_evidence

class DemandRouterTests(unittest.TestCase):
    def test_listing_prices_only_do_not_create_elasticity(self):
        out=assess_demand_evidence({"market_quotes":[
          {"match_type":"exact","listed_price":199}]})
        self.assertEqual(out["methods"][0]["method"],"market_price_reference")
        self.assertIn("price_band_only",out["methods"][0]["status"])
        self.assertTrue(any("不能单独识别" in x for x in out["notices"]))
    def test_simulated_sales_and_excluded_quotes_do_not_count_as_empirical_evidence(self):
        out=assess_demand_evidence({
          "sales_observations":[{"actual_price":100+i,"units_sold":10,"is_simulated":True} for i in range(15)],
          "market_quotes":[{"match_type":"exact","listed_price":199,"is_simulated":True},
                           {"match_type":"exact","listed_price":189,"exclusion_reason":"会员专享"}]})
        self.assertFalse(any(x["method"]=="own_sales_log_log" and x["status"]=="available" for x in out["methods"]))
        self.assertFalse(any(x["method"]=="market_price_reference" for x in out["methods"]))
    def test_native_trial_learning_produces_separately_labeled_observed_elasticity(self):
        study={"groups":[{"store":"甲店","label":"工作日晚间","sku":"sku-1","levels":[
          {"price":10000,"n":2,"meanUnits":10},
          {"price":11000,"n":2,"meanUnits":10*(1.1**-1.5)}]}]}
        out=assess_demand_evidence({"demand_learning":study})
        row=next(x for x in out["methods"] if x["method"]=="merchant_comparable_trial_periods")
        self.assertEqual(row["evidence_label"],"observed_trial_period_association")
        self.assertAlmostEqual(row["result"]["groups"][0]["elasticity"],-1.5,places=8)
    def test_owner_judgment_is_separate_prior(self):
        out=assess_demand_evidence({"merchant_judgment":{"elasticity":-1.4,"reason":"店主经验"}})
        row=next(x for x in out["methods"] if x["method"]=="merchant_judgment")
        self.assertEqual(row["evidence_label"],"subjective_prior")
        self.assertEqual(row["value"],-1.4)
    def test_insufficient_own_sales_is_not_forced(self):
        rows=[{"actual_price":100,"units_sold":10} for _ in range(14)]
        out=assess_demand_evidence({"sales_observations":rows})
        row=next(x for x in out["methods"] if x["method"]=="own_sales_log_log")
        self.assertEqual(row["status"],"insufficient_data")
        self.assertIsNone(row["result"]["elasticity"])
    def test_comparable_sales_requires_review(self):
        out=assess_demand_evidence({"comparable_sales":[{"actual_price":99,"units_sold":20}]})
        row=next(x for x in out["methods"] if x["method"]=="comparable_sales_estimation")
        self.assertEqual(row["status"],"candidate_data_available")
        self.assertEqual(row["evidence_label"],"requires_comparability_review")
if __name__=="__main__":unittest.main()

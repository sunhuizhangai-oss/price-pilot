import unittest, math
from backend.demand_estimation import estimate_price_elasticity, build_elasticity_evidence

class DemandElasticityTests(unittest.TestCase):
    def test_recovers_log_log_elasticity_with_exposure_and_promo_controls(self):
        rows=[]
        for i,p in enumerate([10,11,12,13,14,15,16,17,18,19,20,21,22,23]):
            q=500*(p/10)**-1.7
            rows.append({"product_id":"a","actual_price":p,"units_sold":q,
              "exposure":100,"promotion_flag":False,"inventory":10000})
        out=estimate_price_elasticity(rows)
        self.assertEqual(out["status"],"estimated_association")
        self.assertAlmostEqual(out["elasticity"],-1.7,places=5)
    def test_stockouts_are_excluded(self):
        rows=[{"actual_price":10+i,"units_sold":20-i/2,"inventory":100} for i in range(12)]
        rows[0]["stockout"]=True
        out=estimate_price_elasticity(rows)
        self.assertEqual(out["excluded"]["stockout"],1)
    def test_simulated_sales_are_excluded_from_empirical_estimation(self):
        rows=[{"actual_price":10+i,"units_sold":20-i/2,"is_simulated":True} for i in range(15)]
        out=estimate_price_elasticity(rows)
        self.assertEqual(out["status"],"insufficient_data")
        self.assertEqual(out["excluded"]["simulated"],15)
    def test_insufficient_price_variation(self):
        rows=[{"actual_price":10,"units_sold":10+i} for i in range(15)]
        self.assertEqual(estimate_price_elasticity(rows)["status"],"insufficient_data")
    def test_sources_are_not_silently_averaged(self):
        out=build_elasticity_evidence({"elasticity":-1.2,"n_observations":20},
          {"elasticity":-1.5,"basis":"可比商品"}, {"elasticity":-2,"reason":"店主判断"})
        self.assertEqual(len(out["sources"]),3)
        self.assertEqual([x["source"] for x in out["sources"]],["own_sales_data","comparable_product_data","merchant_judgment"])
if __name__=="__main__": unittest.main()

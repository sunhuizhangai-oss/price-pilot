import unittest
from backend.hcmp import ConsumerSegment, ProductAlternative, price_elasticity_matrix
from backend.hcmp.service import calculate_price_elasticities

class HCMPPriceElasticityTests(unittest.TestCase):
    def setUp(self):
        self.segments=[
          ConsumerSegment("price_sensitive",100,.01,{"quality":.5},evidence_label="user_assumption"),
          ConsumerSegment("quality",50,.005,{"quality":1.5},evidence_label="simulated")]
        self.alternatives=[
          ProductAlternative("own_a",100,{"quality":1},True,50,evidence_label="user_assumption"),
          ProductAlternative("own_b",150,{"quality":2},True,80,evidence_label="user_assumption"),
          ProductAlternative("competitor",120,{"quality":1.2},False,evidence_label="external_observation")]
    def test_own_elasticities_negative_and_cross_elasticities_positive(self):
        result=price_elasticity_matrix(self.segments,self.alternatives)
        matrix=result["aggregate_elasticities"]
        for pid in result["product_ids"]:
            self.assertLess(matrix[pid][pid],0)
            for other in result["product_ids"]:
                if other!=pid:
                    self.assertGreater(matrix[pid][other],0)
    def test_aggregate_elasticity_matches_finite_difference(self):
        result=price_elasticity_matrix(self.segments,self.alternatives)
        base=result["expected_demand"]["own_a"]
        eps=.001
        changed=list(self.alternatives)
        a=self.alternatives[0]
        changed[0]=ProductAlternative(a.product_id,a.price*(1+eps),a.attributes,a.is_own,
          a.unit_variable_cost,a.fee_rate,a.inventory,a.unsold_unit_cost,a.evidence_label)
        from backend.hcmp import price_elasticity_matrix as calc
        new=calc(self.segments,changed)["expected_demand"]["own_a"]
        numerical=((new-base)/base)/eps
        analytical=result["aggregate_elasticities"]["own_a"]["own_a"]
        self.assertAlmostEqual(numerical,analytical,places=3)
    def test_segment_heterogeneity_is_preserved(self):
        result=price_elasticity_matrix(self.segments,self.alternatives)
        self.assertEqual(len(result["segment_results"]),2)
        self.assertNotEqual(
          result["segment_results"][0]["elasticities"]["own_a"]["own_a"],
          result["segment_results"][1]["elasticities"]["own_a"]["own_a"])
    def test_api_adapter(self):
        out=calculate_price_elasticities({
          "segments":[{"segment_id":"s","market_opportunities":100,"price_sensitivity":.01}],
          "alternatives":[{"product_id":"a","price":100},{"product_id":"b","price":120,"is_own":False}]})
        self.assertLess(out["aggregate_elasticities"]["a"]["a"],0)
        self.assertGreater(out["aggregate_elasticities"]["a"]["b"],0)
if __name__=="__main__": unittest.main()

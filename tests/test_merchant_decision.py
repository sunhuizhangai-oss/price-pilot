import json, tempfile, unittest
from pathlib import Path
from backend.merchant_evidence import normalize_evidence, save_evidence
from backend.merchant_decision import optimize_imported_garment

class MerchantDecisionTests(unittest.TestCase):
    def test_native_competition_scenario_runs_through_authoritative_hcmp(self):
        payload={
          "Product":{"id":"sku-1","name":"羊毛针织衫","purchase_quantity":20,
            "purchase_per_piece_yuan":85,"other_variable_cost_per_piece_yuan":3,
            "stated_unit_variable_cost_yuan":90,"fee_rate_pct":2,"attributes":"羊毛80%"},
          "MarketQuote":[{"id":"peer1","source":"同款A","url":"https://example.com",
            "match_type":"exact","listing_price_yuan":199,"shipping_yuan":0}],
          "competition_scenario":{"assumptions":{"reference":18900,"groups":[
            {"name":"价格敏感","own":15,"outside":10,"half":300,"counts":{"peer1":12}},
            {"name":"品质偏好","own":12,"outside":8,"half":700,"counts":{"peer1":6}}]},
            "offers":[{"id":"peer1","label":"同款A","price":19900,"detail":"同款"}]}}
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/"e.sqlite"
            imported=save_evidence(normalize_evidence(payload),db)
            result=optimize_imported_garment(imported["import_id"],[169,189,209,229],db_path=db)
        self.assertEqual(result["model"],"HCMP_segmented_MNL_V1.0a")
        self.assertEqual(result["unit_variable_cost_yuan"],90)
        self.assertEqual(result["n_price_vectors"],4)
        self.assertEqual(result["evidence_label"],"merchant_stated_choice_assumption")
        self.assertIsNone(result["inventory"]) # original purchase quantity is not assumed to be current stock
        self.assertTrue(result["human_approval_required"])
        self.assertFalse(result["absolute_sales_forecast_valid"])
        self.assertEqual(result["segment_market_opportunities"][0]["choice_sample_size"],37)
        self.assertEqual(result["segment_market_opportunities"][0]["market_opportunities"],1.0)
        self.assertIn("不是市场规模",result["volume_warning"])
        self.assertTrue(result["pareto_portfolios"])
        matrix=result["mnl_price_elasticities_at_reference_price"]["aggregate_elasticities"]
        own_id=result["mnl_price_elasticities_at_reference_price"]["product_ids"][0]
        self.assertLess(matrix[own_id][own_id],0)
        self.assertGreater(matrix[own_id]["peer1"],0)
    def test_explicit_market_opportunities_enable_absolute_volume_forecast(self):
        payload={
          "Product":{"id":"sku-1","name":"羊毛针织衫","purchase_per_piece_yuan":85,
            "other_variable_cost_per_piece_yuan":3,"stated_unit_variable_cost_yuan":90,"fee_rate_pct":2},
          "competition_scenario":{"assumptions":{"reference":18900,"groups":[
            {"name":"价格敏感","own":15,"outside":10,"half":300,"market_opportunities":500,"counts":{}}]},
            "offers":[]}}
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/"e.sqlite"; imported=save_evidence(normalize_evidence(payload),db)
            result=optimize_imported_garment(imported["import_id"],[169,189,209],db_path=db)
        self.assertTrue(result["absolute_sales_forecast_valid"])
        self.assertEqual(result["segment_market_opportunities"][0]["market_opportunities"],500)
        self.assertIsNone(result["volume_warning"])
    def test_missing_choice_assumptions_does_not_fabricate_demand(self):
        payload={"Product":{"id":"sku-1","name":"商品","purchase_per_piece_yuan":50}}
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/"e.sqlite"; imported=save_evidence(normalize_evidence(payload),db)
            result=optimize_imported_garment(imported["import_id"],[80,90],db_path=db)
        self.assertEqual(result["status"],"needs_choice_assumptions")
if __name__=="__main__":unittest.main()

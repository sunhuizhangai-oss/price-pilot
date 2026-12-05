import tempfile, unittest
from pathlib import Path
from backend.wtp_experiment import create_experiment, assign_price, submit_response, analyze_experiment, suggest_test_prices
from backend.merchant_evidence import normalize_evidence, save_evidence, load_evidence

class WTPExperimentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.db=Path(self.tmp.name)/"test.sqlite"
        self.exp=create_experiment({"name":"测试针织衫"},[159,189,219],self.db)
    def tearDown(self): self.tmp.cleanup()
    def test_random_assignment_and_analysis(self):
        for i in range(60):
            a=assign_price(self.exp["experiment_id"],self.db)
            submit_response(self.exp["experiment_id"],a["respondent_id"],a["assigned_price"],i%3!=0,db_path=self.db)
        out=analyze_experiment(self.exp["experiment_id"],0.05,100,self.db)
        self.assertEqual(out["total_responses"],60)
        self.assertEqual(len(out["price_groups"]),3)
        self.assertTrue(all(x["wilson_95_ci"] is not None for x in out["price_groups"]))
        self.assertTrue(all(x["owner_adjusted_intent_rate"] is not None for x in out["price_groups"]))
    def test_duplicate_response_rejected(self):
        a=assign_price(self.exp["experiment_id"],self.db)
        submit_response(self.exp["experiment_id"],a["respondent_id"],a["assigned_price"],True,db_path=self.db)
        with self.assertRaises(ValueError):
            submit_response(self.exp["experiment_id"],a["respondent_id"],a["assigned_price"],True,db_path=self.db)
    def test_bad_price_rejected(self):
        with self.assertRaises(ValueError):
            submit_response(self.exp["experiment_id"],"x",999,True,db_path=self.db)

    def test_suggested_prices_respect_cost_floor(self):
        out=suggest_test_prices(85,2,0.02,199,189)
        self.assertGreaterEqual(min(out["candidate_prices"]),out["price_floor"])
        self.assertEqual(len(out["candidate_prices"]),3)

class EvidenceTests(unittest.TestCase):
    def test_preserves_provenance_and_match_types(self):
        out=normalize_evidence({"Product":{"name":"针织衫","is_simulated":False},
          "MarketQuote":[{"title":"同款","listed_price":199,"match_type":"exact"},
                         {"title":"相似款","listed_price":169,"match_type":"similar"}]})
        self.assertEqual([q["match_type"] for q in out["market_quotes"]],["exact","similar"])
        self.assertFalse(out["product"]["is_simulated"])
    def test_native_li_shuhe_garment_export_is_mapped(self):
        out=normalize_evidence({
          "schema_version":1,"currency":"CNY","unit":"件",
          "Product":{"id":"sku-1","name":"女式针织衫","brand":"品牌A",
            "style_code":"K01","purchase_quantity":20,
            "purchase_per_piece_yuan":85,"other_variable_cost_per_piece_yuan":3,
            "stated_unit_variable_cost_yuan":90,"store_sku":"store-01","intake":"店主确认总变动成本90元",
            "fee_rate_pct":2,"attributes":{"material":"羊毛"}},
          "MarketQuote":[{"id":"q1","source":"店铺A","url":"https://example.com/a",
            "match_type":"exact","listing_price_yuan":199,"member_price_yuan":179,
            "shipping_yuan":0,"differences_or_evidence":"同款","observed_at":"2026-12-05",
            "excerpt":"女式针织衫普通单买价199元"}],
          "market_reference":{"match_type":"exact","market_price_yuan":199},
          "demand_learning":{"groups":[{"store":"甲店","label":"工作日晚间","sku":"","levels":[
            {"price":10000,"n":2,"meanUnits":10,"units":20,"from":"2026-12-01","to":"2026-12-02"},
            {"price":11000,"n":2,"meanUnits":10*(1.1**-1.5),"units":18.27,"from":"2026-12-03","to":"2026-12-04"}]}]},
          "SalesObservation":[{"product_id":"sku-1","date":"2026-12-01","units":4,
            "actual_unit_price_yuan":189,"net_revenue_yuan":756,
            "variable_cost_total_yuan":352,"source":"POS"}],
          "TrialPlan":{"adopted_price_yuan":189}})
        self.assertEqual(out["product"]["product_id"],"sku-1")
        self.assertEqual(out["product"]["store_sku"],"store-01")
        self.assertEqual(out["product"]["stated_unit_variable_cost"],90)
        self.assertEqual(out["product"]["fee_rate_pct"],2)
        self.assertEqual(out["market_quotes"][0]["source_name"],"店铺A")
        self.assertEqual(out["market_reference"]["market_price_yuan"],199)
        self.assertEqual(out["demand_learning"]["groups"][0]["levels"][0]["n"],2)
        self.assertIn("普通单买价",out["market_quotes"][0]["excerpt"])
        self.assertEqual(out["cost_records"][0]["unit_purchase_cost"],85)
        self.assertEqual(out["cost_records"][0]["other_variable_cost_per_unit"],3)
        self.assertEqual(out["market_quotes"][0]["listed_price"],199)
        self.assertEqual(out["market_quotes"][0]["promotion_price"],179)
        self.assertEqual(out["sales_observations"][0]["units_sold"],4)
        self.assertEqual(out["sales_observations"][0]["actual_price"],189)
        self.assertEqual(out["trial_plan"]["adopted_price_yuan"],189)
        self.assertEqual(out["product"]["attributes"]["material"],"羊毛")
        self.assertEqual(out["cost_records"][0]["fee_rate_pct"],2)
    def test_imported_sales_can_be_loaded_for_demand_analysis(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/"evidence.sqlite"
            normalized=normalize_evidence({"Product":{"id":"sku-2","name":"外套",
              "purchase_per_piece_yuan":80,"attributes":"羊毛 80%"},
              "SalesObservation":[{"product_id":"sku-2","date":"2026-12-01",
                "actual_unit_price_yuan":120,"units":8,"source":"POS"}],
              "MarketQuote":[{"match_type":"exact","listing_price_yuan":129,
                "source":"店铺A","url":"https://example.com"}]})
            saved=save_evidence(normalized,db)
            loaded=load_evidence(saved["import_id"],db)
            self.assertEqual(loaded["sales_observations"][0]["actual_price"],120)
            self.assertEqual(loaded["sales_observations"][0]["units_sold"],8)
            self.assertEqual(loaded["market_quotes"][0]["listed_price"],129)
    def test_native_trial_plan_adopted_history_supplies_demand_learning(self):
        study={"money_unit":"fen","groups":[{"store":"甲店","label":"试卖","sku":"sku-1","levels":[
          {"price":10000,"n":2,"meanUnits":10},{"price":11000,"n":2,"meanUnits":9}]}]}
        out=normalize_evidence({"Product":{"id":"sku-3","name":"针织衫","purchase_per_piece_yuan":80},
          "TrialPlan":{"adopted_price_yuan":109,"adopted_history":[
            {"adopted_at":"2026-11-01","price_yuan":99},
            {"adopted_at":"2026-12-01","price_yuan":109,"demand_learning":study}]}})
        self.assertEqual(out["demand_learning"],study)
        self.assertEqual(len(out["trial_demand_learning_history"]),1)
        self.assertEqual(out["trial_plan"]["adopted_price_yuan"],109)
    def test_missing_product_rejected(self):
        with self.assertRaises(ValueError): normalize_evidence({})
if __name__=="__main__": unittest.main()

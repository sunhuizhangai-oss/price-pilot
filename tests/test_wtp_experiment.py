import tempfile, unittest
from pathlib import Path
from backend.wtp_experiment import create_experiment, assign_price, submit_response, analyze_experiment, suggest_test_prices
from backend.merchant_evidence import normalize_evidence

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
    def test_missing_product_rejected(self):
        with self.assertRaises(ValueError): normalize_evidence({})
if __name__=="__main__": unittest.main()

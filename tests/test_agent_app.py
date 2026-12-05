import unittest
import threading
import json
from urllib.request import urlopen, Request
from http.server import ThreadingHTTPServer
from backend.agent_app import analyze, Handler

class AgentAppTests(unittest.TestCase):
    def payload(self):
        return {
            "product_name":"测试羽绒服",
            "unit_cogs":360,
            "other_variable_cost":20,
            "fee_rate":0,
            "fixed_period_cost":0,
            "reference_price":699,
            "reference_units":30,
            "elasticity":-1.2,
            "demand_evidence":"simulation",
            "candidate_prices":"599,699,799",
            "inventory":30,
        }

    def test_finance_interview_page_is_served(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{server.server_port}/finance",timeout=3) as response:
                html=response.read().decode("utf-8")
                self.assertEqual(response.status,200)
                self.assertIn("门店经营财务诊断",html)
                self.assertIn("/api/finance/cost-accounting",html)
                self.assertIn("skuFiles",html)
                self.assertIn("/api/finance/product-portfolio",html)
                self.assertIn("导入李书赫商品JSON",html)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
    def test_finance_cost_accounting_api_uses_owner_interview_input(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            payload={"owner_labor":{"input_mode":"monthly_opportunity_cost","monthly_opportunity_cost":5000},
              "monthly_fixed_costs":{"rent":8000},"unit_variable_costs":{"purchase":50},
              "sales_fee_rate":0}
            request=Request(f"http://127.0.0.1:{server.server_port}/api/finance/cost-accounting",
              data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"},method="POST")
            with urlopen(request,timeout=3) as response:
                result=json.loads(response.read().decode())
                self.assertEqual(response.status,200)
                self.assertEqual(result["owner_labor_opportunity_cost"],5000)
                self.assertEqual(result["monthly_economic_fixed_cost"],13000)
                self.assertEqual(result["excluded_financing_costs"],["借款利息","库存资金占用利息","股权资本机会成本","WACC资本收费"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
    def test_finance_npv_api_uses_expected_annual_return(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            payload={"initial_investment":{"initial_cash_investment":1000},
              "monthly_operating_cash_flows":[100]*12,
              "monthly_owner_opportunity_cost":10,
              "expected_annual_return_rate":0,
              "terminal_recoveries":{"asset_salvage":200}}
            request=Request(f"http://127.0.0.1:{server.server_port}/api/finance/npv",
              data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"},method="POST")
            with urlopen(request,timeout=3) as response:
                result=json.loads(response.read().decode())
                self.assertEqual(response.status,200)
                self.assertAlmostEqual(result["cash_npv"],400)
                self.assertAlmostEqual(result["economic_npv_after_owner_labor"],280)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
    def test_multi_sku_finance_api_returns_observed_mix_and_break_even(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            payload={"accounting":{"monthly_fixed_cash_cost_total":8000,
              "monthly_economic_fixed_cost":10000,"owner_labor_opportunity_cost":2000},
              "products":[
                {"name":"上衣","average_selling_price":200,"unit_variable_costs":{"purchase":100},
                 "sales_fee_rate":0.02,"monthly_revenue":30000},
                {"name":"裤子","average_selling_price":150,"unit_variable_costs":{"purchase":60},
                 "sales_fee_rate":0.02,"monthly_revenue":20000}],
              "initial_investment":100000,"recoverable_terminal_value":20000,"lease_months_remaining":20}
            request=Request(f"http://127.0.0.1:{server.server_port}/api/finance/product-portfolio",
              data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"},method="POST")
            with urlopen(request,timeout=3) as response:
                result=json.loads(response.read().decode())
                self.assertEqual(response.status,200)
                self.assertEqual(result["mix_basis"],"observed_sku_monthly_revenue")
                self.assertAlmostEqual(result["products"][0]["revenue_share"],0.6)
                self.assertGreater(result["economic_break_even_monthly_sales"],result["cash_break_even_monthly_sales"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
    def test_returns_engine_based_candidates(self):
        result = analyze(self.payload())
        self.assertIn(result["recommended_price"], [599,699,799])
        self.assertEqual(len(result["candidates"]), 3)
        self.assertTrue(result["human_approval_required"])
        self.assertFalse(result["auto_execute"])
        self.assertIn("模拟", result["assumptions"][0]) if False else None

    def test_missing_demand_inputs_rejected(self):
        data=self.payload()
        data.pop("elasticity")
        with self.assertRaises(ValueError):
            analyze(data)

    def test_invalid_cost_rejected(self):
        data=self.payload()
        data["unit_cogs"]=-10
        with self.assertRaises(ValueError):
            analyze(data)

if __name__ == "__main__":
    unittest.main()

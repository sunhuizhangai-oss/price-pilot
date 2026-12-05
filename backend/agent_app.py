"""Standalone PricePilot Agent MVP. Run: python -m backend.agent_app"""
from __future__ import annotations
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from backend.agent_orchestrator import handle_message

ROOT=Path(__file__).resolve().parent.parent
HTML=ROOT/"frontend"/"ui-v1.html"
SURVEY_HTML=ROOT/"frontend"/"survey.html"
from backend.wtp_experiment import create_experiment, assign_price, submit_response, analyze_experiment, suggest_test_prices
from backend.merchant_evidence import normalize_evidence, save_evidence, load_evidence
from backend.merchant_decision import optimize_imported_garment
from backend.demand_estimation import estimate_price_elasticity, build_elasticity_evidence, forecast_price_scenarios
from backend.hcmp.service import calculate_price_elasticities, elasticities_from_mnl_fit
from backend.demand_router import assess_demand_evidence
from backend.model_evaluation import evaluate_demand_models
from backend.cost_accounting import calculate_cost_accounting, calculate_break_even, calculate_portfolio_break_even, calculate_monthly_depreciation, derive_monthly_asset_depreciation, calculate_product_portfolio
from backend.cashflow_model import calculate_initial_investment, calculate_undiscounted_payback, calculate_npv


# Backward-compatible deterministic API retained for V0.1 callers and tests.
def analyze(payload: dict) -> dict:
    from backend.price_scenarios import simulate_price_scenarios
    name=str(payload.get("product_name","")).strip()
    if not name: raise ValueError("请填写商品名称")
    try:
        result=simulate_price_scenarios({
            "product_name":name,
            "unit_cost":payload.get("unit_cogs"),
            "other_variable_cost":payload.get("other_variable_cost",0),
            "fee_rate_pct":payload.get("fee_rate",0),
            "fixed_period_cost":payload.get("fixed_period_cost",0),
            "reference_price":payload.get("reference_price"),
            "candidate_prices":[float(x.strip()) for x in str(payload.get("candidate_prices","")).replace("，",",").split(",") if x.strip()],
            "inventory_units":payload.get("inventory"),
            "scenarios":[{"name":"保守","reference_units":float(payload.get("reference_units"))*0.7,"elasticity":float(payload.get("elasticity"))*1.3,"evidence_label":payload.get("demand_evidence","user_assumption")},{"name":"中性","reference_units":payload.get("reference_units"),"elasticity":payload.get("elasticity"),"evidence_label":payload.get("demand_evidence","user_assumption")},{"name":"乐观","reference_units":float(payload.get("reference_units"))*1.2,"elasticity":float(payload.get("elasticity"))*0.7,"evidence_label":payload.get("demand_evidence","user_assumption")}]
        })
    except (TypeError,ValueError) as exc:
        raise ValueError(str(exc))
    rows=[]
    for item in result["candidate_results"]:
        if not item.get("feasible"): continue
        s=item["scenarios"][0]
        rows.append({"price":item["price"],"expected_demand":s["expected_demand"],"expected_sales":s["expected_sales"],"expected_unsold":s["expected_unsold"],"stockout_probability":s["stockout_probability"],"revenue":s["revenue"],"unit_contribution":s["unit_contribution"],"contribution_profit":s["contribution_profit"],"gross_margin_pct":None,"contribution_margin_pct":s["contribution_margin_pct"]})
    if not rows: raise ValueError("没有满足成本底线的候选价格")
    best=max(rows,key=lambda x:x["contribution_profit"])
    from backend.pricing_engine import CostStructure,PriceConstraints,derive_price_floor,break_even_units
    costs=CostStructure(unit_cogs=float(payload["unit_cogs"]),other_variable_cost_per_unit=float(payload.get("other_variable_cost",0)),percentage_fee_rate=float(payload.get("fee_rate",0))/100,fixed_period_cost=float(payload.get("fixed_period_cost",0)))
    return {"product_name":name,"recommended_price":best["price"],"price_floor":result["price_floor"],"break_even_units_at_recommended_price":break_even_units(best["price"],costs),"objective":"期间贡献利润最大化（候选价格集合内）","candidates":rows,"assumptions":result["assumptions"],"human_approval_required":True,"auto_execute":False}

class Handler(BaseHTTPRequestHandler):
    def send_json(self,status,data):
        raw=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(raw)));self.send_header("Cache-Control","no-store")
        self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/favicon.ico":
            self.send_response(204);self.end_headers();return
        if path=="/api/health":
            return self.send_json(200,{"ok":True,"version":"ui-v1.1-survey-alpha","mode":"agent-with-merchant-evidence-and-stated-preference-experiment"})
        if path=="/finance":
            try: raw=(ROOT/"frontend"/"finance-interview.html").read_bytes()
            except FileNotFoundError:return self.send_json(500,{"error":"frontend/finance-interview.html not found"})
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw);return
        if path=="/survey-admin":
            try: raw=(ROOT/"frontend"/"survey-admin.html").read_bytes()
            except FileNotFoundError:return self.send_json(500,{"error":"frontend/survey-admin.html not found"})
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw);return
        if path=="/survey":
            try: raw=SURVEY_HTML.read_bytes()
            except FileNotFoundError:return self.send_json(500,{"error":"frontend/survey.html not found"})
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw);return
        if path in ("/","/index.html","/agent.html","/ui-v1.html"):path="/ui-v1.html"
        if path=="/ui-v1.html":
            try:raw=HTML.read_bytes()
            except FileNotFoundError:return self.send_json(500,{"error":"frontend/ui-v1.html not found"})
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw);return
        return self.send_json(404,{"error":"Not found"})
    def do_POST(self):
        routes={
            "/api/agent/message":lambda p:handle_message(p.get("session_id"),p.get("message",""),p.get("action","message"),p.get("extra")),
            "/api/finance/cost-accounting":lambda p:calculate_cost_accounting(p),
            "/api/finance/break-even":lambda p:calculate_break_even(p.get("accounting") or {},p.get("average_selling_price"),p.get("monthly_sales_revenue",0)),
            "/api/finance/portfolio-break-even":lambda p:calculate_portfolio_break_even(p.get("accounting") or {},p.get("product_mix") or [],p.get("monthly_actual_revenue",0),p.get("initial_investment",0),p.get("recoverable_terminal_value",0),p.get("lease_months_remaining")),
            "/api/finance/product-portfolio":lambda p:calculate_product_portfolio(p.get("accounting") or {},p.get("products") or [],p.get("monthly_actual_revenue",0),p.get("initial_investment",0),p.get("recoverable_terminal_value",0),p.get("lease_months_remaining")),
            "/api/finance/depreciation":lambda p:derive_monthly_asset_depreciation(p.get("assets") or []),
            "/api/finance/initial-investment":lambda p:calculate_initial_investment(p),
            "/api/finance/payback":lambda p:calculate_undiscounted_payback(p.get("initial_investment") or {},p.get("monthly_operating_cash_flows") or [],p.get("terminal_recoveries"),p.get("monthly_owner_opportunity_cost",0)),
            "/api/finance/npv":lambda p:calculate_npv(p.get("initial_investment") or {},p.get("monthly_operating_cash_flows") or [],p.get("monthly_owner_opportunity_cost",0),p.get("expected_annual_return_rate"),p.get("terminal_recoveries")),
            "/api/evidence/normalize":lambda p:normalize_evidence(p),
            "/api/evidence/import":lambda p:save_evidence(normalize_evidence(p)),
            "/api/evidence/get":lambda p:load_evidence(p.get("import_id","")),
            "/api/evidence/price-portfolio":lambda p:optimize_imported_garment(p.get("import_id",""),p.get("candidate_prices_yuan") or [],p.get("fixed_period_cost",0)),
            "/api/evidence/analyze-demand":lambda p:(lambda d:assess_demand_evidence({
                "sales_observations":d.get("sales_observations",[]),
                "market_quotes":d.get("market_quotes",[]),
                "demand_learning":d.get("demand_learning"),
                "comparable_sales":p.get("comparable_sales",[]),
                "survey_summary":p.get("survey_summary"),
                "merchant_judgment":p.get("merchant_judgment"),
                "mnl_fit":p.get("mnl_fit"),
                "market_opportunities":p.get("market_opportunities",{}),
                "alternatives":p.get("alternatives",[])
            }))(load_evidence(p.get("import_id",""))),
            "/api/demand/assess":lambda p:assess_demand_evidence(p),
            "/api/models/evaluate":lambda p:evaluate_demand_models(p.get("rows") or [],p.get("model_predictions") or {}),
            "/api/demand/estimate":lambda p:estimate_price_elasticity(p.get("observations") or []),
            "/api/hcmp/elasticities":lambda p:calculate_price_elasticities(p),
            "/api/hcmp/elasticities-from-fit":lambda p:elasticities_from_mnl_fit(p.get("fit_result") or {},p.get("market_opportunities") or {},p.get("alternatives") or []),
            "/api/demand/evidence":lambda p:build_elasticity_evidence(p.get("empirical"),p.get("comparable"),p.get("merchant_judgment")),
            "/api/demand/forecast":lambda p:forecast_price_scenarios(p.get("reference_price"),p.get("reference_units"),p.get("elasticity"),p.get("candidate_prices") or [],p.get("unit_variable_cost"),p.get("fee_rate",0),p.get("inventory"),p.get("evidence_label","user_assumption")),
            "/api/survey/suggest-prices":lambda p:suggest_test_prices(float(p.get("unit_cost",0)),float(p.get("other_variable_cost",0)),float(p.get("fee_rate",0)),p.get("market_reference"),p.get("current_price")),
            "/api/survey/create":lambda p:create_experiment(p.get("product") or {},p.get("prices") or []),
            "/api/survey/assign":lambda p:assign_price(p.get("experiment_id","")),
            "/api/survey/respond":lambda p:submit_response(p.get("experiment_id",""),p.get("respondent_id",""),p.get("assigned_price"),p.get("would_buy"),p.get("segment_label","未分类")),
            "/api/survey/analyze":lambda p:analyze_experiment(p.get("experiment_id",""),p.get("owner_adjustment",0),p.get("reachable_customers"))
        }
        route=urlsplit(self.path).path
        fn=routes.get(route)
        if not fn:return self.send_json(404,{"error":"Not found"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size<=0 or size>128*1024:raise ValueError("请求为空或超过128KB")
            p=json.loads(self.rfile.read(size))
            return self.send_json(200,fn(p))
        except Exception as exc:return self.send_json(400,{"error":str(exc)})
    def log_message(self,fmt,*args):print("[PricePilot Agent]",fmt%args)

def main():
    server=ThreadingHTTPServer(("127.0.0.1",8770),Handler)
    print("PricePilot Agent V0.3-alpha running at http://127.0.0.1:8770")
    print("Mode: local orchestration; demand inputs in this MVP are explicitly simulated.")
    server.serve_forever()

if __name__=="__main__":main()

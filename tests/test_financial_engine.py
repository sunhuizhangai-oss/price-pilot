import unittest
from backend.cost_accounting import (
    calculate_cost_accounting, calculate_break_even,
    calculate_monthly_depreciation, calculate_portfolio_break_even,
    derive_monthly_asset_depreciation, calculate_product_portfolio,
)
from backend.cashflow_model import calculate_initial_investment, calculate_undiscounted_payback, calculate_npv

class CostAccountingTests(unittest.TestCase):
    def test_owner_labor_is_interview_input_not_auto_imputed(self):
        data={"owner_labor":{"input_mode":"hourly","hours_per_day":10,
          "days_per_month":26,"opportunity_cost_per_hour":25},
          "monthly_fixed_costs":{"rent":5000,"employee_wages":3000},
          "unit_variable_costs":{"purchase":80,"packaging":5,"expected_markdown_loss":4,"expected_return_loss":2}}
        out=calculate_cost_accounting(data)
        self.assertEqual(out["owner_labor_opportunity_cost"],6500)
        self.assertEqual(out["monthly_fixed_cash_cost_total"],8000)
        self.assertEqual(out["monthly_economic_fixed_cost"],14500)
        self.assertEqual(out["unit_variable_cost_total"],91)
        self.assertIn("owner_interview",out["owner_labor_basis"])
        self.assertEqual(out["excluded_financing_costs"],["借款利息","库存资金占用利息","股权资本机会成本","WACC资本收费"])
    def test_missing_owner_interview_is_not_silently_treated_as_zero(self):
        with self.assertRaises(ValueError):
            calculate_cost_accounting({"monthly_fixed_costs":{"rent":5000}})
    def test_owner_can_enter_monthly_opportunity_cost_directly(self):
        out=calculate_cost_accounting({"owner_labor":{"input_mode":"monthly_opportunity_cost","monthly_opportunity_cost":7000}})
        self.assertEqual(out["owner_labor_opportunity_cost"],7000)
    def test_owner_can_explicitly_exclude_labor(self):
        out=calculate_cost_accounting({"owner_labor":{"input_mode":"exclude"}})
        self.assertEqual(out["owner_labor_opportunity_cost"],0)
    def test_break_even_cash_and_economic_are_separate(self):
        a=calculate_cost_accounting({"owner_labor":{"input_mode":"monthly_opportunity_cost","monthly_opportunity_cost":2000},
          "monthly_fixed_costs":{"rent":8000},"monthly_depreciation":{"fixtures":500},
          "unit_variable_costs":{"purchase":60},"sales_fee_rate":0.02})
        b=calculate_break_even(a,100,30000)
        self.assertAlmostEqual(b["cash_break_even_monthly_sales"],8000/(1-(60/100)-.02))
        self.assertAlmostEqual(b["economic_break_even_monthly_sales"],10500/(1-(60/100)-.02))
        self.assertIsNotNone(b["economic_safety_margin"])
    def test_no_positive_contribution_returns_no_break_even(self):
        a=calculate_cost_accounting({"owner_labor":{"input_mode":"exclude"},"unit_variable_costs":{"purchase":100}})
        b=calculate_break_even(a,90)
        self.assertEqual(b["status"],"no_positive_contribution")
    def test_investment_recovery_target_does_not_double_count_depreciation(self):
        a=calculate_cost_accounting({"owner_labor":{"input_mode":"monthly_opportunity_cost","monthly_opportunity_cost":3000},
          "monthly_fixed_costs":{"rent":5000},"monthly_depreciation":{"renovation":2000}})
        b=calculate_portfolio_break_even(a,[{"revenue_share":1,"contribution_margin_ratio":.5}],
          initial_investment=120000,recoverable_terminal_value=20000,lease_months_remaining=20)
        self.assertAlmostEqual(b["economic_break_even_monthly_sales"],(5000+3000+2000)/.5)
        self.assertAlmostEqual(b["investment_recovery_monthly_sales_target"],(5000+3000+5000)/.5)
    def test_multi_sku_break_even_uses_observed_revenue_mix(self):
        accounting=calculate_cost_accounting({"owner_labor":{"input_mode":"monthly_opportunity_cost","monthly_opportunity_cost":2000},
          "monthly_fixed_costs":{"rent":8000}})
        out=calculate_product_portfolio(accounting,[
          {"name":"上衣","average_selling_price":200,"unit_variable_costs":{"purchase":100},"sales_fee_rate":.02,"monthly_revenue":30000},
          {"name":"裤子","average_selling_price":150,"unit_variable_costs":{"purchase":60},"sales_fee_rate":.02,"monthly_revenue":20000}],
          initial_investment=100000,recoverable_terminal_value=20000,lease_months_remaining=20)
        self.assertEqual(out["mix_basis"],"observed_sku_monthly_revenue")
        self.assertAlmostEqual(out["products"][0]["revenue_share"],.6)
        self.assertAlmostEqual(out["weighted_contribution_margin_ratio"],(.6*(1-.02-100/200)+.4*(1-.02-60/150)))
        self.assertAlmostEqual(out["cash_break_even_monthly_sales"],8000/out["weighted_contribution_margin_ratio"])
        self.assertAlmostEqual(out["economic_break_even_monthly_sales"],10000/out["weighted_contribution_margin_ratio"])
        self.assertIn("break_even_units_at_mix",out["break_even_product_targets"][0])
    def test_multi_sku_break_even_labels_owner_estimated_mix(self):
        accounting=calculate_cost_accounting({"owner_labor":{"input_mode":"exclude"},"monthly_fixed_costs":{"rent":5000}})
        out=calculate_product_portfolio(accounting,[
          {"name":"A","average_selling_price":100,"unit_variable_costs":{"purchase":50},"revenue_share":.7},
          {"name":"B","average_selling_price":200,"unit_variable_costs":{"purchase":120},"revenue_share":.3}])
        self.assertEqual(out["mix_basis"],"merchant_estimated_revenue_mix")
        self.assertAlmostEqual(sum(x["revenue_share"] for x in out["products"]),1)
    def test_loss_making_sku_reduces_weighted_contribution_instead_of_being_hidden(self):
        accounting=calculate_cost_accounting({"owner_labor":{"input_mode":"exclude"},"monthly_fixed_costs":{"rent":1000}})
        out=calculate_product_portfolio(accounting,[
          {"name":"正常商品","average_selling_price":100,"unit_variable_costs":{"purchase":50},"revenue_share":.5},
          {"name":"亏损商品","average_selling_price":100,"unit_variable_costs":{"purchase":160},"revenue_share":.5}])
        self.assertAlmostEqual(out["weighted_contribution_margin_ratio"],-.05)
        self.assertEqual(out["status"],"no_positive_contribution")
    def test_multi_sku_requires_valid_mix_when_no_sales_history(self):
        accounting=calculate_cost_accounting({"owner_labor":{"input_mode":"exclude"}})
        with self.assertRaises(ValueError):
            calculate_product_portfolio(accounting,[{"name":"A","average_selling_price":100,
              "unit_variable_costs":{"purchase":50},"revenue_share":.5}])
    def test_straight_line_depreciation(self):
        self.assertEqual(calculate_monthly_depreciation(60000,6000,54),1000)
        out=derive_monthly_asset_depreciation([{"name":"装修","cost":60000,"residual_value":6000,"useful_life_months":54}])
        self.assertEqual(out["monthly_depreciation_total"],1000)
    def test_multi_product_break_even_and_recovery_target(self):
        a=calculate_cost_accounting({"owner_labor":{"input_mode":"monthly_opportunity_cost","monthly_opportunity_cost":4000},
          "monthly_fixed_costs":{"rent":6000}})
        b=calculate_portfolio_break_even(a,[
          {"revenue_share":.6,"contribution_margin_ratio":.4},
          {"revenue_share":.4,"contribution_margin_ratio":.5}],
          monthly_actual_revenue=30000,initial_investment=120000,
          recoverable_terminal_value=20000,lease_months_remaining=20)
        self.assertAlmostEqual(b["weighted_contribution_margin_ratio"],.44)
        self.assertAlmostEqual(b["cash_break_even_monthly_sales"],6000/.44)
        self.assertAlmostEqual(b["economic_break_even_monthly_sales"],10000/.44)
        self.assertAlmostEqual(b["investment_recovery_monthly_sales_target"],(10000+5000)/.44)

class CashflowTests(unittest.TestCase):
    def test_initial_investment_separates_recoverable_and_nonrecoverable(self):
        out=calculate_initial_investment({"renovation":80000,"transfer_fee_nonrecoverable":20000,
          "fixtures":15000,"refundable_deposit":10000,"opening_inventory_working_capital":30000})
        self.assertEqual(out["initial_cash_investment"],155000)
        self.assertEqual(out["nonrecoverable_total"],115000)
        self.assertEqual(out["recoverable_total"],40000)
        self.assertFalse(out["financing_cost_included"])
    def test_undiscounted_payback_and_owner_economic_view(self):
        initial=calculate_initial_investment({"renovation":60000,"fixtures":20000,"opening_inventory_working_capital":20000})
        out=calculate_undiscounted_payback(initial,[10000,12000,15000,70000],{"asset_salvage":10000,"inventory_recovery":10000},monthly_owner_opportunity_cost=5000)
        self.assertAlmostEqual(out["cash_payback_month"],(3+63000/70000))
        self.assertIsNone(out["economic_payback_month"])
        self.assertFalse(out["npv_calculated"])
        self.assertIsNone(out["discount_rate"])
    def test_npv_uses_owner_entered_annual_return_and_separates_owner_labor(self):
        initial=calculate_initial_investment({"renovation":1000})
        out=calculate_npv(initial,[100]*12,10,0.0,{"asset_salvage":200})
        self.assertAlmostEqual(out["cash_npv"],400)
        self.assertAlmostEqual(out["economic_npv_after_owner_labor"],280)
        self.assertEqual(out["expected_annual_return_rate"],0)
        self.assertEqual(out["effective_monthly_discount_rate"],0)
        self.assertFalse(out["financing_interest_added_to_costs"])
    def test_npv_converts_effective_annual_rate_to_monthly(self):
        initial=calculate_initial_investment({"renovation":1000})
        out=calculate_npv(initial,[100]*12,0,0.12,{})
        expected_monthly=(1.12)**(1/12)-1
        self.assertAlmostEqual(out["effective_monthly_discount_rate"],expected_monthly)
        expected=-1000+sum(100/((1+expected_monthly)**m) for m in range(1,13))
        self.assertAlmostEqual(out["cash_npv"],expected)
    def test_npv_rejects_negative_expected_return(self):
        initial=calculate_initial_investment({"renovation":1000})
        with self.assertRaises(ValueError):
            calculate_npv(initial,[100]*12,0,-0.01,{})
    def test_invalid_owner_cost_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_cost_accounting({"owner_labor":{"input_mode":"hourly","hours_per_day":-1}})
if __name__=="__main__": unittest.main()

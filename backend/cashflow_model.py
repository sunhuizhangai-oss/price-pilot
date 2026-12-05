"""Undiscounted investment cash recovery for small retail shops.

V1 explicitly excludes interest, WACC and financing charges. This is not NPV.
"""
from __future__ import annotations
from math import isfinite

CAPEX_KEYS=("renovation","transfer_fee_nonrecoverable","fixtures","equipment","opening_setup")
RECOVERABLE_KEYS=("refundable_deposit","recoverable_transfer_component","opening_inventory_working_capital")

def _amount(mapping,key):
    x=float((mapping or {}).get(key,0) or 0)
    if not isfinite(x) or x<0: raise ValueError(f"{key}必须是非负有限数")
    return x

def calculate_initial_investment(data: dict) -> dict:
    if not isinstance(data,dict): raise ValueError("初始投资数据必须是对象")
    capex={k:_amount(data,k) for k in CAPEX_KEYS}
    recoverable={k:_amount(data,k) for k in RECOVERABLE_KEYS}
    total=sum(capex.values())+sum(recoverable.values())
    return {"model":"initial_shop_investment_V1","nonrecoverable_initial_outlays":capex,
      "recoverable_cash_tied_up":recoverable,"initial_cash_investment":total,
      "nonrecoverable_total":sum(capex.values()),"recoverable_total":sum(recoverable.values()),
      "financing_cost_included":False,
      "notice":"可退押金、可回收转让组成部分和初始库存属于现金占用/营运资金，不应全部当作费用；期末回收须按实际可回收金额计入。装修、设备等应另行记录折旧和残值，不能在月度利润中重复扣除初始投入。"}

def calculate_undiscounted_payback(initial_investment: dict,
                                   monthly_operating_cash_flows: list[float],
                                   terminal_recoveries: dict|None=None,
                                   monthly_owner_opportunity_cost: float=0.0) -> dict:
    initial=float(initial_investment.get("initial_cash_investment",0))
    owner=float(monthly_owner_opportunity_cost)
    if not isfinite(initial) or initial<0 or not isfinite(owner) or owner<0:
        raise ValueError("初始投资和老板劳动机会成本不合法")
    if not isinstance(monthly_operating_cash_flows,list) or not monthly_operating_cash_flows:
        raise ValueError("请提供逐月经营净现金流")
    flows=[]
    for value in monthly_operating_cash_flows:
        x=float(value)
        if not isfinite(x): raise ValueError("月度经营净现金流必须是有限数")
        flows.append(x)
    terminal=terminal_recoveries or {}
    recovery=sum(_amount(terminal,k) for k in
      ("refundable_deposit","asset_salvage","inventory_recovery","other_recovery"))
    cumulative=-initial
    economic_cumulative=-initial
    cash_payback=None
    economic_payback=None
    rows=[]
    for month,flow in enumerate(flows,1):
        previous=cumulative
        cumulative+=flow
        economic_previous=economic_cumulative
        economic_cumulative+=flow-owner
        if cash_payback is None and previous<0<=cumulative:
            cash_payback=(month-1)+(-previous/flow if flow>0 else 0)
        if economic_payback is None and economic_previous<0<=economic_cumulative:
            net=flow-owner
            economic_payback=(month-1)+(-economic_previous/net if net>0 else 0)
        rows.append({"month":month,"operating_net_cash_flow":flow,
          "owner_labor_opportunity_cost":owner,
          "economic_net_flow_after_owner_labor":flow-owner,
          "cumulative_cash_after_initial_investment":cumulative,
          "cumulative_economic_value_after_owner_labor":economic_cumulative})
    final_cash=cumulative+recovery
    final_economic=economic_cumulative+recovery
    if cash_payback is None and final_cash>=0 and recovery>0:
        cash_payback=float(len(flows))
    return {"model":"undiscounted_cash_recovery_V1",
      "initial_cash_investment":initial,"monthly_periods":len(flows),
      "monthly_flows":rows,"terminal_recoveries":terminal,
      "terminal_recovery_total":recovery,
      "final_cumulative_cash_after_recovery":final_cash,
      "final_cumulative_economic_value_after_owner_labor":final_economic,
      "cash_payback_month":cash_payback,
      "economic_payback_month":economic_payback,
      "discount_rate":None,"npv_calculated":False,
      "financing_cost_included":False,
      "notice":"本模型为未折现现金回收及扣除老板劳动机会成本后的经济回收分析，不是NPV；未计利息、WACC或库存资金占用成本。期末回收只按明确输入金额计算。"}


def calculate_npv(initial_investment: dict,
                  monthly_operating_cash_flows: list[float],
                  owner_labor_opportunity_cost: float,
                  expected_annual_return_rate: float,
                  terminal_recoveries: dict|None=None) -> dict:
    """Optional NPV using owner-entered annual required return.

    Annual rate is an effective annual rate (e.g. 0.12 for 12%).
    It is converted to an effective monthly rate. Cash NPV excludes unpaid
    owner labor; economic NPV deducts the owner-entered opportunity cost monthly.
    No borrowing interest or inventory carrying interest is added as an expense.
    """
    initial=float(initial_investment.get("initial_cash_investment",0))
    owner=float(owner_labor_opportunity_cost)
    annual=float(expected_annual_return_rate)
    if not isfinite(initial) or initial<0: raise ValueError("初始投资不合法")
    if not isfinite(owner) or owner<0: raise ValueError("老板劳动机会成本不合法")
    if not isfinite(annual) or annual<0: raise ValueError("期望年回报率必须是非负有限数")
    if not isinstance(monthly_operating_cash_flows,list) or not monthly_operating_cash_flows:
        raise ValueError("计算NPV需要至少一个月度经营净现金流")
    flows=[]
    for value in monthly_operating_cash_flows:
        x=float(value)
        if not isfinite(x): raise ValueError("月度经营净现金流必须是有限数")
        flows.append(x)
    terminal=terminal_recoveries or {}
    recovery=sum(_amount(terminal,k) for k in
      ("refundable_deposit","asset_salvage","inventory_recovery","other_recovery"))
    monthly_rate=(1+annual)**(1/12)-1
    cash_pv=0.0
    economic_pv=0.0
    rows=[]
    for month,flow in enumerate(flows,1):
        factor=(1+monthly_rate)**month
        cash_discounted=flow/factor
        economic_flow=flow-owner
        economic_discounted=economic_flow/factor
        cash_pv+=cash_discounted
        economic_pv+=economic_discounted
        rows.append({"month":month,"cash_flow":flow,
          "owner_labor_opportunity_cost":owner,
          "economic_flow_after_owner_labor":economic_flow,
          "discount_factor":factor,
          "present_value_cash_flow":cash_discounted,
          "present_value_economic_flow":economic_discounted})
    terminal_month=len(flows)
    terminal_pv=recovery/((1+monthly_rate)**terminal_month)
    cash_npv=-initial+cash_pv+terminal_pv
    economic_npv=-initial+economic_pv+terminal_pv
    return {"model":"monthly_npv_owner_required_return_V1",
      "initial_cash_investment":initial,
      "expected_annual_return_rate":annual,
      "effective_monthly_discount_rate":monthly_rate,
      "monthly_periods":len(flows),
      "monthly_cash_flows":rows,
      "terminal_recovery_nominal":recovery,
      "terminal_recovery_present_value":terminal_pv,
      "cash_npv":cash_npv,
      "economic_npv_after_owner_labor":economic_npv,
      "cash_npv_interpretation":"实际现金流口径，不扣除老板未实际支付的劳动机会成本",
      "economic_npv_interpretation":"在实际现金流基础上，每月扣除老板亲自填写的劳动机会成本",
      "financing_interest_added_to_costs":False,
      "notice":"期望年回报率是老板填写的投资评价折现基准，不是新增经营费用或贷款利息。月折现率按有效年利率换算。期末回收在最后一个月折现。现金NPV和经济NPV分别呈现，避免把老板未支付工资当作现金流出。"}

"""Cost accounting for a small retail business.

No financing interest, inventory carrying interest, WACC or capital charge is
included in V1. Owner labor opportunity cost is supplied by owner interview.
"""
from __future__ import annotations
from math import isfinite

def _nonnegative(data, key, default=0.0):
    value=float(data.get(key,default) or 0)
    if not isfinite(value) or value<0:
        raise ValueError(f"{key}必须是非负有限数")
    return value

def calculate_cost_accounting(data: dict) -> dict:
    if not isinstance(data,dict):
        raise ValueError("经营数据必须是对象")
    owner=data.get("owner_labor")
    if not isinstance(owner,dict) or not owner.get("input_mode"):
        raise ValueError("请先通过访谈确认老板劳动机会成本，或由老板明确选择暂不计入")
    owner_mode=owner.get("input_mode")
    if owner_mode=="monthly_opportunity_cost":
        owner_labor=_nonnegative(owner,"monthly_opportunity_cost")
        owner_basis="owner_interview_monthly_opportunity_cost"
    elif owner_mode=="hourly":
        hours=_nonnegative(owner,"hours_per_day")
        days=_nonnegative(owner,"days_per_month")
        wage=_nonnegative(owner,"opportunity_cost_per_hour")
        owner_labor=hours*days*wage
        owner_basis="owner_interview_hours_times_hourly_opportunity_cost"
    elif owner_mode=="exclude":
        owner_labor=0.0
        owner_basis="owner_explicitly_excluded"
    else:
        raise ValueError("owner_labor.input_mode不支持")
    fixed=data.get("monthly_fixed_costs") or {}
    fixed_cash={
      "rent":_nonnegative(fixed,"rent"),
      "employee_wages":_nonnegative(fixed,"employee_wages"),
      "utilities":_nonnegative(fixed,"utilities"),
      "marketing":_nonnegative(fixed,"marketing"),
      "maintenance":_nonnegative(fixed,"maintenance"),
      "other":_nonnegative(fixed,"other"),
    }
    fixed_cash_total=sum(fixed_cash.values())
    depreciation=data.get("monthly_depreciation") or {}
    depreciation_total=sum(_nonnegative(depreciation,k) for k in
      ("renovation","fixtures","equipment","other"))
    variable=data.get("unit_variable_costs") or {}
    unit_variable={
      "purchase":_nonnegative(variable,"purchase"),
      "packaging":_nonnegative(variable,"packaging"),
      "freight":_nonnegative(variable,"freight"),
      "expected_markdown_loss":_nonnegative(variable,"expected_markdown_loss"),
      "expected_return_loss":_nonnegative(variable,"expected_return_loss"),
      "other":_nonnegative(variable,"other"),
    }
    unit_variable_total=sum(unit_variable.values())
    fee_rate=_nonnegative(data,"sales_fee_rate")
    if fee_rate>=1: raise ValueError("sales_fee_rate必须小于1，使用0.02表示2%")
    economic_fixed=fixed_cash_total+owner_labor+depreciation_total
    return {
      "model":"small_business_cost_accounting_V1",
      "currency":data.get("currency","CNY"),
      "monthly_fixed_cash_costs":fixed_cash,
      "monthly_fixed_cash_cost_total":fixed_cash_total,
      "owner_labor_opportunity_cost":owner_labor,
      "owner_labor_basis":owner_basis,
      "monthly_depreciation":depreciation_total,
      "monthly_economic_fixed_cost":economic_fixed,
      "unit_variable_costs":unit_variable,
      "unit_variable_cost_total":unit_variable_total,
      "sales_fee_rate":fee_rate,
      "cash_cost_basis":"不含老板未实际领取的机会工资；不含利息和资金成本",
      "economic_cost_basis":"在现金固定成本上增加老板访谈填写的劳动机会成本及固定资产折旧；不含利息和资金成本",
      "excluded_financing_costs":["借款利息","库存资金占用利息","股权资本机会成本","WACC资本收费"],
      "notice":"老板劳动机会成本来自老板访谈填写，不由系统推断。折旧用于经济成本分析，不是当期现金支出。"
    }

def calculate_break_even(accounting: dict, average_selling_price: float,
                         monthly_sales_revenue: float=0.0) -> dict:
    p=float(average_selling_price)
    revenue=float(monthly_sales_revenue)
    if not isfinite(p) or p<=0: raise ValueError("平均售价必须大于0")
    if not isfinite(revenue) or revenue<0: raise ValueError("月销售额必须是非负有限数")
    v=float(accounting["unit_variable_cost_total"])
    fee=float(accounting["sales_fee_rate"])
    cm_per_unit=p*(1-fee)-v
    if cm_per_unit<=0:
        return {"status":"no_positive_contribution","unit_contribution":cm_per_unit,
          "message":"当前售价扣除变动成本和销售费率后没有正贡献，无法通过增加销量达到保本。"}
    cmr=cm_per_unit/p
    cash_fixed=float(accounting["monthly_fixed_cash_cost_total"])
    economic_fixed=float(accounting["monthly_economic_fixed_cost"])
    cash_sales=cash_fixed/cmr
    economic_sales=economic_fixed/cmr
    cash_units=cash_fixed/cm_per_unit
    economic_units=economic_fixed/cm_per_unit
    actual_contribution=revenue*cmr
    return {"status":"calculated","average_selling_price":p,
      "unit_contribution":cm_per_unit,"contribution_margin_ratio":cmr,
      "cash_break_even_monthly_sales":cash_sales,
      "economic_break_even_monthly_sales":economic_sales,
      "cash_break_even_units_at_average_price":cash_units,
      "economic_break_even_units_at_average_price":economic_units,
      "cash_safety_margin":(revenue-cash_sales)/revenue if revenue>0 else None,
      "economic_safety_margin":(revenue-economic_sales)/revenue if revenue>0 else None,
      "monthly_cash_operating_surplus_estimate":actual_contribution-cash_fixed,
      "monthly_economic_surplus_estimate":actual_contribution-economic_fixed,
      "notice":"多商品门店须使用商品组合加权贡献毛益率；本函数是单一代表商品/已知组合平均售价的简化计算。"}

def calculate_monthly_depreciation(cost: float, residual_value: float,
                                   useful_life_months: int) -> float:
    cost=float(cost); residual=float(residual_value)
    if not isfinite(cost) or not isfinite(residual) or cost<0 or residual<0 or residual>cost:
        raise ValueError("资产成本和残值不合法")
    if not isinstance(useful_life_months,int) or useful_life_months<=0:
        raise ValueError("使用年限必须为正整数月")
    return (cost-residual)/useful_life_months

def calculate_portfolio_break_even(accounting: dict, product_mix: list[dict],
                                   monthly_actual_revenue: float=0.0,
                                   initial_investment: float=0.0,
                                   recoverable_terminal_value: float=0.0,
                                   lease_months_remaining: int|None=None) -> dict:
    """Multi-product CVP using revenue-share-weighted contribution margin."""
    if not isinstance(product_mix,list) or not product_mix:
        raise ValueError("多商品经营必须提供商品组合")
    shares=[]; weighted_cmr=0.0
    for row in product_mix:
        share=float(row.get("revenue_share",0))
        cmr=float(row.get("contribution_margin_ratio",0))
        if not isfinite(share) or share<0 or not isfinite(cmr) or cmr<0 or cmr>1:
            raise ValueError("商品收入占比和贡献毛益率不合法")
        shares.append(share); weighted_cmr+=share*cmr
    if abs(sum(shares)-1.0)>0.01:
        raise ValueError("商品收入占比之和应为100%（允许1个百分点误差）")
    if weighted_cmr<=0:
        raise ValueError("加权贡献毛益率必须大于0")
    actual=float(monthly_actual_revenue)
    invest=float(initial_investment); recovery=float(recoverable_terminal_value)
    if any(not isfinite(x) or x<0 for x in (actual,invest,recovery)) or recovery>invest:
        raise ValueError("销售额、初始投资或可回收金额不合法")
    cash_fixed=float(accounting["monthly_fixed_cash_cost_total"])
    economic_fixed=float(accounting["monthly_economic_fixed_cost"])
    result={"model":"multi_product_break_even_V1",
      "weighted_contribution_margin_ratio":weighted_cmr,
      "cash_break_even_monthly_sales":cash_fixed/weighted_cmr,
      "economic_break_even_monthly_sales":economic_fixed/weighted_cmr,
      "actual_monthly_sales":actual,
      "cash_safety_margin":(actual-cash_fixed/weighted_cmr)/actual if actual else None,
      "economic_safety_margin":(actual-economic_fixed/weighted_cmr)/actual if actual else None,
      "product_mix":product_mix,
      "financing_cost_included":False}
    if lease_months_remaining is not None:
        if not isinstance(lease_months_remaining,int) or lease_months_remaining<=0:
            raise ValueError("剩余租期必须为正整数月")
        net_recovery=invest-recovery
        # Recover initial investment separately. Do not add depreciation here:
        # the principal/asset outlay is already included in net investment recovery.
        # Adding depreciation again would double count fixed-asset investment.
        owner_labor=float(accounting["owner_labor_opportunity_cost"])
        required_monthly_contribution=cash_fixed+owner_labor+net_recovery/lease_months_remaining
        result["investment_recovery_monthly_sales_target"]=required_monthly_contribution/weighted_cmr
        result["investment_recovery_basis"]={"initial_investment":invest,
          "terminal_recovery":recovery,"net_investment_to_recover":net_recovery,
          "lease_months_remaining":lease_months_remaining,
          "method":"现金固定费用+老板劳动机会成本+净初始投资/剩余租期；未折现，不是NPV或IRR；不重复计入折旧"}
    return result

def derive_monthly_asset_depreciation(assets: list[dict]) -> dict:
    """Straight-line depreciation for economic break-even; no financing charge."""
    rows=[]; total=0.0
    for asset in assets:
        name=str(asset.get("name","未命名资产"))
        monthly=calculate_monthly_depreciation(
          asset.get("cost",0),asset.get("residual_value",0),asset.get("useful_life_months",0))
        rows.append({"name":name,"monthly_depreciation":monthly})
        total+=monthly
    return {"assets":rows,"monthly_depreciation_total":total,
      "notice":"折旧计入经济保本成本，但不作为当期现金流出；初始购置支出另在投资现金流中记录。"}

def calculate_product_portfolio(accounting: dict, products: list[dict],
                                monthly_actual_revenue: float=0.0,
                                initial_investment: float=0.0,
                                recoverable_terminal_value: float=0.0,
                                lease_months_remaining: int|None=None) -> dict:
    """Calculate multi-SKU CVP from SKU-level economics and observed/estimated mix.

    Use monthly_revenue to derive observed revenue shares, or revenue_share
    (fractions summing to one) when the merchant has no sales history. The
    latter is explicitly labeled as a merchant estimate.
    """
    if not isinstance(products,list) or not products:
        raise ValueError("请至少录入一件商品")
    rows=[]; revenue_total=0.0; share_total=0.0
    revenue_mode=(all(x.get("monthly_revenue") is not None for x in products)
      and sum(float(x.get("monthly_revenue") or 0) for x in products)>0)
    for index,p in enumerate(products):
        name=str(p.get("name") or f"商品{index+1}").strip()
        price=float(p.get("average_selling_price",0))
        if not isfinite(price) or price<=0: raise ValueError(f"{name}的平均售价必须大于0")
        costs=p.get("unit_variable_costs") or {}
        variable=sum(_nonnegative(costs,k) for k in
          ("purchase","packaging","freight","expected_markdown_loss","expected_return_loss","other"))
        fee=float(p.get("sales_fee_rate",0))
        if not isfinite(fee) or fee<0 or fee>=1: raise ValueError(f"{name}的手续费率必须在0到1之间")
        contribution=price*(1-fee)-variable
        # Preserve negative SKU contribution: hiding loss-making products as
        # zero margin would overstate the portfolio's break-even performance.
        cmr=contribution/price
        row={"product_id":str(p.get("product_id") or index+1),"name":name,
          "average_selling_price":price,"unit_variable_cost":variable,
          "sales_fee_rate":fee,"unit_contribution":contribution,
          "contribution_margin_ratio":cmr}
        if revenue_mode:
            rev=float(p.get("monthly_revenue",0) or 0)
            if not isfinite(rev) or rev<0: raise ValueError(f"{name}月销售额不合法")
            row["monthly_revenue"]=rev
            revenue_total+=rev
        else:
            share=float(p.get("revenue_share",0))
            if not isfinite(share) or share<0: raise ValueError(f"{name}收入占比不合法")
            row["revenue_share"]=share
            share_total+=share
        rows.append(row)
    if revenue_mode:
        if revenue_total<=0: raise ValueError("各商品月销售额合计必须大于0，或改用店主估计的收入占比")
        for row in rows: row["revenue_share"]=row["monthly_revenue"]/revenue_total
        mix_basis="observed_sku_monthly_revenue"
    else:
        if abs(share_total-1.0)>0.01: raise ValueError("店主估计的各商品收入占比之和应为100%")
        mix_basis="merchant_estimated_revenue_mix"
    weighted_cmr=sum(x["revenue_share"]*x["contribution_margin_ratio"] for x in rows)
    if weighted_cmr<=0:
        return {"status":"no_positive_contribution","products":rows,
          "weighted_contribution_margin_ratio":weighted_cmr,
          "message":"当前商品组合没有正的加权贡献毛益率，无法通过增加销售额达到保本。"}
    actual=float(monthly_actual_revenue) if monthly_actual_revenue else revenue_total if revenue_mode else 0.0
    if not isfinite(actual) or actual<0: raise ValueError("整店月销售额不合法")
    cash_fixed=float(accounting["monthly_fixed_cash_cost_total"])
    economic_fixed=float(accounting["monthly_economic_fixed_cost"])
    cash_be=cash_fixed/weighted_cmr
    economic_be=economic_fixed/weighted_cmr
    result={"model":"multi_sku_financial_break_even_V1","status":"calculated",
      "products":rows,"mix_basis":mix_basis,
      "weighted_contribution_margin_ratio":weighted_cmr,
      "cash_break_even_monthly_sales":cash_be,
      "economic_break_even_monthly_sales":economic_be,
      "actual_monthly_revenue":actual,
      "cash_safety_margin":(actual-cash_be)/actual if actual>0 else None,
      "economic_safety_margin":(actual-economic_be)/actual if actual>0 else None,
      "monthly_cash_operating_surplus_estimate":actual*weighted_cmr-cash_fixed,
      "monthly_economic_surplus_estimate":actual*weighted_cmr-economic_fixed,
      "break_even_product_targets":[{"product_id":x["product_id"],"name":x["name"],
        "revenue_share":x["revenue_share"],
        "break_even_revenue_at_mix":economic_be*x["revenue_share"],
        "break_even_units_at_mix":(economic_be*x["revenue_share"]/x["average_selling_price"]
          if x["contribution_margin_ratio"]>0 else None)}
        for x in rows],
      "notice":"按输入的商品收入结构计算。若收入结构来自历史销售，属于历史组合假设；若由店主估计，结果继承主观假设。负贡献商品会完整拉低组合贡献毛益率；商品组合变化会改变盈亏平衡点。"}
    if lease_months_remaining is not None:
        if not isinstance(lease_months_remaining,int) or lease_months_remaining<=0:
            raise ValueError("剩余租期必须为正整数月")
        invest=float(initial_investment); recovery=float(recoverable_terminal_value)
        if not isfinite(invest) or not isfinite(recovery) or invest<0 or recovery<0 or recovery>invest:
            raise ValueError("初始投资或期末回收金额不合法")
        owner=float(accounting["owner_labor_opportunity_cost"])
        required=cash_fixed+owner+(invest-recovery)/lease_months_remaining
        result["investment_recovery_monthly_sales_target"]=required/weighted_cmr
        result["investment_recovery_basis"]={"initial_investment":invest,
          "terminal_recovery":recovery,"lease_months_remaining":lease_months_remaining,
          "method":"现金固定费用+老板劳动机会成本+净初始投资/剩余租期，不重复计入折旧"}
    return result

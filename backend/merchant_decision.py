"""Build a merchant's one-SKU HCMP portfolio from Li Shuhe's native export.

The existing JavaScript competition board stores prices in integer cents and
merchant-entered choice counts. This adapter converts those explicit inputs
into MNL anchor utilities. Results inherit the subjective/simulation status
of those assumptions; they are not estimated consumer demand.
"""
from __future__ import annotations
from math import log, isfinite
from backend.hcmp import ConsumerSegment, ProductAlternative, enumerate_price_portfolios, price_elasticity_matrix
from backend.merchant_evidence import load_evidence
from backend.merchant_demand_learning import forecast_trial_price_scenarios

def optimize_imported_garment(import_id: str, candidate_prices_yuan: list[float],
                              fixed_period_cost: float=0.0, db_path=None) -> dict:
    evidence=load_evidence(import_id,db_path)
    product=evidence["product"]
    scenario=evidence.get("competition_scenario") or {}
    config=scenario.get("assumptions") or {}
    groups=config.get("groups") or []
    offers=scenario.get("offers") or []
    if not groups or not offers and not groups:
        return {"status":"needs_choice_assumptions",
          "message":"该商品尚未保存消费者客群选择假设。请在李书赫应用的“比较竞争情景”中设置各客群选择本店、竞品和不购买的次数，以及加价减半幅度，再重新导出。",
          "evidence_label":"missing"}
    reference_cents=config.get("reference")
    if not isinstance(reference_cents,(int,float)) or reference_cents<=0:
        raise ValueError("缺少有效的消费者选择参照价格")
    cost_rows=evidence.get("cost_records") or []
    if not cost_rows:
        raise ValueError("缺少已确认的商品采购成本")
    cost_row=cost_rows[-1]
    purchase=float(cost_row.get("unit_purchase_cost") or 0)
    other=float(cost_row.get("other_variable_cost_per_unit") or 0)
    if purchase<0 or other<0: raise ValueError("商品成本不能为负数")
    fee_pct=cost_row.get("fee_rate_pct")
    fee_rate=float(fee_pct or 0)/100.0
    if not 0<=fee_rate<1: raise ValueError("手续费率必须在0%至100%之间")
    stated_total=product.get("stated_unit_variable_cost")
    unit_cost=float(stated_total) if stated_total is not None else purchase+other
    if not isfinite(unit_cost) or unit_cost<0: raise ValueError("已确认单位变动成本不合法")
    # Purchase quantity is not necessarily current on-hand inventory.
    # Only use an explicitly supplied current stock or the merchant's saved
    # competition-scenario stock assumption.
    stock_raw=product.get("current_inventory",product.get("inventory_units",scenario.get("stock")))
    stock=int(stock_raw) if stock_raw is not None else None
    if stock is not None and stock<0: raise ValueError("库存不能为负数")
    # Merchant-entered competitive assumptions are keyed by native offer IDs.
    offer_map={str(row.get("id")):row for row in offers if row.get("id") is not None}
    competitor_alts=[]
    for oid,row in offer_map.items():
        cents=row.get("price")
        if cents is None or float(cents)<=0: continue
        competitor_alts.append(ProductAlternative(
          product_id=oid,price=float(cents)/100.0,
          attributes={f"anchor_{oid}":1.0},is_own=False,
          evidence_label="external_observation"))
    segments=[]
    segment_evidence=[]
    all_market_opportunities_observed=True
    for index,g in enumerate(groups):
        own=float(g.get("own",0)); outside=float(g.get("outside",0)); half=float(g.get("half",0))
        if own<0 or outside<=0 or half<=0: raise ValueError(f"第{index+1}组客群的选择次数或加价幅度无效")
        counts=g.get("counts") or {}
        choice_sample_size=own+outside+sum(max(0,float(counts.get(oid,0))) for oid in offer_map)
        if choice_sample_size<=0: continue
        raw_opportunities=g.get("market_opportunities")
        if raw_opportunities is None:
            raw_opportunities=(config.get("market_opportunities_by_group") or {}).get(str(g.get("name") or ""))
        if raw_opportunities is None:
            raw_opportunities=config.get("market_opportunities")
        if raw_opportunities is None:
            opportunities=1.0
            all_market_opportunities_observed=False
            volume_basis="normalized_one_opportunity_index"
        else:
            opportunities=float(raw_opportunities)
            if not isfinite(opportunities) or opportunities<=0:
                raise ValueError(f"第{index+1}组的真实市场机会数必须为正数")
            volume_basis="merchant_reported_market_opportunities"
        segment_evidence.append({"segment_id":str(g.get("name") or f"merchant_segment_{index+1}"),
          "choice_sample_size":choice_sample_size,"market_opportunities":opportunities,
          "market_opportunities_basis":volume_basis})
        lam=log(2.0)/(half/100.0) # half is cents; convert to yuan
        weights={}
        for oid,row in offer_map.items():
            count=float(counts.get(oid,0))
            if count>0 and row.get("price") is not None:
                weights[f"anchor_{oid}"]=log(count/outside)+lam*(float(row["price"])/100.0)
        weights["anchor_own"]=log(own/outside)+lam*(float(reference_cents)/100.0) if own>0 else -50.0
        segments.append(ConsumerSegment(
          segment_id=str(g.get("name") or f"merchant_segment_{index+1}"),
          market_opportunities=opportunities,price_sensitivity=lam,
          attribute_weights=weights,intercept=0.0,
          evidence_label="merchant_stated_choice_assumption"))
    if not segments: raise ValueError("没有有效的消费者客群假设")
    if not all_market_opportunities_observed and fixed_period_cost:
        raise ValueError("未提供真实市场机会数时不能将期间固定成本摊入标准化情景利润")
    own=ProductAlternative(
      product_id=str(product.get("product_id") or product.get("name")),
      price=float(reference_cents)/100.0,
      attributes={"anchor_own":1.0},is_own=True,
      unit_variable_cost=unit_cost,fee_rate=fee_rate,inventory=stock if all_market_opportunities_observed else None,
      evidence_label="merchant_confirmed_cost")
    prices=sorted({round(float(p),2) for p in candidate_prices_yuan
      if isfinite(float(p)) and float(p)>unit_cost/(1-fee_rate)})
    if not prices: raise ValueError("没有高于含手续费成本底线的候选售价")
    elasticity_result=price_elasticity_matrix(segments,[own]+competitor_alts)
    result=enumerate_price_portfolios(segments,[own],competitor_alts,
      {own.product_id:prices},fixed_period_cost=fixed_period_cost)
    trial_demand=forecast_trial_price_scenarios(evidence.get("demand_learning"),unit_cost,fee_rate,prices,stock)
    result.update({"mnl_price_elasticities_at_reference_price":elasticity_result,
      "empirical_trial_demand":trial_demand,
      "primary_demand_evidence":"observed_trial_period_association" if trial_demand.get("status")=="estimated" else "merchant_stated_choice_assumption",
      "primary_recommended_price":(trial_demand["groups"][0].get("recommended_price")
        if len(trial_demand.get("groups",[]))==1 else None),
      "decision_note":"若存在可用的本店可比试卖弹性，优先查看 empirical_trial_demand；HCMP Pareto仍是店主选择次数/半衰价格假设下的情景，不代表实证交叉替代。",
      "status":"evaluated","product":product["name"],
      "candidate_prices_yuan":prices,"unit_variable_cost_yuan":unit_cost,
      "fee_rate":fee_rate,"inventory":stock,
      "segment_market_opportunities":segment_evidence,
      "absolute_sales_forecast_valid":all_market_opportunities_observed,
      "volume_basis":"merchant_reported_market_opportunities" if all_market_opportunities_observed else "normalized_per_one_market_opportunity_index",
      "volume_warning":None if all_market_opportunities_observed else "店主选择次数仅用于估计选择比例，不是市场规模。当前没有真实客流/品类购买机会数，销量和贡献利润仅为每1个标准化机会的指数，不能解读为实际件数或门店总利润。",
      "evidence_label":"merchant_stated_choice_assumption",
      "demand_evidence":"客群选择次数和价格敏感度来自店主在李书赫应用中的手动假设；不是消费者调查或真实销量估计。",
      "limitations":result.get("limitations",[])+[
        "本次将李书赫应用的分组选择次数和加价减半幅度映射到MNL效用锚点。",
        "结果是店主假设下的情景模拟，不代表真实市场销量预测。",
        "本版本仍使用HCMP V1.0a独立SKU库存截断，不模拟售罄后的消费者重新选择。"],
      "human_approval_required":True,"auto_execute":False})
    return result

"""JSON adapter for the HCMP deterministic model API."""
from __future__ import annotations
from backend.hcmp import ConsumerSegment, ProductAlternative, price_elasticity_matrix

def calculate_price_elasticities(payload: dict) -> dict:
    if not isinstance(payload,dict): raise ValueError("请求必须是JSON对象")
    segments=[]
    for row in payload.get("segments") or []:
        segments.append(ConsumerSegment(
            segment_id=str(row.get("segment_id","")),
            market_opportunities=float(row.get("market_opportunities",0)),
            price_sensitivity=float(row.get("price_sensitivity",0)),
            attribute_weights=row.get("attribute_weights") or {},
            intercept=float(row.get("intercept",0)),
            evidence_label=str(row.get("evidence_label","user_assumption"))))
    alternatives=[]
    for row in payload.get("alternatives") or []:
        alternatives.append(ProductAlternative(
            product_id=str(row.get("product_id","")),
            price=float(row.get("price",0)),
            attributes=row.get("attributes") or {},
            is_own=bool(row.get("is_own",True)),
            unit_variable_cost=float(row.get("unit_variable_cost",0)),
            fee_rate=float(row.get("fee_rate",0)),
            inventory=row.get("inventory"),
            evidence_label=str(row.get("evidence_label","user_assumption"))))
    return price_elasticity_matrix(segments,alternatives)

def elasticities_from_mnl_fit(fit_result: dict, market_opportunities: dict,
                              alternatives_payload: list) -> dict:
    """Convert fitted segmented-MNL coefficients into local own/cross elasticities.

    Market opportunities are external exposure estimates and must be supplied
    with their own provenance by the caller.
    """
    if not isinstance(fit_result,dict) or not isinstance(market_opportunities,dict):
        raise ValueError("fit_result和market_opportunities必须是对象")
    segments=[]
    for sid,row in (fit_result.get("segments") or {}).items():
        coeff=row.get("coefficients") or {}
        lam=row.get("price_sensitivity_lambda")
        if lam is None or lam<=0:
            raise ValueError(f"分群 {sid} 的价格系数未识别为负值")
        if sid not in market_opportunities:
            raise ValueError(f"缺少分群 {sid} 的市场触达人数")
        segments.append(ConsumerSegment(
          segment_id=str(sid),market_opportunities=float(market_opportunities[sid]),
          price_sensitivity=float(lam),
          attribute_weights={k:float(v) for k,v in coeff.items() if k not in {"intercept","price_per_100_currency_units"}},
          intercept=float(coeff.get("intercept",0)),
          evidence_label=row.get("evidence_label","observed_or_mixed")))
    alternatives=[]
    for row in alternatives_payload:
        alternatives.append(ProductAlternative(
          product_id=str(row.get("product_id","")),price=float(row.get("price",0)),
          attributes=row.get("attributes") or {},is_own=bool(row.get("is_own",True)),
          unit_variable_cost=float(row.get("unit_variable_cost",0)),
          fee_rate=float(row.get("fee_rate",0)),inventory=row.get("inventory"),
          evidence_label=str(row.get("evidence_label","user_assumption"))))
    result=price_elasticity_matrix(segments,alternatives)
    result["parameter_source"]="fit_segmented_mnl"
    result["fit_model"]=fit_result.get("model")
    result["fit_n_tasks"]=fit_result.get("n_tasks")
    result["fit_uncertainty_status"]="not_estimated_in_V1.1a"
    result["warning"]="弹性由拟合的MNL参数在当前价格点推导；如果拟合数据为模拟或陈述偏好，结果继承其证据限制。市场触达人数是需求规模输入，不是问卷自动推断值。"
    return result

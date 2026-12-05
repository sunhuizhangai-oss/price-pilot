"""Evidence-aware routing across PricePilot demand models.

This module never fabricates missing demand parameters. It reports which
estimators are supportable from the supplied evidence and which are not.
"""
from __future__ import annotations
from backend.demand_estimation import estimate_price_elasticity, build_elasticity_evidence
from backend.hcmp.service import elasticities_from_mnl_fit
from backend.merchant_demand_learning import estimate_trial_learning_elasticity

def assess_demand_evidence(payload: dict) -> dict:
    if not isinstance(payload,dict): raise ValueError("请求必须是JSON对象")
    observations=[r for r in (payload.get("sales_observations") or [])
      if isinstance(r,dict) and not r.get("is_simulated")]
    market_quotes=payload.get("market_quotes") or []
    comparable_sales=payload.get("comparable_sales") or []
    survey=payload.get("survey_summary")
    trial_learning=estimate_trial_learning_elasticity(payload.get("demand_learning"))
    merchant=payload.get("merchant_judgment")
    mnl_fit=payload.get("mnl_fit")
    market_opportunities=payload.get("market_opportunities") or {}
    alternatives=payload.get("alternatives") or []
    empirical=estimate_price_elasticity(observations) if observations else None
    empirical_ok=bool(empirical and empirical.get("elasticity") is not None)
    mnl=None
    if mnl_fit and market_opportunities and alternatives:
        try: mnl=elasticities_from_mnl_fit(mnl_fit,market_opportunities,alternatives)
        except (ValueError,TypeError) as exc:
            mnl={"status":"not_available","reason":str(exc)}
    comparable_supported=any(
      isinstance(r,dict) and r.get("actual_price") is not None and
      r.get("units_sold") is not None for r in comparable_sales)
    has_exact_quote=any(isinstance(q,dict) and not q.get("is_simulated")
      and not q.get("exclusion_reason") and q.get("match_type")=="exact"
      and q.get("listed_price") is not None for q in market_quotes)
    methods=[]
    if trial_learning.get("n_estimable_groups",0):
        methods.append({"method":"merchant_comparable_trial_periods","status":"available",
          "evidence_label":"observed_trial_period_association","result":trial_learning})
    elif payload.get("demand_learning"):
        methods.append({"method":"merchant_comparable_trial_periods","status":"insufficient_data",
          "evidence_label":"not_estimated","result":trial_learning})
    if empirical_ok:
        methods.append({"method":"own_sales_log_log","status":"available",
          "evidence_label":"observational_association_only","result":empirical})
    elif observations:
        methods.append({"method":"own_sales_log_log","status":"insufficient_data",
          "evidence_label":"not_estimated","result":empirical})
    if comparable_supported:
        methods.append({"method":"comparable_sales_estimation","status":"candidate_data_available",
          "evidence_label":"requires_comparability_review",
          "note":"必须核验商品、渠道、季节、促销和库存口径后才能估计。"})
    if mnl and mnl.get("model"):
        methods.append({"method":"hcmp_segmented_mnl","status":"available",
          "evidence_label":"model_implied_local_elasticity","result":mnl})
    elif mnl_fit:
        methods.append({"method":"hcmp_segmented_mnl","status":"not_available",
          "evidence_label":"not_estimated","result":mnl})
    if survey:
        methods.append({"method":"stated_preference","status":"available_as_supplement",
          "evidence_label":"stated_preference","note":"购买意愿不是实际成交；需样本和随机分组质量检查。"})
    if merchant:
        methods.append({"method":"merchant_judgment","status":"available_as_prior",
          "evidence_label":"subjective_prior","value":merchant.get("elasticity"),
          "reason":str(merchant.get("reason",""))[:300]})
    if has_exact_quote:
        methods.append({"method":"market_price_reference","status":"available_for_price_band_only",
          "evidence_label":"external_price_observation",
          "note":"同款挂牌价可用于市场价格带，不可单独识别价格弹性。"})
    if not methods:
        methods.append({"method":"cold_start_attribute_matching","status":"requires_comparable_product_data",
          "evidence_label":"unknown",
          "note":"商品属性仅用于匹配可比商品，不能直接推导弹性。"})
    return {"model":"PricePilot_evidence_aware_demand_router_V1",
      "methods":methods,
      "evidence_summary":{"own_sales_rows":len(observations),
        "comparable_sales_rows":len(comparable_sales),"market_quote_rows":len(market_quotes),
        "has_survey_summary":bool(survey),"has_merchant_judgment":bool(merchant),
        "has_mnl_fit":bool(mnl_fit),"has_trial_learning":bool(payload.get("demand_learning"))},
      "recommended_policy":"按证据等级分别报告结果；不对不同来源的弹性简单平均。若无可识别需求证据，输出情景分析并明确参数未知。",
      "notices":["挂牌价格不是销量数据，只有挂牌价不能单独识别价格弹性。",
        "商品属性本身不能识别价格弹性。",
        "观察性弹性不是因果弹性。",
        "问卷陈述偏好不等于实际成交。",
        "模型隐含弹性继承其参数训练数据的证据等级。"]}

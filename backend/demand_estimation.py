"""Evidence-aware demand elasticity estimation for PricePilot.

Observational estimates are associations, not causal effects. Rows with stockouts
are excluded from the simple log-log estimator because observed sales are censored.
"""
from __future__ import annotations
from math import log, sqrt, isfinite
from collections import defaultdict

def _ols(x, y):
    n=len(y); k=len(x[0]) if n else 0
    if n<=k: raise ValueError("有效样本不足以估计参数")
    a=[list(row)+[float(v)] for row,v in zip(x,y)]
    for col in range(k):
        pivot=max(range(col,n),key=lambda r:abs(a[r][col]))
        if abs(a[pivot][col])<1e-10: raise ValueError("价格或控制变量缺少独立变化，无法识别弹性")
        a[col],a[pivot]=a[pivot],a[col]
        d=a[col][col]; a[col]=[v/d for v in a[col]]
        for r in range(n):
            if r==col: continue
            f=a[r][col]
            if f:
                a[r]=[u-f*v for u,v in zip(a[r],a[col])]
    beta=[a[i][-1] for i in range(k)]
    residual=[yv-sum(b*v for b,v in zip(beta,row)) for row,yv in zip(x,y)]
    sse=sum(v*v for v in residual); dof=n-k
    sigma2=sse/dof if dof>0 else float("nan")
    # Invert X'X by solving against unit vectors.
    xtx=[[sum(row[i]*row[j] for row in x) for j in range(k)] for i in range(k)]
    inv=[]
    for j in range(k):
        rhs=[1.0 if i==j else 0.0 for i in range(k)]
        aug=[xtx[i][:]+[rhs[i]] for i in range(k)]
        for c in range(k):
            p=max(range(c,k),key=lambda r:abs(aug[r][c]))
            if abs(aug[p][c])<1e-10: raise ValueError("控制变量共线，无法估计标准误")
            aug[c],aug[p]=aug[p],aug[c]
            d=aug[c][c]; aug[c]=[v/d for v in aug[c]]
            for r in range(k):
                if r!=c:
                    f=aug[r][c]; aug[r]=[u-f*v for u,v in zip(aug[r],aug[c])]
        inv.append([aug[i][-1] for i in range(k)])
    se=[sqrt(max(0.0,sigma2*inv[i][i])) for i in range(k)]
    return beta,se,sse,dof

def estimate_price_elasticity(observations: list[dict], min_rows: int=12) -> dict:
    if not isinstance(observations,list): raise ValueError("observations必须是列表")
    grouped=defaultdict(list); excluded={"stockout":0,"invalid":0,"simulated":0}
    for r in observations:
        if isinstance(r,dict) and r.get("is_simulated"):
            excluded["simulated"]+=1
            continue
        try:
            p=float(r["actual_price"]); q=float(r["units_sold"])
            exposure=float(r.get("exposure",1) or 1)
            promo=1.0 if r.get("promotion_flag") else 0.0
            pid=str(r.get("product_id") or "single_product")
            if not all(isfinite(v) for v in (p,q,exposure)) or p<=0 or q<=0 or exposure<=0:
                excluded["invalid"]+=1; continue
            if r.get("stockout") or (r.get("inventory") is not None and q>=float(r["inventory"])):
                excluded["stockout"]+=1; continue
            grouped[pid].append((log(p),log(q),log(exposure),promo))
        except (KeyError,TypeError,ValueError):
            excluded["invalid"]+=1
    rows=[v for v in grouped.values()]
    n=sum(map(len,rows))
    prices={round(x[0],8) for group in rows for x in group}
    if n<min_rows or len(prices)<3:
        return {"status":"insufficient_data","elasticity":None,"n_observations":n,
          "distinct_price_levels":len(prices),"excluded":excluded,
          "message":"有效非缺货样本或价格变化不足。请补充不同日期的实际成交价、销量和库存；不能用挂牌价替代销量。"}
    # Product fixed effects via within transformation. Controls: log exposure and promotion.
    X=[]; Y=[]
    controls=[]
    # Omit controls with no within-product variation to avoid singular designs.
    for idx,name in [(2,"log_exposure"),(3,"promotion_flag")]:
        spread=sum((v[idx]-sum(row[idx] for row in group)/len(group))**2 for group in rows for v in group)
        if spread>1e-10: controls.append((idx,name))
    for group in rows:
        means=[sum(v[i] for v in group)/len(group) for i in range(4)]
        for v in group:
            X.append([v[0]-means[0]]+[v[idx]-means[idx] for idx,_ in controls])
            Y.append(v[1]-means[1])
    try: beta,se,sse,dof=_ols(X,Y)
    except ValueError as e:
        return {"status":"not_identified","elasticity":None,"n_observations":n,
          "distinct_price_levels":len(prices),"excluded":excluded,"message":str(e)}
    elasticity=beta[0]; standard_error=se[0]
    if not isfinite(elasticity) or not isfinite(standard_error):
        return {"status":"not_identified","elasticity":None,"n_observations":n,"excluded":excluded,
          "message":"估计数值不稳定，请检查数据。"}
    return {"status":"estimated_association","elasticity":elasticity,
      "standard_error":standard_error,"approx_95_ci":[elasticity-1.96*standard_error,elasticity+1.96*standard_error],
      "n_observations":n,"n_products":len(rows),"distinct_price_levels":len(prices),
      "controls":["product_fixed_effects"]+[name for _,name in controls],
      "excluded":excluded,"r_squared":None,
      "evidence_label":"observational_association_only",
      "causal_warning":"观察性价格与销量关系可能受促销、流量、选品和定价内生性影响；该结果不是因果弹性。随机价格实验或可信工具变量设计可增强因果识别。",
      "data_requirements":"实际成交价、实际销量、曝光/客流、促销标记、库存/缺货状态；同一商品需有至少3个价格水平。"}

def build_elasticity_evidence(empirical: dict|None=None, comparable: dict|None=None,
                              merchant_judgment: dict|None=None) -> dict:
    """Keep evidence sources separate; do not silently average incompatible evidence."""
    sources=[]
    if empirical and empirical.get("elasticity") is not None:
        sources.append({"source":"own_sales_data","value":empirical["elasticity"],
          "label":empirical.get("evidence_label","observational_association_only"),
          "n":empirical.get("n_observations"),"interval":empirical.get("approx_95_ci")})
    if comparable and comparable.get("elasticity") is not None:
        sources.append({"source":"comparable_product_data","value":float(comparable["elasticity"]),
          "label":comparable.get("evidence_label","comparable_observational_assumption"),
          "basis":comparable.get("basis","店主确认的可比商品数据")})
    if merchant_judgment and merchant_judgment.get("elasticity") is not None:
        v=float(merchant_judgment["elasticity"])
        if not isfinite(v) or v>0: raise ValueError("店主判断的需求弹性应为小于或等于0的数值")
        sources.append({"source":"merchant_judgment","value":v,
          "label":"subjective_prior","reason":str(merchant_judgment.get("reason",""))[:300]})
    return {"sources":sources,"recommended_status":"evidence_available" if sources else "no_elasticity_evidence",
      "rule":"不把挂牌价、商品属性或主观判断伪装成实证弹性；不同证据分别展示。未经验证不自动加权平均。",
      "next_step":"用可用弹性及其区间生成销量情景；积累本店真实成交数据后再更新。"}

def forecast_price_scenarios(reference_price: float, reference_units: float, elasticity: float,
                             candidate_prices: list, unit_variable_cost: float,
                             fee_rate: float=0.0, inventory: float|None=None,
                             evidence_label: str="user_assumption") -> dict:
    vals=[float(reference_price),float(reference_units),float(elasticity),float(unit_variable_cost),float(fee_rate)]
    if any(not isfinite(x) for x in vals) or reference_price<=0 or reference_units<0 or unit_variable_cost<0 or not 0<=fee_rate<1 or elasticity>0:
        raise ValueError("需求预测输入不合法；弹性必须小于或等于0")
    if not isinstance(candidate_prices,list) or not candidate_prices:
        raise ValueError("请提供候选价格")
    rows=[]
    for raw in candidate_prices:
        p=float(raw)
        if not isfinite(p) or p<=0: raise ValueError("候选价格必须大于0")
        demand=reference_units*(p/reference_price)**elasticity
        sales=min(demand,float(inventory)) if inventory is not None else demand
        ending=max(0,float(inventory)-sales) if inventory is not None else None
        cm=p*(1-fee_rate)-unit_variable_cost
        rows.append({"price":p,"expected_demand":demand,"expected_sales":sales,
          "expected_ending_inventory":ending,"unit_contribution":cm,
          "contribution_profit_before_fixed":cm*sales,
          "revenue":p*sales,"feasible":cm>=0})
    return {"model":"constant_elasticity_scenario_V1","reference_price":reference_price,
      "reference_units":reference_units,"elasticity":elasticity,"evidence_label":evidence_label,
      "is_empirically_estimated":evidence_label in {"observational_association_only","randomized_experiment"},
      "results":rows,"notice":"销量为给定参考销量与弹性假设下的情景结果；观察性估计不是因果效应，售罄时需求可能被库存截断。"}

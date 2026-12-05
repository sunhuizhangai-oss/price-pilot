"""Descriptive price-elasticity estimates from Li Shuhe's comparable trial-period study.

This consumes the demand_learning summary produced by web/demand.js. It keeps
store/period/SKU groups separate and never pools unlike periods. The result is
an observational trial association, not a randomized causal effect.
"""
from __future__ import annotations
from math import log, isfinite

def estimate_trial_learning_elasticity(study: dict | None) -> dict:
    if not isinstance(study,dict):
        return {"status":"no_trial_learning","groups":[],"message":"商品没有可用的可比试卖学习记录。"}
    groups_out=[]
    for group in study.get("groups") or []:
        valid=[]
        excluded={"too_few_periods":0,"invalid":0,"zero_mean_sales":0}
        for level in group.get("levels") or []:
            try:
                p=float(level.get("price"))
                n=int(level.get("n",0))
                q=float(level.get("meanUnits"))
                if not isfinite(p) or p<=0 or n<2:
                    excluded["too_few_periods" if n<2 else "invalid"]+=1
                    continue
                if not isfinite(q) or q<0:
                    excluded["invalid"]+=1; continue
                if q==0:
                    excluded["zero_mean_sales"]+=1; continue
                valid.append({"price":p,"periods":n,"mean_units":q,
                  "from":level.get("from"),"to":level.get("to")})
            except (TypeError,ValueError):
                excluded["invalid"]+=1
        valid.sort(key=lambda x:x["price"])
        if len(valid)<2:
            groups_out.append({"store":group.get("store"),"period_group":group.get("label"),
              "sku":group.get("sku"),"status":"insufficient_price_levels",
              "n_price_levels":len(valid),"levels":valid,"excluded":excluded,
              "elasticity":None,
              "message":"至少需要两个不同售价，且每个售价至少有两个完整、可比的销售时段。"})
            continue
        xs=[log(x["price"]) for x in valid]
        ys=[log(x["mean_units"]) for x in valid]
        ws=[float(x["periods"]) for x in valid]
        xbar=sum(w*x for w,x in zip(ws,xs))/sum(ws)
        ybar=sum(w*y for w,y in zip(ws,ys))/sum(ws)
        denom=sum(w*(x-xbar)**2 for w,x in zip(ws,xs))
        if denom<=1e-12:
            elasticity=None; status="not_identified"
        else:
            elasticity=sum(w*(x-xbar)*(y-ybar) for w,x,y in zip(ws,xs,ys))/denom
            status="estimated_trial_association"
        groups_out.append({"store":group.get("store"),"period_group":group.get("label"),
          "sku":group.get("sku"),"status":status,"elasticity":elasticity,
          "n_price_levels":len(valid),"total_period_observations":sum(ws),
          "levels":valid,"excluded":excluded,
          "reference_level":max(valid,key=lambda x:(x["periods"],x.get("to") or "")),
          "uncertainty_status":"not_estimated_from_aggregated_export",
          "evidence_label":"observed_trial_period_association",
          "causal_warning":"这是同店同组可比试卖时段的观察性价格—销量关联；若价格安排与日期、客流、促销或天气同时变化，不能解释为纯因果价格弹性。"})
    available=[g for g in groups_out if g.get("elasticity") is not None]
    return {"model":"merchant_trial_period_log_log_V1",
      "status":"estimated" if available else "insufficient_data",
      "groups":groups_out,"n_groups":len(groups_out),"n_estimable_groups":len(available),
      "pooling":"不同门店、试卖时段和SKU组不自动合并；需要先确认可比性。",
      "notice":"只使用李书赫 demand_learning 中已筛选的完整供货、可比销售时段；聚合导出没有足够信息计算可靠标准误或因果区间。零销量价格层单独计数，不能直接取对数。"}

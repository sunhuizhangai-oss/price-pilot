"""Holdout evaluation metrics for comparing PricePilot demand models."""
from __future__ import annotations
from math import isfinite, log

def evaluate_demand_models(rows: list[dict], model_predictions: dict) -> dict:
    """Compare model predictions against the same held-out actual observations.

    Each row needs actual_units. model_predictions maps model name to a list
    aligned with rows; each item may be a number or {prediction, lower, upper}.
    """
    if not isinstance(rows,list) or not rows:
        raise ValueError("请提供留出集实际销量")
    if not isinstance(model_predictions,dict) or not model_predictions:
        raise ValueError("请提供至少一个模型的预测结果")
    actual=[]
    for row in rows:
        try: y=float(row["actual_units"])
        except (KeyError,TypeError,ValueError): raise ValueError("每条留出记录必须有actual_units")
        if not isfinite(y) or y<0: raise ValueError("actual_units必须是非负有限数")
        actual.append(y)
    results={}
    for name,items in model_predictions.items():
        if not isinstance(items,list) or len(items)!=len(actual):
            raise ValueError(f"模型{name}的预测数量必须与留出记录一致")
        preds=[]; lower=[]; upper=[]
        has_interval=True
        for item in items:
            if isinstance(item,dict):
                p=float(item.get("prediction"))
                lo=item.get("lower"); hi=item.get("upper")
                lower.append(float(lo) if lo is not None else None)
                upper.append(float(hi) if hi is not None else None)
                if lo is None or hi is None: has_interval=False
            else:
                p=float(item); lower.append(None); upper.append(None); has_interval=False
            if not isfinite(p) or p<0: raise ValueError(f"模型{name}预测值必须是非负有限数")
            preds.append(p)
        errors=[p-y for p,y in zip(preds,actual)]
        mae=sum(abs(e) for e in errors)/len(errors)
        denom=sum(actual)
        wape=sum(abs(e) for e in errors)/denom if denom>0 else None
        bias=sum(errors)/len(errors)
        row={"n":len(actual),"mae":mae,"wape":wape,"mean_error_bias":bias}
        if has_interval:
            if any(not isfinite(x) for x in lower+upper) or any(lo>hi for lo,hi in zip(lower,upper)):
                raise ValueError(f"模型{name}预测区间不合法")
            row["interval_coverage_95"]=sum(lo<=y<=hi for lo,y,hi in zip(lower,actual,upper))/len(actual)
            row["mean_interval_width"]=sum(hi-lo for lo,hi in zip(lower,upper))/len(actual)
        results[name]=row
    ranking=sorted(results,key=lambda k:(results[k]["wape"] is None,results[k]["wape"] if results[k]["wape"] is not None else results[k]["mae"]))
    return {"evaluation":"same_holdout_demand_forecast_comparison_V1",
      "n_observations":len(actual),"metrics":results,"ranking_by_wape_then_mae":ranking,
      "warning":"仅当所有模型使用相同时间/商品留出集、相同实际销量口径时才可比较。预测误差更低不自动证明因果识别更好或利润更高。"}

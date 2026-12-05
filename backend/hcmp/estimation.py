"""Small-sample segmented MNL maximum-likelihood estimator (HCMP V1.1a)."""
from __future__ import annotations
from math import exp, log
from typing import Sequence


def _softmax(u):
    m=max([0.0]+u)
    w=[exp(max(-745.0,x-m)) for x in u]+[exp(-m)]
    z=sum(w)
    return [x/z for x in w]


def _row(alt, features):
    return [1.0,float(alt["price"])/100.0]+[float((alt.get("attributes") or {}).get(k,0.0)) for k in features]


def _loss_grad(tasks, theta, features, l2):
    loss=0.0
    grad=[0.0]*len(theta)
    for task in tasks:
        alts=task["alternatives"]
        ids=[str(a["product_id"]) for a in alts]+["outside_option"]
        chosen=str(task["chosen_alternative_id"])
        if chosen not in ids: raise ValueError("chosen alternative not in choice set")
        rows=[_row(a,features) for a in alts]
        probs=_softmax([sum(t*x for t,x in zip(theta,r)) for r in rows])
        ci=ids.index(chosen)
        loss-=log(max(probs[ci],1e-300))
        for i,row in enumerate(rows):
            residual=probs[i]-(1.0 if i==ci else 0.0)
            for k,x in enumerate(row): grad[k]+=residual*x
    n=max(1,len(tasks)); loss/=n; grad=[x/n for x in grad]
    for k in range(1,len(theta)):
        loss+=0.5*l2*theta[k]**2; grad[k]+=l2*theta[k]
    return loss,grad


def fit_segmented_mnl(tasks: Sequence[dict], feature_names: Sequence[str],
                      max_iter: int=4000, learning_rate: float=0.03,
                      tolerance: float=1e-7, l2: float=1e-4) -> dict:
    """Fit separate MNL coefficients for observed segment labels.

    Choice sets must vary prices and attributes within each segment. This does
    not discover latent segments and does not establish causal price effects.
    """
    rows=list(tasks)
    if not rows: raise ValueError("choice tasks required")
    if max_iter<=0 or learning_rate<=0 or l2<0: raise ValueError("invalid optimizer settings")
    for t in rows:
        if not t.get("segment_id") or not t.get("alternatives") or not t.get("chosen_alternative_id"):
            raise ValueError("each task needs segment_id, alternatives and chosen_alternative_id")
        if any(float(a.get("price",0))<=0 for a in t["alternatives"]):
            raise ValueError("all alternative prices must be positive")
    features=list(feature_names); results={}
    for sid in sorted({str(t["segment_id"]) for t in rows}):
        group=[t for t in rows if str(t["segment_id"])==sid]
        theta=[0.0]*(2+len(features)); converged=False
        for iteration in range(1,max_iter+1):
            loss,grad=_loss_grad(group,theta,features,l2)
            norm=sum(g*g for g in grad)**0.5
            if norm<tolerance: converged=True; break
            step=learning_rate; accepted=False
            while step>1e-12:
                candidate=[x-step*g for x,g in zip(theta,grad)]
                new_loss,_=_loss_grad(group,candidate,features,l2)
                if new_loss<=loss-1e-4*step*norm*norm:
                    theta=candidate; accepted=True; break
                step*=0.5
            if not accepted:
                converged=norm<1e-5; break
        final_loss,final_grad=_loss_grad(group,theta,features,l2)
        coeff={"intercept":theta[0],"price_per_100_currency_units":theta[1]}
        coeff.update({name:theta[i+2] for i,name in enumerate(features)})
        results[sid]={
            "n_tasks":len(group),"coefficients":coeff,
            "price_sensitivity_lambda":-theta[1]/100.0 if theta[1]<0 else None,
            "price_coefficient_nonnegative_warning":theta[1]>=0,
            "negative_log_likelihood_per_task":final_loss,
            "gradient_norm":sum(g*g for g in final_grad)**0.5,
            "iterations":iteration,"converged":converged,
            "standard_errors":None,"uncertainty_status":"not_estimated_in_V1.1a",
            "evidence_label":"simulated" if all(t.get("is_simulated",False) for t in group) else "observed_or_mixed"
        }
    return {"model":"HCMP_segmented_MNL_MLE_V1.1a","segments":results,
            "feature_names":features,"n_tasks":len(rows),
            "limitations":["Requires observed segment labels; no latent-class discovery.",
            "Price and attributes must vary within segments for identification.",
            "L2 regularization is used; coefficients are not automatically causal.",
            "Standard errors and confidence intervals are not yet implemented.",
            "Simulation estimates are not real consumer preference evidence."]}


def estimate_wtp(fit_result: dict) -> dict:
    result={}
    for sid,row in fit_result.get("segments",{}).items():
        coeff=row["coefficients"]; lam=row.get("price_sensitivity_lambda")
        result[sid]=({"wtp":{k:v/lam for k,v in coeff.items() if k not in {"intercept","price_per_100_currency_units"}},
                      "status":"point_estimate_only_no_confidence_interval"}
                     if lam and lam>0 else {"wtp":None,"status":"price coefficient not negative"})
    return {"model":"HCMP_WTP_ratio_V1.1a","segments":result,
            "warning":"Point estimates only; no standard errors or confidence intervals."}


def generate_randomized_design_tasks(segment_parameters: dict, price_levels: Sequence[float],
                                     attribute_designs: Sequence[dict], tasks_per_segment: int=300,
                                     seed: int=20261206) -> dict:
    """Generate reproducible simulated choice sets with price/attribute variation."""
    import random
    if not price_levels or not attribute_designs or tasks_per_segment<=0:
        raise ValueError("design inputs and positive task count required")
    rng=random.Random(seed); tasks=[]
    for sid,params in segment_parameters.items():
        theta=params["coefficients"]
        for n in range(tasks_per_segment):
            alts=[]
            for j in range(2):
                attrs=dict(attribute_designs[rng.randrange(len(attribute_designs))])
                price=float(price_levels[rng.randrange(len(price_levels))])
                alts.append({"product_id":f"alt_{j+1}","price":price,"attributes":attrs})
            utilities=[theta.get("intercept",0)+theta.get("price",0)*(a["price"]/100.0)+
                       sum(theta.get(k,0)*v for k,v in a["attributes"].items()) for a in alts]
            probs=_softmax(utilities); draw=rng.random(); cumulative=0; chosen="outside_option"
            for alt,p in zip(alts,probs[:-1]):
                cumulative+=p
                if draw<=cumulative: chosen=alt["product_id"]; break
            tasks.append({"task_id":f"{sid}-{n+1:05d}","respondent_anon_id":f"SIM-{sid}-{n+1:05d}",
                          "segment_id":sid,"alternatives":alts,"chosen_alternative_id":chosen,
                          "source_type":"simulation","is_simulated":True,"seed":seed})
    return {"tasks":tasks,"n_tasks":len(tasks),"seed":seed,"is_simulated":True}

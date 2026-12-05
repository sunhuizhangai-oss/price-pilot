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

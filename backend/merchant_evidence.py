"""Validation adapter for normalized merchant evidence imported from the Li Shuhe app."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import json, sqlite3, uuid
from typing import Any

ALLOWED_STATUS={"user_input","ocr_unverified","user_confirmed","external_observation","simulated"}

def _text(v, limit=500):
    return str(v).strip()[:limit] if v is not None else None

def normalize_evidence(payload: dict) -> dict:
    if not isinstance(payload,dict): raise ValueError("导入内容必须是JSON对象")
    product=payload.get("Product") or payload.get("product") or {}
    if not isinstance(product,dict): raise ValueError("Product必须是对象")
    name=_text(product.get("name"),120)
    if not name: raise ValueError("商品名称不能为空")
    simulated=bool(product.get("is_simulated",False))
    attrs=product.get("attributes") or {}
    if isinstance(attrs,str):
        attrs={"raw_description":attrs}
    if not isinstance(attrs,dict): raise ValueError("商品attributes必须是对象或文本")
    clean_attrs=[]
    raw_attrs=payload.get("ProductAttribute") or payload.get("attributes_evidence") or []
    for item in raw_attrs:
        if not isinstance(item,dict): continue
        status=item.get("verification_status","unverified")
        if status not in {"unverified","user_confirmed","source_verified"}: status="unverified"
        clean_attrs.append({"field_name":_text(item.get("field_name"),80),
          "field_value":_text(item.get("field_value"),500),"raw_text":_text(item.get("raw_text"),2000),
          "source_type":_text(item.get("source_type"),40),"source_ref":_text(item.get("source_ref"),1000),
          "confidence":item.get("confidence") if isinstance(item.get("confidence"),(int,float)) and 0<=item["confidence"]<=1 else None,
          "verification_status":status})
    costs=[]
    raw_costs=payload.get("CostRecord",payload.get("cost_records",[])) or []
    # Native Li Shuhe garment export stores unit cost on Product and adopted
    # pricing snapshots under TrialPlan; normalize those without losing source.
    if not raw_costs and product.get("purchase_per_piece_yuan") is not None:
        raw_costs=[{"quantity":product.get("purchase_quantity"),
          "unit_purchase_cost":product.get("purchase_per_piece_yuan"),
          "other_variable_cost_per_unit":product.get("other_variable_cost_per_piece_yuan"),
          "fee_rate_pct":product.get("fee_rate_pct"),
          "currency":payload.get("currency","CNY"),
          "verification_status":"user_confirmed",
          "source_type":"li_shuhe_garment_export"}]
    for row in raw_costs:
        if not isinstance(row,dict): continue
        costs.append({"quantity":row.get("quantity"),"unit_purchase_cost":row.get("unit_purchase_cost"),
          "freight_total":row.get("freight_total"),"other_variable_cost_per_unit":row.get("other_variable_cost_per_unit"),
          "fee_rate_pct":row.get("fee_rate_pct"),"source_type":row.get("source_type","merchant_cost_record"),
          "currency":row.get("currency","CNY"),"purchase_date":row.get("purchase_date"),
          "verification_status":row.get("verification_status","unverified"),
          "is_simulated":bool(row.get("is_simulated",simulated))})
    quotes=[]
    for row in payload.get("MarketQuote",payload.get("market_quotes",[])) or []:
        if not isinstance(row,dict): continue
        match=row.get("match_type","unverified")
        if match not in {"exact","similar","unverified","incomparable"}: match="unverified"
        quotes.append({"source_name":_text(row.get("source_name") or row.get("source"),120),
          "source_url":_text(row.get("source_url") or row.get("url"),1000),
          "title":_text(row.get("title") or row.get("excerpt") or row.get("source"),300),
          "excerpt":_text(row.get("excerpt"),2000),
          "listed_price":row.get("listed_price",row.get("listing_price_yuan")),
          "promotion_price":row.get("promotion_price",row.get("member_price_yuan")),
          "shipping_fee":row.get("shipping_fee",row.get("shipping_yuan")),
          "currency":row.get("currency",payload.get("currency","CNY")),
          "specification":row.get("specification") or {},"match_type":match,
          "match_reason":_text(row.get("match_reason") or row.get("differences_or_evidence"),1000),
          "observed_at":row.get("observed_at"),
          "price_type":row.get("price_type") or "listed",
          "conditions":_text(row.get("conditions"),500),
          "exclusion_reason":_text(row.get("exclusion_reason"),500),
          "reviewed_at":row.get("reviewed_at"),
          "used_in_reference":bool(row.get("used_in_reference",False)),
          "selected_price_evidence":bool(row.get("selected_price_evidence",False)),
          "is_simulated":bool(row.get("is_simulated",simulated))})
    sales=[]
    for row in payload.get("SalesObservation",payload.get("sales_observations",[])) or []:
        if not isinstance(row,dict): continue
        sales.append({"product_id":_text(row.get("product_id"),100),
          "business_date":row.get("business_date") or row.get("date"),
          "store_id":_text(row.get("store_id") or row.get("store"),100),
          "actual_price":row.get("actual_unit_price_yuan",row.get("actual_price")),
          "units_sold":row.get("units_sold",row.get("units")),
          "net_revenue":row.get("net_revenue_yuan"),
          "discount_total":row.get("discount_total_yuan"),
          "refund_total":row.get("refund_total_yuan"),
          "variable_cost_total":row.get("variable_cost_total_yuan"),
          "exposure":row.get("exposure",1),
          "promotion_flag":bool(row.get("promotion_flag",False)),
          "stockout":bool(row.get("stockout",False)),
          "is_simulated":bool(row.get("is_simulated",False)),
          "trial_period":row.get("trial_period") or row.get("trial_period"),
          "source":_text(row.get("source"),100)})
    trial_plan=payload.get("TrialPlan") or payload.get("trial_plan") or {}
    reference_trial=trial_plan.get("reference") or {}
    adopted_history=trial_plan.get("adopted_history") or []
    latest_adopted_learning=next((row.get("demand_learning") for row in reversed(adopted_history)
      if isinstance(row,dict) and isinstance(row.get("demand_learning"),dict)),None)
    demand_learning=(payload.get("demand_learning") or reference_trial.get("demand_learning")
      or latest_adopted_learning)
    exact_prices=[float(q["listed_price"])+float(q["shipping_fee"]) for q in quotes
      if q.get("match_type")=="exact" and q.get("listed_price") is not None
      and q.get("shipping_fee") is not None and q.get("currency")=="CNY"
      and q.get("price_type")=="public" and not q.get("exclusion_reason")
      and not q.get("is_simulated")]
    exact_market_reference=sorted(exact_prices)[(len(exact_prices)-1)//2] if exact_prices else None
    return {"product":{"product_id":_text(product.get("product_id") or product.get("id"),100),
      "name":name,"category":_text(product.get("category"),80),"brand":_text(product.get("brand"),100),
      "style_code":_text(product.get("style_code") or product.get("store_sku") or product.get("sku"),100),
      "store_sku":_text(product.get("store_sku"),100),
      "intake":_text(product.get("intake"),2000),
      "stated_unit_variable_cost":product.get("stated_unit_variable_cost_yuan"),
      "fee_rate_pct":product.get("fee_rate_pct"),
      "supplier":_text(product.get("supplier"),120),
      "specifications":product.get("specifications"),"attributes":attrs,
      "identity_source":product.get("identity_source"),"photo_sources":product.get("photo_sources") or [],
      "is_simulated":simulated,"data_source":_text(product.get("data_source"),60)},
      "attribute_evidence":clean_attrs,"cost_records":costs,"market_quotes":quotes,
      "sales_observations":sales,
      "trial_plan":trial_plan,
      "market_reference":payload.get("market_reference"),
      "demand_learning":demand_learning,
      "trial_demand_learning_history":[row.get("demand_learning") for row in adopted_history
        if isinstance(row,dict) and isinstance(row.get("demand_learning"),dict)],
      "competition_scenario":payload.get("competition_scenario") or payload.get("competitionScenario"),
      "imported_at":datetime.now(timezone.utc).isoformat(),
      "exact_market_reference":exact_market_reference,
      "notice":"OCR字段未经用户确认前不得作为已核验事实；市场挂牌价不等于成交价；同款与相似款分开使用。"}

def save_evidence(normalized: dict, db_path=None) -> dict:
    path=Path(db_path or (Path(__file__).resolve().parent.parent/"private"/"merchant_evidence.sqlite3"))
    path.parent.mkdir(parents=True,exist_ok=True)
    import_id=uuid.uuid4().hex
    with sqlite3.connect(path) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS evidence_imports(
          import_id TEXT PRIMARY KEY, product_id TEXT, product_name TEXT NOT NULL,
          evidence_json TEXT NOT NULL, imported_at TEXT NOT NULL)""")
        c.execute("INSERT INTO evidence_imports VALUES(?,?,?,?,?)",
          (import_id,normalized["product"].get("product_id"),normalized["product"]["name"],
           json.dumps(normalized,ensure_ascii=False),normalized["imported_at"]))
    return {"import_id":import_id,"product":normalized["product"],
      "attribute_evidence_count":len(normalized["attribute_evidence"]),
      "cost_record_count":len(normalized["cost_records"]),
      "market_quote_count":len(normalized["market_quotes"]),
      "exact_market_reference":normalized.get("exact_market_reference"),
      "notice":normalized["notice"]}


def load_evidence(import_id: str, db_path=None) -> dict:
    path=Path(db_path or (Path(__file__).resolve().parent.parent/"private"/"merchant_evidence.sqlite3"))
    if not path.exists(): raise ValueError("尚无导入的商品数据")
    with sqlite3.connect(path) as conn:
        row=conn.execute("SELECT evidence_json FROM evidence_imports WHERE import_id=?",(str(import_id),)).fetchone()
    if not row: raise ValueError("找不到该商品导入记录")
    return json.loads(row[0])

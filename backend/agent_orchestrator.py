"""PricePilot Agent MVP: deterministic conversation state + pricing tools.

No external framework required. LLM can be added later as an extraction/planning adapter.
"""
from __future__ import annotations
import json, re, sqlite3, uuid
from pathlib import Path
from datetime import datetime, timezone
from backend.price_scenarios import simulate_price_scenarios
from backend.pricing_risks import assess_pricing_risks

DB_PATH = Path(__file__).resolve().parent.parent / "private" / "agent_sessions.sqlite3"

def _now():
    return datetime.now(timezone.utc).isoformat()

def _extract(text: str, state: dict) -> dict:
    data = dict(state.get("product", {}))
    text_clean=text.strip()
    data.setdefault("unknown_fields", [])
    # Clean legacy parser artifacts that may have been stored as literal unknown labels.
    if data.get("brand") in {"未知","暂时未知","没有品牌","不详"}:
        data.pop("brand", None)
        if "brand" not in data["unknown_fields"]: data["unknown_fields"].append("brand")
    if data.get("style_code") in {"未知","暂时未知","厂家款号暂时未知","不详"}:
        data.pop("style_code", None)
        if "style_code" not in data["unknown_fields"]: data["unknown_fields"].append("style_code")
    # Explicitly unknown brand/style should remain null, not be captured as literal values.
    brand_unknown = bool(re.search(r"(?:没有品牌|无品牌|品牌(?:暂时)?未知|品牌不详)", text_clean))
    style_unknown = bool(re.search(r"(?:厂家款号|款号|货号|SKU)(?:暂时)?未知|没有(?:厂家)?款号", text_clean, re.I))
    if brand_unknown:
        data.pop("brand", None)
        if "brand" not in data["unknown_fields"]: data["unknown_fields"].append("brand")
    if style_unknown:
        data.pop("style_code", None)
        if "style_code" not in data["unknown_fields"]: data["unknown_fields"].append("style_code")

    # Parse positive unit-cost statements such as “每件还有20元包装和运输费用”.
    other_cost_patterns = [
        r"每件(?:还有|另有|增加|包含)?\s*(\d+(?:\.\d+)?)\s*元\s*(?:的)?(?:包装|运输|运费|物流|其他变动成本)",
        r"(?:其他变动成本|其他成本|包装费|运费|单件其他成本)\s*(?:每件|单件)?\s*(?:是|为|约|[:：])?\s*(\d+(?:\.\d+)?)\s*元?",
    ]
    if any(term in text_clean for term in ["没有其他成本","没有其他变动成本","无其他成本","没有运费和包装","暂时没有其他成本"]):
        data["other_variable_cost"] = 0.0
        data.setdefault("_sources", {})["other_variable_cost"] = "user_confirmed_zero"
    else:
        for pattern in other_cost_patterns:
            m = re.search(pattern, text_clean)
            if m:
                data["other_variable_cost"] = float(m.group(1))
                data.setdefault("_sources", {})["other_variable_cost"] = "user_input"
                break

    patterns = {
        "unit_cost": r"(?:拿货价|进货价|进价|成本价|成本)\s*(?:是|为|约|[:：])?\s*(\d+(?:\.\d+)?)\s*元?",
        "quantity": r"(?:进了|进货|数量|件数|库存)\s*(\d+)\s*(?:件|套|个)?",
        "reference_price": r"(?:当前售价|参考售价|现在卖|售价)\s*(?:是|为|约|[:：])?\s*(\d+(?:\.\d+)?)\s*元?",
    }
    for key, pattern in patterns.items():
        m = re.search(pattern, text)
        if m:
            data[key] = float(m.group(1)) if key != "quantity" else int(m.group(1))
            data.setdefault("_sources", {})[key] = "user_input"
    if not brand_unknown:
        brand = re.search(r"(?:品牌|牌子)\s*(?:是|为|叫|[:：])?\s*([\w\u4e00-\u9fff-]{2,30})", text)
        if brand and brand.group(1) not in {"未知","不详","没有"}:
            data["brand"] = brand.group(1)
            data.setdefault("_sources", {})["brand"] = "user_input"
            data["unknown_fields"] = [x for x in data["unknown_fields"] if x != "brand"]
    if not style_unknown:
        style = re.search(r"(?:款号|货号|SKU)\s*(?:是|为|叫|[:：])?\s*([\w-]{2,40})", text, re.I)
        if style and style.group(1) not in {"未知","不详"}:
            data["style_code"] = style.group(1)
            data.setdefault("_sources", {})["style_code"] = "user_input"
            data["unknown_fields"] = [x for x in data["unknown_fields"] if x != "style_code"]
    clothing_terms=["羽绒服","夹克","卫衣","T恤","衬衫","裤子","裙子","外套","大衣"]
    if any(term in text for term in clothing_terms):
        data["name"]=next(term for term in clothing_terms if term in text)
        data["category"]="服装"
        data.setdefault("_sources", {})["name"]="user_input"
    if not data.get("name") and text.strip():
        # retain natural-language product description; do not infer missing specs
        data["description"] = text[:500]
    return data

def _missing(product: dict) -> list[str]:
    questions=[]
    if not product.get("name"): questions.append("这件商品具体是什么品类或名称？")
    if product.get("unit_cost") is None: questions.append("每件进货价是多少？")
    if not product.get("quantity"): questions.append("这次进货多少件？")
    unknown=set(product.get("unknown_fields", []))
    if not product.get("brand") and not product.get("style_code") and not {"brand","style_code"}.issubset(unknown):
        questions.append("有品牌或厂家款号吗？没有也可以回答暂时未知。")
    if product.get("other_variable_cost") is None and "other_variable_cost" not in unknown:
        questions.append("每件还有运费、包装等其他变动成本吗？没有可填0。")
    return questions[:3]

def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn=sqlite3.connect(DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS sessions(
      session_id TEXT PRIMARY KEY, state_json TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
    return conn

def load_session(session_id: str) -> dict:
    with _connect() as c:
        row=c.execute("SELECT state_json FROM sessions WHERE session_id=?",(session_id,)).fetchone()
    if row: return json.loads(row[0])
    return {"product":{},"history":[],"status":"intake"}

def save_session(session_id: str, state: dict):
    now=_now()
    with _connect() as c:
        c.execute("INSERT INTO sessions VALUES(?,?,?,?) ON CONFLICT(session_id) DO UPDATE SET state_json=excluded.state_json,updated_at=excluded.updated_at",
                  (session_id,json.dumps(state,ensure_ascii=False),now,now))

def _report(product: dict, payload: dict) -> dict:
    costs={
      "product_name":product.get("name","服装商品"),
      "unit_cost":product["unit_cost"],
      "other_variable_cost":product.get("other_variable_cost",0),
      "fee_rate_pct":product.get("fee_rate_pct",0),
      "fixed_period_cost":product.get("fixed_period_cost",0),
      "reference_price":product.get("reference_price",599),
      "candidate_prices":product.get("candidate_prices",[499,599,699,799]),
      "inventory_units":product.get("quantity"),
      "scenarios":payload.get("scenarios") or [
        {"name":"保守","reference_units":max(1,product.get("quantity",10)*0.5),"elasticity":-1.6,"evidence_label":"simulated"},
        {"name":"中性","reference_units":max(1,product.get("quantity",10)),"elasticity":-1.2,"evidence_label":"simulated"},
        {"name":"乐观","reference_units":max(1,product.get("quantity",10)*1.3),"elasticity":-0.8,"evidence_label":"simulated"},
      ]
    }
    sim=simulate_price_scenarios(costs)
    risks=assess_pricing_risks(payload.get("risk_inputs",{}))
    feasible=[x for x in sim["candidate_results"] if x.get("feasible")]
    if not feasible: recommendation=None
    else:
        base=[s for s in feasible for s in s["scenarios"] if s["name"]=="中性"]
        recommendation=max(base,key=lambda x:x["contribution_profit"])["name"] if False else None
        # Rank candidate prices by neutral scenario contribution profit.
        recommendation=max(feasible,key=lambda x:next(s["contribution_profit"] for s in x["scenarios"] if s["name"]=="中性"))["price"]
    return {"product":product,"simulation":sim,"risks":risks,
            "recommendation":{"price":recommendation,"basis":"在给定的候选价格和中性需求假设下，比较期间贡献利润；不是市场已验证最优价。"},
            "evidence_notice":"本次需求情景参数为系统演示假设（simulated），不是历史数据估计或真实销量预测。",
            "human_approval_required":True}

def handle_message(session_id: str | None, message: str, action: str="message", extra: dict | None=None) -> dict:
    sid=session_id or str(uuid.uuid4())
    state=load_session(sid)
    text=(message or "").strip()
    if action=="reset":
        state={"product":{},"history":[],"status":"intake"}
        save_session(sid,state)
        return {"session_id":sid,"reply":"已开启新的商品定价会话。请告诉我商品名称、进货价和数量。","state":state}
    if text:
        state["product"]=_extract(text,state)
        state.setdefault("history",[]).append({"role":"user","text":text,"at":_now()})
    product=state.get("product",{})
    missing=_missing(product)
    if missing:
        reply="我已经整理出目前明确的信息：\n"+json.dumps({k:v for k,v in product.items() if not k.startswith("_")},ensure_ascii=False,indent=2)+"\n\n还需要确认：\n"+"\n".join(f"{i+1}. {q}" for i,q in enumerate(missing))+"\n\n你可以一次回答，也可以回复‘暂时未知’跳过。"
        state["status"]="intake"
        state.setdefault("history",[]).append({"role":"assistant","text":reply,"at":_now()})
        save_session(sid,state)
        return {"session_id":sid,"reply":reply,"state":state,"ready":False}
    if action=="analyze" or (product.get("unit_cost") is not None and product.get("quantity") and product.get("name")):
        result=_report(product,extra or {})
        state["status"]="analysis_ready"
        state["last_report"]=result
        reply="商品信息已收集完成。我已调用确定性定价引擎完成价格情景模拟和风险筛查。\n\n候选价格中的中性情景贡献利润最高者：{}元。\n\n注意：需求参数是模拟假设，不是已验证预测。下面附完整报告。".format(result["recommendation"]["price"] if result["recommendation"]["price"] is not None else "暂无可行方案")
        state.setdefault("history",[]).append({"role":"assistant","text":reply,"at":_now()})
        save_session(sid,state)
        return {"session_id":sid,"reply":reply,"state":state,"ready":True,"report":result}
    save_session(sid,state)
    return {"session_id":sid,"reply":"请继续补充商品信息。","state":state,"ready":False}

"""PricePilot V0.2 clothing decision assistant.

Run from repository root: python -m backend.clothing_app
Optional LLM + web research: OPENAI_API_KEY and PRICEPILOT_MODEL.
"""
from __future__ import annotations
import json, os, re
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from backend.clothing_decision import analyze_price_ladder, analyze_quotes, validate_product
from backend.pricing_risks import assess_pricing_risks
from backend.price_scenarios import simulate_price_scenarios

ROOT=Path(__file__).resolve().parent.parent
HTML=ROOT/"frontend"/"clothing.html"
MODEL=os.getenv("PRICEPILOT_MODEL","gpt-4.1-mini")


def _llm_response(prompt: str, use_search: bool=False):
    key=os.getenv("OPENAI_API_KEY")
    if not key: return None
    body={"model":MODEL,"instructions":"你是PricePilot服装零售定价研究助手。严格区分已核验事实、用户输入、网络搜索线索和假设。不得编造商品属性、价格、销量、市场份额或质量等级。对无法确认的字段明确标记待核验。只用中文回答。","input":prompt,"store":False}
    if use_search:
        body["tools"]=[{"type":"web_search"}]
        body["tool_choice"]="auto"
    req=Request("https://api.openai.com/v1/responses",data=json.dumps(body,ensure_ascii=False).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    try:
        with urlopen(req,timeout=45) as res: data=json.loads(res.read().decode())
        parts=[]; citations=[]
        for block in data.get("output",[]):
            for item in block.get("content",[]):
                if item.get("type")=="output_text":
                    parts.append(item.get("text",""))
                    for ann in item.get("annotations",[]):
                        if ann.get("type")=="url_citation":
                            citations.append({"title":ann.get("title","来源"),"url":ann.get("url","")})
        return {"text":"\n".join(parts).strip(),"citations":citations,"model":MODEL}
    except (HTTPError,URLError,TimeoutError,ValueError) as exc:
        return {"error":str(exc),"text":"","citations":[]}


def intake(payload):
    text=str(payload.get("message","")).strip()
    if not text: raise ValueError("请先描述你进的商品和拿货价格")
    llm=_llm_response("请从以下服装店老板的自然语言中提取已明确的信息，并用简洁中文列出还需要追问的关键字段。不要猜测。\n输入："+text)
    # Local deterministic fallback extracts a simple amount if no model is configured.
    cost_match=re.search(r"(?:拿货价|进货价|成本|拿货|进价)\s*(?:是|为|约|[:：])?\s*(\d+(?:\.\d+)?)\s*元?",text)
    qty_match=re.search(r"(?:进了|数量|件数|库存)\s*(\d+)\s*(?:件|套)?",text)
    data={"message":text,"extracted":{"unit_cost":float(cost_match.group(1)) if cost_match else None,
           "quantity":int(qty_match.group(1)) if qty_match else None},
          "missing_questions":["品牌和款号是什么？","面料成分、克重及关键工艺是什么？","除进货价外，每件还有哪些运输、包装或平台费用？","是否有当前线上同款或相似款报价？","你希望偏向利润、销量还是品质定位？"],
          "ai_used":False}
    if llm and llm.get("text"):
        data["ai_used"]=True; data["ai_summary"]=llm["text"]; data["model"]=llm["model"]
    return data


def market_research(payload):
    product=validate_product(payload.get("product") or {})
    attrs=product["attributes"]
    query=(f"请研究中国大陆服装零售市场中以下商品的公开可核验同款与相似款信息。商品：{product['name']}；品牌：{product['brand'] or '未知'}；款号：{product['style_code'] or '未知'}；属性：{json.dumps(attrs,ensure_ascii=False)}。"
           "优先品牌官网、官方旗舰店和可识别的零售商品页。输出表格：平台/商家、商品标题、可核验款号、材质/关键规格、标价、优惠条件、链接。严格区分同款和相似款；没有证据就写无法确认。不要猜价格，不要把搜索摘要当作实时成交价。")
    result=_llm_response(query,use_search=True)
    if not result: return {"available":False,"message":"尚未配置模型 API，自动联网搜索不可用。请先手动粘贴报价来源，或配置 OPENAI_API_KEY 后再使用联网研究。","product":product}
    return {"available":bool(result.get("text")),"product":product,**result,
            "notice":"网络搜索结果是待核验的公开信息，不等于实际成交价。请人工确认商品规格、价格条件和采集时间后再录入报价。"}


class Handler(BaseHTTPRequestHandler):
    def send_json(self,status,obj):
        raw=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(raw))); self.send_header("Cache-Control","no-store")
        self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/favicon.ico":
            self.send_response(204); self.end_headers(); return
        if path=="/api/health":
            return self.send_json(200,{"ok":True,"version":"0.3","llm_enabled":bool(os.getenv("OPENAI_API_KEY")),"market_search_enabled":bool(os.getenv("OPENAI_API_KEY"))})
        if path in ("/","/index.html"): path="/clothing.html"
        if path=="/clothing.html":
            try: raw=HTML.read_bytes()
            except FileNotFoundError: return self.send_json(500,{"error":"frontend/clothing.html not found"})
            self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw); return
        return self.send_json(404,{"error":"Not found"})
    def do_POST(self):
        routes={"/api/intake":intake,"/api/market-research":market_research,"/api/price-ladder":lambda p:analyze_price_ladder(
            p.get("product") or {},p.get("tiers") or [],p.get("survey") or [],
            p.get("fee_rate_pct",0),p.get("fixed_cost_period",0),p.get("target_exposure"),p.get("objective","balanced")),
            "/api/quote-analysis":lambda p:analyze_quotes(p.get("quotes") or [],p.get("currency","CNY")),\n            "/api/risk-assessment":assess_pricing_risks,\n            "/api/price-scenarios":simulate_price_scenarios}
        fn=routes.get(self.path)
        if not fn:return self.send_json(404,{"error":"Not found"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size<=0 or size>128*1024: raise ValueError("请求为空或超过128KB")
            payload=json.loads(self.rfile.read(size))
            return self.send_json(200,fn(payload))
        except Exception as exc:return self.send_json(400,{"error":str(exc)})
    def log_message(self,fmt,*args): print("[PricePilot V0.3]",fmt%args)


def main():
    host=os.getenv("PRICEPILOT_HOST","127.0.0.1"); port=int(os.getenv("PRICEPILOT_V02_PORT","8766"))
    server=ThreadingHTTPServer((host,port),Handler)
    print(f"PricePilot V0.3 clothing decision assistant running at http://{host}:{port}")
    print("LLM and web research:", "enabled" if os.getenv("OPENAI_API_KEY") else "disabled (manual market quotes supported)")
    server.serve_forever()

if __name__=="__main__": main()

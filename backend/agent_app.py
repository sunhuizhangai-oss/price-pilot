"""Minimal PricePilot V0.1 web agent.

Run: python -m backend.app
Optional LLM: set OPENAI_API_KEY and PRICEPILOT_MODEL (default gpt-4.1-mini).
Without a key, deterministic pricing still works and explanation uses templates.
"""
from __future__ import annotations
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from backend.pricing_engine import (
    CostStructure, DemandScenario, PriceConstraints, optimize_prices,
    unit_economics, derive_price_floor, break_even_units,
)

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "frontend" / "index.html"
MODEL = os.getenv("PRICEPILOT_MODEL", "gpt-4.1-mini")


def _num(data, key, default=None, minimum=None, maximum=None):
    value = data.get(key, default)
    if value is None or value == "":
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{key} 必须是数字")
    if minimum is not None and value < minimum:
        raise ValueError(f"{key} 不能小于 {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{key} 不能大于 {maximum}")
    return value


def analyze(payload: dict) -> dict:
    name = str(payload.get("product_name", "")).strip()
    if not name or len(name) > 120:
        raise ValueError("请填写商品名称（1—120字）")

    cogs = _num(payload, "unit_cogs", minimum=0)
    if cogs is None:
        raise ValueError("必须提供单位进货/商品成本")
    other = _num(payload, "other_variable_cost", 0, 0)
    fee = _num(payload, "fee_rate", 0, 0, 0.99)
    fixed = _num(payload, "fixed_period_cost", 0, 0)
    inventory = _num(payload, "inventory", None, 0, 1000000)
    current = _num(payload, "current_price", None, 0.01)
    min_contribution = _num(payload, "min_unit_contribution", 0, 0)
    user_min = _num(payload, "user_min_price", None, 0.01)
    max_price = _num(payload, "max_price", None, 0.01)
    max_change_pct = _num(payload, "max_change_pct", None, 0, 99)

    reference_price = _num(payload, "reference_price", None, 0.01)
    reference_units = _num(payload, "reference_units", None, 0)
    elasticity = _num(payload, "elasticity", None, -10, 0)
    if reference_price is None or reference_units is None or elasticity is None:
        raise ValueError("请提供需求情景：参考价格、参考销量、价格弹性。没有历史数据时，可使用明确标注的假设值。")

    candidates_raw = str(payload.get("candidate_prices", "")).replace("，", ",")
    try:
        candidates = sorted({round(float(x.strip()), 2) for x in candidates_raw.split(",") if x.strip()})
    except ValueError:
        raise ValueError("候选售价请用逗号分隔数字，例如 599,699,799")
    if len(candidates) < 2 or len(candidates) > 30:
        raise ValueError("请提供2—30个候选售价")
    if any(x <= 0 for x in candidates):
        raise ValueError("候选售价必须大于0")

    costs = CostStructure(
        unit_cogs=cogs,
        other_variable_cost_per_unit=other,
        percentage_fee_rate=fee / 100,
        fixed_period_cost=fixed,
    )
    constraints = PriceConstraints(
        user_min_price=user_min,
        max_price=max_price,
        current_price=current,
        min_unit_contribution=min_contribution,
        max_change_pct=(max_change_pct / 100) if max_change_pct is not None and current is not None else None,
    )
    # The elasticity is a user-supplied scenario, never silently inferred.
    scenario = DemandScenario(
        name="base",
        reference_price=reference_price,
        reference_units=reference_units,
        elasticity=elasticity,
        evidence_label=str(payload.get("demand_evidence", "user_assumption")),
        notes=str(payload.get("demand_notes", ""))[:500],
    )
    business_goal = str(payload.get("business_goal", "利润优先"))
    objective = "units_sold" if business_goal in ("市场进入/新品试销", "库存周转") else "contribution_profit"
    result = optimize_prices(
        costs=costs,
        scenarios=[scenario],
        price_candidates=candidates,
        constraints=constraints,
        selection_rule="base_case",
        objective=objective,
        inventory_units=int(inventory) if inventory is not None else None,
    )
    rows = []
    for row in result["candidate_results"]:
        detail = row["scenario_results"][0]
        rows.append({
            "price": row["price"],
            "expected_demand": detail["expected_demand"],
            "expected_sales": detail["expected_sales"],
            "expected_unsold": detail["expected_unsold"],
            "stockout_probability": detail["stockout_probability"],
            "revenue": detail["gross_revenue"],
            "unit_contribution": detail["unit_contribution"],
            "contribution_profit": detail["expected_contribution_profit"],
            "gross_margin_pct": detail["gross_margin_pct"],
            "contribution_margin_pct": detail["contribution_margin_pct"],
        })
    best_price = result["recommended_price_under_assumptions"]
    best = next(x for x in rows if x["price"] == best_price)
    floor = derive_price_floor(costs, constraints)
    output = {
        "product_name": name,
        "recommended_price": best_price,
        "recommendation_type": "基于所提供需求假设的候选方案最优值",
        "price_floor": floor,
        "break_even_units_at_recommended_price": break_even_units(best_price, costs),
        "objective": ("预计销量最大化（受价格底线约束，候选价格集合内）" if objective == "units_sold" else "期间贡献利润最大化（候选价格集合内）"),
        "selection_rule": "base_case",
        "evidence": {
            "cost": "user_input",
            "demand": scenario.evidence_label,
            "market": "not_verified_by_v0.1",
        },
        "assumptions": [
            f"参考价格 {reference_price:.2f} 元、参考销量 {reference_units:g} 件、价格弹性 {elasticity:g} 均为用户提供的情景参数。",
            "销量由恒定价格弹性模型估计；若参数为假设值，结果仅为情景测算，不是真实预测。",
            "未提供固定成本时，期间贡献利润不代表净利润。",
            "经营目标映射：" + business_goal + "；" + ("本次以预计销量为优化目标，但仍受价格底线约束。" if objective == "units_sold" else "本次以期间贡献利润为优化目标。"),
            "未接入实时竞品及宏观数据；相关分析只能基于用户填写的信息。",
            "推荐价只是在本次输入的候选价格中，按当前情景贡献利润最高的价格，不代表全局最优市场价格。",
        ],
        "market_context": {
            "competitor_notes": str(payload.get("competitor_notes", ""))[:1000],
            "macro_notes": str(payload.get("macro_notes", ""))[:1000],
            "business_goal": str(payload.get("business_goal", "利润优先")),
        },
        "candidates": rows,
        "human_approval_required": True,
        "auto_execute": False,
    }
    output["explanation"] = explain(output)
    return output


def explain(result: dict) -> str:
    rows = result["candidates"]
    best = result["recommended_price"]
    selected = next(r for r in rows if r["price"] == best)
    lines = [
        f"对商品「{result['product_name']}」，在本次提供的候选价格中，模型选择 {best:.2f} 元。",
        f"该方案预计销量 {selected['expected_sales']:.1f} 件，销售额 {selected['revenue']:.2f} 元，期间贡献利润 {selected['contribution_profit']:.2f} 元。",
        f"成本约束下的价格底线为 {result['price_floor']:.2f} 元。",
        "请注意：需求销量依赖你提供的参考销量和价格弹性。若这些参数是估计或假设，结果只能用于情景比较。",
        "市场竞争和宏观环境备注已记录，但 V0.1 不会把未核验的市场信息伪装成实时数据。",
        "建议先小规模试销，记录实际成交价、销量、折扣、库存、客流和促销，再更新需求参数。",
    ]
    return "\n".join(lines)


def llm_explain(result: dict) -> str | None:
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return None
    prompt = (
        "你是PricePilot定价决策助手。只根据给定JSON解释，不得更改任何数字、推断缺失数据或把假设说成事实。"
        "用中文输出：推荐结论、关键依据、方案权衡、数据限制、下一步验证。明确说明候选集合内最优不等于全局最优。"
        "不得提供未经数据支持的市场/宏观判断。\n\n数据："
        + json.dumps(result, ensure_ascii=False)
    )
    body = json.dumps({
        "model": MODEL,
        "instructions": "你负责解释确定性计算结果。不得重新计算或修改结果数值。缺少证据时明确说不知道。",
        "input": prompt,
        "store": False,
    }).encode()
    req = Request("https://api.openai.com/v1/responses", data=body, headers={
        "Authorization": "Bearer " + key,
        "Content-Type": "application/json",
    })
    try:
        with urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode())
        text = "".join(
            item.get("text", "")
            for block in data.get("output", [])
            for item in block.get("content", [])
            if item.get("type") == "output_text"
        )
        return text.strip() or None
    except (HTTPError, URLError, TimeoutError, ValueError):
        return None


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type="application/json; charset=utf-8"):
        raw = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/api/health":
            return self._send(200, json.dumps({"ok": True, "llm_enabled": bool(os.getenv("OPENAI_API_KEY"))}))
        if self.path in ("/", "/index.html"):
            return self._send(200, HTML.read_bytes(), "text/html; charset=utf-8")
        return self._send(404, json.dumps({"error": "Not found"}))

    def do_POST(self):
        if self.path != "/api/analyze":
            return self._send(404, json.dumps({"error": "Not found"}))
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self._send(415, json.dumps({"error": "Content-Type must be application/json"}))
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > 64 * 1024:
                raise ValueError("请求为空或超过64KB")
            payload = json.loads(self.rfile.read(size))
            result = analyze(payload)
            ai_text = llm_explain(result)
            if ai_text:
                result["explanation"] = ai_text
                result["llm_used"] = MODEL
            else:
                result["llm_used"] = None
            return self._send(200, json.dumps(result, ensure_ascii=False))
        except Exception as exc:
            return self._send(400, json.dumps({"error": str(exc)}, ensure_ascii=False))

    def log_message(self, fmt, *args):
        print("[PricePilot]", fmt % args)


def main():
    host = os.getenv("PRICEPILOT_HOST", "127.0.0.1")
    port = int(os.getenv("PRICEPILOT_PORT", "8765"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"PricePilot V0.1 running at http://{host}:{port}")
    print("LLM explanation:", "enabled" if os.getenv("OPENAI_API_KEY") else "rule-based fallback")
    server.serve_forever()


if __name__ == "__main__":
    main()

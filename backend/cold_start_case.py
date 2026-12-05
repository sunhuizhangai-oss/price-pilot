"""Cold-start demo inputs and a thin call into the pricing engine.

The simulated case is the same one used by examples/cold_start_demo.py.
This module does not recompute demand, revenue, or profit. It checks that
required inputs are present, calls optimize_prices, and copies the engine
fields into a shape the demo page can show.
"""
from __future__ import annotations

from math import isfinite

from backend.pricing_engine import (
    CostStructure, DemandScenario, break_even_units, optimize_prices,
)

CASE_ID = "cold_start_demo"
ENGINE_NAME = "backend.pricing_engine.engine.optimize_prices"
BASE_SCENARIO = "base"

SOURCE_LABELS = {
    "simulation": "模拟假设",
    "user_input": "用户输入",
    "user_assumption": "用户假设",
    "imported_sales": "导入销售",
    "public_market": "公开市场",
    "survey": "调查",
    "comparable_product": "可比商品",
    "model_estimate": "模型估计",
    "experiment": "价格实验",
    "historical_data": "历史数据",
}
ALLOWED_SOURCES = set(SOURCE_LABELS)

SCENARIO_LABELS = {
    "conservative": "保守",
    "base": "中性",
    "optimistic": "乐观",
}
SELECTION_LABELS = {
    "base_case": "中性情景",
    "maximin": "最差情景（保护利润）",
    "expected_value": "概率加权",
}
OBJECTIVE_LABELS = {
    "contribution_profit": "贡献利润",
    "revenue": "销售额",
    "units_sold": "预计销量",
}

COST_FIELDS = (
    ("unit_cogs", "请填写单位商品成本（元）。没有这个数字，定价引擎不能计算贡献利润。"),
    ("other_variable_cost_per_unit", "请填写其他单位变动成本（元）。如果没有，请填 0，不要留空。"),
    ("fee_rate_pct", "请填写平台或支付费率（%）。如果没有，请填 0，不要留空。"),
    ("fixed_period_cost", "请填写本周期固定成本（元）。如果没有，请填 0，不要留空。填 0 时，预计利润不是完整净利润。"),
    ("unsold_unit_loss", "请填写每件未售库存的损失（元）。可以留到以后卖的库存请填 0，不要留空。"),
)


def simulated_case() -> dict:
    """Return the canonical simulated inputs. No prices are calculated here."""
    return {
        "case_id": CASE_ID,
        "product_name": "冷启动模拟新品",
        "observed_facts": False,
        "note": "与 examples/cold_start_demo.py 使用同一组模拟假设，不是真实门店的成本或销量。",
        "costs": {
            "unit_cogs": 6.0,
            "other_variable_cost_per_unit": 1.0,
            "fee_rate_pct": 5.0,
            "fixed_period_cost": 80.0,
            "unsold_unit_loss": 0.0,
        },
        "scenarios": [
            {
                "name": "conservative",
                "label": "保守",
                "reference_price": 24.0,
                "reference_units": 35.0,
                "elasticity": -1.6,
                "evidence_label": "simulation",
                "notes": "冷启动模拟假设，不是观察到的需求。",
            },
            {
                "name": "base",
                "label": "中性",
                "reference_price": 24.0,
                "reference_units": 45.0,
                "elasticity": -1.2,
                "evidence_label": "simulation",
                "notes": "冷启动模拟假设，不是观察到的需求。",
            },
            {
                "name": "optimistic",
                "label": "乐观",
                "reference_price": 24.0,
                "reference_units": 55.0,
                "elasticity": -0.8,
                "evidence_label": "simulation",
                "notes": "冷启动模拟假设，不是观察到的需求。",
            },
        ],
        "price_candidates": [16, 19, 22, 24, 27, 29],
        "default_selection_rule": "base_case",
        "default_objective": "contribution_profit",
    }


def _incomplete(questions: list[dict], error: str | None = None) -> dict:
    return {
        "ok": False,
        "recommended_price": None,
        "candidates": [],
        "missing_inputs": questions,
        "error": error,
        "human_approval_required": True,
        "auto_execute": False,
        "explanation": "还缺少能交给定价引擎的输入。我不会编造成本、销量或弹性。",
    }


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _number(value) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("not a number")
    number = float(str(value).strip())
    if not isfinite(number):
        raise ValueError("not finite")
    return number


def _unwrap(raw):
    if isinstance(raw, dict):
        source = raw.get("source") or "user_input"
        return raw.get("value"), source
    return raw, "user_input"


def _resolve_costs(payload: dict, case: dict) -> tuple[dict, dict, list[dict]]:
    supplied = payload.get("costs") or {}
    if not isinstance(supplied, dict):
        return {}, {}, [{"field": "costs", "question": "成本需要按字段填写。请补上单位商品成本、其他变动成本、费率和固定成本。"}]
    use_sim = bool(payload.get("use_simulated_dataset"))
    resolved = {}
    provenance = {}
    questions = []
    for key, question in COST_FIELDS:
        if key in supplied:
            value, source = _unwrap(supplied[key])
            if _blank(value):
                questions.append({"field": key, "question": question})
                continue
            try:
                number = _number(value)
            except ValueError:
                questions.append({"field": key, "question": question})
                continue
            if source not in ALLOWED_SOURCES:
                questions.append({"field": key, "question": f"{question}请同时标明这个数字是模拟假设、用户输入，还是其他已有来源。"})
                continue
            if not _cost_in_range(key, number):
                questions.append({"field": key, "question": question})
                continue
            resolved[key] = number
            provenance[key] = {"value": number, "source": source, "label": SOURCE_LABELS[source]}
        elif use_sim:
            number = case["costs"][key]
            resolved[key] = number
            provenance[key] = {"value": number, "source": "simulation", "label": "模拟假设"}
        else:
            questions.append({"field": key, "question": question})
    return resolved, provenance, questions


def _cost_in_range(key: str, number: float) -> bool:
    if key == "fee_rate_pct":
        return 0 <= number < 100
    return number >= 0


def _cost_structure(costs: dict) -> CostStructure:
    return CostStructure(
        unit_cogs=costs["unit_cogs"],
        other_variable_cost_per_unit=costs["other_variable_cost_per_unit"],
        percentage_fee_rate=costs["fee_rate_pct"] / 100,
        fixed_period_cost=costs["fixed_period_cost"],
        unsold_unit_loss=costs["unsold_unit_loss"],
    )


def _scenarios(case: dict) -> list[DemandScenario]:
    built = []
    for item in case["scenarios"]:
        built.append(DemandScenario(
            name=item["name"],
            reference_price=item["reference_price"],
            reference_units=item["reference_units"],
            elasticity=item["elasticity"],
            evidence_label=item["evidence_label"],
            notes=item.get("notes", ""),
        ))
    return built


def _price_text(value: float) -> str:
    number = float(value)
    if abs(number - round(number)) < 1e-9:
        return str(int(round(number)))
    return f"{number:.2f}"


def _focus_detail(engine_row: dict, selection_rule: str) -> dict:
    details = engine_row["scenario_results"]
    if selection_rule == "base_case":
        return next(item for item in details if item["scenario"] == BASE_SCENARIO)
    values = engine_row["scenario_objective_values"]
    index = min(range(len(values)), key=lambda i: values[i])
    return details[index]


def _copy_scenario(item: dict) -> dict:
    label = SOURCE_LABELS.get(item["evidence_label"], item["evidence_label"])
    return {
        "name": item["scenario"],
        "label": SCENARIO_LABELS.get(item["scenario"], item["scenario"]),
        "evidence_label": item["evidence_label"],
        "evidence_label_zh": label,
        "expected_demand": item["expected_demand"],
        "expected_sales": item["expected_sales"],
        "revenue": item["gross_revenue"],
        "expected_profit": item["expected_contribution_profit"],
        "unit_contribution": item["unit_contribution"],
    }


def _scenario_item(engine_result: dict, price: float, scenario_name: str) -> dict:
    row = next(item for item in engine_result["candidate_results"] if item["price"] == price)
    return next(item for item in row["scenario_results"] if item["scenario"] == scenario_name)


def _explain(selection_rule: str, objective: str, selected: dict, other: dict | None) -> str:
    recommended = selected["recommended_price_under_assumptions"]
    rec = _price_text(recommended)
    selected_row = next(row for row in selected["candidate_results"] if row["price"] == recommended)
    focus = _focus_detail(selected_row, selection_rule)
    focus_label = SCENARIO_LABELS.get(focus["scenario"], focus["scenario"])
    selection_label = SELECTION_LABELS.get(selection_rule, selection_rule)
    objective_label = OBJECTIVE_LABELS.get(objective, objective)
    lines = [
        "下面的预计销量、销售额和预计利润都来自定价引擎，用的是模拟假设，不是这家店已经发生的销售事实。",
        f"你现在选的决策方法是「{selection_label}」，比较的是「{objective_label}」。在给出的候选价格里，引擎推荐 {rec} 元。",
        (
            f"按这个口径，{rec} 元对应「{focus_label}」情景：预计销量 {focus['expected_sales']:.1f} 件，"
            f"销售额 {focus['gross_revenue']:.2f} 元，预计贡献利润 {focus['expected_contribution_profit']:.2f} 元。"
            "这一行的证据标签是模拟假设。"
        ),
    ]
    if other is not None and objective == "contribution_profit":
        other_rule = "maximin" if selection_rule == "base_case" else "base_case"
        other_price = other["recommended_price_under_assumptions"]
        other_text = _price_text(other_price)
        anchor = selected if selection_rule == "base_case" else other
        conservative_at_rec = _scenario_item(anchor, recommended, "conservative")
        neutral_at_rec = _scenario_item(anchor, recommended, "base")
        if abs(other_price - recommended) > 1e-9:
            conservative_at_other = _scenario_item(anchor, other_price, "conservative")
            if selection_rule == "base_case":
                lines.append(
                    f"如果改成最差情景、优先保住利润，同一组模拟假设下引擎会推荐 {other_text} 元。"
                    f"中性情景看的是基准需求下哪个价格贡献利润最高，所以选出 {rec} 元"
                    f"（中性情景贡献利润 {neutral_at_rec['expected_contribution_profit']:.2f} 元）。"
                    f"最差情景不看最好的情况，而是先看每个价格在保守、中性、乐观里利润最低的一档。"
                    f"{rec} 元在保守情景只剩下 {conservative_at_rec['expected_contribution_profit']:.2f} 元，"
                    f"低于 {other_text} 元在保守情景的 {conservative_at_other['expected_contribution_profit']:.2f} 元。"
                    "高价每件赚得更多，但需求一差，销量掉得更快，最差那档就不划算。这是两种风险偏好下的不同选择。"
                )
            else:
                lines.append(
                    f"最差情景不会拿最乐观的销量做主建议。引擎先看每个候选价在保守、中性、乐观三种模拟假设里贡献利润最低的一档，再选这一档仍然最高的价格，所以是 {rec} 元。"
                    f"当前最差的一档是「{focus_label}」。"
                    f"同一组假设如果只看中性情景，引擎会推荐 {other_text} 元"
                    f"（中性情景贡献利润更高，但保守情景下 {other_text} 元的贡献利润是 {conservative_at_other['expected_contribution_profit']:.2f} 元，"
                    f"不如 {rec} 元的 {conservative_at_rec['expected_contribution_profit']:.2f} 元）。"
                    "日子按基准假设走时，可以更看中性情景；你想先保住差情况下的利润时，用现在这个结果。"
                )
        else:
            lines.append(
                f"同一组模拟假设下，中性情景和最差情景推荐的是同一个价格 {rec} 元。"
                "按当前成本，基准需求和最差需求都指向这个候选价。"
            )
    elif objective != "contribution_profit":
        lines.append(
            f"你把比较目标改成了「{objective_label}」。引擎仍用同一组候选价格和模拟需求，但排序时比较的是{objective_label}。"
            "预计利润仍会列在表里，供你看每个价格还能留下多少贡献利润。"
        )
    lines.append("这只是给定候选价格和假设下的比较，不是市场上唯一正确的价格。系统不会自动修改真实售价，要上架或调价需要你自己确认。")
    return "\n".join(lines)


def _assumptions(costs: dict, provenance: dict) -> list[str]:
    notes = [
        "保守、中性、乐观三个情景的参考销量和价格弹性都是模拟假设，不是本店账单里的销量，也不能当成已经验证的价格规律。",
        "未设置库存上限。预计销量来自恒定弹性需求；在不设库存时，引擎给出的期望销量等于需求均值。",
        "销售额是引擎按售价乘以预计销量得到的。预计利润是期间贡献利润：扣掉商品成本、其他变动成本和费率，再减去未售损失和期间固定成本。",
        "候选价格只在给定的几个价格里比较，不是连续价格上的全局最优。",
        "真实改价必须由经营者确认。",
    ]
    if costs["fixed_period_cost"] == 0:
        notes.append("期间固定成本为 0。这时的预计利润不能称为完整净利润。")
    edited = [key for key, item in provenance.items() if item["source"] != "simulation"]
    if edited:
        notes.append("你改过的成本按用户输入计算；没有改过的成本和全部需求情景仍是模拟假设。")
    else:
        notes.append("当前成本、费率和需求情景全部是模拟假设。")
    return notes


def optimize_for_demo(payload: dict | None) -> dict:
    """Validate inputs and return optimize_prices output for the demo page."""
    payload = payload or {}
    if not isinstance(payload, dict):
        return _incomplete([{"field": "payload", "question": "请按页面表单提交成本和决策方法。"}])
    case = simulated_case()
    if not payload.get("use_simulated_dataset"):
        return _incomplete([{
            "field": "dataset",
            "question": "请明确使用冷启动模拟数据集，或自行提供成本、需求情景和候选价格。系统不会自动填入模拟销量或弹性。",
        }])

    costs, provenance, questions = _resolve_costs(payload, case)
    if questions:
        return _incomplete(questions)

    selection_rule = payload.get("selection_rule") or case["default_selection_rule"]
    objective = payload.get("objective") or case["default_objective"]
    if selection_rule not in SELECTION_LABELS:
        return _incomplete([{"field": "selection_rule", "question": "请选择决策方法：中性情景，或最差情景（保护利润）。"}])
    if objective not in OBJECTIVE_LABELS:
        return _incomplete([{"field": "objective", "question": "请选择经营目标：贡献利润、销售额或预计销量。"}])

    try:
        cost_structure = _cost_structure(costs)
        scenarios = _scenarios(case)
        prices = list(case["price_candidates"])
    except (TypeError, ValueError) as exc:
        return _incomplete([{"field": "costs", "question": f"成本或情景参数无法交给定价引擎：{exc}"}])

    runs = {}
    try:
        for rule in ("base_case", "maximin"):
            runs[rule] = optimize_prices(
                costs=cost_structure,
                scenarios=scenarios,
                price_candidates=prices,
                selection_rule=rule,
                base_scenario=BASE_SCENARIO,
                objective=objective,
            )
        if selection_rule == "expected_value":
            optimize_prices(
                costs=cost_structure,
                scenarios=scenarios,
                price_candidates=prices,
                selection_rule="expected_value",
                base_scenario=BASE_SCENARIO,
                objective=objective,
            )
    except ValueError as exc:
        message = str(exc)
        if "probabilities" in message or selection_rule == "expected_value":
            return _incomplete([{
                "field": "scenario_probability",
                "question": "三种情景没有给出可以相加为 1 的概率，不能做概率加权。请改用中性情景，或改用最差情景来保护利润。",
            }])
        return _incomplete([{"field": "constraints", "question": f"定价引擎没有给出推荐价：{message}"}])

    selected = runs[selection_rule]
    other_rule = "maximin" if selection_rule == "base_case" else "base_case"
    other = runs[other_rule]
    recommended = selected["recommended_price_under_assumptions"]
    candidates = []
    for engine_row in selected["candidate_results"]:
        focus = _focus_detail(engine_row, selection_rule)
        candidates.append({
            "price": engine_row["price"],
            "recommended": engine_row["price"] == recommended,
            "feasible": True,
            "focus_scenario": focus["scenario"],
            "focus_scenario_label": SCENARIO_LABELS.get(focus["scenario"], focus["scenario"]),
            "evidence_label": focus["evidence_label"],
            "evidence_label_zh": SOURCE_LABELS.get(focus["evidence_label"], focus["evidence_label"]),
            "expected_sales": focus["expected_sales"],
            "revenue": focus["gross_revenue"],
            "expected_profit": focus["expected_contribution_profit"],
            "score": engine_row["score"],
            "scenarios": [_copy_scenario(item) for item in engine_row["scenario_results"]],
        })
    for item in case["scenarios"]:
        provenance[f"scenario:{item['name']}"] = {
            "value": {
                "reference_price": item["reference_price"],
                "reference_units": item["reference_units"],
                "elasticity": item["elasticity"],
            },
            "source": item["evidence_label"],
            "label": SOURCE_LABELS.get(item["evidence_label"], item["evidence_label"]),
        }
    break_even = break_even_units(recommended, cost_structure)
    return {
        "ok": True,
        "case_id": CASE_ID,
        "product_name": case["product_name"],
        "observed_facts": False,
        "engine": ENGINE_NAME,
        "model_note": "恒定弹性需求与单位经济性由定价引擎计算。推荐价只在给定候选价格内比较。",
        "selection_rule": selection_rule,
        "selection_label": SELECTION_LABELS[selection_rule],
        "objective": objective,
        "objective_label": OBJECTIVE_LABELS[objective],
        "recommended_price": recommended,
        "objective_value": selected["objective_value"],
        "price_floor": selected["price_floor"],
        "break_even_units": break_even,
        "engine_recommendations": {
            "base_case": runs["base_case"]["recommended_price_under_assumptions"],
            "maximin": runs["maximin"]["recommended_price_under_assumptions"],
        },
        "candidates": candidates,
        "input_provenance": provenance,
        "assumptions": _assumptions(costs, {key: value for key, value in provenance.items() if not key.startswith("scenario:")}),
        "explanation": _explain(selection_rule, objective, selected, other),
        "human_approval_required": True,
        "auto_execute": False,
        "missing_inputs": [],
    }

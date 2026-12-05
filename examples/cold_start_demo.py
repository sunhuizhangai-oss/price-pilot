from backend.cold_start_case import simulated_case
from backend.pricing_engine import CostStructure, DemandScenario, optimize_prices


def main():
    # Entirely simulated example; not a real store forecast.
    # Inputs live in backend.cold_start_case so the demo page uses the same case.
    case = simulated_case()
    raw_costs = case["costs"]
    costs = CostStructure(
        unit_cogs=raw_costs["unit_cogs"],
        other_variable_cost_per_unit=raw_costs["other_variable_cost_per_unit"],
        percentage_fee_rate=raw_costs["fee_rate_pct"] / 100,
        fixed_period_cost=raw_costs["fixed_period_cost"],
        unsold_unit_loss=raw_costs["unsold_unit_loss"],
    )
    scenarios = [
        DemandScenario(
            item["name"], item["reference_price"], item["reference_units"],
            item["elasticity"], evidence_label=item["evidence_label"],
        )
        for item in case["scenarios"]
    ]
    prices = case["price_candidates"]

    for rule in ("base_case", "maximin"):
        result = optimize_prices(
            costs=costs,
            scenarios=scenarios,
            price_candidates=prices,
            selection_rule=rule,
            base_scenario="base",
        )
        print(rule, result["recommended_price_under_assumptions"])


if __name__ == "__main__":
    main()

from backend.pricing_engine import CostStructure, DemandScenario, optimize_prices


def main():
    # Entirely simulated example; not a real bakery forecast.
    costs = CostStructure(
        unit_cogs=6,
        other_variable_cost_per_unit=1,
        percentage_fee_rate=0.05,
        fixed_period_cost=80,
    )
    scenarios = [
        DemandScenario("conservative", 24, 35, -1.6, evidence_label="simulation"),
        DemandScenario("base", 24, 45, -1.2, evidence_label="simulation"),
        DemandScenario("optimistic", 24, 55, -0.8, evidence_label="simulation"),
    ]
    prices = [16, 19, 22, 24, 27, 29]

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

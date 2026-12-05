"""Run a reproducible simulated HCMP portfolio example.

From repository root:
    python -m examples.run_hcmp_demo
"""
import json
from backend.hcmp import (
    ConsumerSegment, ProductAlternative, enumerate_price_portfolios,
    generate_synthetic_choice_tasks,
)


def main():
    segments = [
        ConsumerSegment("price_sensitive", 120, 0.018,
                        {"warmth": 0.25, "service": 0.05}),
        ConsumerSegment("quality_oriented", 80, 0.009,
                        {"warmth": 1.10, "service": 0.20}),
        ConsumerSegment("experience_oriented", 60, 0.012,
                        {"warmth": 0.25, "service": 1.00}),
    ]
    own = [
        ProductAlternative("basic", 599, {"warmth": 1.0, "service": 0.0},
                           True, 320, 0.0, 20),
        ProductAlternative("quality", 799, {"warmth": 2.0, "service": 0.3},
                           True, 410, 0.0, 15),
        ProductAlternative("premium_service", 999, {"warmth": 2.3, "service": 1.0},
                           True, 500, 0.0, 10),
    ]
    competitors = [
        ProductAlternative("competitor_value", 499,
                           {"warmth": 0.7, "service": 0.0},
                           False, evidence_label="simulated"),
        ProductAlternative("competitor_brand", 899,
                           {"warmth": 2.0, "service": 0.2},
                           False, evidence_label="simulated"),
    ]
    synthetic = generate_synthetic_choice_tasks(
        segments, own + competitors, tasks_per_segment=20, seed=20261205
    )
    result = enumerate_price_portfolios(
        segments, own, competitors,
        {
            "basic": [499, 549, 599, 649],
            "quality": [699, 749, 799, 849],
            "premium_service": [899, 949, 999, 1049],
        },
        fixed_period_cost=300,
    )
    print("Synthetic choice tasks:", synthetic["n_tasks"])
    print("All simulated:", synthetic["is_simulated"])
    print("Price vectors evaluated:", result["n_price_vectors"])
    print("Pareto portfolios:")
    for row in result["pareto_portfolios"]:
        print(json.dumps({
            "price_vector": row["price_vector"],
            "objectives": row["objectives"],
        }, ensure_ascii=False))
    print("Limitations:", " | ".join(result["limitations"]))


if __name__ == "__main__":
    main()

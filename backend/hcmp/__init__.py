"""HCMP: heterogeneous-consumer, differentiated-product, multi-objective pricing."""
from .model import (
    ConsumerSegment, ProductAlternative, choice_probabilities,
    evaluate_portfolio, dominates, pareto_frontier, enumerate_price_portfolios,
)
from .simulation import generate_synthetic_choice_tasks
from .estimation import fit_segmented_mnl, estimate_wtp, generate_randomized_design_tasks

__all__ = [
    "ConsumerSegment", "ProductAlternative", "choice_probabilities",
    "evaluate_portfolio", "dominates", "pareto_frontier",
    "enumerate_price_portfolios", "generate_synthetic_choice_tasks",
    "fit_segmented_mnl", "estimate_wtp", "generate_randomized_design_tasks",
]

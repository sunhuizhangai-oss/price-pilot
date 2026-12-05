"""HCMP: heterogeneous-consumer, differentiated-product, multi-objective pricing."""
from .model import (
    ConsumerSegment, ProductAlternative, choice_probabilities,
    evaluate_portfolio, dominates, pareto_frontier, enumerate_price_portfolios,
)
from .simulation import generate_synthetic_choice_tasks

__all__ = [
    "ConsumerSegment", "ProductAlternative", "choice_probabilities",
    "evaluate_portfolio", "dominates", "pareto_frontier",
    "enumerate_price_portfolios", "generate_synthetic_choice_tasks",
]

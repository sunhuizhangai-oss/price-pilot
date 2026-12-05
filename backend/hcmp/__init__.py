"""HCMP: heterogeneous-consumer, differentiated-product, multi-objective pricing."""
from .model import ConsumerSegment, ProductAlternative, evaluate_portfolio, pareto_frontier
from .simulation import generate_synthetic_choice_tasks

__all__ = [
    "ConsumerSegment", "ProductAlternative", "evaluate_portfolio",
    "pareto_frontier", "generate_synthetic_choice_tasks",
]

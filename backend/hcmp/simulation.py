"""Reproducible synthetic choice-task generator for HCMP testing."""
from __future__ import annotations

import random
from typing import Sequence

from .model import ConsumerSegment, ProductAlternative, choice_probabilities


def generate_synthetic_choice_tasks(
    segments: Sequence[ConsumerSegment],
    alternatives: Sequence[ProductAlternative],
    tasks_per_segment: int = 100,
    seed: int = 20261205,
) -> dict:
    """Generate simulated individual choices from known segment-level MNL.

    This validates the mechanics of simulation and downstream estimators.
    It is not real consumer research or evidence about a real market.
    """
    if tasks_per_segment <= 0:
        raise ValueError("tasks_per_segment must be positive")
    rng = random.Random(seed)
    tasks = []
    for segment in segments:
        probabilities = choice_probabilities(segment, alternatives)
        weights = [
            item["choice_probability"] for item in probabilities["alternatives"]
        ] + [probabilities["outside_option_probability"]]
        choices = [a.product_id for a in alternatives] + ["outside_option"]
        for index in range(tasks_per_segment):
            draw = rng.random()
            cumulative = 0.0
            chosen = choices[-1]
            for choice, probability in zip(choices, weights):
                cumulative += probability
                if draw <= cumulative:
                    chosen = choice
                    break
            tasks.append({
                "task_id": f"{segment.segment_id}-{index+1:05d}",
                "respondent_anon_id": f"SIM-{segment.segment_id}-{index+1:05d}",
                "segment_id": segment.segment_id,
                "alternatives": [
                    {
                        "product_id": a.product_id,
                        "price": a.price,
                        "attributes": dict(a.attributes),
                        "is_own": a.is_own,
                    } for a in alternatives
                ],
                "chosen_alternative_id": chosen,
                "source_type": "simulation",
                "is_simulated": True,
                "seed": seed,
            })
    return {
        "tasks": tasks,
        "n_tasks": len(tasks),
        "seed": seed,
        "is_simulated": True,
        "notice": "Synthetic choices generated from known parameters; not real consumer evidence.",
    }

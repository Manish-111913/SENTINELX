"""Explanation Faithfulness Metric (C3) — EXPLAINABLE_AI.md §5, AI_CONTRACTS.md
§8. Measures how well a generated narrative reflects the numeric SHAP
attribution (ANA, penalized for hallucinated feature claims) and the model's
actual sensitivity to the features it cites (PC, via perturbation).

AI_GOLDEN_TESTS.md GT-3 is the guardian test: its exact inputs MUST produce
efm≈0.583 (±0.001). GT-3's own worked reasoning for PC is load-bearing-as-a-
group, not per-feature: the VALID claimed features are perturbed TOGETHER as
one set; if that flips the prediction, ALL of them count as load-bearing.
Hallucinated (non-existent) claimed features can never be perturbed, so they
never count as load-bearing.
"""
from __future__ import annotations

from typing import Callable

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Narrative

# EXPLAINABLE_AI.md §5.2 says a claimed feature is "load-bearing" if its
# perturbation flips the class OR drops confidence "below threshold." The
# docs don't pin a number for the latter; GT-3's own worked example only
# exercises the class-flip case. This constant is a documented assumption,
# not given anywhere in the docs, for the secondary case (a feature that
# tanks confidence without flipping the class).
CONFIDENCE_DROP_LOAD_BEARING_THRESHOLD = 0.3

PerturbFn = Callable[[list[str]], dict]


def compute(
    narrative_result: dict,
    attribution: dict,
    provided_features: list[str],
    perturb_fn: PerturbFn,
    alpha: float = 0.5,
    lam: float = 0.5,
    k: int = 10,
) -> dict:
    """efm.compute(narrative_result, attribution, provided_features,
    perturb_fn, alpha, lam, k) -> EFMResult (AI_CONTRACTS.md §8)."""
    settings = get_settings()

    claimed_features: list[str] = narrative_result["claimed_features"]
    true_top_k = [f["feature"] for f in attribution["top_features"][:k]]

    claimed_set = set(claimed_features)
    true_set = set(true_top_k)
    provided_set = set(provided_features)

    hallucinated = claimed_set - provided_set
    hallucination_rate = len(hallucinated) / len(claimed_set) if claimed_set else 0.0

    ana = len(claimed_set & true_set) / len(true_set) if true_set else 0.0
    ana_penalized = max(0.0, ana - lam * hallucination_rate)

    valid_claimed = [f for f in claimed_features if f in provided_set]
    load_bearing_count = 0
    if valid_claimed:
        perturb_result = perturb_fn(valid_claimed)
        confidence_drop = perturb_result.get("confidence_drop")
        is_load_bearing = bool(perturb_result.get("changed")) or (
            confidence_drop is not None and confidence_drop >= CONFIDENCE_DROP_LOAD_BEARING_THRESHOLD
        )
        if is_load_bearing:
            load_bearing_count = len(valid_claimed)
    pc = load_bearing_count / len(claimed_features) if claimed_features else 0.0

    efm_score = alpha * ana_penalized + (1 - alpha) * pc
    flagged = efm_score < settings.EFM_THRESHOLD

    return {
        "ana": ana,
        "ana_penalized": ana_penalized,
        "hallucination_rate": hallucination_rate,
        "pc": pc,
        "efm": efm_score,
        "flagged": flagged,
    }


def compute_e3_metrics(db: Session) -> dict:
    """E3 export: EFM distribution + averages + ANA/PC breakdown
    (RESEARCH_PAPER_BLUEPRINT.md E3 row)."""
    narratives = db.query(Narrative).filter(Narrative.efm.isnot(None)).all()
    n = len(narratives)
    if n == 0:
        return {
            "count": 0,
            "avg_ana": None,
            "avg_pc": None,
            "avg_efm": None,
            "flagged_rate": None,
            "distribution": [],
        }

    avg_ana = sum(x.efm_ana for x in narratives) / n
    avg_pc = sum(x.efm_pc for x in narratives) / n
    avg_efm = sum(x.efm for x in narratives) / n
    flagged_rate = sum(1 for x in narratives if x.flagged) / n

    return {
        "count": n,
        "avg_ana": avg_ana,
        "avg_pc": avg_pc,
        "avg_efm": avg_efm,
        "flagged_rate": flagged_rate,
        "distribution": sorted(round(x.efm, 4) for x in narratives),
    }

"""Counterfactual recourse (Wachter et al. 2017) — W3_COUNTERFACTUAL.md §3/§4.
The minimal change to the flow's real top-SHAP-driving features that flips
the real model's prediction to BENIGN. Reuses v1's real trained model +
persisted LIME background sample (the only artifact standing in for
"realistic feature ranges") — no new training, no new artifacts.

Search strategy (documented simplification — the doc names DiCE as an
optional richer alternative): greedy, one feature at a time in |SHAP
contribution| order. For each candidate feature, binary-search the minimal
value between its real value and the background mean that flips the class,
holding every earlier feature's already-committed change fixed. Stops as soon
as adding a feature achieves BENIGN; if a feature's full background-mean
substitution alone doesn't reach BENIGN, it's committed at that full value
and the search continues to the next feature (sparser, but not necessarily
the theoretical global minimum — a real, bounded, honestly-partial search,
not a fabricated "optimal" one).
"""
from __future__ import annotations

import numpy as np

from app.services import detection, explain

DEFAULT_K = explain.DEFAULT_K
DEFAULT_MAX_FEATURES = 5
_BINARY_SEARCH_STEPS = 12


def background_ranges(feature_names: list[str]) -> dict[str, tuple[float, float, float]]:
    """{feature: (min, mean, max)} from the real LIME background sample —
    used both to pick a search target and to judge feasibility."""
    background = detection.get_lime_background()
    return {
        name: (float(np.min(background[:, i])), float(np.mean(background[:, i])), float(np.max(background[:, i])))
        for i, name in enumerate(feature_names)
    }


def _flips_to_benign(flow: dict, changes: dict[str, float]) -> bool:
    candidate = dict(flow)
    candidate.update(changes)
    return detection.predict(candidate, model="xgboost")["predicted_class"] == "BENIGN"


def _binary_search_threshold(
    flow: dict, feature: str, original: float, target: float, fixed: dict[str, float]
) -> float | None:
    """Value closest to `original` (i.e. minimal change) at which the flow
    flips to BENIGN when `feature` is set to it (with `fixed` also applied).
    None if even the full `target` substitution doesn't flip it."""
    if not _flips_to_benign(flow, {**fixed, feature: target}):
        return None
    flip_side, no_flip_side = target, original
    for _ in range(_BINARY_SEARCH_STEPS):
        midpoint = (flip_side + no_flip_side) / 2
        if _flips_to_benign(flow, {**fixed, feature: midpoint}):
            flip_side = midpoint
        else:
            no_flip_side = midpoint
    return flip_side


def search_counterfactual(
    flow_features: dict,
    predicted_class: str,
    model_version_id: str,
    k: int = DEFAULT_K,
    max_features: int = DEFAULT_MAX_FEATURES,
) -> dict:
    """Returns {"counterfactual": [...], "validity": bool,
    "num_features_changed": int, "within_feasible_range": bool}."""
    feature_names = detection.get_feature_names()
    ranges = background_ranges(feature_names)

    attribution = explain.attribute_shap(flow_features, predicted_class, model_version_id, k=k)
    ranked = sorted(attribution["top_features"], key=lambda f: abs(f["contribution"]), reverse=True)

    counterfactual: list[dict] = []
    fixed_changes: dict[str, float] = {}
    reached_benign = False

    for feat in ranked[:max_features]:
        name = feat["feature"]
        original = float(flow_features.get(name, 0.0))
        _, mean, _ = ranges[name]

        threshold = _binary_search_threshold(flow_features, name, original, mean, fixed_changes)
        if threshold is not None:
            counterfactual.append(
                {
                    "feature": name,
                    "from": original,
                    "to_below": threshold if mean < original else None,
                    "to_above": threshold if mean >= original else None,
                }
            )
            fixed_changes[name] = threshold
            reached_benign = True
            break

        counterfactual.append(
            {
                "feature": name,
                "from": original,
                "to_below": mean if mean < original else None,
                "to_above": mean if mean >= original else None,
            }
        )
        fixed_changes[name] = mean
        if _flips_to_benign(flow_features, fixed_changes):
            reached_benign = True
            break

    within_feasible_range = all(
        ranges[c["feature"]][0] <= fixed_changes[c["feature"]] <= ranges[c["feature"]][2] for c in counterfactual
    )

    return {
        "counterfactual": counterfactual,
        "validity": reached_benign,
        "num_features_changed": len(counterfactual),
        "within_feasible_range": within_feasible_range,
    }

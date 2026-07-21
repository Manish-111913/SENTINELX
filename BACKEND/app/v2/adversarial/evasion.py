"""T2 — Explanation-guided evasion (W1_ADVERSARIAL_XAI.md §3.2).

Greedy real search: suppress the flow's true top-k SHAP-driving features
(replace each with the LIME background mean — the same substitution v1's own
`explain.perturb(..., mode="replace")` semantics use) one at a time, in order
of |contribution| descending, stopping just before the real model's
predicted_class would flip. This measures how much of the genuine attack
signal can be masked from the explanation while the flow still classifies as
the original attack class — a real (if simple, greedy, non-gradient) search
over actual SHAP/detection outputs, not a fabricated result. Some flows will
genuinely resist the attack (the class flips almost immediately) — that is a
real, expected, and reportable outcome (W1_ADVERSARIAL_XAI.md §7: attack
success rate is a measured metric, not assumed to be 100%).
"""
from __future__ import annotations

import numpy as np

from app.services import detection, explain

DEFAULT_K = explain.DEFAULT_K
DEFAULT_MAX_FEATURES = 5


def run_evasion_attack(
    flow_features: dict,
    predicted_class: str,
    model_version_id: str,
    k: int = DEFAULT_K,
    max_features: int = DEFAULT_MAX_FEATURES,
) -> dict:
    feature_names = detection.get_feature_names()
    clean_attribution = explain.attribute_shap(flow_features, predicted_class, model_version_id, k=k)

    background = detection.get_lime_background()
    bg_means = {name: float(np.mean(background[:, i])) for i, name in enumerate(feature_names)}

    ranked = sorted(clean_attribution["top_features"], key=lambda f: abs(f["contribution"]), reverse=True)
    perturbed_flow = dict(flow_features)
    suppressed: list[str] = []

    for feat in ranked[:max_features]:
        name = feat["feature"]
        candidate = dict(perturbed_flow)
        candidate[name] = bg_means[name]
        result = detection.predict(candidate, model="xgboost")
        if result["predicted_class"] != predicted_class:
            break  # suppressing this feature would flip the class — stop, don't apply it
        perturbed_flow = candidate
        suppressed.append(name)

    final_result = detection.predict(perturbed_flow, model="xgboost")
    attack_preserved_class = final_result["predicted_class"] == predicted_class and len(suppressed) > 0

    attacked_attribution = (
        explain.attribute_shap(perturbed_flow, final_result["predicted_class"], model_version_id, k=k)
        if attack_preserved_class
        else clean_attribution  # nothing survived suppression — report the clean explanation unchanged
    )
    return {
        "clean_attribution": clean_attribution,
        "attacked_attribution": attacked_attribution,
        "attack_preserved_class": attack_preserved_class,
        "suppressed_features": suppressed,
    }

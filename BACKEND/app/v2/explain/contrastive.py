"""Contrastive / pertinent-negative recourse (Dhurandhar et al. 2018 CEM) —
W3_COUNTERFACTUAL.md §2/§4: which of the flow's own currently-present
top-SHAP features, if simply ABSENT, would alone remove the attack
classification. Reuses v1's real `explain.perturb(mode="remove")` verbatim —
the exact same mechanic E2/PC already uses, just checked against the specific
BENIGN target class instead of "did it change at all."
"""
from __future__ import annotations

from app.services import explain

DEFAULT_K = explain.DEFAULT_K


def search_contrastive_absent(
    flow_features: dict, predicted_class: str, model_version_id: str, k: int = DEFAULT_K
) -> list[str]:
    attribution = explain.attribute_shap(flow_features, predicted_class, model_version_id, k=k)
    ranked = sorted(attribution["top_features"], key=lambda f: abs(f["contribution"]), reverse=True)

    absent: list[str] = []
    for feat in ranked:
        result = explain.perturb(flow_features, [feat["feature"]], mode="remove")
        if result["perturbed"]["predicted_class"] == "BENIGN":
            absent.append(feat["feature"])
    return absent

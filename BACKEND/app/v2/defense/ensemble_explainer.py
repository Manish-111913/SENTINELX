"""SHLIME-style ensemble agreement (W1_ADVERSARIAL_XAI.md §4.1): LIME and SHAP
have complementary OOD vulnerabilities (Slack et al.'s scaffolding attack only
fools perturbation-based explainers querying synthetic points; it does not
touch SHAP's exact TreeExplainer), so disagreement between the two methods on
the SAME input is a manipulation signal.

Agreement is the Jaccard overlap of their top-k feature SETS. Both methods
already report `top_features` as feature NAMES (AI_CONTRACTS.md §3) — directly
comparable as sets without needing to reconcile SHAP's roughly-bounded scale
against LIME's unbounded local-regression weights.
"""
from __future__ import annotations


def ensemble_agreement(shap_attribution: dict, lime_attribution: dict) -> float:
    """Returns a 0..1 score; low = suspicious (the two explainers are citing
    substantially different evidence for the same prediction)."""
    shap_set = {f["feature"] for f in shap_attribution["top_features"]}
    lime_set = {f["feature"] for f in lime_attribution["top_features"]}
    union = shap_set | lime_set
    if not union:
        return 1.0
    return len(shap_set & lime_set) / len(union)

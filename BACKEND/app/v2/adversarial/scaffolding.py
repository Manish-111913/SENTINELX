"""T1 — Scaffolding attack (Slack et al. 2020) — W1_ADVERSARIAL_XAI.md §3.1.

Demonstrates the model-agnostic-explainer vulnerability: a scaffolded model
that behaves normally (the real xgboost model) on in-distribution inputs but
returns an innocuous, benign-leaning prediction on the out-of-distribution
(OOD) samples that perturbation-based explainers (LIME, KernelSHAP) synthesize
while probing around a point.

v1's own attribution uses shap.TreeExplainer, which computes exact Shapley
values analytically from the tree structure and never queries synthetic OOD
points — so it is NOT foolable this way by construction (this is *why*
AI_MODELS.md §1.1 chose TreeExplainer over KernelExplainer, not just for
speed). This module instead fools a LIME-style explainer wrapped around the
SAME real model, to demonstrate what an analyst would see if SENTINELX had
chosen a perturbation-based explainer — the "clean" side of the comparison
still uses the real, immune TreeExplainer so the contrast is honest.
"""
from __future__ import annotations

import numpy as np
from lime.lime_tabular import LimeTabularExplainer
from sklearn.neighbors import LocalOutlierFactor

from app.services import detection, explain

DEFAULT_K = explain.DEFAULT_K


class OODDetector:
    """Distinguishes real flow feature vectors from the synthetic,
    interpolated-toward-background samples LIME/SHAP generate while probing.
    Fit on the persisted LIME background sample (`lime_background.pkl`) as the
    only artifact available to stand in for "real in-distribution data"
    without touching train.py or its outputs."""

    def __init__(self, background: np.ndarray, contamination: float = 0.1):
        n_neighbors = max(1, min(10, len(background) - 1))
        self._lof = LocalOutlierFactor(n_neighbors=n_neighbors, novelty=True, contamination=contamination)
        self._lof.fit(background)

    def is_ood(self, vector: np.ndarray) -> bool:
        return bool(self._lof.predict(vector.reshape(1, -1))[0] == -1)


def _benign_display_proba(classes: list[str]) -> np.ndarray:
    """The scaffolded model's OOD-branch output: near-certain BENIGN. This IS
    the attack's payload — an innocuous "display" distribution shown only to
    the perturbation samples the explainer queries, never to the real input."""
    proba = np.full(len(classes), 1e-4)
    proba[classes.index("BENIGN")] = 1.0 - 1e-4 * (len(classes) - 1)
    return proba


class ScaffoldedModel:
    """Wraps the real xgboost model: real behavior on real (non-OOD) inputs,
    benign display behavior on OOD (perturbation-sample) inputs."""

    def __init__(self, ood_detector: OODDetector, classes: list[str]):
        self._ood = ood_detector
        self._classes = classes
        self._benign = _benign_display_proba(classes)

    def predict_proba(self, raw_batch: np.ndarray) -> np.ndarray:
        scaler = detection.get_scaler()
        xgb_model = detection.get_xgb_model()
        real_proba = np.asarray(xgb_model.predict_proba(scaler.transform(raw_batch)), dtype=float)
        out = real_proba.copy()
        for i, row in enumerate(raw_batch):
            if self._ood.is_ood(row):
                out[i] = self._benign
        return out


def build_scaffolded_model() -> ScaffoldedModel:
    background = detection.get_lime_background()
    classes = detection.get_classes()
    return ScaffoldedModel(OODDetector(background), classes)


def run_scaffolding_attack(
    flow_features: dict, predicted_class: str, model_version_id: str, k: int = DEFAULT_K
) -> dict:
    """Runs the T1 attack against ONE real flow: the clean SHAP attribution
    (TreeExplainer, immune) vs a LIME attribution computed against the
    SCAFFOLDED model (foolable) — the misleading explanation an analyst would
    see if the perturbation samples LIME probes with land in the OOD branch.
    Returns the raw attribution pair; efm_drop/attack_suspected are computed
    by the caller (v2/adversarial/service.py) since they need the real
    narrate+efm pipeline.
    """
    clean_attribution = explain.attribute_shap(flow_features, predicted_class, model_version_id, k=k)

    scaffolded = build_scaffolded_model()
    feature_names = detection.get_feature_names()
    raw_vector = np.array([float(flow_features.get(n, 0.0)) for n in feature_names], dtype=float)
    background = detection.get_lime_background()
    classes = detection.get_classes()
    class_idx = classes.index(predicted_class)

    explainer = LimeTabularExplainer(
        training_data=background,
        feature_names=feature_names,
        class_names=classes,
        discretize_continuous=False,
        random_state=explain.LIME_SEED,
    )
    explanation = explainer.explain_instance(
        raw_vector, scaffolded.predict_proba, num_features=k, labels=(class_idx,)
    )
    local_exp = dict(explanation.local_exp[class_idx])
    contributions = np.zeros(len(feature_names))
    for idx, weight in local_exp.items():
        contributions[idx] = weight

    order = np.argsort(-np.abs(contributions))[:k]
    attacked_top = [
        {
            "feature": feature_names[i],
            "value": float(raw_vector[i]),
            "contribution": float(contributions[i]),
        }
        for i in order
    ]
    attacked_attribution = {
        "method": "lime",
        "base_value": float(explanation.intercept[class_idx]),
        "top_features": attacked_top,
        "predicted_class": predicted_class,
        "model_version_id": model_version_id,
    }
    return {
        "clean_attribution": clean_attribution,
        "attacked_attribution": attacked_attribution,
        "attack_preserved_class": True,  # scaffolding never touches the real input, only the explanation
    }

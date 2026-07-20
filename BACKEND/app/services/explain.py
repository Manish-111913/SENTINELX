"""L1 Attribution: SHAP (primary, persisted at detection time) + LIME (on
demand) + perturbation validation (EXPLAINABLE_AI.md §2, AI_MODELS.md §1.1,
AI_ENV_SETUP.md §2-3).

SHAP, LIME, and perturbation all operate in `feature_names` order
(AI_CONTRACTS.md §1) and report each feature's RAW (unscaled) value — only the
vector actually fed to the model is scaled, internally.
"""
from __future__ import annotations

import numpy as np
from lime.lime_tabular import LimeTabularExplainer
from sqlalchemy.orm import Session

from app.services import detection
from app.services.preprocess import vector_from_flow

DEFAULT_K = 10
LIME_SEED = 42


def _top_k_from_contributions(
    feature_names: list[str], raw_vector: np.ndarray, contributions: np.ndarray, k: int
) -> list[dict]:
    order = np.argsort(-np.abs(contributions))[:k]
    return [
        {
            "feature": feature_names[i],
            "value": float(raw_vector[i]),
            "contribution": float(contributions[i]),
        }
        for i in order
    ]


def _shap_row_for_class(shap_values, class_idx: int) -> np.ndarray:
    """Handles the multiclass shape gotcha (AI_ENV_SETUP.md §2): shap_values may
    be a list-per-class OR a 3D (n_samples, n_features, n_classes) array,
    depending on the installed shap version."""
    if isinstance(shap_values, list):
        return np.asarray(shap_values[class_idx])[0]
    arr = np.asarray(shap_values)
    if arr.ndim == 3:
        return arr[0, :, class_idx]
    return arr[0]


def attribute_shap(
    flow: dict, predicted_class: str, model_version_id: str, k: int = DEFAULT_K
) -> dict:
    """AI_CONTRACTS.md §3 Attribution shape."""
    feature_names = detection.get_feature_names()
    classes = detection.get_classes()
    class_idx = classes.index(predicted_class)

    raw_vector = vector_from_flow(flow, feature_names)
    scaled_vector = detection.get_scaler().transform(raw_vector.reshape(1, -1))

    explainer = detection.get_shap_explainer()
    shap_values = explainer.shap_values(scaled_vector, check_additivity=False)
    contributions = _shap_row_for_class(shap_values, class_idx)

    expected_value = explainer.expected_value
    if isinstance(expected_value, (list, np.ndarray)):
        base_value = float(np.asarray(expected_value)[class_idx])
    else:
        base_value = float(expected_value)

    top_features = _top_k_from_contributions(feature_names, raw_vector, contributions, k)
    return {
        "method": "shap",
        "base_value": base_value,
        "top_features": top_features,
        "predicted_class": predicted_class,
        "model_version_id": model_version_id,
    }


def attribute_lime(
    flow: dict, predicted_class: str, model_version_id: str, k: int = DEFAULT_K
) -> dict:
    """AI_CONTRACTS.md §3 Attribution shape. Computed on demand only — never on
    the hot path (AI_ENV_SETUP.md §3)."""
    feature_names = detection.get_feature_names()
    classes = detection.get_classes()
    class_idx = classes.index(predicted_class)

    raw_vector = vector_from_flow(flow, feature_names)
    scaler = detection.get_scaler()
    xgb_model = detection.get_xgb_model()
    background = detection.get_lime_background()

    def classifier_fn(raw_batch: np.ndarray) -> np.ndarray:
        return xgb_model.predict_proba(scaler.transform(raw_batch))

    explainer = LimeTabularExplainer(
        training_data=background,
        feature_names=feature_names,
        class_names=classes,
        # Undiscretized so LIME's returned feature indices map 1:1 onto
        # feature_names, matching AI_CONTRACTS.md §3 ("feature: must be a name
        # in feature_names") exactly instead of a binned condition string.
        discretize_continuous=False,
        random_state=LIME_SEED,
    )
    explanation = explainer.explain_instance(
        raw_vector,
        classifier_fn,
        num_features=k,
        labels=(class_idx,),
    )
    local_exp = dict(explanation.local_exp[class_idx])  # {feature_index: weight}

    contributions = np.zeros(len(feature_names))
    for idx, weight in local_exp.items():
        contributions[idx] = weight

    top_features = _top_k_from_contributions(feature_names, raw_vector, contributions, k)
    base_value = float(explanation.intercept[class_idx])
    return {
        "method": "lime",
        "base_value": base_value,
        "top_features": top_features,
        "predicted_class": predicted_class,
        "model_version_id": model_version_id,
    }


def attribute(
    flow: dict,
    predicted_class: str,
    model_version_id: str,
    method: str = "shap",
    k: int = DEFAULT_K,
) -> dict:
    if method == "shap":
        return attribute_shap(flow, predicted_class, model_version_id, k=k)
    if method == "lime":
        return attribute_lime(flow, predicted_class, model_version_id, k=k)
    raise ValueError(f"Unknown attribution method: {method}")


def _background_mean(feature: str) -> float:
    feature_names = detection.get_feature_names()
    background = detection.get_lime_background()
    idx = feature_names.index(feature)
    return float(np.mean(background[:, idx]))


def perturb(flow: dict, features: list[str], mode: str = "remove", model: str = "xgboost") -> dict:
    """Reproduces the base paper's perturbation validation (EXPLAINABLE_AI.md
    §2): zero/replace the given features, re-run detection, and report whether
    the prediction changed (AI_CONTRACTS.md §4 PerturbResult)."""
    if mode not in ("remove", "replace"):
        raise ValueError(f"Unknown perturbation mode: {mode}")
    if not features:
        raise ValueError("features must be a non-empty list")

    original = detection.predict(flow, model=model)

    perturbed_flow = dict(flow)
    for name in features:
        perturbed_flow[name] = 0.0 if mode == "remove" else _background_mean(name)

    perturbed = detection.predict(perturbed_flow, model=model)

    return {
        "original": {
            "predicted_class": original["predicted_class"],
            "confidence": original["confidence"],
        },
        "perturbed": {
            "predicted_class": perturbed["predicted_class"],
            "confidence": perturbed["confidence"],
        },
        "changed": original["predicted_class"] != perturbed["predicted_class"],
        "confidence_drop": original["confidence"] - perturbed["confidence"],
        "features_perturbed": list(features),
    }


def run_perturbation_report(db: Session, k: int = DEFAULT_K, model: str = "xgboost") -> dict:
    """E2 export: per-class perturbation table (EXPLAINABLE_AI.md §2, §7) —
    reproduces the base paper's method over every alert that has a persisted
    SHAP attribution: remove its top-k features, measure flip rate and average
    confidence drop per predicted class."""
    from app.models import Alert, Attribution, Flow  # local import: avoid a service/model cycle

    rows = (
        db.query(Alert, Attribution, Flow)
        .join(Attribution, Attribution.alert_id == Alert.id)
        .join(Flow, Flow.id == Alert.flow_id)
        .filter(Attribution.method == "shap")
        .all()
    )

    buckets: dict[str, dict] = {}
    for alert, attribution, flow in rows:
        top_features = [f["feature"] for f in attribution.top_features_json[:k]]
        result = perturb(flow.features_json, top_features, mode="remove", model=model)
        bucket = buckets.setdefault(
            alert.predicted_class, {"n": 0, "n_changed": 0, "confidence_drop_sum": 0.0}
        )
        bucket["n"] += 1
        bucket["n_changed"] += int(result["changed"])
        bucket["confidence_drop_sum"] += result["confidence_drop"]

    table = [
        {
            "class": cls,
            "n": bucket["n"],
            "flip_rate": bucket["n_changed"] / bucket["n"] if bucket["n"] else 0.0,
            "avg_confidence_drop": bucket["confidence_drop_sum"] / bucket["n"]
            if bucket["n"]
            else 0.0,
        }
        for cls, bucket in sorted(buckets.items())
    ]
    return {"k": k, "mode": "remove", "model": model, "table": table}

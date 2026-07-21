"""Combines counterfactual + contrastive search into the Recourse object
(V2_AI_CONTRACTS.md W3), computed on demand for a real alert, and persists the
result into the alert's latest Action's justification_json (additive key —
matches the contract's "Justification Object gains: justification['recourse']").
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Action, Alert, Flow
from app.v2.explain import contrastive, counterfactual

DEFAULT_K = counterfactual.DEFAULT_K
DEFAULT_MAX_FEATURES = counterfactual.DEFAULT_MAX_FEATURES


class RecourseServiceError(ValueError):
    pass


def _describe_change(entry: dict) -> str:
    if entry.get("to_below") is not None:
        return f"{entry['feature']} < {entry['to_below']:.2f}"
    if entry.get("to_above") is not None:
        return f"{entry['feature']} > {entry['to_above']:.2f}"
    return entry["feature"]


def _build_note(counterfactual_result: dict, contrastive_absent: list[str], max_features: int) -> str:
    if counterfactual_result["validity"]:
        changes = " and ".join(_describe_change(e) for e in counterfactual_result["counterfactual"])
        note = f"Would be classified BENIGN if {changes}."
    else:
        note = (
            f"No counterfactual within the top {max_features} SHAP features reached BENIGN "
            "in this bounded search — a larger feature budget might."
        )
    if contrastive_absent:
        note += f" Removing {', '.join(contrastive_absent)} alone would also do it."
    return note


def generate_recourse(
    db: Session, alert_id: str, k: int = DEFAULT_K, max_features: int = DEFAULT_MAX_FEATURES
) -> dict:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise RecourseServiceError(f"Alert not found: {alert_id}")
    flow = db.get(Flow, alert.flow_id)
    if flow is None:
        raise RecourseServiceError(f"Flow not found for alert: {alert_id}")
    if alert.predicted_class == "BENIGN":
        raise RecourseServiceError("Recourse is only meaningful for a non-BENIGN alert")

    counterfactual_result = counterfactual.search_counterfactual(
        flow.features_json, alert.predicted_class, alert.model_version_id, k=k, max_features=max_features
    )
    contrastive_absent = contrastive.search_contrastive_absent(
        flow.features_json, alert.predicted_class, alert.model_version_id, k=k
    )

    recourse = {
        "counterfactual": counterfactual_result["counterfactual"],
        "contrastive_absent": contrastive_absent,
        "validity": counterfactual_result["validity"],
        "num_features_changed": counterfactual_result["num_features_changed"],
        "within_feasible_range": counterfactual_result["within_feasible_range"],
        "note": _build_note(counterfactual_result, contrastive_absent, max_features),
    }

    action = db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()
    if action is not None:
        justification = dict(action.justification_json)
        justification["recourse"] = recourse
        action.justification_json = justification
        db.commit()

    return recourse

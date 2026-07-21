"""Persists a real multi-agent narrative for a given alert
(W2_MULTIAGENT.md §4, V2_AI_CONTRACTS.md W2). On-demand (researcher-triggered)
rather than wired into the automatic ingestion pipeline — v1's automatic path
(narration_worker.process_alert) is untouched; this produces a SEPARATE
Narrative row (explainer_mode="multiagent") for the same alert so the
frontend can compare single vs multiagent side by side, per V2-S2's actual
ask. Reuses the SAME v1 `efm.compute` / `explain.perturb` narration_worker
already uses (V2_AI_CONTRACTS.md's hard rule: never fork EFM).
"""
from __future__ import annotations

import time

from sqlalchemy.orm import Session

from app.models import Action, Alert, Attribution, Flow, Narrative
from app.services import efm as efm_service
from app.services import explain, narrate
from app.services.llm import LLMClient
from app.v2 import shared
from app.v2.agents import orchestrator


class MultiagentServiceError(ValueError):
    pass


def _latest_action_for_alert(db: Session, alert_id: str) -> Action | None:
    return db.query(Action).filter(Action.alert_id == alert_id).order_by(Action.created_at.desc()).first()


def generate_multiagent_narrative(
    db: Session, alert_id: str, audience: str = "analyst", llm_client: LLMClient | None = None
) -> Narrative:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise MultiagentServiceError(f"Alert not found: {alert_id}")
    attribution_row = (
        db.query(Attribution).filter(Attribution.alert_id == alert.id, Attribution.method == "shap").first()
    )
    if attribution_row is None:
        raise MultiagentServiceError(f"No SHAP attribution yet for alert: {alert_id}")
    flow = db.get(Flow, alert.flow_id)
    if flow is None:
        raise MultiagentServiceError(f"Flow not found for alert: {alert_id}")

    detection = {"predicted_class": alert.predicted_class, "confidence": alert.confidence}
    attribution = {"top_features": attribution_row.top_features_json, "base_value": attribution_row.base_value}
    techniques = shared.techniques_for(db, alert)
    action_dict = shared.action_dict_for(db, alert, flow)
    correlated = shared.correlated_alert_count(db, alert)

    narrative_result, agent_trace = orchestrator.run(
        detection,
        attribution_row.top_features_json,
        techniques,
        action_dict,
        audience=audience,
        correlated_alerts=correlated,
        llm_client=llm_client,
    )

    provided_features = [f["feature"] for f in attribution_row.top_features_json]

    def perturb_fn(features: list[str]) -> dict:
        return explain.perturb(flow.features_json, features, mode="remove")

    efm_result = efm_service.compute(narrative_result, attribution, provided_features, perturb_fn)
    flagged = bool(efm_result["flagged"]) or narrative_result["fallback_used"]

    action = _latest_action_for_alert(db, alert.id)
    narrative = Narrative(
        alert_id=alert.id,
        action_id=action.id if action is not None else None,
        audience=audience,
        text=narrative_result["narrative"],
        claimed_features_json=narrative_result["claimed_features"],
        efm_ana=efm_result["ana"],
        efm_pc=efm_result["pc"],
        efm=efm_result["efm"],
        flagged=flagged,
        llm_provider=narrative_result["llm_provider"],
        model_name=narrative_result["model_name"],
        explainer_mode="multiagent",
        agent_trace_json=agent_trace,
    )
    db.add(narrative)
    db.commit()
    db.refresh(narrative)
    return narrative


def latest_trace(db: Session, alert_id: str) -> dict | None:
    narrative = (
        db.query(Narrative)
        .filter(Narrative.alert_id == alert_id, Narrative.explainer_mode == "multiagent")
        .order_by(Narrative.created_at.desc())
        .first()
    )
    return narrative.agent_trace_json if narrative is not None else None


# Fixed by construction (orchestrator.run always calls exactly Evidence ->
# Reasoning -> Coordinator; narrate.generate always makes exactly one call) —
# not measured per-run because both pipelines have no retry/branching that
# would change the count.
LLM_CALLS_SINGLE = 1
LLM_CALLS_MULTIAGENT = 3


def compute_e8_metrics(db: Session, sample_size: int = 5, llm_client: LLMClient | None = None) -> dict:
    """E8 (W2_MULTIAGENT.md §5/§6): paired single-vs-multiagent comparison on
    the SAME real alerts/evidence. Both narrations are freshly generated and
    timed inside this same call (never reused from whatever narration_worker
    already persisted for `single`) so latency is directly comparable, and
    both are scored via the SAME v1 `efm.compute` — never a forked metric.
    """
    alerts = (
        db.query(Alert)
        .join(Attribution, Attribution.alert_id == Alert.id)
        .filter(Alert.predicted_class != "BENIGN", Attribution.method == "shap")
        .order_by(Alert.ts.desc())
        .limit(sample_size)
        .all()
    )

    efm_single: list[float] = []
    efm_multiagent: list[float] = []
    efm_deltas: list[float] = []
    hallucination_single: list[float] = []
    hallucination_multiagent: list[float] = []
    latency_single: list[float] = []
    latency_multiagent: list[float] = []
    n_runs = 0

    for alert in alerts:
        attribution_row = (
            db.query(Attribution).filter(Attribution.alert_id == alert.id, Attribution.method == "shap").first()
        )
        flow = db.get(Flow, alert.flow_id) if attribution_row is not None else None
        if attribution_row is None or flow is None:
            continue

        detection_dict = {"predicted_class": alert.predicted_class, "confidence": alert.confidence}
        attribution = {"top_features": attribution_row.top_features_json, "base_value": attribution_row.base_value}
        techniques = shared.techniques_for(db, alert)
        action_dict = shared.action_dict_for(db, alert, flow)
        correlated = shared.correlated_alert_count(db, alert)
        provided_features = [f["feature"] for f in attribution_row.top_features_json]

        def perturb_fn(features: list[str], _flow=flow) -> dict:
            return explain.perturb(_flow.features_json, features, mode="remove")

        try:
            t0 = time.monotonic()
            single_result = narrate.generate(
                attribution, detection_dict, techniques, action_dict, audience="analyst", llm_client=llm_client
            )
            single_elapsed = time.monotonic() - t0
            single_efm = efm_service.compute(single_result, attribution, provided_features, perturb_fn)

            t0 = time.monotonic()
            multi_result, _trace = orchestrator.run(
                detection_dict, attribution_row.top_features_json, techniques, action_dict,
                audience="analyst", correlated_alerts=correlated, llm_client=llm_client,
            )
            multi_elapsed = time.monotonic() - t0
            multi_efm = efm_service.compute(multi_result, attribution, provided_features, perturb_fn)
        except Exception:
            continue

        n_runs += 1
        efm_single.append(single_efm["efm"])
        efm_multiagent.append(multi_efm["efm"])
        efm_deltas.append(multi_efm["efm"] - single_efm["efm"])
        hallucination_single.append(single_efm["hallucination_rate"])
        hallucination_multiagent.append(multi_efm["hallucination_rate"])
        latency_single.append(single_elapsed)
        latency_multiagent.append(multi_elapsed)

    def _mean(values: list[float]) -> float:
        return sum(values) / len(values) if values else 0.0

    return {
        "n": n_runs,
        "mean_efm_single": _mean(efm_single),
        "mean_efm_multiagent": _mean(efm_multiagent),
        "mean_efm_delta": _mean(efm_deltas),
        "mean_hallucination_rate_single": _mean(hallucination_single),
        "mean_hallucination_rate_multiagent": _mean(hallucination_multiagent),
        "mean_latency_seconds_single": _mean(latency_single),
        "mean_latency_seconds_multiagent": _mean(latency_multiagent),
        "llm_calls_single": LLM_CALLS_SINGLE,
        "llm_calls_multiagent": LLM_CALLS_MULTIAGENT,
    }

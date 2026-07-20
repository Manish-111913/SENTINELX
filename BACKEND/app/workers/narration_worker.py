"""Narration worker (BACKEND.md workers/, Roadmap Sprint 4): for a new
alert/action, generate the grounded narrative, compute EFM, attach both to
the alert's Justification Object, and — if the narrative is flagged (low EFM
or an LLM fallback) — force the related action to approval_required (BR-2).
Emits a WS 'narrative_ready' event.

Invoked synchronously from the ingestion pipeline / manual-action endpoint
today, since QUEUE_BACKEND=inprocess is the only backend implemented so far
(BACKEND.md §7). Swapping to a real background queue (QUEUE_BACKEND=redis)
later only changes *how* `process_alert` gets called, not its logic.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Action, Alert, Attribution, Flow, Narrative
from app.services import efm as efm_service
from app.services import events, explain, narrate, rag, xpe
from app.services.threat_map import CLASS_TECHNIQUE_MAP


def _latest_action_for_alert(db: Session, alert_id: str) -> Action | None:
    return (
        db.query(Action)
        .filter(Action.alert_id == alert_id)
        .order_by(Action.created_at.desc())
        .first()
    )


def process_alert(
    db: Session,
    alert: Alert,
    action: Action | None = None,
    audience: str = "analyst",
    llm_client=None,
) -> Narrative | None:
    attribution_row = (
        db.query(Attribution)
        .filter(Attribution.alert_id == alert.id, Attribution.method == "shap")
        .first()
    )
    if attribution_row is None:
        return None

    flow = db.get(Flow, alert.flow_id)
    if action is None:
        action = _latest_action_for_alert(db, alert.id)

    technique_id = CLASS_TECHNIQUE_MAP.get(alert.predicted_class)
    techniques = rag.retrieve(technique_id, alert.predicted_class, db=db) if technique_id else []

    attribution = {
        "top_features": attribution_row.top_features_json,
        "base_value": attribution_row.base_value,
    }
    detection = {"predicted_class": alert.predicted_class, "confidence": alert.confidence}
    action_dict = (
        {
            "type": action.action_type,
            "target": action.target,
            "policy": action.justification_json.get("policy"),
            # LLM_PROMPTS.md §1's exec-audience instructions reference the
            # business risk level directly.
            "risk_band": action.justification_json.get("risk_band"),
        }
        if action is not None
        else {"type": "SUGGEST_ONLY", "target": flow.src_ip, "policy": None, "risk_band": None}
    )

    narrative_result = narrate.generate(
        attribution, detection, techniques, action_dict, audience=audience, llm_client=llm_client
    )

    provided_features = [f["feature"] for f in attribution_row.top_features_json]

    def perturb_fn(features: list[str]) -> dict:
        return explain.perturb(flow.features_json, features, mode="remove")

    efm_result = efm_service.compute(narrative_result, attribution, provided_features, perturb_fn)
    flagged = bool(efm_result["flagged"]) or narrative_result["fallback_used"]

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
    )
    db.add(narrative)
    db.flush()

    if action is not None:
        justification = dict(action.justification_json)
        justification["narrative"] = narrative_result["narrative"]
        justification["faithfulness"] = {"efm": efm_result["efm"], "flagged": flagged}
        action.justification_json = justification
        xpe.reconcile_after_narration(db, action, flagged)

    db.commit()
    db.refresh(narrative)

    events.emit(
        "narrative_ready",
        {
            "narrative_id": narrative.id,
            "alert_id": alert.id,
            "action_id": action.id if action is not None else None,
            "efm": efm_result["efm"],
            "flagged": flagged,
        },
    )
    return narrative


def run(db: Session, audience: str = "analyst", llm_client=None) -> list[Narrative]:
    """Processes every alert that doesn't have a narrative yet."""
    narrated_alert_ids = {row[0] for row in db.query(Narrative.alert_id).all()}
    alerts = db.query(Alert).filter(~Alert.id.in_(narrated_alert_ids)).all() if narrated_alert_ids else db.query(Alert).all()

    results = []
    for alert in alerts:
        narrative = process_alert(db, alert, audience=audience, llm_client=llm_client)
        if narrative is not None:
            results.append(narrative)
    return results

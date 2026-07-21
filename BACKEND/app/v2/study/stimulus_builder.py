"""Builds W4 EFM-validation stimuli (W4_EFM_VALIDATION.md §2.1/§3): samples
real alerts that already have a real single-LLM narrative, and for a
requested fraction, plants a genuinely low-faithfulness variant by reusing
W1's scaffolding attack (the doc's own suggestion: "some via W1 attacks").
Every stimulus's efm/ana/pc is a real, computed number — planted or not.
"""
from __future__ import annotations

import random

from sqlalchemy.orm import Session

from app.models import Alert, Attribution, Flow, Narrative, StudyStimulus
from app.v2.adversarial import scaffolding
from app.v2.adversarial import service as adversarial_service

DEFAULT_N = 6
DEFAULT_PLANTED_FRACTION = 0.5


class StimulusBuilderError(ValueError):
    pass


def _faithful_stimulus(db: Session, alert: Alert) -> dict | None:
    """Uses the alert's REAL, already-computed single-LLM narrative as a
    faithful stimulus — no new LLM call needed."""
    narrative = (
        db.query(Narrative)
        .filter(Narrative.alert_id == alert.id, Narrative.audience == "analyst")
        .filter((Narrative.explainer_mode == "single") | (Narrative.explainer_mode.is_(None)))
        .order_by(Narrative.created_at.desc())
        .first()
    )
    if narrative is None or narrative.efm is None:
        return None
    attribution_row = (
        db.query(Attribution).filter(Attribution.alert_id == alert.id, Attribution.method == "shap").first()
    )
    if attribution_row is None:
        return None

    claimed = set(narrative.claimed_features_json)
    provided = {f["feature"] for f in attribution_row.top_features_json}
    hallucinated = claimed - provided
    hallucination_rate = len(hallucinated) / len(claimed) if claimed else 0.0

    return {
        "alert_id": alert.id,
        "attribution_json": {
            "top_features": attribution_row.top_features_json,
            "base_value": attribution_row.base_value,
        },
        "narrative": narrative.text,
        "claimed_features_json": narrative.claimed_features_json,
        "efm": narrative.efm,
        "ana": narrative.efm_ana if narrative.efm_ana is not None else 0.0,
        "pc": narrative.efm_pc if narrative.efm_pc is not None else 0.0,
        "hallucination_rate": hallucination_rate,
        "planted_low_faithfulness": False,
    }


def _planted_stimulus(db: Session, alert: Alert) -> dict | None:
    """Reuses W1's real scaffolding attack to produce a genuinely misleading
    narrative + a real (typically low) EFM — not a fabricated low score."""
    flow = db.get(Flow, alert.flow_id)
    if flow is None:
        return None

    ingredients = scaffolding.run_scaffolding_attack(flow.features_json, alert.predicted_class, alert.model_version_id)
    clean_attribution = ingredients["clean_attribution"]
    attacked_attribution = ingredients["attacked_attribution"]

    efm_result, narrative_result = adversarial_service.efm_for_shown_attribution(
        db, alert, flow, attacked_attribution, clean_attribution
    )
    return {
        "alert_id": alert.id,
        "attribution_json": attacked_attribution,
        "narrative": narrative_result["narrative"],
        "claimed_features_json": narrative_result["claimed_features"],
        "efm": efm_result["efm"],
        "ana": efm_result["ana"],
        "pc": efm_result["pc"],
        "hallucination_rate": efm_result["hallucination_rate"],
        "planted_low_faithfulness": True,
    }


def build_stimuli(
    db: Session,
    n: int = DEFAULT_N,
    planted_fraction: float = DEFAULT_PLANTED_FRACTION,
    seed: int | None = None,
) -> list[StudyStimulus]:
    candidates = (
        db.query(Alert)
        .join(Narrative, Narrative.alert_id == Alert.id)
        .filter(Alert.predicted_class != "BENIGN")
        .distinct()
        .order_by(Alert.ts.desc())
        .limit(max(n * 3, n))  # oversample: some candidates may fail to build (missing attribution, etc.)
        .all()
    )
    if not candidates:
        raise StimulusBuilderError("No non-BENIGN alerts with a narrative exist yet — replay some data first")

    rng = random.Random(seed)
    rng.shuffle(candidates)
    n_planted = round(n * planted_fraction)

    stimuli: list[StudyStimulus] = []
    for alert in candidates:
        if len(stimuli) >= n:
            break
        built = _planted_stimulus(db, alert) if len(stimuli) < n_planted else _faithful_stimulus(db, alert)
        if built is None:
            continue
        row = StudyStimulus(**built)
        db.add(row)
        stimuli.append(row)

    if not stimuli:
        raise StimulusBuilderError("Could not build any stimuli from the available alerts")

    db.commit()
    for row in stimuli:
        db.refresh(row)
    return stimuli

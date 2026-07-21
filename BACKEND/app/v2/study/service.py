"""Orchestrates the W4 study lifecycle: build -> export (blind) -> collect
real responses -> analyze. See app/v2/study/{stimulus_builder,analysis}.py
for the actual computations.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import StudyResponse, StudyStimulus
from app.v2.study import analysis, stimulus_builder


class StudyServiceError(ValueError):
    pass


def build_stimuli(db: Session, n: int, planted_fraction: float, seed: int | None = None) -> list[StudyStimulus]:
    return stimulus_builder.build_stimuli(db, n=n, planted_fraction=planted_fraction, seed=seed)


def export_study(db: Session) -> list[dict]:
    """The survey pack: EXCLUDES efm/ana/pc/hallucination_rate/
    planted_low_faithfulness (W4_EFM_VALIDATION.md §2.1: "an EFM score
    HIDDEN from participants") — only what a rater needs to see."""
    stimuli = db.query(StudyStimulus).order_by(StudyStimulus.created_at.asc()).all()
    return [
        {
            "stimulus_id": s.id,
            "attribution": s.attribution_json,
            "narrative": s.narrative,
        }
        for s in stimuli
    ]


def submit_response(
    db: Session, stimulus_id: str, participant_hash: str, faithfulness_rating: int, trust_rating: int
) -> StudyResponse:
    if db.get(StudyStimulus, stimulus_id) is None:
        raise StudyServiceError(f"Stimulus not found: {stimulus_id}")
    if not (1 <= faithfulness_rating <= 5) or not (1 <= trust_rating <= 5):
        raise StudyServiceError("Ratings must be on a 1..5 Likert scale")

    response = StudyResponse(
        stimulus_id=stimulus_id,
        participant_hash=participant_hash,
        faithfulness_rating=faithfulness_rating,
        trust_rating=trust_rating,
    )
    db.add(response)
    db.commit()
    db.refresh(response)
    return response


def get_study_results(db: Session) -> dict:
    stimuli = db.query(StudyStimulus).all()
    if not stimuli:
        raise StudyServiceError("No stimuli have been built yet — call build_stimuli first")
    responses = db.query(StudyResponse).all()

    correlation = analysis.human_efm_correlation(stimuli, responses)
    kappa = analysis.fleiss_kappa(responses)
    sensitivity = analysis.sensitivity_sweep(db, stimuli)
    ablation = analysis.ablation_auc(stimuli)
    points = analysis.correlation_points(stimuli, responses)

    return {
        "n_stimuli": len(stimuli),
        "n_responses": len(responses),
        "spearman_rho": correlation["spearman_rho"] if correlation is not None else None,
        "p_value": correlation["p_value"] if correlation is not None else None,
        "fleiss_kappa": kappa,
        "sensitivity": sensitivity,
        "ablation_auc": ablation,
        "points": points,
    }

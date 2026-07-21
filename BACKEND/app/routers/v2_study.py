"""W4 EFM-validation study endpoints (V2_INTEGRATION.md §5, W4_EFM_VALIDATION.md
§3): build/export/responses/results. Build+results are researcher-gated
(real computation over real alerts); submitting a response is open to any
authenticated user — anonymized `participant_hash`, no PII (W4 §6).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_role
from app.db import get_db
from app.schemas.v2_study import (
    BuildStimuliRequest,
    ExportStimulusOut,
    StimulusOut,
    StudyResultOut,
    SubmitResponseRequest,
)
from app.v2.study import service

router = APIRouter(prefix="/v2/study", tags=["v2-study"])

_RESEARCHER_ROLES = ("researcher", "admin")


@router.post("/build", response_model=list[StimulusOut])
def build_stimuli(
    payload: BuildStimuliRequest,
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
):
    try:
        return service.build_stimuli(db, n=payload.n, planted_fraction=payload.planted_fraction, seed=payload.seed)
    except service.stimulus_builder.StimulusBuilderError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.get("/export", response_model=list[ExportStimulusOut])
def export_study(
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
):
    return service.export_study(db)


@router.post("/responses", status_code=status.HTTP_201_CREATED)
def submit_response(
    payload: SubmitResponseRequest,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
) -> dict:
    try:
        response = service.submit_response(
            db, payload.stimulus_id, payload.participant_hash, payload.faithfulness_rating, payload.trust_rating
        )
    except service.StudyServiceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"id": response.id, "status": "recorded"}


@router.get("/results", response_model=StudyResultOut)
def get_study_results(
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
):
    try:
        return service.get_study_results(db)
    except service.StudyServiceError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


# W4_EFM_VALIDATION.md §3 literally names this endpoint "/v2/study/analyze" —
# kept as a real alias (not a rename) since the frontend already depends on
# /results; both paths run the exact same computation, never two versions.
@router.get("/analyze", response_model=StudyResultOut)
def analyze_study(
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
):
    return get_study_results(db)

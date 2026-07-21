"""W5 explainable-RL endpoints (V2_INTEGRATION.md §5): POST /v2/rl/train,
GET /v2/rl/compare/{alert_id}. Training is researcher-gated (real compute);
the comparison view is open to any authenticated role (fast inference, no
training), matching W3's recourse convention.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_role
from app.db import get_db
from app.schemas.v2_rl import PolicyComparisonOut, RLCheckpointOut, TrainRequest
from app.v2.rl import service
from app.v2.rl.common import RewardWeights
from app.v2.rl.policy_service import PolicyServiceError

router = APIRouter(prefix="/v2/rl", tags=["v2-rl"])

_RESEARCHER_ROLES = ("researcher", "admin")


@router.post("/train", response_model=RLCheckpointOut)
def train_policy(
    payload: TrainRequest,
    db: Session = Depends(get_db),
    _user=Depends(require_role(*_RESEARCHER_ROLES)),
):
    weights = RewardWeights(w_c=payload.w_c, w_d=payload.w_d, w_f=payload.w_f, w_l=payload.w_l)
    return service.train_and_persist(db, seeds=payload.seeds, total_timesteps=payload.total_timesteps, weights=weights)


@router.get("/compare/{alert_id}", response_model=PolicyComparisonOut)
def compare_policy(
    alert_id: str,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    try:
        return service.get_policy_comparison(db, alert_id)
    except service.RLServiceError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except PolicyServiceError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
